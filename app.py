"""Chit Fund Management web application (training / security-testing project).

Entry point. The application is split into five modules (see modules/):
  1. public        - home page and chit plans
  2. registration  - registration form and validation rules
  3. auth          - admin login, lockout, CSRF, security headers
  4. admin         - dashboard, member details, KYC, audit view
  5. database      - database layer, schema setup, demo data
"""
import os
import secrets
from datetime import timedelta

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from modules import admin, auth, database, public, registration


def create_app():
    app = Flask(__name__)
    # Behind Render's proxy: trust one hop for client IP and https scheme
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "change-me-in-production-" + secrets.token_hex(8)),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    app.jinja_env.globals["csrf_token"] = auth.csrf_token
    # Brand name shown everywhere; change here or set the BRAND_NAME environment variable.
    app.jinja_env.globals["BRAND"] = os.environ.get("BRAND_NAME", "Sri Mangalam Chit Funds")
    app.teardown_appcontext(database.close_db)
    for module in (public, registration, auth, admin):
        app.register_blueprint(module.bp)
    app.register_error_handler(400, auth.error_page)
    app.register_error_handler(404, auth.error_page)
    app.register_error_handler(413, auth.error_page)
    return app


app = create_app()
database.init_db()
if os.environ.get("SEED_DEMO", "0") == "1":
    database.seed_demo()

if __name__ == "__main__":
    app.run(debug=False, port=5000)
