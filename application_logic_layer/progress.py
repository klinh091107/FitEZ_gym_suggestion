"""Turn the exercises a user has ticked as done into progress figures.

Rules:
  week      Monday to Sunday; plan day ticks last for one week
  mastered  an exercise done at least once
  session   a date with ticks; ticking several plan days on one date counts
            each plan day as its own session
  streak    weeks in a row that reached the weekly goal; the current week adds
            to it once reached and does not break it before it ends
  goal      changing it keeps the old goal for past weeks, and for the current
            week if that week has already reached it
"""

import re
from datetime import date, timedelta

from dsa_core_layer.progression_planner import find_families, find_roots, node_statuses

NEXT_UP_COUNT = 3
MAX_EXERCISES_PER_UPDATE = 100
SLOT_PATTERN = re.compile(r"today|Day [1-6]")

# Readable family names, found by any one exercise the family contains.
FAMILY_LABELS = {
    "Bodyweight Squat": "Squat & lunge",
    "Barbell Deadlift": "Deadlift",
    "Push-Up": "Push-up",
    "Dumbbell Bench Press": "Bench press",
    "Pullups": "Pull-up",
    "Bent Over Barbell Row": "Row",
    "Crunch": "Crunch & sit-up",
    "Plank": "Plank",
    "Bench Dips": "Dips",
}


def parse_date(value, utc_today):
    """Read the browser's local date. Time zones keep it within one day of UTC."""
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("A date in YYYY-MM-DD format is required.") from None
    if abs((day - utc_today).days) > 1:
        raise ValueError("The date must be today.")
    return day


def parse_update(payload, by_name, utc_today):
    """Validate a request that ticks or unticks exercises."""
    if not isinstance(payload, dict):
        raise ValueError("Request body must contain a JSON object.")
    day = parse_date(payload.get("date"), utc_today)
    slot = payload.get("slot")
    if not isinstance(slot, str) or not SLOT_PATTERN.fullmatch(slot):
        raise ValueError("Unknown workout slot.")
    done = payload.get("done")
    if not isinstance(done, bool):
        raise ValueError("done must be true or false.")
    names = payload.get("exercises")
    if not isinstance(names, list) or not 0 < len(names) <= MAX_EXERCISES_PER_UPDATE:
        raise ValueError("Choose at least one exercise.")
    for name in names:
        if not isinstance(name, str) or name not in by_name:
            raise ValueError("Unknown exercise name.")
    return day, slot, list(dict.fromkeys(names)), done


def week_start(day):
    return day - timedelta(days=day.weekday())


def family_label(members):
    for name in FAMILY_LABELS:
        if name in members:
            return FAMILY_LABELS[name]
    return members[0]


def has_equipment(exercise, profile):
    if profile is None:
        return True
    if exercise["equipment"] != "body only" and exercise["equipment"] not in profile["equipment"]:
        return False
    return profile["has_pullup_bar"] or not exercise["needs_bar"]


def pick_next_up(families, graph, statuses, by_name, profile):
    """Suggest next steps the user has equipment for, one per family.

    Families already started come first, the furthest along before the others.
    A started family suggests a step right after a mastered exercise. A family
    with no progress suggests its first exercise.
    """
    roots = find_roots(graph)
    follow_ups = set()
    for name in graph.adjacency_list:
        if statuses[name] == "mastered":
            follow_ups.update(graph.adjacency_list[name])

    order = []
    # Highest percentage first; ties keep the graph order.
    for wanted in range(100, -1, -1):
        for family in families:
            if family["percent"] == wanted:
                order.append(family)

    suggestions = []
    for family in order:
        # Follow-up steps are tried first, then the first exercises of the family.
        candidates = [name for name in family["members"] if name in follow_ups]
        candidates += [name for name in family["members"] if name in roots]
        for name in candidates:
            exercise = by_name[name]
            if statuses[name] == "next" and has_equipment(exercise, profile):
                suggestions.append({
                    "name": name,
                    "family": family["label"],
                    "level": exercise["level"],
                    "equipment": exercise["equipment"]
                })
                break
        if len(suggestions) == NEXT_UP_COUNT:
            break
    return suggestions


def build_sessions(completions):
    """Group ticks into sessions, oldest first.

    Ticks from the Today slot join the first plan day ticked on the same date,
    so one workout ticked in two places is counted once.
    """
    by_date = {}
    for item in completions:
        slots = by_date.setdefault(item["date"], {})
        slots.setdefault(item["slot"], []).append(item["name"])

    sessions = []
    if not by_date:
        return sessions
    # Walk the calendar so the sessions come out in date order.
    day = min(by_date)
    last = max(by_date)
    while day <= last:
        slots = by_date.get(day, {})
        # "Day 1" to "Day 6" in order.
        plan_slots = [f"Day {number}" for number in range(1, 7) if f"Day {number}" in slots]
        if slots and not plan_slots:
            plan_slots = ["today"]
        for index, slot in enumerate(plan_slots):
            names = list(slots.get(slot, []))
            if index == 0 and slot != "today":
                names += slots.get("today", [])
            sessions.append({"date": day, "slot": slot, "exercises": list(dict.fromkeys(names))})
        day += timedelta(days=1)
    return sessions


def count_week_sessions(completions):
    """Return {Monday: number of sessions in that week}."""
    week_counts = {}
    for session in build_sessions(completions):
        monday = week_start(session["date"])
        week_counts[monday] = week_counts.get(monday, 0) + 1
    return week_counts


def goals_to_keep(completions, week_goals, old_goal, today):
    """Decide which weekly goals to store when the Profile goal changes.

    Returns {Monday: goal}. None means the week should follow the new goal.
    """
    this_week = week_start(today)
    changes = {}
    for monday, count in count_week_sessions(completions).items():
        if monday < this_week and monday not in week_goals:
            changes[monday] = old_goal
        elif monday == this_week:
            goal = week_goals.get(monday, old_goal)
            changes[monday] = goal if count >= goal else None
    # A week whose ticks were all removed has nothing left to protect.
    if this_week not in changes:
        changes[this_week] = None
    return changes


def count_streak(week_counts, week_goals, goal, this_week):
    """goal is the Profile goal, used for weeks without a stored goal."""
    if goal is None:
        return 0

    def reached(week):
        return week_counts.get(week, 0) >= week_goals.get(week, goal)

    streak = 1 if reached(this_week) else 0
    week = this_week - timedelta(weeks=1)
    while reached(week):
        streak += 1
        week -= timedelta(weeks=1)
    return streak


def build_tracker(completions, profile, by_name, today, week_goals):
    """Count sessions this week, month and year, and list this week's sessions."""
    this_week = week_start(today)
    month_count = 0
    year_count = 0
    week_sessions = []
    for session in build_sessions(completions):
        day = session["date"]
        if day.year == today.year:
            year_count += 1
            if day.month == today.month:
                month_count += 1
        if week_start(day) == this_week:
            exercises = []
            for name in session["exercises"]:
                exercises.append({
                    "name": name,
                    "primary_muscle": by_name.get(name, {}).get("primary_muscle", "")
                })
            week_sessions.append({
                "date": day.isoformat(), "slot": session["slot"], "exercises": exercises
            })

    goal = None if profile is None else profile["days_per_week"]
    week_counts = count_week_sessions(completions)
    return {
        "weekly_goal": None if goal is None else week_goals.get(this_week, goal),
        "profile_goal": goal,
        "streak_weeks": count_streak(week_counts, week_goals, goal, this_week),
        "week_count": len(week_sessions),
        "month_count": month_count,
        "year_count": year_count,
        "week_sessions": week_sessions
    }


def build_progress(completions, profile, graph, by_name, today, week_goals=None):
    """completions is a list of {"name", "slot", "date"} for one user.

    week_goals maps a Monday to the goal stored for that week.
    """
    this_week = week_start(today)

    done_names = set()
    this_week_items = []
    for item in completions:
        done_names.add(item["name"])
        if week_start(item["date"]) == this_week:
            this_week_items.append(dict(item, date=item["date"].isoformat()))

    statuses = node_statuses(graph, done_names)
    families = []
    for members in find_families(graph):
        mastered = 0
        for name in members:
            if statuses[name] == "mastered":
                mastered += 1
        families.append({
            "label": family_label(members),
            "members": members,
            "mastered": mastered,
            "total": len(members),
            "percent": round(mastered * 100 / len(members))
        })

    return {
        "today": today.isoformat(),
        "week_start": this_week.isoformat(),
        "completions": this_week_items,
        "families": families,
        "next_up": pick_next_up(families, graph, statuses, by_name, profile),
        "node_status": statuses,
        "tracker": build_tracker(completions, profile, by_name, today, week_goals or {})
    }
