"""Module 3 - Admin authentication and security: login, lockout, CSRF, security headers."""
import secrets
from datetime import datetime, timedelta
from functools import wraps

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash

from .database import audit, get_db

bp = Blueprint("auth", __name__)


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]



@bp.before_app_request
def csrf_protect():
    if request.method == "POST":
        sent = request.form.get("_csrf", "")
        if not sent or not secrets.compare_digest(sent, session.get("_csrf", "")):
            abort(400, "Invalid or missing CSRF token")


@bp.after_app_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'")
    resp.headers["Cache-Control"] = "no-store" if request.path.startswith(("/dashboard", "/admin", "/member")) else "no-cache"
    return resp


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("auth.login", next=request.path))
        return view(*a, **kw)
    return wrapped


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        db = get_db()
        u = (request.form.get("username") or "").strip()
        p = request.form.get("password") or ""
        row = db.execute("SELECT * FROM admins WHERE username=?", (u,)).fetchone()
        now = datetime.utcnow()
        if row and row["locked_until"] and datetime.fromisoformat(row["locked_until"]) > now:
            flash("Account temporarily locked. Try again later.", "error")
        elif row and check_password_hash(row["password_hash"], p):
            db.execute("UPDATE admins SET failed_logins=0, locked_until=NULL WHERE id=?", (row["id"],))
            db.commit()
            session.clear()
            session.permanent = True
            session["admin"] = row["username"]
            audit(u, "LOGIN_OK")
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("admin.dashboard"))
        else:
            if row:
                fails = row["failed_logins"] + 1
                lock = (now + timedelta(minutes=5)).isoformat() if fails >= 5 else None
                db.execute("UPDATE admins SET failed_logins=?, locked_until=? WHERE id=?",
                           (0 if lock else fails, lock, row["id"]))
                db.commit()
            audit(u[:50] or "?", "LOGIN_FAIL")
            flash("Invalid username or password.", "error")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("public.index"))


def error_page(e):
    return render_template("error.html", e=e), e.code
