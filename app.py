# app.py - the file you RUN
import os

from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, session, url_for

from backend import guard
from db import mongo
from Payroll.routes import pay_bp
from Screens.routes import screens_bp
from HR.routes import hr_bp          # NEW: all the HR pages
from Employee.routes import employee_bp   # all the Employee pages
from Manager.routes import manager_bp     # all the Manager pages
from UserManagement.routes import users_bp  # the login page
from Admin.routes import admin_bp         # all the Admin pages

load_dotenv()

app = Flask(__name__)
app.config["MONGO_URI"] = os.getenv("MONGO_URI")
mongo.init_app(app)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY") or os.urandom(24)
app.before_request(guard)

# old sample pages now open the real ones
REAL = {}


def real(target, area, names):
    REAL.update({f"{area}.{n}": target for n in names.split()})


for area in ("admin", "hr", "manager", "employee"):
    real("screens.home", area, "overview")
    real("screens.profile", area, "profile")
    real("pay.payslips", area, "payslips payslip payslip_print "
         "payroll payroll_review payroll_released payroll_payslip payroll_print")
real("pay.team", "manager", "directory member")
real("pay.team_attendance", "manager", "team_attendance")
for area in ("hr", "admin", "manager"):
    real("pay.mine", area, "my_payslips my_payslip my_print")
real("screens.accounts", "admin", "accounts create_account edit_account deactivate")
real("screens.settings", "admin", "settings")
real("hr.directory", "admin", "directory add record edit archive documents preview")
real("hr.directory", "hr", "documents preview soon")
real("hr.departments", "admin", "departments create_department edit_department")
real("hr.positions", "admin", "positions create_position edit_position")
real("hr.attendance", "admin", "attendance attendance_detail")
real("hr.attendance", "hr", "attendance_detail")
real("screens.home", "admin", "soon")


@app.before_request
def use_real_pages():
    if request.endpoint in REAL:
        return redirect(url_for(REAL[request.endpoint]))


app.register_blueprint(pay_bp)
app.register_blueprint(screens_bp)

app.register_blueprint(hr_bp)        # NEW: plug in the HR pages
app.register_blueprint(employee_bp)
app.register_blueprint(manager_bp)
app.register_blueprint(users_bp)
app.register_blueprint(admin_bp)


@app.route("/")                      # start page
def index():
    session.clear()                  # "Sign out" comes here
    return render_template("index.html")


if __name__ == "__main__":
    app.run(debug=True)
