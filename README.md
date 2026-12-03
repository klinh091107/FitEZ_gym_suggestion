# FitEZ — four-layer architecture

FitEZ is a Flask workout recommendation website for the COMP50065 DSA project. Its source folders are organized into the **same four architecture layers** as `system_design.drawio`:

1. Interface Layer
2. Application / Logic Layer
3. DSA Core Layer
4. Data Layer

`benchmark_layer/` sits beside these folders and holds the timing tools of the Admin area; the user features do not depend on it. The `tests/` directory is offline evaluation support, not a runtime layer.

## Project structure

```text
FitEZ/
├── interface_layer/                 # 1. INTERFACE LAYER
│   ├── templates/
│   │   ├── index.html                # Web Page (UI)
│   │   ├── login.html                # Login page
│   │   ├── register.html             # Create account page
│   │   └── admin/
│   │       └── _nav.html             # Admin navigation bar
│   ├── static/
│   │   ├── css/
│   │   │   ├── style.css
│   │   │   └── admin.css             # Admin area styles
│   │   └── js/
│   │       ├── app.js
│   │       └── live_compare.js       # Live timing tables (User Preview)
│   └── web/
│       ├── __init__.py
│       ├── app.py                    # API Gateway (Flask)
│       └── admin.py                  # Admin routes (User Preview)
│
├── application_logic_layer/         # 2. APPLICATION / LOGIC LAYER
│   ├── auth.py                       # Account validation & password hashing
│   ├── profile_parser.py             # Profile Service
│   ├── recommender.py                 # Recommendation Controller
│   ├── progress.py                    # Family %, node status, Next up and Tracker
│   └── workout_sets.py                # Quick Routines logic
│
├── dsa_core_layer/                   # 3. DSA CORE LAYER
│   ├── progression_planner.py         # Progression Planner
│   ├── exercise_ranker.py             # Exercise Ranker
│   ├── exercise_search.py             # Exercise Search (hash map word index)
│   ├── training_time.py               # Set / rest time of an exercise
│   ├── weekly_plan/                   # Weekly Scheduler ("Your plan")
│   │   ├── weekly_scheduler.py        # Builds the whole week: days, warm-up, cool-down, rotation
│   │   └── daily_group_dp.py          # Picks the exercises of one day (group-wise DP)
│   └── structures/
│       ├── graph.py                   # Custom adjacency-list Graph
│       └── max_heap.py                # Custom Max Heap
│
├── data_layer/                       # 4. DATA LAYER
│   ├── data_loader.py                 # Data Loader & Enrichment
│   ├── user_data.py                   # Tables (SQLAlchemy models)
│   ├── preview_store.py               # In-memory store for the Admin User Preview
│   ├── database.py                    # Engine, sessions and queries (SQLite / PostgreSQL)
│   └── data/
│       ├── raw/exercises.csv          # Exercise dataset
│       ├── progression_edges.json     # Progression edges
│       ├── beginner_exercises.json    # Beginner +1-point mapping
│       └── Muscle_Groups_Images/      # Muscle group pictures + muscle_groups_table.csv
│
├── benchmark_layer/                  # BENCHMARK LAYER (Admin area only)
│   ├── benchmark.py                   # Timing tools for the comparison tables + scaling benchmark
│   ├── live_compare.py                # Live timing tables in User Preview
│   └── compared_algo/                 # Comparison algorithms, one per file
│       ├── ranking/                   # linear_scan, merge_sort, kmp_search
│       ├── progression/               # dag_shortest, dfs_search, kahn_cycle, matrix_bfs
│       └── scheduler/                 # group_dp, knapsack_check, bitmask_dp, bitmask_dp_pruned,
│                                      # dominance, greedy_coverage, brute_force, schedule_helpers
│
├── tests/                             # Offline tests (not a runtime layer)
│   ├── README.md
│   ├── check_edges.py
│   ├── test_admin.py
│   ├── test_auth.py
│   ├── test_modules.py
│   ├── test_progress.py
│   └── test_scheduler_opt.py          # group_dp / pruned bitmask / dominance vs original bitmask DP
├── .env.example
├── requirements.txt
└── README.md
```

## Features by tab

| Tab | What it does | Main code |
|---|---|---|
| **Profile** | Saves your training profile: about you, experience level, goal, equipment, focus muscles and weekly availability. Saving it generates everything else. | `application_logic_layer/profile_parser.py` |
| **Today Exercise** | Today's workout: top exercises matched to your goal, level and equipment, filtered by muscle group, with set/rest time, warm-up, cool-down and a "Complete session" button. | `recommender.py`, `exercise_ranker.py`, `training_time.py` |
| **Quick Routines** | Ready-made short sets for stretching, desk breaks and cardio, built from the exercise dataset. | `workout_sets.py` |
| **Progression** | Pick a target exercise and see the shortest path from a beginner move to it (no profile needed). Shows Mastered / Next / Locked status, "Next up" and per-family progress. | `progression_planner.py`, `progress.py` |
| **Weekly plan** | Your training week: days, exercises and planned minutes, covering several muscle groups, with optional warm-up / cool-down and rest days. | `weekly_plan/weekly_scheduler.py`, `daily_group_dp.py` |
| **Tracker** | Tick exercises as done. Shows streak, weekly goal, sessions this month / year and this week's sessions. | `progress.py`, `data_layer/database.py` |
| **All Exercise** | The full library (1,066 exercises): search by word while typing, filter by muscle group and experience level. | `exercise_search.py` |

Admin only: each tab also shows live timing tables comparing the alternative algorithms (see "Admin area").

## Admin area

Log in on the normal login page, <http://127.0.0.1:5000/login> (demo account `admin` / `12345678`; set `ADMIN_PASSWORD` in `.env` before putting the site online).

- **User Preview:** every user feature, kept in server memory (`data_layer/preview_store.py`). Nothing reaches the database. Saving a profile or finding a progression also shows live timing tables for the alternative algorithms (`benchmark_layer/live_compare.py`).

An admin login lasts two hours. Preview data is lost on restart and is not shared between server processes.

## Dataset

The Data Layer reads `data/raw/exercises.csv` directly at startup: 1,066 exercises.

| Pool | Count |
|---|---:|
| Main exercises + cardio | 869 |
| Warm-up | 65 |
| Cool-down | 118 |
| Hip Mobility | 14 |
| **Total** | **1,066** |

The dataset and edge files are located inside `data_layer/data/`.

## Run locally

Local development uses **SQLite**, so no database server is needed. You need **Python 3.10+** and `git`.

### Step 1 — Clone the project

```bash
git clone <repository-url>
cd FitEZ
```

All following commands are run from this `FitEZ/` folder.

### Step 2 — Create a virtual environment

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

### Step 3 — Install the packages

```bash
pip install -r requirements.txt
```

### Step 4 — Create the database on your machine

```bash
python -m data_layer.database
```

This one command creates the local SQLite file `fitez.db` with all the tables (users, profiles, plans, done ticks). It is safe to run again: existing data is kept. No `.env` is needed locally; the secret key is created automatically in `.secret_key`. Optionally copy `.env.example` to `.env` to change settings.

### Step 5 — Start the app

```bash
python -m flask --app interface_layer.web.app run --debug
```

### Step 6 — Open the website

Open <http://127.0.0.1:5000>, choose **Create an account**, then save your profile. Your exercises and weekly plan appear automatically.

### Useful notes

- Admin area: log in with `admin` / `12345678` (see "Admin area").
- Next time you only need `source .venv/bin/activate` (Step 2) and Step 5.
- Stop the app: `Ctrl+C`.
- Reset all local data: stop the app, delete `fitez.db`, then run Step 4 again.
- If you see `ModuleNotFoundError`, the virtual environment is not active or Step 3 was skipped.

## Run tests

Activate the virtual environment first (see "Run locally"), then:

```bash
python -m unittest discover -s tests -v   # all unit and API tests
python tests/check_edges.py               # every progression edge exists in the CSV
```

The last line of the first command must be `OK`. Nine tests are reported as skipped: they need PostgreSQL and run only when `TEST_DATABASE_URL` is set (see below). Run one file with `python -m unittest tests.test_modules -v`.

Scaling benchmark of the weekly-scheduler algorithms (varying the number of exercises `n` and muscle groups `g`):

```bash
python -m benchmark_layer.benchmark
```

The database tests run on a temporary SQLite file. To run them on PostgreSQL as well, create a separate database (`createdb fitez_test`) and set `TEST_DATABASE_URL=postgresql:///fitez_test` in `.env`. The tests remove the users they create.

The tests cover normal, edge and invalid inputs. Test references are kept outside the runtime algorithm implementations. The comparison algorithms used by the Admin area are in `benchmark_layer/compared_algo/`.
