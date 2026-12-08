"""Connect profile validation, exercise ranking, progression and scheduling."""

from dsa_core_layer.exercise_ranker import rank_exercises, rank_by_muscle_group
from dsa_core_layer.weekly_plan.weekly_scheduler import (
    generate_weekly_schedule, daily_budget_minutes, fit_to_time, main_exercise_budget,
    pick_support_moves
)
from dsa_core_layer.training_time import add_training_times, time_breakdown
from application_logic_layer.profile_parser import parse_profile


def public_exercise(exercise):
    """Return the exercise fields used by the browser."""
    result = {}
    fields = [
        "id", "name", "level", "mechanic", "equipment", "category",
        "primary_muscle", "steps", "group", "secondary_muscles",
        "duration_min", "activity_type", "needs_bar", "role"
    ]
    for field in fields:
        result[field] = exercise[field]
    # Only exercises in a generated plan have times worked out for a goal.
    for field in ["sets", "rest_between_sets_min", "time_min"]:
        if field in exercise:
            result[field] = exercise[field]

    result["step_list"] = []
    for step in exercise["steps"].split("||"):
        clean_step = step.strip()
        if clean_step:
            result["step_list"].append(clean_step)
    return result


def public_ranked(ranked, profile, beginner_bonus_names):
    result = []
    for score, exercise in ranked:
        item = public_exercise(exercise)
        item["score"] = score
        item["beginner_bonus"] = profile["level"] == "beginner" and exercise["name"] in beginner_bonus_names
        result.append(item)
    return result


def timed_dataset(dataset, goal):
    """Return the exercise pools with sets, rest and time worked out for the goal."""
    result = dict(dataset)
    for pool in ["main_pool", "warm_up_pool", "cool_down_pool", "hip_mobility_pool"]:
        result[pool] = add_training_times(dataset[pool], goal)
    result["muscle_index"] = {
        group: add_training_times(exercises, goal)
        for group, exercises in dataset["muscle_index"].items()
    }
    return result


def build_today(picks, include_support, warm_up_ranked, cool_down_ranked):
    """Add the warm-up, cool-down and time totals of the Today Plan."""
    exercises, warm_count, cool_count = picks
    warm_up = []
    cool_down = []
    if include_support and warm_count:
        warm_up = pick_support_moves(exercises, warm_up_ranked, set(), warm_count)
    if include_support and cool_count:
        cool_down = pick_support_moves(exercises, cool_down_ranked, set(), cool_count)
    today = time_breakdown(exercises, warm_up, cool_down)
    today["warm_up"] = [public_exercise(item) for item in warm_up]
    today["cool_down"] = [public_exercise(item) for item in cool_down]
    return today


def last_today_groups(completions, by_name):
    """Muscle groups of the exercises ticked in Today on the most recent date."""
    today_ticks = [item for item in completions if item["slot"] == "today"]
    if not today_ticks:
        return set()
    latest = max(item["date"] for item in today_ticks)
    groups = set()
    for item in today_ticks:
        exercise = by_name.get(item["name"])
        if item["date"] == latest and exercise and exercise["group"] != "Cardio":
            groups.add(exercise["group"])
    return groups


def last_today_names(completions):
    """Names of the exercises ticked in Today on the most recent date."""
    today_ticks = [item for item in completions if item["slot"] == "today"]
    if not today_ticks:
        return set()
    latest = max(item["date"] for item in today_ticks)
    return {item["name"] for item in today_ticks if item["date"] == latest}


def prefer_other_groups(ranked, avoid_groups):
    """Move exercises of the groups just trained behind the others, keeping rank order.

    They stay in the list, so a day with nothing else that fits still gets them.
    """
    if not avoid_groups:
        return ranked
    fresh = [pair for pair in ranked if pair[1]["group"] not in avoid_groups]
    repeat = [pair for pair in ranked if pair[1]["group"] in avoid_groups]
    return fresh + repeat


def recommend(payload, dataset, avoid_groups=None, avoid_names=None):
    """Build the plan. avoid_groups/avoid_names come from the last Today exercises done."""
    avoid_names = avoid_names or set()
    profile = parse_profile(payload)
    dataset = timed_dataset(dataset, profile["goals"][0])

    beginner_bonus_names = dataset["beginner_bonus_names"]
    all_ranked = rank_exercises(dataset["main_pool"], profile, len(dataset["main_pool"]), beginner_bonus_names)

    # Today Plan: same ranking, limited to the time the user has today.
    today_minutes = daily_budget_minutes(profile)
    hip_pairs = rank_exercises(
        dataset["hip_mobility_pool"], profile, len(dataset["hip_mobility_pool"]), beginner_bonus_names
    )
    # Chosen Hip Mobility moves count as normal exercises, so they take their time first.
    today_hip = []
    if profile["include_hip_mobility"]:
        today_hip = fit_to_time(
            [pair for pair in hip_pairs if pair[1]["name"] not in avoid_names], today_minutes, 2
        )
    group_ranked = rank_by_muscle_group(
        dataset["muscle_index"], profile, len(dataset["main_pool"]), beginner_bonus_names
    )
    for group in group_ranked:
        group_ranked[group] = fit_to_time(group_ranked[group], today_minutes, 3)

    warm_up_pairs = rank_exercises(
        dataset["warm_up_pool"], profile, len(dataset["warm_up_pool"]), beginner_bonus_names
    )
    warm_up_ranked = []
    for score, exercise in warm_up_pairs:
        warm_up_ranked.append(exercise)

    cool_down_pairs = rank_exercises(
        dataset["cool_down_pool"], profile, len(dataset["cool_down_pool"]), beginner_bonus_names
    )
    cool_down_ranked = []
    for score, exercise in cool_down_pairs:
        cool_down_ranked.append(exercise)

    hip_ranked = []
    for score, exercise in hip_pairs:
        hip_ranked.append(exercise)

    # Warm-up and cool-down take their time before the main picks are chosen.
    hip_exercises = [exercise for score, exercise in today_hip]
    main_minutes, support_counts = main_exercise_budget(
        today_minutes, all_ranked, hip_exercises, profile["include_stretch"],
        warm_up_ranked, cool_down_ranked
    )
    # Exercises already done today never come back in the new Today plan.
    fresh_ranked = [pair for pair in all_ranked if pair[1]["name"] not in avoid_names]
    today_ranked = prefer_other_groups(fresh_ranked, avoid_groups)
    # No fixed top-k: fill the time the user has.
    main_ranked = fit_to_time(today_ranked, main_minutes)
    top_ranked = main_ranked + today_hip
    today_exercises = [exercise for score, exercise in top_ranked]
    today = build_today(
        (today_exercises, *support_counts), profile["include_stretch"],
        warm_up_ranked, cool_down_ranked
    )

    schedule = generate_weekly_schedule(
        all_ranked,
        profile,
        profile["include_stretch"],
        warm_up_ranked,
        cool_down_ranked,
        profile["include_hip_mobility"],
        hip_ranked,
        dataset["group_bit"]
    )

    public_schedule = []
    for day in schedule:
        public_day = {
            "day": day["day"],
            "score": day["score"],
            "min_groups_met": day["min_groups_met"],
            "exercises": [],
            "warm_up": [],
            "cool_down": [],
            "hip_mobility": []
        }
        for field in ["warm_up_minutes", "execution_minutes", "rest_minutes",
                      "cool_down_minutes", "total_minutes"]:
            public_day[field] = day[field]
        for exercise in day["exercises"]:
            public_day["exercises"].append(public_exercise(exercise))
        for exercise in day["warm_up"]:
            public_day["warm_up"].append(public_exercise(exercise))
        for exercise in day["cool_down"]:
            public_day["cool_down"].append(public_exercise(exercise))
        for exercise in day["hip_mobility"]:
            public_day["hip_mobility"].append(public_exercise(exercise))
        public_schedule.append(public_day)

    public_groups = {}
    for group in group_ranked:
        public_groups[group] = public_ranked(group_ranked[group], profile, beginner_bonus_names)

    return {
        "profile": {
            "height_cm": profile["height_cm"],
            "weight_kg": profile["weight_kg"],
            "age": profile["age"],
            "level": profile["level"],
            "goals": profile["goals"],
            "bmi": profile["bmi"],
            "bmi_class": profile["bmi_class"],
            "bmi_standard": profile["bmi_standard"]
        },
        "today_minutes": today_minutes,
        "today": today,
        "top_k": public_ranked(top_ranked, profile, beginner_bonus_names),
        "by_group": public_groups,
        "schedule": public_schedule
    }
