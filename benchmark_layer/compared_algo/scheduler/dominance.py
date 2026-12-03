# Dominance filter for the coverage-first scheduler objective.
# Items are dicts {"score", "units", "muscle"}; "muscle" is any hashable primary-muscle key.
#
# Naive rule "drop B if some A of the same muscle has units(A) <= units(B) and score(A) >= score(B)"
# is NOT exact when a session may hold several exercises of one muscle: with A=(1, 10), B=(2, 5)
# and T=3, {A, B} scores 15 but {A} only 10. The exact version: B can be dropped only if it has at
# least `cap` dominators, where cap is the most exercises of that muscle a session can hold
# (T // smallest units of the muscle). Then any solution containing B (at most cap - 1 of its
# dominators) misses some dominator and can swap B for it without losing score or time.
# Time: O(n log n). Space: O(n).

import heapq


def remove_dominated(exercises, T):
    """Return the exercises that survive the exact dominance rule (same objects, same order).

    Items longer than T are dropped too, because they can never be chosen.
    """
    by_muscle = {}
    for index, item in enumerate(exercises):
        if item["units"] <= T:
            by_muscle.setdefault(item["muscle"], []).append(index)

    removed = set()
    for indexes in by_muscle.values():
        # Shortest first, then highest score, then input order: earlier = dominates later.
        indexes.sort(key=lambda i: (exercises[i]["units"], -exercises[i]["score"], i))
        cap = max(1, T // exercises[indexes[0]]["units"])
        top = []  # min-heap with the `cap` best scores among the earlier items
        for i in indexes:
            score = exercises[i]["score"]
            if len(top) == cap and top[0] >= score:
                removed.add(i)  # at least `cap` earlier items dominate it
            if len(top) < cap:
                heapq.heappush(top, score)
            elif score > top[0]:
                heapq.heapreplace(top, score)

    return [
        item for index, item in enumerate(exercises)
        if item["units"] <= T and index not in removed
    ]
