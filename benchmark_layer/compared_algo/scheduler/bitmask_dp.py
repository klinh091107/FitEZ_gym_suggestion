# Bitmask DP: 0/1 knapsack with a bitmask of the muscle groups already trained.
# dp[time][mask] = best score and chosen list. The best state must cover at least the minimum
# number of groups; the highest score wins, and on equal score the one with more groups.
# If no state reaches the minimum, the state covering the most groups wins (fallback).
# Exact, so it is the reference the knapsack + post-check is compared with.
# Time: O(n x T x 2^m x K). Space: O(T x 2^m x K).

from dsa_core_layer.weekly_plan.weekly_scheduler import NUM_GROUPS, count_bits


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



def bitmask_dp_schedule(pool, budget_units, min_groups, num_groups=NUM_GROUPS):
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
