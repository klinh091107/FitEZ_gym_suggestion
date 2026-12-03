"""Algorithms used only for comparison in the Admin area, one algorithm per file.

The application itself never uses these; it uses the max-heap, BFS, DFS topological sort and the group-wise DP.
"""

# Exercise ranking
from benchmark_layer.compared_algo.ranking.linear_scan import linear_scan_top_k
from benchmark_layer.compared_algo.ranking.kmp_search import kmp_search
from benchmark_layer.compared_algo.ranking.merge_sort import merge_sort_top_k

# Progression graph
from benchmark_layer.compared_algo.progression.dfs_search import dfs_path
from benchmark_layer.compared_algo.progression.kahn_cycle import kahn_has_cycle
from benchmark_layer.compared_algo.progression.dag_shortest import dag_shortest_path
from benchmark_layer.compared_algo.progression.matrix_bfs import build_matrix, matrix_shortest_path

# Weekly scheduler
from benchmark_layer.compared_algo.scheduler.bitmask_dp import bitmask_dp_schedule
from benchmark_layer.compared_algo.scheduler.brute_force import SearchTimeout, brute_force_schedule
from benchmark_layer.compared_algo.scheduler.greedy_coverage import coverage_greedy_schedule
from benchmark_layer.compared_algo.scheduler.knapsack_check import knapsack_with_check
from benchmark_layer.compared_algo.scheduler.bitmask_dp_pruned import bitmask_dp_pruned
from benchmark_layer.compared_algo.scheduler.dominance import remove_dominated
from benchmark_layer.compared_algo.scheduler.group_dp import group_dp
