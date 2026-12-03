# daily_group_dp.py — picks the main exercises for ONE training day (used by weekly_scheduler.py).
# What this file does: given the day's candidate exercises and its time budget T, it chooses the
# set that trains the MOST distinct muscle groups, then has the highest total score, within T.
# It is a group-wise dynamic programme (not a bitmask), so it stays fast with many muscle groups.
# It does NOT rank exercises or build the week: ranking is exercise_ranker.py, the week is
# weekly_scheduler.py.
#
# Group-wise DP for the coverage-first objective: maximize the number of distinct primary
# muscles, then the total score, within the time budget T.
# Items are dicts {"score", "units", "muscle"}.
#
# Instead of a bitmask the state only counts covered groups: dp[j][t] = best score with j groups
# covered using exactly t units. One muscle group is one stage. Inside a stage a small 0/1
# knapsack gives h[c] = best score of a NONEMPTY subset of that group with exactly c units.
# Then dp'[j+1][t+c] = max(dp[j][t] + h[c]); skipping the group keeps dp as it is.
# Time: O(sum n_k x T + g^2 x T^2). Space: O(g x T).

EMPTY = (0, -1, None)  # (score, item index, previous state): a linked list, no list copying


def group_knapsack(members, items, T):
    """h[c] = best state with exactly c units for a nonempty subset of `members`, else None."""
    h = [None] * (T + 1)
    for index in members:
        units = items[index]["units"]
        score = items[index]["score"]
        # Go downwards so this exercise cannot be selected more than once.
        for c in range(T, units - 1, -1):
            previous = EMPTY if c == units else h[c - units]
            if previous is None:
                continue
            new_score = previous[0] + score
            if h[c] is None or new_score > h[c][0]:
                h[c] = (new_score, index, previous)
    return h


def group_dp(exercises, T):
    """Return (groups covered, total score, chosen indexes) for the lexicographic objective.

    Only valid when every exercise has exactly ONE primary muscle ("muscle" key): then covering
    a muscle means taking at least one exercise of its group, and a count of covered groups is
    enough state. With several primary muscles per exercise the groups are no longer
    independent stages and a mask over the muscles is needed.
    """
    groups = {}
    for index, item in enumerate(exercises):
        if item["units"] <= T:
            groups.setdefault(item["muscle"], []).append(index)

    # dp[j][t]: (score, group state, previous dp state), exact time t, j groups covered.
    dp = [[None] * (T + 1) for _ in range(len(groups) + 1)]
    dp[0][0] = (0, None, None)
    for stage, members in enumerate(groups.values()):
        h = [(c, state) for c, state in enumerate(group_knapsack(members, exercises, T)) if state]
        new_dp = [row[:] for row in dp]  # skipping this group keeps every state
        for j in range(stage + 1):
            for t in range(T + 1):
                current = dp[j][t]
                if current is None:
                    continue
                for c, state in h:
                    if t + c > T:
                        break
                    new_score = current[0] + state[0]
                    old = new_dp[j + 1][t + c]
                    if old is None or new_score > old[0]:
                        new_dp[j + 1][t + c] = (new_score, state, current)
        dp = new_dp

    # Most groups first, then the highest score over every time used.
    for j in range(len(groups), -1, -1):
        best = None
        for state in dp[j]:
            if state is not None and (best is None or state[0] > best[0]):
                best = state
        if best is not None:
            return j, best[0], sorted(unpack(best))
    return 0, 0, []


def unpack(state):
    """Walk the linked states back to the chosen exercise indexes."""
    chosen = []
    while state is not None:
        group_state = state[1]
        while group_state is not None and group_state[1] >= 0:
            chosen.append(group_state[1])
            group_state = group_state[2]
        state = state[2]
    return chosen
