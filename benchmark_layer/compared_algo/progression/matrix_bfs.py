# BFS on an adjacency matrix.
# Idea: the same BFS as the application, but the graph is a V x V table of 0 and 1.
# Time: O(V^2). Space: O(V^2).

from dsa_core_layer.progression_planner import build_path


def build_matrix(graph):
    """Turn the adjacency list into a matrix. Done before timing starts."""
    names = []
    index_of = {}
    for name in graph.adjacency_list:
        index_of[name] = len(names)
        names.append(name)
    matrix = []
    for row in range(len(names)):
        matrix.append([0] * len(names))
    for name in names:
        for next_name in graph.adjacency_list[name]:
            matrix[index_of[name]][index_of[next_name]] = 1
    return names, index_of, matrix


def has_parent(matrix, column):
    for row in range(len(matrix)):
        if matrix[row][column] == 1:
            return True
    return False


def matrix_shortest_path(names, index_of, matrix, target):
    if target not in index_of:
        return []
    size = len(names)
    goal = index_of[target]
    parent = {}
    queue = []
    # A root is a column that contains no 1, so no exercise leads to it.
    for column in range(size):
        if not has_parent(matrix, column):
            parent[column] = None
            queue.append(column)
    head = 0
    while head < len(queue):
        node = queue[head]
        head += 1
        if node == goal:
            break
        # The whole row must be checked to find the neighbours.
        for next_node in range(size):
            if matrix[node][next_node] == 1 and next_node not in parent:
                parent[next_node] = node
                queue.append(next_node)
    if goal not in parent:
        return []
    path = []
    for index in build_path(parent, goal):
        path.append(names[index])
    return path
