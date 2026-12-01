# Benchmark Layer

Measures the DSA Core algorithms for the Admin area. The user features do not depend on it.

- `benchmark.py` — shared timing and input preparation for the comparison tables.
- `live_compare.py` — live timing tables shown in User Preview.
- `compared_algo/` — alternative algorithms used only for comparison, one per file.

## compared_algo

| File | Algorithm | Used for |
|---|---|---|
| `ranking/linear_scan.py` | Top K with repeated linear scan | Ranking |
| `ranking/merge_sort.py` | Top K with merge sort | Ranking |
| `progression/dfs_search.py` | DFS path search | Progression |
| `progression/dfs_topological.py` | DFS topological sort and cycle check | Progression |
| `progression/dag_shortest.py` | Shortest path in topological order | Progression |
| `progression/matrix_bfs.py` | BFS on an adjacency matrix | Progression |
| `scheduler/brute_force.py` | Every subset (backtracking) | Scheduler |
| `scheduler/greedy_coverage.py` | Muscle groups first, then ratio | Scheduler |
| `scheduler/knapsack_check.py` | Knapsack with a group check | Scheduler |

`scheduler/schedule_helpers.py` holds the small sums shared by the scheduler files.
