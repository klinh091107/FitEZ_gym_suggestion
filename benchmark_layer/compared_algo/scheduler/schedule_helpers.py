"""
Small sums shared by the scheduler algorithms.
Every scheduler returns (chosen indexes, total score, minimum groups met),
the same shape as solve_daily_knapsack.
"""

from dsa_core_layer.weekly_plan.weekly_scheduler import count_bits


def total_units(items, chosen):
    total = 0
    for index in chosen:
        total += items[index]["units"]
    return total


def total_score(items, chosen):
    total = 0
    for index in chosen:
        total += items[index]["score"]
    return total


def group_mask(items, chosen):
    """One bit for each muscle group the chosen exercises train."""
    mask = 0
    for index in chosen:
        mask = mask | items[index]["bit"]
    return mask


def has_enough_groups(items, chosen, min_groups):
    return count_bits(group_mask(items, chosen)) >= min_groups
