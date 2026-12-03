# 0/1 knapsack with a coverage check afterwards, and nothing to repair a failed check.
# This was the weekly scheduler's algorithm (solve_daily_knapsack); the app now uses the group-wise DP.
# Muscle groups are ignored while filling the table and only checked at the end.
# Time: Θ(n x T). Space: O(n x T).

from benchmark_layer.compared_algo.scheduler.schedule_helpers import has_enough_groups
from dsa_core_layer.weekly_plan.weekly_scheduler import solve_knapsack


def knapsack_with_check(items, budget_units, min_groups):
    chosen, score = solve_knapsack(items, budget_units)
    return chosen, score, has_enough_groups(items, chosen, min_groups)
