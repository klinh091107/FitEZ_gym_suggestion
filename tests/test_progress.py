"""Tests for exercise families, node colours and Next up."""

import os
import sys
import unittest
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from application_logic_layer.progress import build_progress, goals_to_keep
from dsa_core_layer.progression_planner import build_graph, find_families, node_statuses

GRAPH = build_graph([["A", "B"], ["B", "C"], ["D", "C"], ["X", "Y"]])
BY_NAME = {name: {"level": "beginner", "equipment": "body only", "needs_bar": False}
           for name in "ABCDXY"}
MONDAY = date(2026, 3, 2)


class ProgressTests(unittest.TestCase):
    def test_families_are_connected_groups(self):
        families = [set(members) for members in find_families(GRAPH)]
        self.assertEqual(families, [set("ABCD"), set("XY")])

    def test_node_statuses(self):
        self.assertEqual(node_statuses(GRAPH, set()), {
            "A": "next", "B": "locked", "C": "locked", "D": "next", "X": "next", "Y": "locked"
        })
        # One mastered parent is enough to open a step.
        statuses = node_statuses(GRAPH, {"B"})
        self.assertEqual((statuses["B"], statuses["C"]), ("mastered", "next"))

    def test_summary(self):
        completions = [
            {"name": "X", "slot": "today", "date": MONDAY - timedelta(days=1)},
            {"name": "A", "slot": "today", "date": MONDAY},
            {"name": "B", "slot": "Day 1", "date": MONDAY},
        ]
        profile = {"days_per_week": 3, "equipment": [], "has_pullup_bar": False}
        result = build_progress(completions, profile, GRAPH, BY_NAME, MONDAY)
        self.assertEqual(len(result["completions"]), 2)  # last Sunday is another week
        self.assertEqual([family["percent"] for family in result["families"]], [50, 50])
        self.assertEqual([item["name"] for item in result["next_up"]], ["C", "Y"])

    def test_next_up_without_progress_is_the_first_exercise(self):
        result = build_progress([], None, GRAPH, BY_NAME, MONDAY)
        self.assertEqual([item["name"] for item in result["next_up"]], ["A", "X"])

    def test_next_up_follows_a_mastered_step_before_other_starts(self):
        # A is still an untouched start, but C follows the mastered D.
        done = [{"name": "D", "slot": "today", "date": MONDAY}]
        result = build_progress(done, None, GRAPH, BY_NAME, MONDAY)
        self.assertEqual([item["name"] for item in result["next_up"]], ["C", "X"])

    def test_tracker_counts_sessions(self):
        def tick(name, day, slot="today"):
            return {"name": name, "slot": slot, "date": day}

        completions = [
            tick("A", date(2025, 12, 31)),       # last year
            tick("A", date(2026, 1, 5)),         # this year, another month
            tick("A", MONDAY - timedelta(1)),    # 1 March: this month, last week
            tick("A", MONDAY, "Day 1"),          # one session with the next two ticks
            tick("A", MONDAY),
            tick("B", MONDAY),
            tick("C", MONDAY + timedelta(1), "Day 2"),  # two plan days, two sessions
            tick("D", MONDAY + timedelta(1), "Day 3"),
        ]
        tracker = build_progress(
            completions, None, GRAPH, BY_NAME, MONDAY + timedelta(1)
        )["tracker"]
        self.assertEqual(
            (tracker["week_count"], tracker["month_count"], tracker["year_count"]), (3, 4, 5)
        )
        self.assertIsNone(tracker["weekly_goal"])
        self.assertEqual(
            [[item["name"] for item in session["exercises"]] for session in tracker["week_sessions"]],
            [["A", "B"], ["C"], ["D"]]
        )

    def test_streak_counts_weeks_that_reached_the_goal(self):
        profile = {"days_per_week": 2, "equipment": [], "has_pullup_bar": False}

        def streak(weeks):
            """weeks maps "weeks ago" to the number of sessions in that week."""
            completions = []
            for ago, count in weeks.items():
                for offset in range(count):
                    day = MONDAY - timedelta(weeks=ago) + timedelta(days=offset)
                    completions.append({"name": "A", "slot": "today", "date": day})
            today = MONDAY + timedelta(days=6)
            return build_progress(completions, profile, GRAPH, BY_NAME, today)["tracker"]["streak_weeks"]

        self.assertEqual(streak({}), 0)
        self.assertEqual(streak({0: 1, 1: 2, 2: 3}), 2)  # this week is still open
        self.assertEqual(streak({0: 2, 1: 2, 2: 2}), 3)
        self.assertEqual(streak({0: 2, 1: 1, 2: 2}), 1)  # a missed week breaks it
        self.assertEqual(streak({2: 2}), 0)

    def test_changing_the_goal_keeps_earlier_weeks(self):
        last_week = MONDAY - timedelta(weeks=1)
        completions = [{"name": "A", "slot": "today", "date": day} for day in
                       [last_week, last_week + timedelta(1), MONDAY, MONDAY + timedelta(1)]]
        today = MONDAY + timedelta(1)

        # Both weeks reached the old goal of 2, so both keep it.
        kept = goals_to_keep(completions, {}, 2, today)
        self.assertEqual(kept, {last_week: 2, MONDAY: 2})
        profile = {"days_per_week": 5, "equipment": [], "has_pullup_bar": False}
        tracker = build_progress(completions, profile, GRAPH, BY_NAME, today, kept)["tracker"]
        self.assertEqual(
            (tracker["streak_weeks"], tracker["weekly_goal"], tracker["profile_goal"]), (2, 2, 5)
        )

        # An unfinished current week follows the new goal.
        kept = goals_to_keep(completions, {last_week: 2}, 3, today)
        self.assertEqual(kept, {MONDAY: None})
        # A stored past week is never overwritten.
        self.assertNotIn(last_week, goals_to_keep(completions, {last_week: 1}, 4, today))


if __name__ == "__main__":
    unittest.main()
