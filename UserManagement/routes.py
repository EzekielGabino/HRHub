# UserManagement/routes.py - the login page
from flask import Blueprint, render_template, request, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash

users_bp = Blueprint("users", __name__, url_prefix="/login",
                     template_folder="templates", static_folder="static")

# SAMPLE ACCOUNTS (no database yet). Never use this password in a real system.
SAMPLE_PASSWORD = "Sample@12345"

# role in the address : (email, role name, text at the bottom left, page after login)
ROLES = {
    "admin":    ("miguel.ramos@ilocandiapamilya.ph", "Admin",
                 "Full control. Clear roles. One system.", "admin.overview"),
    "hr":       ("lucia.santos@ilocandiapamilya.ph", "HR Officer",
                 "Company-wide HR records.", "hr.overview"),
    "manager":  ("luis.delacruz@ilocandiapamilya.ph", "Manager",
                 "Your team, at a glance.", "manager.overview"),
    "employee": ("ana.reyes@ilocandiapamilya.ph", "Employee",
                 "Your workday and payslips in one place.", "employee.overview"),
}

# Passwords are stored "hashed" (scrambled), never as plain text
PASSWORD_HASHES = {role: generate_password_hash(SAMPLE_PASSWORD) for role in ROLES}


@users_bp.route("/<role>", methods=["GET", "POST"])   # /login/admin, /login/hr, ...
def login(role):
    if role not in ROLES:
        return redirect(url_for("index"))
    email, name, slogan, next_page = ROLES[role]
    message = ""
    typed_email = email                       # prefilled, like the design

    if request.method == "POST":              # the Sign in button was clicked
        typed_email = request.form["email"].strip().lower()
        password_ok = check_password_hash(PASSWORD_HASHES[role], request.form["password"])
        if typed_email == email and password_ok:
            if next_page:
                return redirect(url_for(next_page))
            message = "Signed in. The Admin screens are not built yet."
        else:
            message = "Wrong email or password. Please try again."

    return render_template("usermanagement/login.html", role=role, name=name, slogan=slogan,
                           email=typed_email, password=SAMPLE_PASSWORD, message=message)


@users_bp.route("/<role>/forgot", methods=["GET", "POST"])   # reset password, check inbox
def forgot(role):
    if role not in ROLES:
        return redirect(url_for("index"))
    email, name, slogan, _ = ROLES[role]
    if role == "admin":                        # text used in the Admin reset design
        slogan = "Your profile. Your time. Your payslips."
    sent = request.method == "POST"            # "Send reset link" was clicked
    if sent:
        email = request.form["email"].strip().lower()
    return render_template("usermanagement/forgot.html", role=role, name=name,
                           slogan=slogan, email=email, sent=sent)


@users_bp.route("/<role>/new-password", methods=["GET", "POST"])   # first sign-in
def new_password(role):
    if role not in ROLES:
        return redirect(url_for("index"))
    name, slogan = ROLES[role][1], ROLES[role][2]
    done, message = False, ""
    if request.method == "POST":
        done = request.form["new"] == request.form["confirm"]
        if not done:
            message = "The passwords do not match. Type them again."
    return render_template("usermanagement/new_password.html", role=role, name=name,
                           slogan=slogan, done=done, message=message)


@users_bp.route("/")                  # plain /login
def choose_role():
    return redirect(url_for("index"))
