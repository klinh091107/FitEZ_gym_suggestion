# FitEZ test notes

Run from the project root with the virtual environment active (`source .venv/bin/activate`, packages from `requirements.txt`):

```bash
python -m unittest discover -s tests -v
python tests/check_edges.py
```

The first command must end with `OK`. The 9 skipped tests need PostgreSQL (`TEST_DATABASE_URL`). `check_edges.py` prints `0 missing` when every progression edge names an existing exercise.

Files: `test_modules.py` (algorithms, data, recommender, API), `test_scheduler_opt.py` (group DP / pruned bitmask / dominance against the original bitmask DP), `test_progress.py` (families, Next up, tracker goals), `test_auth.py` (accounts), `test_admin.py` (Admin area and comparison tables).

The unit suite checks:

- **Heap:** custom max-heap against a manually written linear-scan reference, including empty and boundary inputs.
- **Graph:** BFS shortest paths, root and unknown targets, plus DFS cycle detection.
- **Scheduler:** group-wise DP, most groups first then score (score, time budget, pass/fail flag), checked against the bitmask DP and brute force used in the Admin comparison.
- **Dataset:** 1,066 total records, 869 main/cardio, 65 regular warm-up, 118 regular cool-down and 14 Hip Mobility rows.
- **Beginner bonus:** a mapped exercise gets exactly +1 point for a Beginner profile and no bonus for other levels.
- **Recommendations:** equipment and level filters, profile validation, BMI cutoffs and optional Hip Mobility.
- **Training time:** per-set durations, rest by goal, no rest after the last set, and warm-up + exercise + rest + cool-down totals within the session minutes.
- **Weekly plan:** warm-up and cool-down records are returned in separate fields and use the matching role from the raw dataset; each day gets 3 warm-ups and 3 cool-downs when time allows, favouring its most trained muscle groups.
- **Quick Routines:** every preset references an existing dataset exercise and displayed durations equal the sum of exercise durations.
- **API:** Flask tests cover metadata, All Exercise filters, standalone Progression, Quick Routines and recommendations. They use fake database functions, so no database is needed for them.
- **Accounts (`test_auth.py`):** route protection and CSRF checks, plus password hashing, login, logout, duplicate accounts and per-user data separation. The database tests run on SQLite, and also on PostgreSQL when `TEST_DATABASE_URL` is set.

- **Admin (`test_admin.py`):** admin login and route protection, a preview that never opens the database, baselines against the real algorithms, brute-force timeout and the comparison tables.

The test algorithms do not use `sorted()` or library DSA implementations as the reference for the custom heap.
