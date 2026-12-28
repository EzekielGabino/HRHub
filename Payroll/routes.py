# Payroll/routes.py - real payroll, payslips and the manager's team
import calendar
import io
from datetime import datetime
from bson import ObjectId
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, session, url_for
from backend import MANILA
from db import mongo
from services import compute, send_email

pay_bp = Blueprint("pay", __name__, url_prefix="/pay", template_folder="templates")
STAFF = ("Admin", "HR Officer")


@pay_bp.before_request
def signed_in():
    if not session.get("email") or session.get("must_change"):
        return redirect(url_for("index"))


@pay_bp.route("/mine", endpoint="mine")
@pay_bp.route("/", methods=["GET", "POST"])
def payslips():
    staff = session["role"] in STAFF and request.path != url_for("pay.mine")
    if request.method == "POST":
        if not staff:
            abort(403)
        try:
            year, month = map(int, request.form["month"].split("-"))
            half = int(request.form["half"])
            datetime(year, month, 1)
        except ValueError:
            abort(400)
        period = f"{year}-{month:02d} " + ("1-15" if half == 1 else "16-end")
        last = 15 if half == 1 else calendar.monthrange(year, month)[1]
        if f"{year}-{month:02d}-{last}" > datetime.now(MANILA).strftime("%Y-%m-%d"):
            flash("That cutoff has not ended yet.")
            return redirect(url_for("pay.payslips"))
        for user in mongo.db.users.find({"active": True, "employee_no": {"$exists": True}}):
            emp = mongo.db.employees.find_one({"employee_no": user["employee_no"], "archived": {"$ne": True}})
            key = {"employee_no": user["employee_no"], "period": period}
            if not emp:
                continue
            mongo.db.payslips.replace_one(key, {**key, "name": emp["name"], **compute(emp, user["email"], year, month, half)}, upsert=True)
            send_email(user["email"], "Your HRHub payslip is ready", f"Your payslip for {period} is now in HRHub.")
        return redirect(url_for("pay.payslips"))
    own = {"employee_no": session.get("employee_no")}
    rows = mongo.db.payslips.find({} if staff else own).sort("period", -1)
    return render_template("pay.html", rows=list(rows), staff=staff, today=datetime.now(MANILA))


@pay_bp.route("/<id>/pdf")
def pdf(id):
    r = (ObjectId.is_valid(id) and mongo.db.payslips.find_one({"_id": ObjectId(id)})) or abort(404)
    if session["role"] not in STAFF and r["employee_no"] != session.get("employee_no"):
        abort(403)
    out = io.BytesIO()
    page = canvas.Canvas(out, pagesize=A4)
    page.setFont("Helvetica-Bold", 14)
    page.drawString(60, 780, "Ilocandia Pamilya Foods, Inc. - Payslip")
    page.setFont("Helvetica", 11)
    page.drawString(60, 755, f"{r['name']} ({r['employee_no']})   Period: {r['period']}   Days: {r['days']}")
    y = 720
    for label, key in [("Basic pay", "basic"), ("Overtime", "overtime"), ("Night differential", "night"),
                       ("Allowance", "allowance"), ("Less: late/undertime", "late_undertime"), ("Less: SSS", "sss"),
                       ("Less: PhilHealth", "philhealth"), ("Less: Pag-IBIG", "pagibig"),
                       ("Less: withholding tax", "tax"), ("NET PAY", "net")]:
        page.drawString(60, y, label)
        page.drawRightString(420, y, f"PHP {r.get(key, 0):,.2f}")
        y -= 22
    page.save()
    out.seek(0)
    return send_file(out, mimetype="application/pdf", as_attachment=True,
                     download_name=f"payslip_{r['employee_no']}_{r['period'].replace(' ', '_')}.pdf")


@pay_bp.route("/team")
@pay_bp.route("/team-attendance", endpoint="team_attendance")
def team():
    if session["role"] != "Manager":
        abort(403)
    me = mongo.db.employees.find_one({"employee_no": session.get("employee_no")}) or abort(404)
    people = list(mongo.db.employees.find({"department": me["department"], "archived": {"$ne": True}}))
    numbers = [p["employee_no"] for p in people]
    emails = [u["email"] for u in mongo.db.users.find({"employee_no": {"$in": numbers}})]
    logs = mongo.db.attendance.find({"email": {"$in": emails}}).sort("date", -1).limit(100)
    return render_template("team.html", people=people, logs=list(logs), show_logs=request.path.endswith("attendance"), dept=me["department"])
