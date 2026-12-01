# Topological sort and cycle check with a 3-colour DFS.
# Idea: a node is added to the order after all the nodes it points to.
# Time: O(V + E). Space: O(V).

WHITE = 0  # not visited yet
GREY = 1   # being visited
BLACK = 2  # finished


def visit(node, adjacency_list, colour, finished):
    """Visit one node. Return True if a cycle is found below it."""
    cycle = False
    colour[node] = GREY
    for next_node in adjacency_list[node]:
        if colour[next_node] == GREY:
            cycle = True  # an edge back to a node still being visited
        elif colour[next_node] == WHITE:
            if visit(next_node, adjacency_list, colour, finished):
                cycle = True
    colour[node] = BLACK
    finished.append(node)
    return cycle


def dfs_topological_sort(graph):
    """Return (has a cycle, topological order)."""
    adjacency_list = graph.adjacency_list
    colour = {}
    for node in adjacency_list:
        colour[node] = WHITE
    finished = []
    cycle = False
    for node in adjacency_list:
        if colour[node] == WHITE:
            if visit(node, adjacency_list, colour, finished):
                cycle = True
    # Nodes finish from last to first, so reverse the list.
    finished.reverse()
    return cycle, finished
