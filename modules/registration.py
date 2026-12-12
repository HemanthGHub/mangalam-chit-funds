"""Module 2 - Registration and validation: 7-section form and server-side validation rules."""
import re
from datetime import date, datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .database import DB_INTEGRITY_ERRORS, audit, get_db

bp = Blueprint("registration", __name__)

STATES = ["Andhra Pradesh", "Karnataka", "Kerala", "Tamil Nadu", "Telangana",
          "Maharashtra", "Gujarat", "Delhi", "Uttar Pradesh", "West Bengal", "Other"]
OCCUPATIONS = ["Salaried", "Self-employed", "Business owner",
               "Farmer", "Professional", "Retired", "Other"]
RELATIONS = ["Spouse", "Father", "Mother", "Son",
             "Daughter", "Brother", "Sister", "Other"]
PURPOSES = ["Business expansion", "Education", "Marriage", "Home construction / repair",
            "Medical expenses", "Savings", "Other"]


# ---------------------------------------------------------------- validation
RE_PHONE = re.compile(r"^[6-9]\d{9}$")
RE_EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
RE_PAN = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
RE_PIN = re.compile(r"^[1-9]\d{5}$")
RE_IFSC = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
RE_ACCT = re.compile(r"^\d{9,18}$")
RE_NAME = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,79}$")
RE_A4 = re.compile(r"^\d{4}$")


def validate(form, db):
    f = {k: (form.get(k) or "").strip() for k in [
        "full_name", "father_name", "dob", "gender", "marital_status", "phone", "email",
        "address", "city", "state", "pincode", "pan", "aadhaar_last4", "occupation", "employer",
        "monthly_income", "purpose", "nominee_name", "nominee_relation", "nominee_phone",
        "guarantor_name", "guarantor_phone", "guarantor_address", "bank_name", "account_number",
        "ifsc", "group_id"]}
    f["pan"] = f["pan"].upper()
    f["ifsc"] = f["ifsc"].upper()
    e = {}

    for k, label in [("full_name", "Full name"), ("father_name", "Father/Spouse name"),
                     ("nominee_name", "Nominee name"), ("guarantor_name", "Guarantor name")]:
        if not RE_NAME.match(f[k]):
            e[k] = f"{label}: letters, spaces, . ' - only (2-80 chars)."

    try:
        dob = datetime.strptime(f["dob"], "%Y-%m-%d").date()
        age = (date.today() - dob).days // 365.25
        if age < 18:
            e["dob"] = "You must be at least 18 years old."
        elif age > 70:
            e["dob"] = "Maximum age for enrolment is 70."
    except ValueError:
        e["dob"] = "Enter a valid date of birth."

    if f["gender"] not in ("Male", "Female", "Other"):
        e["gender"] = "Select a gender."
    if f["marital_status"] not in ("Single", "Married", "Widowed", "Divorced"):
        e["marital_status"] = "Select marital status."
    for k in ("phone", "nominee_phone", "guarantor_phone"):
        if not RE_PHONE.match(f[k]):
            e[k] = "Enter a valid 10-digit Indian mobile number."
    if f["nominee_phone"] and f["nominee_phone"] == f["phone"]:
        e["nominee_phone"] = "Nominee phone must differ from your own."
    if f["guarantor_phone"] and f["guarantor_phone"] == f["phone"]:
        e["guarantor_phone"] = "Guarantor cannot be you."
    if f["guarantor_name"] and f["guarantor_name"].lower() == f["full_name"].lower():
        e["guarantor_name"] = "Guarantor cannot be the applicant."
    if not RE_EMAIL.match(f["email"]) or len(f["email"]) > 120:
        e["email"] = "Enter a valid email address."
    for k, label in [("address", "Address"), ("guarantor_address", "Guarantor address")]:
        if not (10 <= len(f[k]) <= 250):
            e[k] = f"{label} must be 10-250 characters."
    if not (2 <= len(f["city"]) <= 60) or not re.match(r"^[A-Za-z .'-]+$", f["city"]):
        e["city"] = "Enter a valid city."
    if f["state"] not in STATES:
        e["state"] = "Select a state."
    if not RE_PIN.match(f["pincode"]):
        e["pincode"] = "Enter a valid 6-digit PIN code."
    if not RE_PAN.match(f["pan"]):
        e["pan"] = "PAN format: ABCDE1234F."
    if not RE_A4.match(f["aadhaar_last4"]):
        e["aadhaar_last4"] = "Enter the last 4 digits of Aadhaar."
    if f["occupation"] not in OCCUPATIONS:
        e["occupation"] = "Select occupation."
    if len(f["employer"]) > 100:
        e["employer"] = "Employer name too long."
    try:
        inc = int(f["monthly_income"])
        if not (5000 <= inc <= 10_000_000):
            raise ValueError
    except ValueError:
        inc = 0
        e["monthly_income"] = "Monthly income must be between 5,000 and 1,00,00,000."
    if f["purpose"] not in PURPOSES:
        e["purpose"] = "Select a purpose."
    if f["nominee_relation"] not in RELATIONS:
        e["nominee_relation"] = "Select relation."
    if not (2 <= len(f["bank_name"]) <= 80):
        e["bank_name"] = "Enter bank name."
    if not RE_ACCT.match(f["account_number"]):
        e["account_number"] = "Account number must be 9-18 digits."
    if not RE_IFSC.match(f["ifsc"]):
        e["ifsc"] = "IFSC format: ABCD0123456."

    group = None
    if f["group_id"].isdigit():
        group = db.execute(
            "SELECT * FROM chit_groups WHERE id=? AND status='OPEN'", (int(f["group_id"]),)).fetchone()
    if not group:
        e["group_id"] = "Select an open chit group."
    elif "monthly_income" not in e and group["monthly_contribution"] > inc * 0.5:
        e["group_id"] = "Monthly contribution exceeds 50% of declared income. Choose a smaller chit."

    if not form.get("consent"):
        e["consent"] = "You must accept the declaration."

    if "phone" not in e and db.execute("SELECT 1 FROM members WHERE phone=?", (f["phone"],)).fetchone():
        e["phone"] = "This mobile number is already registered."
    if "email" not in e and db.execute("SELECT 1 FROM members WHERE email=?", (f["email"].lower(),)).fetchone():
        e["email"] = "This email is already registered."
    if "pan" not in e and db.execute("SELECT 1 FROM members WHERE pan=?", (f["pan"],)).fetchone():
        e["pan"] = "This PAN is already registered."
    return f, e, group


@bp.route("/register", methods=["GET", "POST"])
def register():
    db = get_db()
    groups = db.execute(
        "SELECT * FROM chit_groups WHERE status='OPEN' ORDER BY total_value").fetchall()
    errors, values = {}, {}
    if request.method == "POST":
        values, errors, group = validate(request.form, db)
        if not errors:
            filled = db.execute(
                "SELECT COUNT(*) FROM enrollments WHERE group_id=?", (group["id"],)).fetchone()[0]
            if filled >= group["member_limit"]:
                errors["group_id"] = "This chit group is full."
        if not errors:
            try:
                member_id = db.insert_returning_id("""INSERT INTO members
                    (full_name,father_name,dob,gender,marital_status,phone,email,address,city,state,pincode,
                     pan,aadhaar_last4,occupation,employer,monthly_income,purpose,nominee_name,nominee_relation,
                     nominee_phone,guarantor_name,guarantor_phone,guarantor_address,bank_name,account_number,ifsc)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                                                   (values["full_name"], values["father_name"], values["dob"], values["gender"],
                                                    values["marital_status"], values["phone"], values["email"].lower(
                                                   ), values["address"],
                                                       values["city"], values["state"], values["pincode"], values["pan"], values["aadhaar_last4"],
                                                       values["occupation"], values["employer"], int(
                                                       values["monthly_income"]), values["purpose"],
                                                       values["nominee_name"], values["nominee_relation"], values["nominee_phone"],
                                                       values["guarantor_name"], values["guarantor_phone"], values["guarantor_address"],
                                                       values["bank_name"], values["account_number"], values["ifsc"]))
                db.execute(
                    "INSERT INTO enrollments (member_id, group_id) VALUES (?,?)", (member_id, group["id"]))
                db.commit()
                audit("public", "REGISTER", f"member_id={member_id}")
                session["last_ref"] = f"SC{member_id:06d}"
                return redirect(url_for("registration.success"))
            except DB_INTEGRITY_ERRORS:
                db.rollback()
                errors["phone"] = "A record with these details already exists."
        flash("Please correct the highlighted fields.", "error")
    return render_template("register.html", groups=groups, errors=errors, v=values,
                           states=STATES, occupations=OCCUPATIONS, relations=RELATIONS, purposes=PURPOSES)


@bp.route("/success")
def success():
    ref = session.pop("last_ref", None)
    if not ref:
        return redirect(url_for("public.index"))
    return render_template("success.html", ref=ref)
