"""Register, sign in, sign out, profile and the login_required decorator."""

from __future__ import annotations

import secrets
import time
from functools import wraps

from flask import Blueprint, current_app, g, jsonify, request, session

from utils.validators import ValidationError
from web.store import AuthError

auth_bp = Blueprint("auth", __name__)

MAX_ATTEMPTS = 5
LOCK_SECONDS = 300


def store():
    return current_app.extensions["store"]


def _api_error(message, status=400, field=None):
    from web.app import ApiError
    return ApiError(message, status, field)


def _csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def json_body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("Send the form data as a JSON object.")
    return data


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        user_id = session.get("uid")
        user = store().get(user_id) if user_id else None
        if user is None:
            session.pop("uid", None)
            raise _api_error("Please sign in to continue.", 401)
        g.user = user
        return view(*args, **kwargs)
    return wrapper


def _start_session(user: dict, remember: bool) -> None:
    session.clear()                       # new session id after login (prevents session fixation)
    session["uid"] = user["id"]
    session["csrf"] = secrets.token_urlsafe(32)
    session.permanent = bool(remember)


# ---------------------------------------------------------------------- login throttling (per email + IP)
def _attempt_key(email) -> str:
    return f"{request.remote_addr}|{store().normalise_email(email)}"


def _check_lock(key) -> None:
    record = current_app.extensions["login_attempts"].get(key)
    if record and record["locked_until"] > time.time():
        minutes = max(1, int((record["locked_until"] - time.time()) // 60) + 1)
        raise _api_error(f"Too many failed attempts. Try again in {minutes} minute(s).", 429)


def _register_failure(key) -> None:
    attempts = current_app.extensions["login_attempts"]
    record = attempts.setdefault(key, {"count": 0, "locked_until": 0})
    record["count"] += 1
    if record["count"] >= MAX_ATTEMPTS:
        record.update(count=0, locked_until=time.time() + LOCK_SECONDS)


@auth_bp.get("/session")
def current_session():
    user_id = session.get("uid")
    user = store().get(user_id) if user_id else None
    return jsonify(user=user, csrf=_csrf_token())


@auth_bp.post("/register")
def register():
    data = json_body()
    user = store().register(data.get("name"), data.get("email"), data.get("password"))
    _start_session(user, remember=True)
    return jsonify(user=user, csrf=session["csrf"]), 201


@auth_bp.post("/login")
def login():
    data = json_body()
    key = _attempt_key(data.get("email"))
    _check_lock(key)
    try:
        user = store().authenticate(data.get("email"), data.get("password"))
    except AuthError:
        _register_failure(key)
        raise _api_error("Email or password is incorrect.", 401)
    current_app.extensions["login_attempts"].pop(key, None)
    _start_session(user, remember=bool(data.get("remember")))
    return jsonify(user=user, csrf=session["csrf"])


@auth_bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True, csrf=_csrf_token())


@auth_bp.patch("/profile")
@login_required
def update_profile():
    user = store().update_profile(g.user["id"], json_body().get("name"))
    return jsonify(user=user)


@auth_bp.post("/password")
@login_required
def change_password():
    data = json_body()
    store().change_password(g.user["id"], data.get("current_password"), data.get("new_password"))
    return jsonify(ok=True)
