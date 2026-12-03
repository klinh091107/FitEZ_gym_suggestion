"""Admin login, User Preview and the live comparison API.

The admin is a demo account checked on the server. It has no database record.
"""

import os
import secrets
import time
from functools import wraps

from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, session, url_for

from application_logic_layer import auth
from benchmark_layer import benchmark, live_compare
from data_layer import preview_store

ADMIN_USERNAME = "admin"
ADMIN_SESSION_SECONDS = 2 * 60 * 60

admin_pages = Blueprint("admin", __name__, url_prefix="/admin")
_password_hash = None


def password_hash():
    """Hash the demo password once. ADMIN_PASSWORD in .env can replace it."""
    global _password_hash
    if _password_hash is None:
        _password_hash = auth.hash_password(os.environ.get("ADMIN_PASSWORD") or "12345678")
    return _password_hash


def is_admin():
    # The session cookie is signed with SECRET_KEY, so the browser cannot fake it.
    since = session.get("admin_since")
    return since is not None and time.time() - since < ADMIN_SESSION_SECONDS


def is_admin_login(username, password):
    """True when the shared login form was filled in with the admin account."""
    return username == ADMIN_USERNAME and auth.password_is_correct(password_hash(), password)


def start_admin_session():
    # A fresh session: an admin is never also a logged-in normal user.
    session.clear()
    session["admin_since"] = time.time()
    session["preview_id"] = secrets.token_hex(16)


def admin_required(view):
    """Only run the view for the admin, using temporary storage instead of the database."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not is_admin():
            if request.path.startswith("/admin/api/"):
                return jsonify({"error": "Admin login required."}), 401
            return redirect(url_for("login"))
        # The shared user views read g.store and g.user, so they never see the database.
        g.store = preview_store
        g.user = {"id": session["preview_id"]}
        return view(*args, **kwargs)
    return wrapped


@admin_pages.post("/logout")
def logout():
    preview_store.forget(session.get("preview_id"))
    session.clear()
    return redirect(url_for("login"))


@admin_pages.get("/preview")
@admin_required
def preview():
    """The normal user page, talking to /admin/api/... instead of /api/..."""
    return render_template("index.html", admin=True, page="preview")


# ---------- Live comparison tables in User Preview ----------

def timed_response(compare, argument):
    # Wait for any other measurement, so they do not slow each other down.
    with benchmark.run_lock:
        try:
            return jsonify(compare(argument))
        except ValueError as error:
            return jsonify({"error": str(error)}), 400


@admin_pages.get("/api/compare/<section>")
@admin_required
def compare_api(section):
    if section == "graph":
        return timed_response(live_compare.compare_graph, request.args.get("target", "").strip())
    if section == "search":
        index = current_app.config["SEARCH_INDEX"]
        return timed_response(lambda q: live_compare.compare_search(q, index), request.args.get("q", ""))
    compare = {
        "ranking": live_compare.compare_ranking,
        "scheduler": live_compare.compare_scheduler
    }.get(section)
    if compare is None:
        return jsonify({"error": "Unknown comparison."}), 404
    profile = g.store.get_profile(g.user["id"])
    if profile is None:
        return jsonify({"error": "Please complete and save your profile first."}), 400
    return timed_response(compare, profile)
