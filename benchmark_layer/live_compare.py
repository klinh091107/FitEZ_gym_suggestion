"""Timed comparison tables for the Admin User Preview.

The inputs come from what was chosen in the preview: the saved profile, or the
target exercise on the Progression tab. Every number is measured at request time.
"""

from application_logic_layer.profile_parser import parse_profile
from benchmark_layer.benchmark import (
    DEFAULT_REPEATS, get_data, measure, weekly_input
)
from benchmark_layer.compared_algo import (
    kmp_search, bitmask_dp_pruned, bitmask_dp_schedule, coverage_greedy_schedule, remove_dominated, dag_shortest_path, dfs_path, kahn_has_cycle,
    knapsack_with_check, linear_scan_top_k, merge_sort_top_k
)
from dsa_core_layer.exercise_search import search
from dsa_core_layer.exercise_ranker import passes_filters, score_exercise
from dsa_core_layer.progression_planner import build_graph, dfs_topological_sort, has_cycle, shortest_path
from dsa_core_layer.weekly_plan.weekly_scheduler import (
    MIN_GROUPS, POOL_CAP, daily_budget_minutes, fit_to_time, generate_weekly_schedule, solve_daily_group_dp,
    solve_daily_knapsack
)
from dsa_core_layer.training_time import add_training_times
from dsa_core_layer.structures.max_heap import get_top_k

def build_table(title, input_label, algorithms, legend=""):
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
    return {"title": title, "input": input_label, "legend": legend, "repeats": DEFAULT_REPEATS, "rows": rows}


# ---------- 1. Ranking ----------

def compare_ranking(profile):
    profile = parse_profile(profile)
    dataset = get_data()["dataset"]
    items = []
    for exercise in dataset["main_pool"]:
        if passes_filters(exercise, profile):
            score = score_exercise(exercise, profile, dataset["beginner_bonus_names"])
            items.append(((score, exercise["n_groups"], exercise["id"]), exercise))

    # k is no longer fixed: it is how many ranked exercises fit in the user's daily time.
    timed = {item["id"]: item for item in add_training_times([pair[1] for pair in items], profile["goals"][0])}
    ranked = [(key[0], timed[exercise["id"]]) for key, exercise in get_top_k(items, len(items))]
    top_k = max(1, len(fit_to_time(ranked, daily_budget_minutes(profile))))

    def describe(result, results):
        if not result:
            return "No exercise passes the filters."
        same = "same as MaxHeap" if result == results[0] else "DIFFERENT from MaxHeap"
        return f"Top {len(result)} {same}; first: {result[0][1]['name']}."

    algorithms = [
        ("MaxHeap (heapify + k pops)", True, "O(N + k log N)", "O(N + k log N)", "O(N)",
         "Bottom-up heapify, then k pops.", lambda: get_top_k(items, top_k), describe),
        ("Merge sort + take k", False, "O(N log N + k)", "O(N log N + k)", "O(N)",
         "Does the same work for any input order.", lambda: merge_sort_top_k(items, top_k), describe),
        ("Linear scan repeated k times", False, "O(kN)", "O(kN)", "O(N)",
         "Works on an O(N) copy so the input is not changed.",
         lambda: linear_scan_top_k(items, top_k), describe)
    ]
    label = f"N = {len(items)} candidates after filter, k = {top_k}"
    legend = ("N = candidates after the filter · k = number of top exercises taken. "
              "The app pops all candidates (k = N), so its ranking cost is O(N log N).")
    return {"tables": [build_table("Ranking (top-k exercises that fit the time)", label, algorithms, legend)]}


# ---------- Search (All Exercise) ----------

def compare_search(query, index):
    if not query.strip():
        raise ValueError("Type a word in the search box first.")
    exercises = get_data()["dataset"]["all_rows"]

    def describe(result, results):
        if len(result) == len(results[0]):
            return f"{len(result)} exercises found (same as hash map)."
        return f"{len(result)} exercises found (hash map: {len(results[0])}; hash map matches the start of a word; KMP matches anywhere)."

    algorithms = [
        ("Hash map (word → exercises)", True, "O(p + r)", "O(1 + r)", "O(N·L) index",
         "Every word prefix is a key, built once at startup. One lookup per typed word, so results show while typing.",
         lambda: search(index, query), describe),
        ("KMP substring search", False, "O(N·(L + m))", "O(N·(L + m))", "O(m)",
         "Scans every name once per search. Also finds part of a word (\"squa\" → squat).",
         lambda: kmp_search(exercises, query), describe)
    ]
    label = f'Search: "{query}" · N = {len(exercises)} exercises'
    legend = ("N = exercises in the library · "
              "p = letters typed (prefix length) · r = exercises found · L = letters in one exercise name · m = letters in the typed word.")
    return {"tables": [build_table("Exercise search", label, algorithms, legend)]}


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
        ("DFS topological sort + cycle check", True, "O(V + E)", "O(V + E)", "O(V)",
         "3-colour marking; a back edge means a cycle. The app runs this at startup.",
         lambda: has_cycle(graph), describe_check),
        ("Kahn's topological sort", False, "O(V + E)", "O(V + E)", "O(V)",
         "In-degree and queue.",
         lambda: kahn_has_cycle(graph), describe_check)
    ]
    size = f"V = {vertices}, E = {edges}"
    graph_legend = "V = exercises (vertices of the graph) · E = progression edges (\"easier → harder\" links)."
    return {"tables": [
        build_table("Progression path", f"Target: {target} · {size}", path_algorithms, graph_legend),
        build_table("Cycle check (whole graph, a different task)", size, check_algorithms, graph_legend)
    ]}


# ---------- 3. Weekly scheduler ----------

def coverage_first(algorithm, prune=False):
    """Adapt a coverage-first algorithm (most groups, then score) to the solver shape
    (items, budget, min_groups, num_groups) -> (chosen, score, min groups met)."""
    def solve(items, budget, min_groups, _num_groups):
        exercises = [{"score": i["score"], "units": i["units"], "muscle": i["bit"]} for i in items]
        if prune:
            kept = remove_dominated(exercises, budget)
            where = {id(e): i for i, e in enumerate(exercises)}
            positions = [where[id(e)] for e in kept]
        else:
            kept, positions = exercises, list(range(len(exercises)))
        groups, score, chosen = algorithm(kept, budget)
        return [positions[i] for i in chosen], score, groups >= min_groups
    return solve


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
        ("Knapsack DP + coverage post-check", False, "Θ(nT)", "Θ(nT)", "O(nT)",
         "Best score in the time budget, then checks the group rule. No repair step. Per day.",
         plan(solve_daily_knapsack), describe),
        ("Bitmask DP", False, "O(n·T·2^m·K)", "O(n·T·2^m·K)", "O(T·2^m·K)",
         "dp[t][mask]. Exact for the group rule; each state keeps its chosen list (K items). Per day.",
         plan(bitmask_dp_schedule), describe),
        ("Group-wise DP (coverage-first)", True, "O(Σnₖ·T + g²T²)", "O(Σnₖ·T + g²T²)", "O(gT)",
         "Counts covered groups instead of a mask; most groups first, then score. Per day.",
         plan(solve_daily_group_dp), describe),
        ("Pruned bitmask DP + dominance (coverage-first)", False, "O(n·T·2^m)", "O(n log n + n′·T·2^m), n′ ≤ m·⌊T/t_min⌋",
         "O(T·2^m)", "Sparse masks, pruned states, dominated exercises removed. Most groups first. Per day.",
         plan(coverage_first(bitmask_dp_pruned, prune=True)), describe),
        ("Coverage-first greedy", False, "O(nm + n log n)", "O(nm + n log n)", "O(n)",
         "Covers 3 groups first when time allows. Optimality not guaranteed.",
         plan(lambda items, budget, groups, _m: coverage_greedy_schedule(items, budget, groups)),
         describe)
    ]
    label = (f"Whole week: {days} days, up to {daily_minutes} min a day, "
             f"n ≤ {POOL_CAP} candidates per day (complexities are per day)")
    legend = ("n = candidate exercises in a day · T = the day's time budget in time units (1 unit = 15 s) · "
              "m = muscle groups tracked by the bitmask · g = number of muscle groups · "
              "K = exercises stored in one DP state · nₖ = candidates in muscle group k (Σnₖ = n) · "
              "n′ = candidates left after dominated ones are removed · t_min = shortest exercise time.")
    return {"tables": [build_table("Weekly scheduler", label, algorithms, legend)]}

