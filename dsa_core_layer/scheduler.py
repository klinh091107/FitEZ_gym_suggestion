# scheduler.py — choose exercises that fit the daily time budget.
# Idea: run the cheap 0/1 knapsack DP first (best score within the time budget, muscle groups
# ignored), then check that it trains at least MIN_GROUPS groups. If it does, that answer is
# already the best possible. Only when it fails, run the exact bitmask DP below.
# Knapsack time: Θ(items x units). Space: O(items x units).
# Bitmask DP idea: 0/1 knapsack DP with a bitmask to track trained muscle groups.
# Best state: it must cover at least the minimum number of groups; then the highest
# score wins, and on equal score the state covering more groups wins.
# If no state reaches the minimum (a very short day), the state covering the most groups
# wins, then the highest score (fallback), so a short day is not spent on one group.
# Across the week, groups already trained on earlier days score lower, so the days rotate.
# With no focus muscles every group is weighted the same, so the week is spread evenly.
# Focus groups get a score boost and a gentler repeat decay: every group is still
# covered, but the focus groups take more exercises and more minutes.
# Time: O(items x units x 512). Space: O(units x 512).
# One time unit is 15 seconds, so every set and rest time is a whole number of units.
# An exercise's time_min (see training_time.py) already includes rest between sets;
# no rest is added after its last set.

from dsa_core_layer.training_time import time_breakdown

NUM_GROUPS = 9
POOL_CAP = 30
MIN_GROUPS = 3
MAX_DAILY_MIN = 120
HIP_MAX_SHARE = 0.2      # Hip Mobility may use at most this share of the day's minutes.
HIP_MAX_COUNT = 2
HIP_SESSIONS_PER_WEEK = 2  # Hip Mobility is trained 1-2 days a week, not every day.
GROUP_REPEAT_DECAY = 0.75  # score multiplier per earlier day a group was already trained
FOCUS_BOOST = 1.15         # score multiplier for a focus group, so it gets more of the day's time
FOCUS_REPEAT_DECAY = 0.85 # focus groups lose less score when repeated, so they come back more often
GROUP_RESERVE = 2          # best moves kept per group in the candidate pool
WARM_UP_COUNT = 3
COOL_DOWN_COUNT = 3
UNITS_PER_MIN = 4
# (warm-ups, cool-downs) to suggest, from the full set down to none for short sessions.
SUPPORT_OPTIONS = [
    (WARM_UP_COUNT, COOL_DOWN_COUNT), (3, 2), (2, 2), (2, 1), (1, 1), (1, 0), (0, 0)
]


def daily_budget_minutes(profile):
    """Return the minutes the user has in one day, capped at MAX_DAILY_MIN."""
    return min(profile["session_min"] * profile["sessions_per_day"], MAX_DAILY_MIN)


def hip_budget_minutes(daily_minutes):
    """Return the most minutes Hip Mobility may take, so main exercises keep their time."""
    return daily_minutes * HIP_MAX_SHARE


def hip_mobility_days(days_per_week):
    """Return the day indexes (0-based) that include Hip Mobility, spread over the week."""
    sessions = min(HIP_SESSIONS_PER_WEEK, max(1, days_per_week // 2))
    return {(2 * i + 1) * days_per_week // (2 * sessions) for i in range(sessions)}


def to_units(minutes):
    return round(minutes * UNITS_PER_MIN)


def sum_minutes(exercises):
    """Return the time of all exercises, rest between sets included."""
    total = 0
    for exercise in exercises:
        total += exercise["time_min"]
    return total


def fit_to_time(ranked, minutes, count):
    """Take up to `count` exercises in rank order that fit in `minutes`."""
    picked = []
    remaining = minutes
    for score, exercise in ranked:
        if len(picked) == count:
            break
        if exercise["time_min"] <= remaining:
            picked.append((score, exercise))
            remaining -= exercise["time_min"]
    return picked


def plan_support(minutes, ranked, warm_up_pool, cool_down_pool):
    """Choose how many warm-ups and cool-downs leave room for a main exercise.

    Returns (warm-up count, cool-down count, minutes to keep free for them). The
    longest moves are assumed, because the actual ones depend on the main exercises.
    """
    shortest = min((exercise["time_min"] for _, exercise in ranked), default=0)
    # Keep room for the shortest move of MIN_GROUPS different groups, so a short day can
    # still train several groups; if that cannot fit, try one group fewer, down to one.
    shortest_per_group = {}
    for _, exercise in ranked:
        group = exercise["group"]
        shortest_per_group[group] = min(
            shortest_per_group.get(group, exercise["time_min"]), exercise["time_min"]
        )
    by_time = sorted(shortest_per_group.values())
    spreads = [sum(by_time[:count]) for count in range(MIN_GROUPS, 1, -1)]
    warm_times = sorted((item["time_min"] for item in warm_up_pool), reverse=True)
    cool_times = sorted((item["time_min"] for item in cool_down_pool), reverse=True)
    for needed in spreads + [shortest]:
        for warm_count, cool_count in SUPPORT_OPTIONS:
            reserved = sum(warm_times[:warm_count]) + sum(cool_times[:cool_count])
            if reserved + needed <= minutes:
                return warm_count, cool_count, reserved
    return 0, 0, 0


def count_bits(mask):
    count = 0
    # Count the groups represented by 1-bits in this mask.
    while mask > 0:
        count += mask & 1
        mask = mask >> 1
    return count


def create_dp(budget_units, num_masks):
    dp = []
    # Create one row for every possible amount of time.
    for time_used in range(budget_units + 1):
        dp.append([None] * num_masks)
    dp[0][0] = (0, [])
    return dp


def update_dp_for_exercise(dp, exercise, index, budget_units, num_masks):
    time_used = budget_units - exercise["units"]
    # Go downwards so this exercise cannot be selected more than once.
    while time_used >= 0:
        # Try adding this exercise to every state already reached.
        for mask in range(num_masks):
            current = dp[time_used][mask]
            if current is None:
                continue
            new_time = time_used + exercise["units"]
            new_mask = mask | exercise["bit"]
            new_score = current[0] + exercise["score"]
            old = dp[new_time][new_mask]
            if old is None or new_score > old[0]:
                dp[new_time][new_mask] = (new_score, current[1] + [index])
        time_used -= 1


def find_best_states(dp, budget_units, num_masks, min_groups):
    best = None
    best_key = None  # (score, number of groups) of the best state
    fallback = None
    fallback_key = None  # (number of groups, score) of the fallback state
    # Look at every possible time and muscle-group combination.
    for time_used in range(budget_units + 1):
        for mask in range(num_masks):
            state = dp[time_used][mask]
            if state is None:
                continue
            groups = count_bits(mask)
            # Fallback: more groups first, then a higher score.
            if fallback is None or (groups, state[0]) > fallback_key:
                fallback = state
                fallback_key = (groups, state[0])
            if groups >= min_groups:
                # Tuples compare the score first and the group count only on a tie.
                key = (state[0], groups)
                if best_key is None or key > best_key:
                    best = state
                    best_key = key
    return best, fallback


def build_knapsack_table(items, budget_units):
    """table[i][t] = best score using the first i items within t time units."""
    table = [[0] * (budget_units + 1)]
    for i in range(1, len(items) + 1):
        units = items[i - 1]["units"]
        score = items[i - 1]["score"]
        previous = table[i - 1]
        row = previous[:]
        for t in range(units, budget_units + 1):
            # Take the item only if that gives a higher score than skipping it.
            if previous[t - units] + score > row[t]:
                row[t] = previous[t - units] + score
        table.append(row)
    return table


def solve_knapsack(items, budget_units):
    """Plain 0/1 knapsack. Returns (chosen indexes, best score); muscle groups are ignored."""
    table = build_knapsack_table(items, budget_units)
    chosen = []
    t = budget_units
    # Walk back through the table: a changed value means the item was taken.
    for i in range(len(items), 0, -1):
        if table[i][t] != table[i - 1][t]:
            chosen.append(i - 1)
            t -= items[i - 1]["units"]
    chosen.reverse()
    return chosen, table[len(items)][budget_units]


def solve_daily_hybrid(pool, budget_units, min_groups, num_groups=NUM_GROUPS):
    """Knapsack first; run the exact bitmask DP only if it trains too few groups."""
    chosen, score = solve_knapsack(pool, budget_units)
    mask = 0
    for index in chosen:
        mask |= pool[index]["bit"]
    if count_bits(mask) >= min_groups:
        return chosen, score, True
    return solve_bitmask_dp(pool, budget_units, min_groups, num_groups)


def solve_bitmask_dp(pool, budget_units, min_groups, num_groups=NUM_GROUPS):
    num_masks = 1 << num_groups
    dp = create_dp(budget_units, num_masks)
    # Add each candidate to the DP table once.
    for index in range(len(pool)):
        update_dp_for_exercise(dp, pool[index], index, budget_units, num_masks)
    best, fallback = find_best_states(dp, budget_units, num_masks, min_groups)
    if best is not None:
        return best[1], best[0], True
    if fallback is None:
        return [], 0, False
    return fallback[1], fallback[0], False


def to_dp_items(exercises, scores, group_bits):
    items = []
    # Keep only the score, time and group bit needed by the DP.
    for index in range(len(exercises)):
        items.append({
            "score": scores[index],
            "units": to_units(exercises[index]["time_min"]),
            "bit": group_bits[exercises[index]["group"]]
        })
    return items


def groups_by_training_volume(exercises):
    """Return the day's groups, the one with the most main exercises first."""
    counts = {}
    for exercise in exercises:
        if exercise["group"] != "Cardio":
            counts[exercise["group"]] = counts.get(exercise["group"], 0) + 1
    # The sort is stable, so tied groups keep the order they appear in the day.
    return sorted(counts, key=lambda group: -counts[group])


def pick_support_moves(exercises, pool, used_names, count):
    """Pick `count` different warm-ups or cool-downs, favouring the most trained muscle groups."""
    # One queue per trained group, moves not yet used this week at the front.
    queues = []
    for group in groups_by_training_volume(exercises):
        matching = [exercise for exercise in pool if exercise["group"] == group]
        matching.sort(key=lambda exercise: exercise["name"] in used_names)
        queues.append(matching)

    picked = []
    # Take one move per group in turn, so the most trained group always goes first.
    while len(picked) < count and any(queues):
        for queue in queues:
            if queue and len(picked) < count:
                picked.append(queue.pop(0))

    # Fill any remaining places with other movements, unused ones first.
    others = sorted(pool, key=lambda exercise: exercise["name"] in used_names)
    for exercise in others:
        if len(picked) == count:
            break
        if exercise not in picked:
            picked.append(exercise)

    for exercise in picked:
        used_names.add(exercise["name"])
    return picked


def pick_hip_mobility(hip_pool, used_names, max_count, max_minutes=None):
    """Pick up to `max_count` hip moves that together stay within `max_minutes`."""
    picked = []
    spent = 0

    def fits(exercise):
        return max_minutes is None or spent + exercise["time_min"] <= max_minutes

    # Pick new hip-mobility exercises before repeating an earlier one.
    for exercise in hip_pool:
        if len(picked) == max_count:
            break
        if exercise["name"] not in used_names and fits(exercise):
            picked.append(exercise)
            spent += exercise["time_min"]
            used_names.add(exercise["name"])

    # Start again only if the available hip-mobility pool has been used up.
    if len(picked) < max_count and len(hip_pool) > 0:
        used_names.clear()
        for exercise in hip_pool:
            if len(picked) == max_count:
                break
            if exercise not in picked and fits(exercise):
                picked.append(exercise)
                spent += exercise["time_min"]
        for exercise in picked:
            used_names.add(exercise["name"])
    return picked


def count_group_use(exercises, group_use):
    """Add the day's main exercises to the number of times each group was trained."""
    for exercise in exercises:
        group_use[exercise["group"]] = group_use.get(exercise["group"], 0) + 1


def build_day_pool(available, group_use, focus_muscles=()):
    """Return up to POOL_CAP candidates that keep every muscle group in the running.

    The best GROUP_RESERVE moves of each group come first, so one group's moves cannot
    fill the pool. The rest is filled in rank order. Each score is lowered for every
    time its group was already trained this week, so quiet groups get the next day.
    Returns (score, exercise) pairs scored for the knapsack.
    """
    reserved = []
    per_group = {}
    for score, exercise in available:
        group = exercise["group"]
        per_group[group] = per_group.get(group, 0) + 1
        if per_group[group] <= GROUP_RESERVE:
            reserved.append(exercise["name"])
    keep = set(reserved)
    pool = []
    # Reserved moves first, then the others in rank order, until the pool is full.
    for score, exercise in available:
        if exercise["name"] in keep:
            pool.append((score, exercise))
    for score, exercise in available:
        if len(pool) >= POOL_CAP:
            break
        if exercise["name"] not in keep:
            pool.append((score, exercise))
    weighted = []
    for score, exercise in pool:
        used = group_use.get(exercise["group"], 0)
        if exercise["group"] in focus_muscles:
            factor = FOCUS_BOOST * FOCUS_REPEAT_DECAY ** used
        else:
            factor = GROUP_REPEAT_DECAY ** used
        weighted.append((score * factor, exercise))
    return weighted


def get_available_candidates(ranked, used):
    available = []
    # Keep exercises that have not been assigned to an earlier day.
    for score, exercise in ranked:
        if exercise["name"] not in used:
            available.append((score, exercise))
    if len(available) < 10:
        return ranked, True
    return available, False


def select_daily_exercises(candidates, budget_units, group_bits, solver=solve_daily_hybrid):
    exercises = []
    scores = []
    # Split ranked records into the data needed by the knapsack.
    for score, exercise in candidates:
        exercises.append(exercise)
        scores.append(score)
    items = to_dp_items(exercises, scores, group_bits)
    chosen, total_score, groups_ok = solver(
        items, budget_units, MIN_GROUPS, len(group_bits)
    )

    todays = []
    groups_today = []
    # Convert the selected indexes back into exercise records.
    for index in chosen:
        exercise = exercises[index]
        todays.append(exercise)
        if exercise["group"] not in groups_today and exercise["group"] != "Cardio":
            groups_today.append(exercise["group"])
    return todays, groups_today, total_score, groups_ok


def build_day_entry(day_index, selected, support_counts, warm_up_pool, cool_down_pool,
                    hip_mobility, used_warm_up_names, used_cool_down_names):
    todays, groups_today, total_score, groups_ok = selected
    warm_count, cool_count = support_counts
    warm_up = []
    cool_down = []

    if warm_count:
        warm_up = pick_support_moves(todays, warm_up_pool, used_warm_up_names, warm_count)
    if cool_count:
        cool_down = pick_support_moves(
            todays, cool_down_pool, used_cool_down_names, cool_count
        )

    entry = {
        "day": "Day " + str(day_index + 1),
        "exercises": todays,
        "warm_up": warm_up,
        "cool_down": cool_down,
        "hip_mobility": hip_mobility,
        "score": total_score,
        "min_groups_met": groups_ok
    }
    entry.update(time_breakdown(todays + hip_mobility, warm_up, cool_down))
    return entry


def main_exercise_budget(daily_minutes, ranked, hip_mobility, include_support,
                         warm_up_pool, cool_down_pool):
    """Return the time left for main exercises after Hip Mobility, warm-up and cool-down."""
    minutes = daily_minutes - sum_minutes(hip_mobility)
    warm_count, cool_count, reserved = 0, 0, 0
    if include_support:
        warm_count, cool_count, reserved = plan_support(
            minutes, ranked, warm_up_pool, cool_down_pool
        )
    return minutes - reserved, (warm_count, cool_count)


def generate_weekly_schedule(ranked, profile, include_support, warm_up_pool,
                             cool_down_pool, include_hip_mobility, hip_mobility_pool,
                             group_bits, solver=solve_daily_hybrid):
    daily_minutes = daily_budget_minutes(profile)
    used = set()
    used_warm_up_names = set()
    used_cool_down_names = set()
    used_hip_names = set()
    group_use = {}
    hip_days = hip_mobility_days(profile["days_per_week"])
    week = []
    # Build the requested number of training days without repeating main exercises early.
    for day_index in range(profile["days_per_week"]):
        hip_mobility = []
        if include_hip_mobility and day_index in hip_days:
            hip_mobility = pick_hip_mobility(
                hip_mobility_pool, used_hip_names, HIP_MAX_COUNT,
                hip_budget_minutes(daily_minutes)
            )
        # Main exercises share whatever time the other parts of the session leave.
        minutes, support_counts = main_exercise_budget(
            daily_minutes, ranked, hip_mobility, include_support, warm_up_pool, cool_down_pool
        )
        budget = to_units(minutes)
        # Drop exercises that are too long before the candidate pool is capped.
        fitting = [pair for pair in ranked if to_units(pair[1]["time_min"]) <= budget]

        available, reset_used = get_available_candidates(fitting, used)
        if reset_used:
            used = set()
        candidates = build_day_pool(available, group_use, profile.get("focus_muscles", ()))
        selected = select_daily_exercises(candidates, budget, group_bits, solver)
        # Report the plain ranking score, not the one lowered for repeated groups.
        plain = {exercise["name"]: score for score, exercise in available}
        selected = (selected[0], selected[1],
                    sum(plain[exercise["name"]] for exercise in selected[0]), selected[3])
        day_entry = build_day_entry(
            day_index, selected, support_counts, warm_up_pool, cool_down_pool,
            hip_mobility, used_warm_up_names, used_cool_down_names
        )

        # Remember the main exercises already used this week.
        for exercise in day_entry["exercises"]:
            used.add(exercise["name"])
        count_group_use(day_entry["exercises"], group_use)
        week.append(day_entry)
    return week
