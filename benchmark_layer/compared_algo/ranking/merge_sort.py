# Top K with merge sort.
# Idea: split in half, sort both halves, then merge them.
# Time: O(n log n). Space: O(n).

from dsa_core_layer.structures.max_heap import is_better


def merge(left, right, comes_before):
    merged = []
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        # Take from the right only when it is strictly better, so equal items keep order.
        if comes_before(right[j], left[i]):
            merged.append(right[j])
            j += 1
        else:
            merged.append(left[i])
            i += 1
    # One half is finished; copy what is left of the other.
    while i < len(left):
        merged.append(left[i])
        i += 1
    while j < len(right):
        merged.append(right[j])
        j += 1
    return merged


def merge_sort(items, comes_before):
    if len(items) <= 1:
        return list(items)
    middle = len(items) // 2
    left = merge_sort(items[:middle], comes_before)
    right = merge_sort(items[middle:], comes_before)
    return merge(left, right, comes_before)


def merge_sort_top_k(items, count):
    ordered = merge_sort(items, is_better)
    return ordered[:count]
