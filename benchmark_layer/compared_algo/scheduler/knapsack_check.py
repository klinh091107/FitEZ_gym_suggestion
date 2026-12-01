# 0/1 knapsack with a coverage check afterwards, and nothing to repair a failed check.
# This is the first step of the app's hybrid solver; here it is used alone for comparison.
# Muscle groups are ignored while filling the table and only checked at the end.
# Time: O(n x T). Space: O(n x T).

from benchmark_layer.compared_algo.scheduler.schedule_helpers import has_enough_groups
from dsa_core_layer.scheduler import solve_knapsack


def knapsack_with_check(items, budget_units, min_groups):
    chosen, score = solve_knapsack(items, budget_units)
    return chosen, score, has_enough_groups(items, chosen, min_groups)
