# UserManagement/routes.py - login, password reset, account requests
import re
import secrets
import string
from datetime import datetime, timezone

from itsdangerous import BadData, URLSafeTimedSerializer
from flask import Blueprint, abort, current_app, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash

from db import mongo
from services import send_email

users_bp = Blueprint("users", __name__, url_prefix="/login",
                     template_folder="templates", static_folder="static")

ROLES = {"admin": ("Admin", "Full control. Clear roles. One system.", "admin.overview"),
         "hr": ("HR Officer", "Company-wide HR records.", "hr.overview"),
         "manager": ("Manager", "Your team, at a glance.", "manager.overview"),
         "employee": ("Employee", "Your workday and payslips in one place.", "employee.overview")}

EMAIL_RE = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")
REQUEST_ROLES = ("Employee", "Manager", "HR Officer")


def signer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="reset")


def valid_email(address):
    return bool(address and EMAIL_RE.match(address) and ".." not in address)


def temp_password(length=12):
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


@users_bp.route("/<role>", methods=["GET", "POST"])
def login(role):
    if role not in ROLES:
        return redirect(url_for("index"))
    name, slogan, next_page = ROLES[role]
    message, typed_email = "", ""
    if request.method == "POST":
        typed_email = request.form["email"].strip().lower()
        user = mongo.db.users.find_one({"email": typed_email, "role": name, "active": True})
        if user and check_password_hash(user["password_hash"], request.form["password"]):
            session.clear()
            session.update(email=user["email"], role=name, name=user["name"],
                           employee_no=user.get("employee_no"),
                           must_change=user.get("must_change", False))
            if session["must_change"]:
                return redirect(url_for("users.new_password", role=role))
            if next_page:
                return redirect(url_for(next_page))
            message = "Signed in."
        else:
            message = "Wrong email or password. Please try again."

    return render_template("usermanagement/login.html", role=role, name=name, slogan=slogan,
                           email=typed_email, password="", message=message)


@users_bp.route("/<role>/forgot", methods=["GET", "POST"])
def forgot(role):
    if role not in ROLES:
        return redirect(url_for("index"))
    name, slogan, _ = ROLES[role]
    email, sent = "", request.method == "POST"
    if sent:
        email = request.form["email"].strip().lower()
        user = mongo.db.users.find_one({"email": email, "role": name, "active": True})
        if user:
            token = signer().dumps([email, user["password_hash"][-12:]])
            link = url_for("users.reset", token=token, _external=True)
            send_email(email, "Reset your HRHub password", f"Open within 30 minutes:\n{link}")
    return render_template("usermanagement/forgot.html", role=role, name=name,
                           slogan=slogan, email=email, sent=sent)


@users_bp.route("/reset/<token>")
def reset(token):
    try:
        email, stamp = signer().loads(token, max_age=1800)
    except BadData:
        abort(400)
    user = mongo.db.users.find_one({"email": email, "active": True})
    if not user or user["password_hash"][-12:] != stamp:
        abort(400)
    role = next(k for k, v in ROLES.items() if v[0] == user["role"])
    session.clear()
    session.update(email=email, role=user["role"], name=user["name"], must_change=True)
    return redirect(url_for("users.new_password", role=role))


@users_bp.route("/<role>/new-password", methods=["GET", "POST"])
def new_password(role):
    if role not in ROLES:
        return redirect(url_for("index"))
    name, slogan = ROLES[role][0], ROLES[role][1]
    done, message = False, ""
    if session.get("role") != name:
        return redirect(url_for("users.login", role=role))
    if request.method == "POST":
        password = request.form["new"]
        done = password == request.form["confirm"] and len(password) >= 8
        if done:
            mongo.db.users.update_one({"email": session["email"]}, {"$set": {
                "password_hash": generate_password_hash(password), "must_change": False}})
            session.clear()
        else:
            message = "Passwords must match and have at least 8 characters."
    return render_template("usermanagement/new_password.html", role=role, name=name,
                           slogan=slogan, done=done, message=message)


@users_bp.route("/request", methods=["GET", "POST"])
def request_account():
    """Public form: anyone can ask HR or Admin to create a login."""
    message, sent = "", False
    form = {"name": "", "email": "", "role": "Employee", "department": "", "note": ""}
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in form}
        form["email"] = form["email"].lower()
        form["role"] = form["role"] if form["role"] in REQUEST_ROLES else "Employee"
        if not form["name"] or len(form["name"]) < 2:
            message = "Enter your full name."
        elif not valid_email(form["email"]):
            message = "Enter a valid working email address."
        elif mongo.db.users.find_one({"email": form["email"]}):
            message = "An account already uses this email. Sign in or use Forgot password."
        elif mongo.db.account_requests.find_one({"email": form["email"], "status": "pending"}):
            message = "A request for this email is already pending. HR or Admin will reply by email."
        else:
            mongo.db.account_requests.insert_one({
                "name": form["name"], "email": form["email"], "role": form["role"],
                "department": form["department"], "note": form["note"],
                "status": "pending",
                "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            })
            sent = True
            message = ""
    return render_template("usermanagement/request.html", form=form, message=message,
                           sent=sent, roles=REQUEST_ROLES)


@users_bp.route("/")
def choose_role():
    return redirect(url_for("index"))
