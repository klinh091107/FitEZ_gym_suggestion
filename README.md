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
│   │   └── register.html             # Create account page
│   ├── static/
│   │   ├── css/style.css
│   │   └── js/app.js
│   └── web/
│       ├── __init__.py
│       └── app.py                    # API Gateway (Flask)
│
├── application_logic_layer/         # 2. APPLICATION / LOGIC LAYER
│   ├── auth.py                       # Account validation & password hashing
│   ├── profile_parser.py             # Profile Service
│   ├── recommender.py                 # Recommendation Controller
│   ├── progress.py                    # Family %, node status, Next up and Tracker
│   └── workout_sets.py                # Quick Routines logic
│
├── dsa_core_layer/                   # 3. DSA CORE LAYER
│   ├── progression_graph.py           # Progression Planner
│   ├── exercise_ranker.py             # Exercise Ranker
│   ├── scheduler.py                   # Weekly Scheduler
│   └── structures/
│       ├── graph.py                   # Custom adjacency-list Graph
│       └── max_heap.py                # Custom Max Heap
│
├── data_layer/                       # 4. DATA LAYER
│   ├── data_loader.py                 # Data Loader & Enrichment
│   ├── user_data.py                 # Tables (SQLAlchemy models)
│   ├── database.py                    # Engine, sessions and queries (SQLite / PostgreSQL)
│   └── data/
│       ├── raw/exercises.csv          # Exercise dataset
│       ├── progression_edges.json     # Progression edges
│       └── beginner_exercises.json    # Beginner +1-point mapping
│
├── benchmark_layer/                  # BENCHMARK LAYER (Admin area only)
│   ├── benchmark.py                   # Timing tools for the comparison tables
│   ├── live_compare.py                # Live timing tables in User Preview
│   └── compared_algo/                 # Comparison algorithms, one per file
│       ├── ranking/
│       ├── progression/
│       └── scheduler/
│
├── tests/                             # Offline tests (not a runtime layer)
│   ├── check_edges.py
│   ├── test_auth.py
│   └── test_modules.py
├── .env.example
├── requirements.txt
└── README.md
```

## How the four layers connect

- **Interface → Application / Logic:** `web/app.py` receives browser requests, validates the request shape, calls the profile/recommendation services and returns JSON.
- **Application / Logic → DSA Core:** `recommender.py` uses the ranker, progression planner and weekly scheduler.
- **DSA Core → Data:** algorithms receive in-memory lists, dictionaries, indexes and progression edges prepared by the Data Layer.
- **Data Layer:** `data_loader.py` loads the exercise CSV and the JSON mapping files once at application startup, derives fields and builds `by_name`, muscle-group indexes and the other in-memory pools. A database (`user_data.py` defines the tables, `database.py` runs the queries with SQLAlchemy: SQLite locally, PostgreSQL in the cloud) stores accounts, profiles, saved plans and done ticks; the exercise data stays in the files.

## Features

- **Profile:** height, weight, age, BMI standard, level, one training goal, equipment and weekly availability.
- **Today Exercise:** recommendations and the weekly plan are generated when you save your profile.
- **All Exercise:** browse and filter by muscle group and level.
- **Quick Routines:** three short routines sourced from the dataset.
- **Progression:** BFS path finder works without a saved profile (login is still required). Path steps are coloured: mastered, next or locked.
- **Done ticks:** one tap marks an exercise done on Today Exercise, Your plan or a Progression path step; tap again to undo. **Complete session** ticks a whole day. Warm-up and cool-down are not tracked.
- **Exercise progress (on the Progression tab):** percentage per exercise family and "Next up" suggestions. A family is a connected group in the progression graph; an exercise is mastered once ticked. "Next up" suggests the first exercise of a family with no progress, otherwise the step after a mastered one.
- **Tracker:** weekly goal bar (sessions done against the training days in your Profile), session counts for this month and year, and the exercises done in each session this week. The **workout streak** counts weeks in a row that reached the goal (changing the Profile goal keeps the old goal for past weeks, and for the current week if it is already complete). A session is a date with ticks; several plan days ticked on one date count separately.
- **Exercise time:** `duration_min` in the CSV is the time of one set (both sides for one-sided moves), without rest. Muscle training has 3 sets; rest between sets depends on the goal (compound / isolation): Get stronger 4 / 3 min, Build muscle 2 / 1.5 min, Endurance and Lose weight 1 / 0.5 min. No rest is counted after the last set. A session total is warm-up + exercise time + rest + cool-down and stays within the session minutes. Short sessions get fewer or no warm-up and cool-down moves. Quick Routines have no rest.
- **Your plan:** warm-up (up to 3 moves, most trained muscle groups first), main exercises, optional Hip Mobility and cool-down (up to 3 moves), all within the session time. Today Plan is timed the same way.
- **Accounts:** register, log in with email or username, and log out. Every page and API requires login.
- Each user's profile, preferences, latest plan, done ticks and kept weekly goals are stored in the database and reloaded at login. Saving a changed profile clears the old plan.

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

## Beginner bonus

The Beginner list contains 139 source entries. Against this CSV, 107 unique exercise names match exactly; 17 unmatched names are retained for reference and do not receive a bonus. A matched exercise receives **+1 score only when the selected profile level is Beginner**. Intermediate and Expert profiles receive no bonus. Uncertain matches are not awarded a point.

## Run locally (macOS / Linux)

Local development uses **SQLite**, so no database server is needed. You need Python 3.10+. Run these commands from the `FitEZ/` project root.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

No configuration is needed locally: on first start the app creates its own secret key in the file `.secret_key`. Then start the app:

```bash
python -m flask --app interface_layer.web.app run --debug
```

Open <http://127.0.0.1:5000>, choose **Create an account**, then save your profile; your exercises and weekly plan appear automatically. The file `fitez.db` and its tables are created automatically. Delete that file to reset all local data.

## Cloud database (PostgreSQL)

1. Create a PostgreSQL database with your cloud provider.
2. Set these environment variables in the hosting settings:

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | `postgresql://USER:PASSWORD@HOST:5432/DATABASE`, as given by the provider (often with `?sslmode=require`). Percent-encode special characters in the password (for example `@` becomes `%40`). |
| `SECRET_KEY` | A long random value, different from your local one. |
| `SESSION_COOKIE_SECURE` | `true` (the site must use HTTPS). |

3. Create the tables once, with the same `DATABASE_URL`:

```bash
python -m data_layer.database
```

**Always set `DATABASE_URL` in the cloud.** If it is empty the app uses SQLite, and many hosts erase local files on restart. Local SQLite data is not copied to PostgreSQL.

The `flask run` command above is a development server. Use your host's production WSGI server when deploying. `.env` and `*.db` files are listed in `.gitignore`; never commit them.

## Login and security

- Passwords are stored only as salted hashes (Werkzeug).
- The login session is a signed, HTTP-only cookie that lasts 7 days and is renewed while you use the site.
- Forms and API writes are protected with a CSRF token.
- The user id always comes from the session, so a user can only read and change their own data.
- Not included: password reset, email verification and login rate limiting. Add rate limiting and HTTPS before putting the site on the internet.

## Run tests

```bash
python -m unittest discover -s tests -v
python tests/check_edges.py
```

The database tests run on a temporary SQLite file. To run them on PostgreSQL as well, create a separate database (`createdb fitez_test`) and set `TEST_DATABASE_URL=postgresql:///fitez_test` in `.env`. The tests remove the users they create.

The tests cover normal, edge and invalid inputs. Test references are kept outside the runtime algorithm implementations. The comparison algorithms used by the Admin area are in `benchmark_layer/compared_algo/`.

## Algorithms

- **Max Heap:** custom implementation in `dsa_core_layer/structures/max_heap.py`.
- **Progression:** custom adjacency-list Graph in `structures/graph.py`, plus BFS and Kahn's cycle check in `progression_graph.py`.
- **Exercise ranking:** filters and weighted score in `exercise_ranker.py`, then custom Max Heap for top K.
- **Weekly schedule:** 0/1 knapsack DP first (best score in the time budget), then a post-check: at least 3 muscle groups? If yes, that result is returned. If not, the exact bitmask DP runs (`solve_daily_hybrid` in `scheduler.py`). In the bitmask DP the best state must cover at least 3 muscle groups; the highest score wins, and on equal score the one with more groups. If 3 groups are impossible, the highest score is used.

The core algorithms are written using basic loops, conditions, lists, dictionaries and sets. They do not use `heapq`, `networkx`, `deque`, `sorted()` or `.sort()` to perform the core operations.
