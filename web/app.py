"""Flask application factory: sessions, CSRF protection, security headers and error handling."""

from __future__ import annotations

import logging
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory, session

from models.budget import BudgetError, CategoryNotFoundError, ExpenseNotFoundError
from services.report_generator import ReportError
from services.trip_planner import PlanStateError
from utils.data_manager import DeveloperConfigError, StorageError
from utils.validators import ValidationError
from web.store import AuthError, UserStore

STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_INSTANCE = Path(__file__).resolve().parent.parent / "instance"

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")


class ApiError(Exception):
    """An error with an HTTP status that is safe to show to the user."""

    def __init__(self, message: str, status: int = 400, field: str = None):
        super().__init__(message)
        self.message, self.status, self.field = message, status, field


def _load_secret(instance_dir: Path) -> str:
    """Use SMART_PLANNER_SECRET if set; otherwise create one once and keep it in instance/secret_key."""
    env = os.environ.get("SMART_PLANNER_SECRET")
    if env:
        return env
    path = instance_dir / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32), encoding="utf-8")
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path.read_text(encoding="utf-8").strip()


def create_app(instance_dir=None, testing: bool = False) -> Flask:
    instance = Path(instance_dir or os.environ.get("SMART_PLANNER_INSTANCE") or DEFAULT_INSTANCE)
    instance.mkdir(parents=True, exist_ok=True)
    app = Flask(__name__, static_folder=None)
    app.config.update(
        SECRET_KEY="test-secret" if testing else _load_secret(instance),
        TESTING=testing,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SMART_PLANNER_HTTPS") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=14),
        MAX_CONTENT_LENGTH=64 * 1024,
        JSON_SORT_KEYS=False,
    )
    app.extensions["store"] = UserStore(instance)
    app.extensions["login_attempts"] = {}

    from web.auth import auth_bp
    from web.api import api_bp
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(api_bp, url_prefix="/api")

    # ------------------------------------------------------------------ CSRF: every write needs the session token
    @app.before_request
    def check_csrf():
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/"):
            expected = session.get("csrf")
            sent = request.headers.get("X-CSRF-Token", "")
            if not expected or not secrets.compare_digest(expected, sent):
                raise ApiError("Your session expired. Refresh the page and try again.", 403)

    @app.after_request
    def security_headers(response):
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    # ------------------------------------------------------------------ errors -> JSON
    @app.errorhandler(ApiError)
    def api_error(error):
        return jsonify(error=error.message, field=error.field), error.status

    @app.errorhandler(AuthError)
    def auth_error(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(ExpenseNotFoundError)
    @app.errorhandler(CategoryNotFoundError)
    def not_found(error):
        return jsonify(error=str(error)), 404

    @app.errorhandler(ValidationError)
    @app.errorhandler(BudgetError)
    @app.errorhandler(PlanStateError)
    @app.errorhandler(ReportError)
    def bad_request(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(DeveloperConfigError)
    @app.errorhandler(StorageError)
    def server_problem(error):
        return jsonify(error=str(error)), 500

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="That request is too large."), 413

    @app.errorhandler(404)
    def missing(_):
        if request.path.startswith("/api/"):
            return jsonify(error="That endpoint does not exist."), 404
        return send_from_directory(STATIC_DIR, "index.html")

    @app.errorhandler(405)
    def wrong_method(_):
        return jsonify(error="That action is not allowed here."), 405

    @app.errorhandler(Exception)
    def unexpected(error):
        app.logger.exception("Unhandled error: %s", error)
        return jsonify(error="Something went wrong on our side. Please try again."), 500

    # ------------------------------------------------------------------ static single-page app
    @app.get("/")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/static/<path:filename>")
    def static_files(filename):
        return send_from_directory(STATIC_DIR, filename, max_age=0 if app.debug else 3600)

    if not testing:
        logging.basicConfig(level=logging.INFO)
    return app
