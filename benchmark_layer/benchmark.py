"""Shared tools for the live comparison tables in the Admin User Preview.

Every comparison prepares its input first, then times only the algorithm itself.
Results are real time.perf_counter() measurements.
"""

import json
import statistics
import threading
import time
from pathlib import Path

from application_logic_layer.recommender import timed_dataset
from data_layer.data_loader import load_data
from dsa_core_layer.exercise_ranker import rank_exercises
from dsa_core_layer.scheduler import (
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
