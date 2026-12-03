# Brute force: try every subset that fits the time budget.
# Idea: for each exercise, try taking it, then try skipping it.
# Time: O(2^N). Space: O(N).

import time

from dsa_core_layer.weekly_plan.weekly_scheduler import count_bits


class SearchTimeout(Exception):
    """Brute force took longer than allowed."""


def check_subset(chosen, mask, score, min_groups, found):
    """Remember this subset if it is the best one so far."""
    # "any": the best score, whatever groups it covers.
    if found["any"] is None or score > found["any"][1]:
        found["any"] = (list(chosen), score)
    # "valid": the best score that also covers enough groups.
    if count_bits(mask) >= min_groups:
        if found["valid"] is None or score > found["valid"][1]:
            found["valid"] = (list(chosen), score)


def search(items, budget_units, min_groups, index, chosen, time_used, mask, score, found):
    found["steps"] += 1
    # Reading the clock is slow, so only check it every 1000 steps.
    if found["steps"] % 1000 == 0 and time.perf_counter() > found["deadline"]:
        raise SearchTimeout()
    if index == len(items):
        check_subset(chosen, mask, score, min_groups, found)
        return
    item = items[index]
    # Branch 1: take this exercise, only if it still fits.
    if time_used + item["units"] <= budget_units:
        chosen.append(index)
        search(items, budget_units, min_groups, index + 1, chosen,
               time_used + item["units"], mask | item["bit"], score + item["score"], found)
        chosen.pop()
    # Branch 2: skip it.
    search(items, budget_units, min_groups, index + 1, chosen, time_used, mask, score, found)


def brute_force_schedule(items, budget_units, min_groups, timeout_seconds):
    found = {
        "valid": None,
        "any": None,
        "steps": 0,
        "deadline": time.perf_counter() + timeout_seconds
    }
    search(items, budget_units, min_groups, 0, [], 0, 0, 0, found)
    if found["valid"] is not None:
        chosen, score = found["valid"]
        return chosen, score, True
    chosen, score = found["any"]
    return chosen, score, False
