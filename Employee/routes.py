# Employee/routes.py - one function per page of the Employee side
from flask import Blueprint, render_template, request, redirect, url_for

from backend import attendance_page, has_position, punch, state

# All addresses here start with /employee
employee_bp = Blueprint("employee", __name__, url_prefix="/employee",
                        template_folder="templates", static_folder="static")

@employee_bp.route("/")                        # screens 02, 06, 08
def overview():
    today = {"clock": state()}
    page = {"none": "02", "in": "06", "done": "08"}[today["clock"]]
    return render_template("employee/overview.html", page=page, clock=today["clock"],
                           can_clock=has_position())


@employee_bp.route("/profile")                 # screen 03
def profile():
    return render_template("employee/profile.html", page="03", crumb="PROFILE")


@employee_bp.route("/attendance")              # screens 04, 05, 07
def attendance():
    return attendance_page("employee/layout.html", "04")


@employee_bp.route("/clock", methods=["POST"])
def clock():
    punch(request.form["action"])
    return redirect(url_for("employee.attendance"))


@employee_bp.route("/payslips")                # screen 09
def payslips():
    return render_template("employee/payslips.html", page="09", crumb="PAYSLIPS")


@employee_bp.route("/payslips/november")       # screen 10
def payslip():
    return render_template("employee/payslip.html", page="10", crumb="PAYSLIPS", printing=False)


@employee_bp.route("/payslips/november/print") # screen 11
def payslip_print():
    return render_template("employee/payslip.html", page="11", crumb="PAYSLIPS", printing=True)


@employee_bp.route("/sign-out")
def sign_out():
    return redirect(url_for("index"))
