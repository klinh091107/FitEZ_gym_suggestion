"""Shared tools for the live comparison tables in the Admin User Preview.

Every comparison prepares its input first, then times only the algorithm itself.
Results are real time.perf_counter() measurements.
"""

import json
import random
import statistics
import threading
import time
import timeit
from pathlib import Path

from application_logic_layer.recommender import timed_dataset
from data_layer.data_loader import load_data
from dsa_core_layer.exercise_ranker import rank_exercises
from dsa_core_layer.weekly_plan.weekly_scheduler import (
    daily_budget_minutes, hip_budget_minutes, main_exercise_budget, pick_hip_mobility, to_units
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data_layer" / "data"

DEFAULT_REPEATS = 5

_data = None
# Only one measurement at a time, otherwise they would slow each other down.
run_lock = threading.Lock()


# ---------- Project data ----------

def reload_data():
    """Read the CSV and JSON files."""
    global _data
    dataset = load_data(
        str(DATA_DIR / "raw" / "exercises.csv"), str(DATA_DIR / "beginner_exercises.json")
    )
    with open(DATA_DIR / "progression_edges.json", encoding="utf-8") as file:
        edges = json.load(file)
    _data = {"dataset": dataset, "edges": edges}
    return _data


def get_data():
    return _data or reload_data()


def get_data():
    return _data or reload_data()


def scheduler_input(dataset, profile):
    """Return the candidates and time budget (in DP units) of the plan's first day."""
    dataset = timed_dataset(dataset, profile["goals"][0])
    bonus = dataset["beginner_bonus_names"]
    ranked = rank_exercises(dataset["main_pool"], profile, len(dataset["main_pool"]), bonus)
    daily_minutes = daily_budget_minutes(profile)

    # The budget is worked out as in generate_weekly_schedule.
    hip_mobility = []
    if profile["include_hip_mobility"]:
        hip_ranked = rank_exercises(
            dataset["hip_mobility_pool"], profile, len(dataset["hip_mobility_pool"]), bonus
        )
        hip_mobility = pick_hip_mobility(
            [exercise for _, exercise in hip_ranked], set(), 2, hip_budget_minutes(daily_minutes)
        )
    support = {}
    for pool in ["warm_up_pool", "cool_down_pool"]:
        support[pool] = [
            exercise for _, exercise in
            rank_exercises(dataset[pool], profile, len(dataset[pool]), bonus)
        ]
    minutes, _ = main_exercise_budget(
        daily_minutes, ranked, hip_mobility, profile["include_stretch"],
        support["warm_up_pool"], support["cool_down_pool"]
    )
    budget = to_units(minutes)

    fitting = [pair for pair in ranked if to_units(pair[1]["time_min"]) <= budget]
    return fitting, budget


# ---------- Timing and results ----------

def measure(function, repeats):
    """One warm-up, then `repeats` timed runs. Returns (median ms, runs, result)."""
    times = []
    result = function()  # warm-up, not counted
    for _ in range(repeats):
        start = time.perf_counter()
        result = function()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times), len(times), result


def count_primary_muscles(chosen, exercises):
    """How many different primary muscles the chosen exercises train (Cardio excluded,
    as in the weekly schedule)."""
    muscles = set()
    for index in chosen:
        if exercises[index]["group"] == "Cardio":
            continue
        muscles.add(exercises[index]["primary_muscle"].strip().lower())
    return len(muscles)


def weekly_input(dataset, profile):
    """Return the arguments of generate_weekly_schedule, prepared as recommend() does."""
    dataset = timed_dataset(dataset, profile["goals"][0])
    bonus = dataset["beginner_bonus_names"]

    def ranked(pool):
        return rank_exercises(dataset[pool], profile, len(dataset[pool]), bonus)

    return (
        ranked("main_pool"), profile, profile["include_stretch"],
        [exercise for _, exercise in ranked("warm_up_pool")],
        [exercise for _, exercise in ranked("cool_down_pool")],
        profile["include_hip_mobility"],
        [exercise for _, exercise in ranked("hip_mobility_pool")],
        dataset["group_bit"]
    )


# ---------- Scaling benchmark: coverage-first scheduler (varying n and g) ----------

SCALE_T = 200          # time budget in 15 s units (50 minutes)
SCALE_REPEATS = 3
# An algorithm is skipped when n x T x 2^g is above its limit (it would run for minutes).
SCALE_WORK_LIMIT = {"original bitmask": 1e8, "pruned bitmask": 1e9}


def synthetic_exercises(n, g, seed=1):
    """n random exercises over g primary muscles: units 4-60, integer scores 1-100."""
    rng = random.Random(seed)
    return [{"score": rng.randint(1, 100), "units": rng.randint(4, 60), "muscle": rng.randrange(g)}
            for _ in range(n)]


def median_ms(function, repeats=SCALE_REPEATS):
    """timeit: median of `repeats` single runs, in milliseconds."""
    return statistics.median(timeit.repeat(function, number=1, repeat=repeats)) * 1000


def scale_row(n, g, T=SCALE_T):
    """Time every coverage-first algorithm on one synthetic instance."""
    from benchmark_layer.compared_algo import (
        bitmask_dp_pruned, bitmask_dp_schedule, group_dp, remove_dominated
    )
    items = synthetic_exercises(n, g)
    bit_items = [{"score": i["score"], "units": i["units"], "bit": 1 << i["muscle"]} for i in items]
    reduced = remove_dominated(items, T)
    work = n * T * 2 ** g
    runs = {
        "original bitmask": (work, lambda: bitmask_dp_schedule(bit_items, T, g + 1, g)),
        "pruned bitmask": (work, lambda: bitmask_dp_pruned(items, T)),
        "pruned bitmask + dominance": (0, lambda: bitmask_dp_pruned(remove_dominated(items, T), T)),
        "group_dp": (0, lambda: group_dp(items, T)),
        "group_dp + dominance": (0, lambda: group_dp(remove_dominated(items, T), T)),
    }
    row = {"n": n, "g": g, "after_dominance": len(reduced)}
    values = set()
    for name, (cost, function) in runs.items():
        if cost > SCALE_WORK_LIMIT.get(name, float("inf")):
            row[name] = None
            continue
        row[name] = median_ms(function)
        result = function()
        # The original returns (indexes, score, met); the others (groups, score, indexes).
        values.add((len({items[i]["muscle"] for i in result[0]}), result[1])
                   if name == "original bitmask" else result[:2])
    row["agree"] = len(values) == 1
    return row


def print_scale(title, rows):
    names = ["original bitmask", "pruned bitmask", "pruned bitmask + dominance",
             "group_dp", "group_dp + dominance"]
    print("\n" + title)
    print(f"{'n':>8} {'g':>3} {'kept':>6} " + " ".join(f"{name:>26}" for name in names) + "  same")
    for row in rows:
        cells = ["skipped" if row[name] is None else f"{row[name]:.1f} ms" for name in names]
        print(f"{row['n']:>8} {row['g']:>3} {row['after_dominance']:>6} "
              + " ".join(f"{cell:>26}" for cell in cells) + f"  {row['agree']}")


def run_scale_benchmark():
    """(a) fix g, vary n; (b) fix n, vary g. Run: python -m benchmark_layer.benchmark"""
    print(f"Coverage-first scheduler, T = {SCALE_T} units, median of {SCALE_REPEATS} runs")
    print_scale("(a) g = 8, n varies",
                [scale_row(n, 8) for n in (1_000, 10_000, 100_000)])
    print_scale("(b) n = 10000, g varies",
                [scale_row(10_000, g) for g in (4, 8, 12, 17)])


if __name__ == "__main__":
    run_scale_benchmark()
