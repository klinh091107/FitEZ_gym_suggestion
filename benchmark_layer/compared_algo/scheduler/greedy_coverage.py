# Coverage-first greedy.
# Idea: first cover `min_groups` muscle groups, then fill the time by ratio.
# Time: O(n x m + n log n), m = min_groups. Space: O(n).

from benchmark_layer.compared_algo.ranking.merge_sort import merge_sort
from benchmark_layer.compared_algo.scheduler.schedule_helpers import (
    group_mask, has_enough_groups, total_score, total_units
)


def has_better_ratio(pair_a, pair_b):
    item_a = pair_a[1]
    item_b = pair_b[1]
    # a.score / a.units > b.score / b.units, written without division.
    return item_a["score"] * item_b["units"] > item_b["score"] * item_a["units"]


def fill_by_ratio(items, budget_units, chosen):
    """Add more items to `chosen`, best ratio first, while they fit."""
    pairs = []
    for index in range(len(items)):
        pairs.append((index, items[index]))
    time_used = total_units(items, chosen)
    taken = set(chosen)
    for index, item in merge_sort(pairs, has_better_ratio):
        if index not in taken and time_used + item["units"] <= budget_units:
            chosen.append(index)
            time_used += item["units"]
    return chosen


def best_of_new_group(items, budget_units, chosen):
    """Return the highest-score item that fits and adds a new group, or None."""
    mask = group_mask(items, chosen)
    time_used = total_units(items, chosen)
    best = None
    for index in range(len(items)):
        item = items[index]
        new_group = (mask & item["bit"]) == 0
        fits = time_used + item["units"] <= budget_units
        if new_group and fits:
            if best is None or item["score"] > items[best]["score"]:
                best = index
    return best


def coverage_greedy_schedule(items, budget_units, min_groups):
    chosen = []
    # Step 1: one exercise for each new group.
    for turn in range(min_groups):
        best = best_of_new_group(items, budget_units, chosen)
        if best is None:
            break  # no time or no new group left
        chosen.append(best)
    # Step 2: use the remaining time.
    chosen = fill_by_ratio(items, budget_units, chosen)
    score = total_score(items, chosen)
    return chosen, score, has_enough_groups(items, chosen, min_groups)
