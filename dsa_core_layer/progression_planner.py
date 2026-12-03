# progression_planner.py — find the fewest progression steps to a target exercise.
# Idea: use a 3-colour DFS topological sort to check cycles and BFS to find the shortest path.
# Time: O(V + E). Space: O(V + E).

from dsa_core_layer.structures.graph import Graph


def build_graph(edges):
    graph = Graph()
    # Add each directed progression relationship to the adjacency list.
    for edge in edges:
        graph.add_edge(edge[0], edge[1])
    return graph


def find_roots(graph):
    adjacency_list = graph.adjacency_list
    has_parent = set()
    # Mark every exercise that appears as a next step.
    for node in adjacency_list:
        for next_node in adjacency_list[node]:
            has_parent.add(next_node)
    roots = []
    # A root has no incoming edge and can start a progression path.
    for node in adjacency_list:
        if node not in has_parent:
            roots.append(node)
    return roots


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
    """Return (has a cycle, topological order) using a 3-colour DFS."""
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


def has_cycle(graph):
    return dfs_topological_sort(graph)[0]


def build_path(parent, target):
    path = []
    # Follow parent links from the target back to a root.
    current = target
    while current is not None:
        path.append(current)
        current = parent[current]
    # Reverse the path with two indexes instead of a built-in reverse method.
    left = 0
    right = len(path) - 1
    while left < right:
        temporary = path[left]
        path[left] = path[right]
        path[right] = temporary
        left += 1
        right -= 1
    return path


def shortest_path(graph, target):
    adjacency_list = graph.adjacency_list
    if target not in adjacency_list:
        return []
    parent = {}
    queue = []
    # Start BFS from every root in the progression graph.
    for root in find_roots(graph):
        parent[root] = None
        queue.append(root)
    head = 0
    # BFS visits nodes in increasing path length.
    while head < len(queue):
        node = queue[head]
        head += 1
        if node == target:
            break
        for next_node in adjacency_list[node]:
            if next_node not in parent:
                parent[next_node] = node
                queue.append(next_node)
    if target not in parent:
        return []
    return build_path(parent, target)


def find_families(graph):
    """Group exercises that are linked by progression edges, in either direction."""
    adjacency_list = graph.adjacency_list
    neighbours = {}
    for node in adjacency_list:
        neighbours[node] = []
    for node in adjacency_list:
        for next_node in adjacency_list[node]:
            neighbours[node].append(next_node)
            neighbours[next_node].append(node)

    families = []
    visited = set()
    # One BFS per unvisited exercise collects one connected family.
    for start in adjacency_list:
        if start in visited:
            continue
        visited.add(start)
        queue = [start]
        head = 0
        while head < len(queue):
            node = queue[head]
            head += 1
            for other in neighbours[node]:
                if other not in visited:
                    visited.add(other)
                    queue.append(other)
        families.append(queue)
    return families


def node_statuses(graph, done_names):
    """Mark every exercise as "mastered", "next" or "locked".

    An exercise is next when it has no earlier step, or any earlier step is mastered.
    """
    adjacency_list = graph.adjacency_list
    statuses = {}
    for node in adjacency_list:
        statuses[node] = "locked"
    for root in find_roots(graph):
        statuses[root] = "next"
    for node in adjacency_list:
        if node in done_names:
            statuses[node] = "mastered"
            for next_node in adjacency_list[node]:
                if next_node not in done_names:
                    statuses[next_node] = "next"
    return statuses
