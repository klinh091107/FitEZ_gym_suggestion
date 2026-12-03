# Depth-first search from the roots.
# Idea: follow one branch as far as possible. Finds A path, not always the shortest.
# Time: O(V + E). Space: O(V).

from dsa_core_layer.progression_planner import build_path, find_roots


def dfs_path(graph, target):
    adjacency_list = graph.adjacency_list
    if target not in adjacency_list:
        return []
    parent = {}
    stack = []
    for root in find_roots(graph):
        parent[root] = None
        stack.append(root)
    while len(stack) > 0:
        node = stack.pop()  # last in, first out: this is what makes it depth-first
        if node == target:
            return build_path(parent, target)
        for next_node in adjacency_list[node]:
            if next_node not in parent:
                parent[next_node] = node
                stack.append(next_node)
    return []
