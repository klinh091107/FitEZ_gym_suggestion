"""Admin login, route protection, isolated preview and comparison tests.

None of these use a database: any attempt to open one makes the test fail.
"""

import os
import random
import sys
import unittest
from datetime import datetime, timezone
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("SECRET_KEY", "test-only-secret")
# The tests expect the demo password, whatever .env contains.
os.environ["ADMIN_PASSWORD"] = "12345678"

from data_layer import database, preview_store
from benchmark_layer.compared_algo import (
    SearchTimeout, brute_force_schedule, build_matrix, coverage_greedy_schedule,
    dag_shortest_path, dfs_path, kahn_has_cycle, knapsack_with_check,
    linear_scan_top_k, matrix_shortest_path, merge_sort_top_k
)
from dsa_core_layer.progression_planner import build_graph, dfs_topological_sort, shortest_path
from benchmark_layer.compared_algo import bitmask_dp_schedule
from dsa_core_layer.structures.max_heap import get_top_k
from interface_layer.web.app import app, GRAPH

PROFILE = {
    "height_cm": 170, "weight_kg": 70, "age": 25, "level": "intermediate",
    "goals": ["build_muscle"], "equipment": ["dumbbell", "barbell"], "focus_muscles": [],
    "session_min": 45, "sessions_per_day": 1, "days_per_week": 3,
    "has_pullup_bar": False, "include_stretch": True, "include_hip_mobility": True
}
ADMIN_GETS = [
    "/admin/api/profile", "/admin/api/metadata", "/admin/api/exercises",
    "/admin/api/progression?target=Bodyweight%20Squat", "/admin/api/workout-sets",
    "/admin/api/progress"
]
ADMIN_PAGES = ["/admin/preview"]


def token(client, page="/login"):
    client.get(page)
    with client.session_transaction() as session:
        return session["csrf_token"]


def admin_client():
    """A logged-in admin client and the headers needed for writes."""
    client = app.test_client()
    client.post("/login", data={
        "csrf_token": token(client), "login": "admin", "password": "12345678"
    })
    return client, {"X-CSRF-Token": token(client, "/admin/preview")}


class NoDatabaseTestCase(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(
            database, "get_engine", side_effect=AssertionError("The database was used")
        )
        self.engine = patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.engine.assert_not_called()


class AdminAccessTests(NoDatabaseTestCase):
    def test_guests_are_blocked(self):
        client = app.test_client()
        for url in ADMIN_PAGES:
            response = client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertTrue(response.location.endswith("/login"), url)
        for url in ADMIN_GETS:
            self.assertEqual(client.get(url).status_code, 401, url)

    def test_a_normal_user_is_blocked(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = 1
            session["csrf_token"] = "abc"
        for url in ADMIN_PAGES:
            self.assertEqual(client.get(url).status_code, 302, url)
        for url in ADMIN_GETS:
            self.assertEqual(client.get(url).status_code, 401, url)
        response = client.post("/admin/api/recommend", headers={"X-CSRF-Token": "abc"})
        self.assertEqual(response.status_code, 401)

    def test_wrong_credentials(self):
        client = app.test_client()
        # Anything but the exact admin account is looked up as a normal user.
        with mock.patch.object(database, "find_user_by_login", return_value=None):
            for login, password in [("admin", "wrong-password"), ("root", "12345678")]:
                response = client.post("/login", data={
                    "csrf_token": token(client), "login": login, "password": password
                })
                self.assertEqual(response.status_code, 401)
        self.assertEqual(client.get("/admin/preview").status_code, 302)

    def test_the_admin_name_cannot_be_registered(self):
        client = app.test_client()
        response = client.post("/register", data={
            "csrf_token": token(client, "/register"), "username": "Admin",
            "email": "someone@example.com", "password": "password123",
            "confirm_password": "password123"
        })
        self.assertEqual(response.status_code, 400)

    def test_login_pages_and_logout(self):
        client, headers = admin_client()
        for url in ADMIN_PAGES:
            response = client.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertIn(b"admin-badge", response.data)
        client.post("/admin/logout", data={"csrf_token": headers["X-CSRF-Token"]})
        self.assertEqual(client.get("/admin/preview").status_code, 302)

    def test_admin_session_expires(self):
        client, _ = admin_client()
        with client.session_transaction() as session:
            session["admin_since"] -= 3 * 60 * 60
        self.assertEqual(client.get("/admin/preview").status_code, 302)

    def test_admin_is_not_a_normal_user(self):
        client, _ = admin_client()
        self.assertEqual(client.get("/api/profile").status_code, 401)

    def test_writes_need_the_csrf_token(self):
        client, _ = admin_client()
        self.assertEqual(client.put("/admin/api/profile", json=PROFILE).status_code, 403)
        self.assertEqual(client.post("/admin/api/recommend").status_code, 403)


class PreviewTests(NoDatabaseTestCase):
    def test_every_user_feature_works_in_memory(self):
        client, headers = admin_client()
        today = datetime.now(timezone.utc).date().isoformat()
        for url in ADMIN_GETS[1:5]:
            self.assertEqual(client.get(url).status_code, 200, url)
        self.assertIsNone(client.get("/admin/api/profile").get_json()["profile"])
        self.assertEqual(client.post("/admin/api/recommend", headers=headers).status_code, 400)

        saved = client.put(f"/admin/api/profile?date={today}", json=PROFILE, headers=headers)
        self.assertEqual(saved.status_code, 200)
        plan = client.post("/admin/api/recommend", headers=headers).get_json()
        self.assertEqual(len(plan["schedule"]), 3)
        self.assertEqual(client.get("/admin/api/profile").get_json()["plan"], plan)

        names = [plan["top_k"][0]["name"]]
        for done, count in [(True, 1), (True, 1), (False, 0)]:
            progress = client.put("/admin/api/progress", headers=headers, json={
                "date": today, "slot": "today", "exercises": names, "done": done
            }).get_json()
            self.assertEqual(len(progress["completions"]), count)

        # A changed profile clears the old plan, as for a normal user.
        client.put("/admin/api/profile", json=dict(PROFILE, days_per_week=2), headers=headers)
        self.assertIsNone(client.get("/admin/api/profile").get_json()["plan"])

    def test_previews_are_separate_and_forgotten_on_logout(self):
        first, first_headers = admin_client()
        second, _ = admin_client()
        first.put("/admin/api/profile", json=PROFILE, headers=first_headers)
        self.assertIsNone(second.get("/admin/api/profile").get_json()["profile"])
        with first.session_transaction() as session:
            preview_id = session["preview_id"]
        self.assertIn(preview_id, preview_store._previews)
        first.post("/admin/logout", data={"csrf_token": first_headers["X-CSRF-Token"]})
        self.assertNotIn(preview_id, preview_store._previews)


class BaselineTests(unittest.TestCase):
    def test_ranking_baselines_match_the_heap(self):
        random.seed(1)
        for count in [0, 1, 7, 60]:
            items = [((random.randint(0, 4), random.randint(1, 3), number), None)
                     for number in range(count)]
            for k in [0, 3, count + 2]:
                expected = get_top_k(items, k)
                self.assertEqual(linear_scan_top_k(items, k), expected)
                self.assertEqual(merge_sort_top_k(items, k), expected)

    def test_graph_baselines(self):
        names, index_of, matrix = build_matrix(GRAPH)
        for target in GRAPH.adjacency_list:
            shortest = shortest_path(GRAPH, target)
            self.assertEqual(len(matrix_shortest_path(names, index_of, matrix, target)), len(shortest))
            path = dfs_path(GRAPH, target)
            self.assertEqual(path[-1], target)
            for start, end in zip(path, path[1:]):
                self.assertIn(end, GRAPH.adjacency_list[start])

    def test_dfs_is_not_always_shortest(self):
        graph = build_graph([["A", "B"], ["A", "C"], ["B", "D"], ["C", "E"], ["E", "D"]])
        self.assertEqual(shortest_path(graph, "D"), ["A", "B", "D"])
        self.assertEqual(dfs_path(graph, "D"), ["A", "C", "E", "D"])

    def test_topological_sort_and_dag_path(self):
        cycle, order = dfs_topological_sort(GRAPH)
        self.assertFalse(cycle)
        for start, targets in GRAPH.adjacency_list.items():
            for end in targets:
                self.assertLess(order.index(start), order.index(end))
        for target in GRAPH.adjacency_list:
            self.assertEqual(len(dag_shortest_path(GRAPH, target)), len(shortest_path(GRAPH, target)))
        self.assertTrue(dfs_topological_sort(build_graph([["A", "B"], ["B", "A"]]))[0])
        self.assertFalse(kahn_has_cycle(GRAPH))
        self.assertTrue(kahn_has_cycle(build_graph([["A", "B"], ["B", "A"]])))

    def test_scheduler_alternatives(self):
        random.seed(3)
        for _ in range(150):
            items = [{"score": random.randint(1, 9), "units": random.randint(1, 8),
                      "bit": 1 << random.randrange(4)} for _ in range(random.randint(0, 9))]
            budget = random.randint(0, 20)
            # With no group rule, brute force gives the true knapsack optimum.
            best = brute_force_schedule(items, budget, 0, 5)[1]
            self.assertEqual(knapsack_with_check(items, budget, 3)[1], best)
            exact = bitmask_dp_schedule(items, budget, 3, 4)
            for function in [knapsack_with_check, coverage_greedy_schedule]:
                chosen, score, met = function(items, budget, 3)
                self.assertEqual(len(chosen), len(set(chosen)))
                self.assertLessEqual(sum(items[index]["units"] for index in chosen), budget)
                self.assertEqual(score, sum(items[index]["score"] for index in chosen))
                if met:
                    self.assertTrue(exact[2])
                    self.assertLessEqual(score, exact[1])

    def test_dp_matches_brute_force(self):
        random.seed(2)
        for _ in range(150):
            items = [{"score": random.randint(1, 9), "units": random.randint(1, 8),
                      "bit": 1 << random.randrange(4)} for _ in range(random.randint(0, 9))]
            budget = random.randint(0, 20)
            _, score, met = bitmask_dp_schedule(items, budget, 3, 4)
            _, brute_score, brute_met = brute_force_schedule(items, budget, 3, 5)
            self.assertEqual(met, brute_met)
            if met:
                # When the group rule cannot be met, the DP falls back to the most groups.
                self.assertEqual(score, brute_score)

    def test_brute_force_times_out(self):
        items = [{"score": 1, "units": 1, "bit": 1}] * 40
        with self.assertRaises(SearchTimeout):
            brute_force_schedule(items, 40, 3, 0.05)


class LiveComparisonTests(NoDatabaseTestCase):
    def test_tables_follow_the_chosen_profile_and_target(self):
        client, headers = admin_client()
        self.assertEqual(client.get("/admin/api/compare/ranking").status_code, 400)
        client.put("/admin/api/profile", json=PROFILE, headers=headers)
        for url, row_counts in [("ranking", [3]), ("scheduler", [5]),
                                ("graph?target=Barbell%20Squat", [3, 2])]:
            response = client.get("/admin/api/compare/" + url)
            self.assertEqual(response.status_code, 200, url)
            tables = response.get_json()["tables"]
            self.assertEqual([len(table["rows"]) for table in tables], row_counts)
        self.assertEqual(client.get("/admin/api/compare/graph?target=x").status_code, 400)
        self.assertEqual(client.get("/admin/api/compare/other").status_code, 404)

    def test_only_the_admin_can_compare(self):
        self.assertEqual(app.test_client().get("/admin/api/compare/ranking").status_code, 401)


if __name__ == "__main__":
    unittest.main()
