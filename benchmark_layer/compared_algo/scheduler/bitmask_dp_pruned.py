# Pruned bitmask DP for the coverage-first objective (most distinct muscles, then score).
# Items are dicts {"score", "units", "muscle"}. Same answer as the original bitmask DP run in
# its fallback mode, but the table is a sparse dict of reachable masks:
#   rows[t] = {mask: (score, count, item index, previous state)}
# Speed-ups, all exact:
#  - only reachable (time, mask) states are stored;
#  - each item is applied to a snapshot of the old states (collect updates first, apply after),
#    so an item is never used twice;
#  - a state may hold at most `cap` = T // min units exercises;
#  - items are processed muscle by muscle, so the groups still available shrink; a state is
#    dropped when covered + still-available groups < best covered so far (strict "<": a state
#    that can only TIE the best coverage may still win on score, so "<=" would lose optimality);
#  - a state is dropped when the same mask is reached with <= time and >= score.
# Time: worst case O(n x T x 2^g), usually far less. Space: O(T x 2^g) worst case.


def popcount(mask):
    return bin(mask).count("1")


def greedy_lower_bound(bits, units, T):
    """Groups a simple cheapest-first choice covers: a valid starting value for best covered."""
    cheapest = {}
    for bit, cost in zip(bits, units):
        if bit not in cheapest or cost < cheapest[bit]:
            cheapest[bit] = cost
    spent = 0
    covered = 0
    for cost in sorted(cheapest.values()):
        if spent + cost > T:
            break
        spent += cost
        covered += 1
    return covered


def drop_dominated_and_hopeless(rows, best_covered, available_after):
    """Keep one state per (mask, time frontier) that can still reach `best_covered` groups."""
    for t in range(len(rows)):
        rows[t] = {
            mask: state for mask, state in rows[t].items()
            if popcount(mask | available_after) >= best_covered
        }
    best_score = {}
    for t in range(len(rows)):
        kept = {}
        for mask, state in rows[t].items():
            if best_score.get(mask, -1) >= state[0] and not (t == 0 and mask == 0):
                continue
            best_score[mask] = max(best_score.get(mask, -1), state[0])
            kept[mask] = state
        rows[t] = kept


def bitmask_dp_pruned(exercises, T):
    """Return (groups covered, total score, chosen indexes)."""
    order = [i for i in range(len(exercises)) if 0 < exercises[i]["units"] <= T]
    muscles = {}
    for i in order:
        muscles.setdefault(exercises[i]["muscle"], len(muscles))
    # Muscle by muscle, so the set of groups still available shrinks along the way.
    order.sort(key=lambda i: muscles[exercises[i]["muscle"]])
    if not order:
        return 0, 0, []
    bits = [1 << muscles[exercises[i]["muscle"]] for i in order]
    units = [exercises[i]["units"] for i in order]
    cap = T // min(units)

    available_after = [0] * (len(order) + 1)
    for k in range(len(order) - 1, -1, -1):
        available_after[k] = available_after[k + 1] | bits[k]

    rows = [{} for _ in range(T + 1)]
    rows[0][0] = (0, 0, -1, None)
    best_covered = greedy_lower_bound(bits, units, T)
    for k, i in enumerate(order):
        cost, score, bit, later = units[k], exercises[i]["score"], bits[k], available_after[k + 1]
        updates = []
        for t in range(T - cost + 1):
            for mask, state in rows[t].items():
                if state[1] >= cap:
                    continue
                new_mask = mask | bit
                if popcount(new_mask | later) < best_covered:
                    continue
                updates.append((t + cost, new_mask, (state[0] + score, state[1] + 1, i, state)))
        if not updates:
            continue
        for new_time, new_mask, new_state in updates:
            old = rows[new_time].get(new_mask)
            if old is None or new_state[0] > old[0]:
                rows[new_time][new_mask] = new_state
            best_covered = max(best_covered, popcount(new_mask))
        drop_dominated_and_hopeless(rows, best_covered, later)

    best = None
    best_key = None
    for row in rows:
        for mask, state in row.items():
            key = (popcount(mask), state[0])
            if best_key is None or key > best_key:
                best, best_key = state, key
    chosen = []
    while best is not None and best[2] >= 0:
        chosen.append(best[2])
        best = best[3]
    return best_key[0], best_key[1], sorted(chosen)
