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


@screens_bp.route("/profile")
def profile():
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


def save_account(f):
    action, email = f.get("action"), f.get("email", "").strip().lower()
    old = mongo.db.users.find_one({"email": email})
    if action == "create" and old:
        return "That email already has an account."
    if action != "create" and not old:
        return "Account not found."
    if action == "toggle":
        if email == session["email"]:
            return "You cannot deactivate your own account."
        mongo.db.users.update_one({"email": email}, {"$set": {"active": not old.get("active")}})
        return ("Deactivated " if old.get("active") else "Activated ") + email
    role, password = f.get("role"), f.get("password", "")
    name = f.get("name", "").strip()
    if role not in AREA or not name or not email:
        return "Enter a name, email and role."
    if (password or action == "create") and len(password) < 8:
        return "The password needs at least 8 characters."
    if email == session["email"] and role != "Admin":
        return "You cannot remove your own Admin access."
    data = {"name": name, "role": role, "employee_no": f.get("employee_no", "").strip()}
    if action == "create":
        data["active"] = True
    if password:
        data.update(password_hash=generate_password_hash(password), must_change=True)
    mongo.db.users.update_one({"email": email}, {"$set": data}, upsert=True)
    if password:
        send_email(email, "Your HRHub account", f"Email: {email}\nTemporary password: {password}")
    return ("Created " if action == "create" else "Saved ") + email


@screens_bp.route("/accounts", methods=["GET", "POST"])
def accounts():
    only("Admin")
    message = ""
    if request.method == "POST":
        message = save_account(request.form)
    return render_template("accounts.html", users=list(mongo.db.users.find().sort("name")),
                           roles=list(AREA), message=message, page="05")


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
