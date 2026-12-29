# Screens/routes.py - dashboard, profile, accounts, settings, documents
import io
from datetime import datetime
from bson import Binary, ObjectId
from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename
from backend import MANILA, today_record
from db import mongo
from services import send_email
from UserManagement.routes import temp_password, valid_email
from HR.routes import next_number

screens_bp = Blueprint("screens", __name__, url_prefix="/app", template_folder="templates")
AREA = {"Admin": "admin", "HR Officer": "hr", "Manager": "manager", "Employee": "employee"}


@screens_bp.app_context_processor
def shared():                    # every template can use {{ layout }}
    area = AREA.get(session.get("role"))
    return {"layout": f"{area}/layout.html" if area else "base.html", "area": area}


@screens_bp.before_request
def signed_in():
    if session.get("role") not in AREA or session.get("must_change"):
        return redirect(url_for("index"))


def only(*roles):
    if session["role"] not in roles:
        abort(403)


def me():
    return mongo.db.employees.find_one({"employee_no": session.get("employee_no") or "-"}) or {}


@screens_bp.route("/")
def home():
    cards = {"Clocked in today": "Yes" if today_record() else "No",
             "My payslips": mongo.db.payslips.count_documents({"employee_no": session.get("employee_no") or "-"})}
    if session["role"] in ("Admin", "HR Officer"):
        cards["Active employees"] = mongo.db.employees.count_documents({"archived": {"$ne": True}})
        cards["Departments"] = mongo.db.departments.count_documents({})
    return render_template("home.html", cards=cards, page="02")


@screens_bp.route("/profile", methods=["GET", "POST"])
def profile():
    if request.method == "POST":
        # only contact details: job and pay information stays with HR
        data = {k: request.form.get(k, "").strip()[:200] for k in ("phone", "emergency", "address")}
        if data["phone"] and not set(data["phone"]) <= set("0123456789+-() "):
            flash("Phone number can only have digits, spaces, + - ( ).")
        elif me():
            mongo.db.employees.update_one({"_id": me()["_id"]}, {"$set": data})
            flash("Profile updated.")
        return redirect(url_for("screens.profile"))
    return render_template("profile.html", p=me(), page="39", crumb="PROFILE")


def can_see(no):
    if session["role"] in ("Admin", "HR Officer") or no == session.get("employee_no"):
        return True
    other = mongo.db.employees.find_one({"employee_no": no}) or {}
    return session["role"] == "Manager" and other.get("department") == me().get("department")


@screens_bp.route("/photo/<no>", methods=["GET", "POST"])
def photo(no):
    if request.method == "POST":
        if no != session.get("employee_no"):
            only("Admin", "HR Officer")
        f = request.files.get("photo")
        data = f.read(2_000_001) if f else b""
        kind = "image/png" if data.startswith(b"\x89PNG") else "image/jpeg" if data.startswith(b"\xff\xd8") else ""
        if kind and len(data) <= 2_000_000:
            mongo.db.photos.update_one({"employee_no": no}, {"$set": {"data": Binary(data), "type": kind}}, upsert=True)
        else:
            flash("Use a JPG or PNG up to 2 MB.")
        return redirect(request.referrer or url_for("screens.profile"))
    if not can_see(no):
        abort(403)
    p = mongo.db.photos.find_one({"employee_no": no}) or abort(404)
    return send_file(io.BytesIO(p["data"]), mimetype=p["type"])


@screens_bp.route("/monthly")
def monthly():
    month = request.args.get("month") or datetime.now(MANILA).strftime("%Y-%m")
    query = {}
    if session["role"] == "Manager":
        dept = me().get("department")
        nos = [e["employee_no"] for e in mongo.db.employees.find({"department": dept})] if dept else []
        query = {"employee_no": {"$in": nos}}
    elif session["role"] == "Employee":
        query = {"email": session["email"]}
    rows = []
    for u in mongo.db.users.find(query).sort("name"):
        logs = list(mongo.db.attendance.find({"email": u["email"], "date": {"$gte": month + "-01", "$lte": month + "-31"}}))
        rows.append([u["name"], len(logs)] + [sum(r.get(k, 0) for r in logs) for k in ("late", "undertime", "overtime")])
    return render_template("monthly.html", rows=rows, month=month, page="--")


@screens_bp.route("/accounts", methods=["GET", "POST"])
def accounts():
    only("Admin")
    message = ""
    if request.method == "POST":
        f = request.form
        action = f.get("action", "save")
        email = f.get("email", "").strip().lower()
        password = f.get("password", "")
        role = f.get("role", "")
        old = mongo.db.users.find_one({"email": email}) if email else None
        employee_no = f.get("employee_no", "").strip()
        name = f.get("name", "").strip()
        if not email:
            message = "Email is required."
        elif action == "deactivate":
            if not old:
                message = "Account not found."
            elif email == session["email"]:
                message = "You cannot deactivate your own account."
            else:
                mongo.db.users.update_one({"email": email}, {"$set": {"active": False}})
                message = "Deactivated " + email
        elif action == "activate":
            if not old:
                message = "Account not found."
            else:
                mongo.db.users.update_one({"email": email}, {"$set": {"active": True}})
                message = "Activated " + email
        elif action == "delete":
            if not old:
                message = "Account not found."
            elif email == session["email"]:
                message = "You cannot delete your own account."
            elif old.get("active") != False:
                message = "Deactivate the account before deleting it."
            else:
                mongo.db.users.delete_one({"email": email})
                message = "Deleted " + email
        elif role not in AREA:
            message = "Choose a valid role."
        else:
            if password and len(password) < 8:
                message = "Password must be at least 8 characters."
            elif not old and not password:
                message = "A new account needs a password of 8+ characters."
            elif email == session["email"] and role != "Admin":
                message = "You cannot remove your own Admin role."
            else:
                data = {"role": role, "name": name, "employee_no": employee_no or None}
                if not old:
                    data["active"] = True
                if password:
                    data.update(password_hash=generate_password_hash(password), must_change=True)
                mongo.db.users.update_one({"email": email}, {"$set": data}, upsert=True)
                if employee_no:
                    mongo.db.employees.update_one(
                        {"employee_no": employee_no},
                        {"$set": {"name": name, "email": email}})
                if password:
                    mailed = send_email(
                        email, "Your HRHub account",
                        f"Email: {email}\nTemporary password: {password}\n"
                        "Sign in and set a new password when prompted.")
                    message = ("Saved and emailed " if mailed else
                               "Saved " + email + " but email failed (check SMTP). Temp password: " +
                               password + " · ") + email
                else:
                    message = ("Created " if action == "create" else "Saved ") + email
    return render_template("accounts.html", users=list(mongo.db.users.find().sort("name")),
                           roles=list(AREA), message=message, page="05")


@screens_bp.route("/account-requests", methods=["GET", "POST"])
def account_requests():
    """HR or Admin reviews public account requests and emails logins."""
    only("Admin", "HR Officer")
    message = ""
    if request.method == "POST":
        rid = request.form.get("id", "")
        action = request.form.get("action", "")
        row = ObjectId.is_valid(rid) and mongo.db.account_requests.find_one({"_id": ObjectId(rid)})
        if not row:
            message = "Request not found."
        elif action == "delete":
            mongo.db.account_requests.delete_one({"_id": row["_id"]})
            message = "Deleted request for " + row.get("email", "")
        elif row.get("status") != "pending":
            message = "That request is no longer pending."
        elif action == "reject":
            mongo.db.account_requests.update_one({"_id": row["_id"]}, {"$set": {
                "status": "rejected", "handled_by": session["email"],
                "handled_at": datetime.now(MANILA).strftime("%Y-%m-%d %H:%M")}})
            message = "Rejected " + row["email"]
        elif action == "approve":
            email = row["email"].strip().lower()
            if not valid_email(email):
                message = "Request email is not valid."
            elif mongo.db.users.find_one({"email": email}):
                message = "An account already exists for " + email
                mongo.db.account_requests.update_one({"_id": row["_id"]}, {"$set": {
                    "status": "rejected", "handled_by": session["email"],
                    "handled_at": datetime.now(MANILA).strftime("%Y-%m-%d %H:%M")}})
            else:
                role = row.get("role") if row.get("role") in AREA else "Employee"
                password = temp_password()
                employee_no = request.form.get("employee_no", "").strip()
                if not employee_no:
                    employee_no = next_number()
                while mongo.db.employees.find_one({"employee_no": employee_no}):
                    employee_no = next_number()
                if not mongo.db.employees.find_one({"email": email}):
                    mongo.db.employees.insert_one({
                        "name": row["name"], "email": email, "employee_no": employee_no,
                        "department": (row.get("department") or "").strip(),
                        "position": "", "status": "Probationary",
                        "phone": "", "emergency": "", "hire_date": "",
                        "pay_type": "Monthly", "daily_rate": 0, "allowance": 0,
                        "shift_start": "", "archived": False,
                    })
                else:
                    existing = mongo.db.employees.find_one({"email": email})
                    employee_no = existing.get("employee_no") or employee_no
                    mongo.db.employees.update_one({"_id": existing["_id"]}, {"$set": {
                        "name": row["name"], "archived": False,
                        "employee_no": employee_no}})
                mongo.db.users.insert_one({
                    "email": email, "name": row["name"], "role": role,
                    "employee_no": employee_no, "active": True, "must_change": True,
                    "password_hash": generate_password_hash(password)})
                login_role = AREA[role]
                link = url_for("users.login", role=login_role, _external=True)
                mailed = send_email(
                    email, "Your HRHub account",
                    f"Hello {row['name']},\n\nYour HRHub account is ready.\n"
                    f"Email: {email}\nTemporary password: {password}\n"
                    f"Sign in: {link}\n\nYou will be asked to set a new password.")
                mongo.db.account_requests.update_one({"_id": row["_id"]}, {"$set": {
                    "status": "approved", "handled_by": session["email"],
                    "handled_at": datetime.now(MANILA).strftime("%Y-%m-%d %H:%M"),
                    "employee_no": employee_no, "emailed": mailed}})
                if mailed:
                    message = ("Created account and employee " + employee_no +
                               " (no position yet). Emailed login to " + email)
                else:
                    message = ("Account and employee " + employee_no + " created for " + email +
                               ", but email was not sent. Temporary password: " + password)
    pending = list(mongo.db.account_requests.find({"status": "pending"}).sort("created_at", -1))
    recent = list(mongo.db.account_requests.find({"status": {"$ne": "pending"}}).sort("handled_at", -1).limit(20))
    return render_template("account_requests.html", pending=pending, recent=recent,
                           message=message, page="05b", crumb="ACCOUNT REQUESTS")


@screens_bp.route("/settings", methods=["GET", "POST"])
def settings():
    only("Admin")
    if request.method == "POST":
        start, end = request.form["start"], request.form["end"]
        if not start < end:
            abort(400)
        mongo.db.settings.update_one({"_id": "work"}, {"$set": {"start": start, "end": end}}, upsert=True)
    s = mongo.db.settings.find_one({"_id": "work"}) or {"start": "08:00", "end": "17:00"}
    return render_template("settings.html", s=s, page="03")


@screens_bp.route("/documents/<no>", methods=["GET", "POST"])
def documents(no):
    only("Admin", "HR Officer")
    file = request.files.get("file")
    if file and file.filename:
        name, content = secure_filename(file.filename), file.read(2_000_001)
        if len(content) > 2_000_000 or not name.lower().endswith((".pdf", ".jpg", ".jpeg", ".png")):
            flash("Use a PDF, JPG or PNG up to 2 MB.")
            return redirect(request.path)
        mongo.db.documents.insert_one({"employee_no": no, "name": name, "data": Binary(content)})
    return render_template("documents.html", no=no, page="09",
                           docs=list(mongo.db.documents.find({"employee_no": no}, {"data": 0})))


@screens_bp.route("/file/<id>")
def file(id):
    only("Admin", "HR Officer")
    d = (ObjectId.is_valid(id) and mongo.db.documents.find_one({"_id": ObjectId(id)})) or abort(404)
    return send_file(io.BytesIO(d["data"]), download_name=d["name"], as_attachment=True)
