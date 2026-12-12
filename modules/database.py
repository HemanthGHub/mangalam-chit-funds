"""Module 5 - Database layer: SQLite/Postgres wrapper, schema setup, audit log, demo data."""
import os
import sqlite3

from flask import g, request
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATABASE = os.path.join(BASE_DIR, "chitfund.db")
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
USE_PG = DATABASE_URL.startswith(("postgres://", "postgresql://"))

if USE_PG:
    import psycopg2
    import psycopg2.extras
    DB_INTEGRITY_ERRORS = (sqlite3.IntegrityError, psycopg2.IntegrityError)
else:
    DB_INTEGRITY_ERRORS = (sqlite3.IntegrityError,)


class DB:
    """Thin wrapper so the same code runs on SQLite (local) and Postgres (Render).
    Queries are written with '?' placeholders; they are translated for Postgres."""

    def __init__(self):
        if USE_PG:
            self.conn = psycopg2.connect(DATABASE_URL)
        else:
            self.conn = sqlite3.connect(DATABASE)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")

    def _cursor(self):
        if USE_PG:
            # DictCursor rows support both row["col"] and row[0], like sqlite3.Row
            return self.conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        return self.conn.cursor()

    def execute(self, sql, params=()):
        cur = self._cursor()
        cur.execute(sql.replace("?", "%s") if USE_PG else sql, params)
        return cur

    def insert_returning_id(self, sql, params=()):
        """Run an INSERT and return the new row id on either database."""
        if USE_PG:
            cur = self.execute(sql + " RETURNING id", params)
            return cur.fetchone()["id"]
        return self.execute(sql, params).lastrowid

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def close(self):
        self.conn.close()


def get_db():
    if "db" not in g:
        g.db = DB()
    return g.db



def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = DB()
    if USE_PG:
        cur = db._cursor()
        cur.execute("SELECT pg_advisory_lock(7421)")  # avoid races between workers
        with open(os.path.join(BASE_DIR, "schema_pg.sql")) as f:
            cur.execute(f.read())
    else:
        with open(os.path.join(BASE_DIR, "schema.sql")) as f:
            db.conn.executescript(f.read())
    admin_user = os.environ.get("ADMIN_USER", "admin")
    admin_pass = os.environ.get("ADMIN_PASSWORD", "Admin@12345")
    if not db.execute("SELECT 1 FROM admins WHERE username=?", (admin_user,)).fetchone():
        db.execute("INSERT INTO admins (username, password_hash) VALUES (?, ?)",
                   (admin_user, generate_password_hash(admin_pass)))
    db.commit()  # also releases the advisory lock's transaction
    if USE_PG:
        db.execute("SELECT pg_advisory_unlock(7421)")
        db.commit()
    db.close()


def audit(actor, action, detail=""):
    get_db().execute("INSERT INTO audit_log (actor, action, detail, ip) VALUES (?,?,?,?)",
                     (actor, action, detail, request.remote_addr))
    get_db().commit()


# ---------------------------------------------------------------- demo data
DEMO_MEMBERS = [
    # name, father, dob, gender, marital, city, state, pin, occupation, income, purpose, group, kyc
    ("Arjun Reddy", "Venkat Reddy", "1988-03-14", "Male", "Married", "Hyderabad", "Telangana", "500081", "Salaried", 85000, "Home construction / repair", 2, "VERIFIED"),
    ("Priya Nair", "Gopalan Nair", "1992-07-21", "Female", "Single", "Kochi", "Kerala", "682016", "Professional", 70000, "Education", 1, "VERIFIED"),
    ("Karthik Subramanian", "Subramanian Iyer", "1985-11-02", "Male", "Married", "Chennai", "Tamil Nadu", "600042", "Business owner", 150000, "Business expansion", 3, "PENDING"),
    ("Lakshmi Devi", "Ramaiah Naidu", "1979-01-30", "Female", "Widowed", "Vijayawada", "Andhra Pradesh", "520010", "Self-employed", 40000, "Marriage", 1, "VERIFIED"),
    ("Mohammed Irfan", "Abdul Rahim", "1990-09-09", "Male", "Married", "Bengaluru", "Karnataka", "560034", "Salaried", 62000, "Savings", 1, "PENDING"),
    ("Divya Shetty", "Ramesh Shetty", "1995-05-18", "Female", "Single", "Mangaluru", "Karnataka", "575001", "Professional", 55000, "Education", 2, "PENDING"),
    ("Suresh Babu", "Narayana Babu", "1974-12-25", "Male", "Married", "Coimbatore", "Tamil Nadu", "641012", "Farmer", 30000, "Medical expenses", 1, "REJECTED"),
    ("Anitha Rao", "Krishna Rao", "1983-04-04", "Female", "Married", "Warangal", "Telangana", "506002", "Business owner", 120000, "Business expansion", 3, "VERIFIED"),
    ("Rahul Menon", "Balan Menon", "1998-08-12", "Male", "Single", "Thiruvananthapuram", "Kerala", "695004", "Salaried", 52000, "Savings", 2, "PENDING"),
    ("Sangeetha Raman", "Raman Pillai", "1969-06-27", "Female", "Married", "Madurai", "Tamil Nadu", "625001", "Retired", 45000, "Marriage", 1, "VERIFIED"),
]


def seed_demo(force=False):
    """Insert 10 fictional sample members. Without force: only if the members table is empty
    (used by SEED_DEMO=1). With force: also adds them next to real members, unless already added.
    All data is made up; emails use example.com."""
    db = DB()
    if db.execute("SELECT 1 FROM members WHERE email=?", ("demo.member1@example.com",)).fetchone() or \
       (not force and db.execute("SELECT COUNT(*) FROM members").fetchone()[0] > 0):
        db.close()
        return False
    letters = "ABCDEFGHIJ"
    for i, (name, father, dob, gen, mar, city, state, pin, occ, inc, purpose, grp, kyc) in enumerate(DEMO_MEMBERS):
        n = i + 1
        mid = db.insert_returning_id(
            """INSERT INTO members (full_name,father_name,dob,gender,marital_status,phone,email,address,city,state,
               pincode,pan,aadhaar_last4,occupation,employer,monthly_income,purpose,nominee_name,nominee_relation,
               nominee_phone,guarantor_name,guarantor_phone,guarantor_address,bank_name,account_number,ifsc,kyc_status)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (name, father, dob, gen, mar, f"98450{n:05d}", f"demo.member{n}@example.com",
             f"{10 + n}, Gandhi Road, Main Area", city, state, pin, f"DEMOP{1000 + n}{letters[i]}",
             f"{2000 + n * 111}", occ, "Demo Employer" if occ == "Salaried" else None, inc, purpose,
             "Demo Nominee", "Spouse", f"97450{n:05d}", "Demo Guarantor", f"96450{n:05d}",
             f"{20 + n}, Temple Street, Main Area", "State Bank of India", f"3000000000{n:04d}",
             "SBIN0001234", kyc))
        enr = {"VERIFIED": "APPROVED", "REJECTED": "REJECTED", "PENDING": "APPLIED"}[kyc]
        db.execute("INSERT INTO enrollments (member_id, group_id, status) VALUES (?,?,?)", (mid, grp, enr))
    db.commit()
    db.close()
    return True

