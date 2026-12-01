"""Timed comparison tables for the Admin User Preview.

The inputs come from what was chosen in the preview: the saved profile, or the
target exercise on the Progression tab. Every number is measured at request time.
"""

from application_logic_layer.profile_parser import parse_profile
from benchmark_layer.benchmark import (
    DEFAULT_REPEATS, get_data, measure, weekly_input
)
from benchmark_layer.compared_algo import (
    coverage_greedy_schedule, dag_shortest_path, dfs_path, dfs_topological_sort,
    knapsack_with_check, linear_scan_top_k, merge_sort_top_k
)
from dsa_core_layer.exercise_ranker import passes_filters, score_exercise
from dsa_core_layer.progression_graph import build_graph, has_cycle, shortest_path
from dsa_core_layer.scheduler import (
    MIN_GROUPS, POOL_CAP, daily_budget_minutes, generate_weekly_schedule, solve_bitmask_dp,
    solve_daily_hybrid
)
from dsa_core_layer.structures.max_heap import get_top_k

TOP_K = 5


def build_table(title, input_label, algorithms):
    """algorithms: list of (name, current?, worst, average, space, note, function, describe).

    describe(result) returns one sentence about what that algorithm produced.
    """
    rows = []
    results = []
    for name, current, worst, average, space, note, function, describe in algorithms:
        median_ms, _, result = measure(function, DEFAULT_REPEATS)
        results.append(result)
        rows.append({
            "name": name, "current": current, "time_ms": median_ms, "worst": worst,
            "average": average, "space": space, "note": note, "describe": describe
        })
    # Describe after all runs, so descriptions can compare with the app's algorithm.
    for row, result in zip(rows, results):
        row["result"] = row.pop("describe")(result, results)
    fastest = min(rows, key=lambda row: row["time_ms"])
    for row in rows:
        row["fastest"] = row is fastest
    return {"title": title, "input": input_label, "repeats": DEFAULT_REPEATS, "rows": rows}


# ---------- 1. Ranking ----------

def compare_ranking(profile):
    profile = parse_profile(profile)
    dataset = get_data()["dataset"]
    items = []
    for exercise in dataset["main_pool"]:
        if passes_filters(exercise, profile):
            score = score_exercise(exercise, profile, dataset["beginner_bonus_names"])
            items.append(((score, exercise["n_groups"], exercise["id"]), exercise))

    def describe(result, results):
        if not result:
            return "No exercise passes the filters."
        same = "same as MaxHeap" if result == results[0] else "DIFFERENT from MaxHeap"
        return f"Top {len(result)} {same}; first: {result[0][1]['name']}."

    algorithms = [
        ("MaxHeap (heapify + k pops)", True, "O(N + k log N)", "O(N + k log N)", "O(N)",
         "Bottom-up heapify, then k pops.", lambda: get_top_k(items, TOP_K), describe),
        ("Merge sort + take k", False, "O(N log N + k)", "O(N log N + k)", "O(N)",
         "Does the same work for any input order.", lambda: merge_sort_top_k(items, TOP_K), describe),
        ("Linear scan repeated k times", False, "O(kN)", "O(kN)", "O(N)",
         "Works on an O(N) copy so the input is not changed.",
         lambda: linear_scan_top_k(items, TOP_K), describe)
    ]
    label = f"N = {len(items)} candidates after filter, k = {TOP_K}"
    return {"tables": [build_table("Ranking (top-5 exercises)", label, algorithms)]}


# ---------- 2. Progression ----------

def compare_graph(target):
    graph = build_graph(get_data()["edges"])
    if target not in graph.adjacency_list:
        raise ValueError("Choose an exercise listed in the progression search.")
    vertices = len(graph.adjacency_list)
    edges = sum(len(targets) for targets in graph.adjacency_list.values())

    def describe_path(path, results):
        steps = len(path)
        verdict = "shortest" if steps == len(results[0]) else "NOT shortest"
        return f"{steps} exercises ({verdict}): {' → '.join(path)}."

    path_algorithms = [
        ("BFS on adjacency list", True, "O(V + E)", "O(V + E)", "O(V)",
         "Fewest steps. Stops at the target.", lambda: shortest_path(graph, target), describe_path),
        ("DAG shortest path (DP in topological order)", False, "O(V + E)", "O(V + E)", "O(V)",
         "Includes the topological sort. Could handle weighted edges with a small change.",
         lambda: dag_shortest_path(graph, target), describe_path),
        ("DFS path search", False, "O(V + E)", "O(V + E)", "O(V)",
         "Finds a path, not guaranteed shortest.", lambda: dfs_path(graph, target), describe_path)
    ]

    def describe_check(cycle, results):
        return "Cycle found." if cycle else "No cycle: the graph is a DAG."

    check_algorithms = [
        ("Kahn's topological sort", True, "O(V + E)", "O(V + E)", "O(V)",
         "In-degree and queue. The app runs this at startup.",
         lambda: has_cycle(graph), describe_check),
        ("DFS topological sort + cycle check", False, "O(V + E)", "O(V + E)", "O(V)",
         "3-colour marking; a back edge means a cycle.",
         lambda: dfs_topological_sort(graph)[0], describe_check)
    ]
    size = f"V = {vertices}, E = {edges}"
    return {"tables": [
        build_table("Progression path", f"Target: {target} · {size}", path_algorithms),
        build_table("Cycle check (whole graph, a different task)", size, check_algorithms)
    ]}


# ---------- 3. Weekly scheduler ----------

def compare_scheduler(profile):
    profile = parse_profile(profile)
    dataset = get_data()["dataset"]
    week_args = weekly_input(dataset, profile)
    days = profile["days_per_week"]
    daily_minutes = daily_budget_minutes(profile)

    def plan(solver):
        """The whole week, every day solved with `solver`."""
        return lambda: generate_weekly_schedule(*week_args, solver=solver)

    def rank(week):
        """(days meeting the group rule, total score, groups) over the whole week."""
        main = [exercise for day in week for exercise in day["exercises"]
                if exercise["group"] != "Cardio"]
        met = sum(1 for day in week if day["min_groups_met"])
        return met, round(sum(day["score"] for day in week), 2), len({e["group"] for e in main})

    def describe(week, results):
        met, score, groups = rank(week)
        best_met, best_score, best_groups = max(rank(other) for other in results)
        muscles = len({
            exercise["primary_muscle"].strip().lower()
            for day in week for exercise in day["exercises"] if exercise["group"] != "Cardio"
        })
        minutes = sum(day["execution_minutes"] + day["rest_minutes"] for day in week)
        if met < best_met:
            verdict = f"breaks the {MIN_GROUPS}-group rule on {days - met} day(s)"
        elif (met, score) != (best_met, best_score):
            verdict = "not optimal"
        elif groups < best_groups:
            verdict = "optimal score, fewer groups"
        else:
            verdict = "optimal"
        return (f"Week: score {score:g}, {minutes:g} min of main exercises, {groups} groups, "
                f"{muscles} primary muscles: {verdict}.")

    algorithms = [
        ("Knapsack DP + post-check → Bitmask DP fallback", True,
         "Θ(nT) best, O(n·T·2^m·K) worst", "Θ(nT) best, O(n·T·2^m·K) worst",
         "O(nT) best, O(T·2^m·K) worst",
         "Knapsack first. If it trains fewer than 3 groups, the exact bitmask DP runs. Per day.",
         plan(solve_daily_hybrid), describe),
        ("Bitmask DP only", False, "O(n·T·2^m·K)", "O(n·T·2^m·K)", "O(T·2^m·K)",
         "dp[t][mask]. Each state keeps its chosen list (K items). Always runs. Per day.",
         plan(solve_bitmask_dp), describe),
        ("Coverage-first greedy", False, "O(nm + n log n)", "O(nm + n log n)", "O(n)",
         "Covers 3 groups first when time allows. Optimality not guaranteed.",
         plan(lambda items, budget, groups, _m: coverage_greedy_schedule(items, budget, groups)),
         describe),
        ("Knapsack DP + coverage post-check", False, "Θ(nT)", "Θ(nT)", "O(nT)",
         "Checks the group rule afterwards. There is no repair step (the app adds one: bitmask DP).",
         plan(lambda items, budget, groups, _m: knapsack_with_check(items, budget, groups)),
         describe)
    ]
    label = (f"Whole week: {days} days, up to {daily_minutes} min a day, "
             f"n ≤ {POOL_CAP} candidates per day (complexities are per day)")
    return {"tables": [build_table("Weekly scheduler", label, algorithms)]}
