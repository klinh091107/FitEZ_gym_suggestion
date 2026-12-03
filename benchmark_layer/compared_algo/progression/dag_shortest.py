# Shortest path on a graph without cycles (DAG).
# Idea: go through the nodes in topological order and keep the smallest distance.
# Time: O(V + E). Space: O(V).

from dsa_core_layer.progression_planner import build_path, dfs_topological_sort, find_roots


def dag_shortest_path(graph, target):
    adjacency_list = graph.adjacency_list
    if target not in adjacency_list:
        return []
    cycle, order = dfs_topological_sort(graph)
    distance = {}
    parent = {}
    for root in find_roots(graph):
        distance[root] = 0
        parent[root] = None
    # All edges into a node come earlier in the order, so its distance is final here.
    for node in order:
        if node not in distance:
            continue
        for next_node in adjacency_list[node]:
            new_distance = distance[node] + 1
            if next_node not in distance or new_distance < distance[next_node]:
                distance[next_node] = new_distance
                parent[next_node] = node
    if target not in parent:
        return []
    return build_path(parent, target)
