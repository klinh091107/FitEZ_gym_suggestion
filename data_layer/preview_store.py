"""Temporary in-memory storage for the Admin User Preview.

It offers the same functions as database.py, so the user API can work with either
one. Nothing here touches a database, and everything is lost when the server stops.
"""

from copy import deepcopy
from datetime import timedelta

MAX_PREVIEWS = 20

# preview id -> that admin session's profile, plan, ticks and weekly goals
_previews = {}


def _state(preview_id):
    if preview_id not in _previews:
        # Forget the oldest preview so memory cannot grow without limit.
        if len(_previews) >= MAX_PREVIEWS:
            del _previews[next(iter(_previews))]
        _previews[preview_id] = {"profile": None, "plan": None, "completions": [], "week_goals": {}}
    return _previews[preview_id]


def forget(preview_id):
    """Delete one preview, used when the admin logs out."""
    _previews.pop(preview_id, None)


def get_profile(preview_id):
    return deepcopy(_state(preview_id)["profile"])


def save_profile(preview_id, profile, week_goals=None):
    """Replace the profile. As in the database, the old plan is deleted."""
    state = _state(preview_id)
    state["profile"] = deepcopy(profile)
    state["plan"] = None
    for monday, goal in (week_goals or {}).items():
        if goal is None:
            state["week_goals"].pop(monday, None)
        else:
            state["week_goals"][monday] = goal


def get_week_goals(preview_id):
    return dict(_state(preview_id)["week_goals"])


def get_plan(preview_id):
    return deepcopy(_state(preview_id)["plan"])


def save_plan(preview_id, plan):
    _state(preview_id)["plan"] = deepcopy(plan)


def get_completions(preview_id):
    """Return the ticked exercises, oldest first."""
    return sorted(deepcopy(_state(preview_id)["completions"]), key=lambda item: item["date"])


def add_completions(preview_id, day, slot, names):
    """Tick exercises as done. Ticking one twice keeps a single entry."""
    completions = _state(preview_id)["completions"]
    for name in names:
        item = {"name": name, "slot": slot, "date": day}
        if item not in completions:
            completions.append(item)


def remove_completions(preview_id, day, slot, names):
    """Undo ticks with the same rules as database.remove_completions."""
    monday = day - timedelta(days=day.weekday())
    sunday = monday + timedelta(days=6)

    def should_remove(item):
        if item["name"] not in names:
            return False
        if slot == "today":
            return item["date"] == day
        return item["slot"] == slot and monday <= item["date"] <= sunday

    state = _state(preview_id)
    state["completions"] = [item for item in state["completions"] if not should_remove(item)]
