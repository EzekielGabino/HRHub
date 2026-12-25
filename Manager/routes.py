# Manager/routes.py - one function per page of the Manager side
from flask import Blueprint, render_template, request, redirect, url_for

# All addresses here start with /manager
manager_bp = Blueprint("manager", __name__, url_prefix="/manager",
                        template_folder="templates", static_folder="static")

# Temporary memory instead of a database. It resets when you restart the app.
# "none" = not clocked in, "in" = clocked in, "done" = clocked out
today = {"clock": "none"}


@manager_bp.route("/")                        # screens 02, 09, 11
def overview():
    page = {"none": "02", "in": "09", "done": "11"}[today["clock"]]
    return render_template("manager/overview.html", page=page, clock=today["clock"])


@manager_bp.route("/profile")                 # screen 06
def profile():
    return render_template("manager/profile.html", page="06", crumb="PROFILE")


@manager_bp.route("/attendance")              # screens 07, 08, 10
def attendance():
    page = {"none": "07", "in": "08", "done": "10"}[today["clock"]]
    return render_template("manager/attendance.html", page=page,
                           clock=today["clock"], crumb="ATTENDANCE")


@manager_bp.route("/clock", methods=["POST"])  # the Clock in / Clock out buttons
def clock():
    today["clock"] = "in" if request.form["action"] == "in" else "done"
    return redirect(url_for("manager.attendance"))   # then show the result


@manager_bp.route("/payslips")                # screen 12
def payslips():
    return render_template("manager/payslips.html", page="12", crumb="PAYSLIPS")


@manager_bp.route("/payslips/november")       # screen 13
def payslip():
    return render_template("manager/payslip.html", page="13", crumb="PAYSLIPS", printing=False)


@manager_bp.route("/payslips/november/print") # screen 14
def payslip_print():
    return render_template("manager/payslip.html", page="14", crumb="PAYSLIPS", printing=True)


@manager_bp.route("/sign-out")
def sign_out():
    today["clock"] = "none"                    # start the demo again
    return redirect(url_for("index"))


# ----- Team pages (only the manager has these) -----
@manager_bp.route("/team")                      # screen 03
def directory():
    return render_template("manager/directory.html", page="03", crumb="PRODUCTION TEAM")


@manager_bp.route("/team/ana")                  # screen 04
def member():
    return render_template("manager/member.html", page="04", crumb="PRODUCTION TEAM")


@manager_bp.route("/team-attendance")           # screen 05
def team_attendance():
    return render_template("manager/team_attendance.html", page="05", crumb="PRODUCTION TEAM")
