"""Module 4 - Admin dashboard: member list, search and filters, KYC decisions, audit view."""
from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)

from .auth import login_required
from .database import audit, get_db

bp = Blueprint("admin", __name__)


@bp.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    q = (request.args.get("q") or "").strip()[:60]
    group = request.args.get("group", "")
    status = request.args.get("status", "")
    sql = """SELECT m.id, m.full_name, m.phone, m.city, m.pan, m.kyc_status, m.created_at,
                    g.name AS group_name, e.status AS enr_status
             FROM members m JOIN enrollments e ON e.member_id=m.id JOIN chit_groups g ON g.id=e.group_id
             WHERE 1=1"""
    args = []
    if q:
        sql += " AND (LOWER(m.full_name) LIKE LOWER(?) OR m.phone LIKE ? OR LOWER(m.city) LIKE LOWER(?))"
        args += [f"%{q}%"] * 3
    if group.isdigit():
        sql += " AND g.id=?"
        args.append(int(group))
    if status in ("PENDING", "VERIFIED", "REJECTED"):
        sql += " AND m.kyc_status=?"
        args.append(status)
    sql += " ORDER BY m.id DESC"
    members = db.execute(sql, args).fetchall()
    stats = {
        "members": db.execute("SELECT COUNT(*) FROM members").fetchone()[0],
        "pending": db.execute("SELECT COUNT(*) FROM members WHERE kyc_status='PENDING'").fetchone()[0],
        "verified": db.execute("SELECT COUNT(*) FROM members WHERE kyc_status='VERIFIED'").fetchone()[0],
        "monthly": db.execute("""SELECT COALESCE(SUM(g.monthly_contribution),0) FROM enrollments e
                                 JOIN chit_groups g ON g.id=e.group_id WHERE e.status!='REJECTED'""").fetchone()[0],
    }
    groups = db.execute("""SELECT g.*, (SELECT COUNT(*) FROM enrollments e WHERE e.group_id=g.id) AS filled
                           FROM chit_groups g ORDER BY g.total_value""").fetchall()
    return render_template("dashboard.html", members=members, stats=stats, groups=groups,
                           q=q, sel_group=group, sel_status=status)


@bp.route("/member/<int:mid>")
@login_required
def member(mid):
    db = get_db()
    m = db.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
    if not m:
        abort(404)
    enr = db.execute("""SELECT e.*, g.name, g.total_value, g.monthly_contribution FROM enrollments e
                        JOIN chit_groups g ON g.id=e.group_id WHERE e.member_id=?""", (mid,)).fetchall()
    masked = "X" * (len(m["account_number"]) - 4) + m["account_number"][-4:]
    return render_template("member.html", m=m, enr=enr, masked=masked)


@bp.route("/member/<int:mid>/kyc", methods=["POST"])
@login_required
def set_kyc(mid):
    status = request.form.get("status")
    if status not in ("VERIFIED", "REJECTED", "PENDING"):
        abort(400)
    db = get_db()
    db.execute("UPDATE members SET kyc_status=? WHERE id=?", (status, mid))
    enr_status = {"VERIFIED": "APPROVED", "REJECTED": "REJECTED", "PENDING": "APPLIED"}[status]
    db.execute("UPDATE enrollments SET status=? WHERE member_id=?", (enr_status, mid))
    db.commit()
    audit(session["admin"], "KYC_" + status, f"member_id={mid}")
    flash(f"KYC marked as {status.title()}.", "ok")
    return redirect(url_for("admin.member", mid=mid))


@bp.route("/audit")
@login_required
def audit_view():
    rows = get_db().execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 200").fetchall()
    return render_template("audit.html", rows=rows)
