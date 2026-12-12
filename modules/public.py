"""Module 1 - Public site: home page with chit plans and seat availability."""
from flask import Blueprint, render_template

from .database import get_db

bp = Blueprint("public", __name__)


@bp.route("/")
def index():
    db = get_db()
    groups = db.execute("""SELECT g.*, (SELECT COUNT(*) FROM enrollments e WHERE e.group_id=g.id) AS filled
                           FROM chit_groups g ORDER BY g.total_value""").fetchall()
    return render_template("index.html", groups=groups)
