# Top K with a repeated linear scan.
# Idea: find the best item, take it out, and repeat `count` times.
# Time: O(N x k). Space: O(N).

from dsa_core_layer.structures.max_heap import is_better


def linear_scan_top_k(items, count):
    remaining = list(items)  # a copy, so the input is not changed
    result = []
    while len(result) < count and len(remaining) > 0:
        best = 0
        for index in range(1, len(remaining)):
            if is_better(remaining[index], remaining[best]):
                best = index
        result.append(remaining[best])
        remaining.pop(best)
    return result
