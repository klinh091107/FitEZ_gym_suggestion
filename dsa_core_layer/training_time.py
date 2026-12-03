"""
training_time.py: how long an exercise takes for a given training goal.
The CSV duration_min is the time of ONE set (both sides for one-sided moves) and
never includes rest. Other activity types (cardio, stretching, ...) are one block.
"""

SETS_PER_EXERCISE = 3

# Rest between two sets in minutes: (compound, isolation) for each goal.
# The heavier, more complex compound lifts get the longer rest of each range.
REST_BETWEEN_SETS_MIN = {
    "get_stronger": (4, 3),        # strength: 3-5 min
    "build_muscle": (2, 1.5),      # hypertrophy: 1.5-3 min
    "endurance": (1, 0.5),         # muscular endurance: 30-60 s
    "lose_weight": (1, 0.5)        # trained like muscular endurance
}


def add_training_time(exercise, goal):
    """Return a copy of the exercise with its sets, rest and total time for `goal`.

    time_min = duration_min x sets + rest x (sets - 1), so no rest follows the last set.
    """
    sets = 1
    rest = 0
    if exercise["activity_type"] == "WeightTraining":
        sets = SETS_PER_EXERCISE
        compound_rest, isolation_rest = REST_BETWEEN_SETS_MIN[goal]
        rest = isolation_rest if exercise["mechanic"] == "isolation" else compound_rest

    timed = dict(exercise)
    timed["sets"] = sets
    timed["rest_between_sets_min"] = rest
    timed["execution_min"] = exercise["duration_min"] * sets
    timed["rest_min"] = rest * (sets - 1)
    timed["time_min"] = timed["execution_min"] + timed["rest_min"]
    return timed


def add_training_times(exercises, goal):
    return [add_training_time(exercise, goal) for exercise in exercises]


def time_breakdown(exercises, warm_up, cool_down):
    """Total = warm-up + exercise execution + rest between sets + cool-down."""
    times = {
        "warm_up_minutes": sum(item["time_min"] for item in warm_up),
        "execution_minutes": sum(item["execution_min"] for item in exercises),
        "rest_minutes": sum(item["rest_min"] for item in exercises),
        "cool_down_minutes": sum(item["time_min"] for item in cool_down)
    }
    times["total_minutes"] = sum(times.values())
    return times
