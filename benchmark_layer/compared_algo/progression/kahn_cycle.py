# Cycle check with Kahn's topological sort.
# Idea: repeatedly remove nodes with no incoming edge; if some nodes are never removed, there is a cycle.
# Time: O(V + E). Space: O(V).


def kahn_has_cycle(graph):
    adjacency_list = graph.adjacency_list
    in_degree = {}
    # Start every node with zero incoming edges.
    for node in adjacency_list:
        in_degree[node] = 0
    # Count incoming edges for each node.
    for node in adjacency_list:
        for next_node in adjacency_list[node]:
            in_degree[next_node] += 1
    queue = []
    # Add all nodes that have no incoming edges.
    for node in adjacency_list:
        if in_degree[node] == 0:
            queue.append(node)
    head = 0
    removed = 0
    # Process the queue without deleting items from the front.
    while head < len(queue):
        node = queue[head]
        head += 1
        removed += 1
        for next_node in adjacency_list[node]:
            in_degree[next_node] -= 1
            if in_degree[next_node] == 0:
                queue.append(next_node)
    return removed != len(adjacency_list)


