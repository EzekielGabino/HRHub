# backend.py - sign-in protection and attendance
from datetime import datetime, timedelta, timezone

from flask import redirect, render_template, request, session, url_for

from db import mongo

ALLOWED = {"hr": ("HR Officer", "Admin"), "admin": ("Admin",),
           "manager": ("Manager",), "employee": ("Employee",)}
MANILA = timezone(timedelta(hours=8))


def guard():
    """Runs before every page: only the right role may open it."""
    if session.get("email"):
        user = mongo.db.users.find_one({"email": session["email"]})
        if not user or not user.get("active") or user["role"] != session.get("role"):
            session.clear()
    area = request.blueprint
    if area not in ALLOWED or request.endpoint.endswith(".static"):
        return
    if session.get("role") not in ALLOWED[area]:
        return redirect(url_for("users.login", role=area))
    if session.get("must_change"):
        return redirect(url_for("users.new_password", role=area))


def today_record():
    now = datetime.now(MANILA)
    open_shift = mongo.db.attendance.find_one({"email": session["email"], "time_out": "",
        "date": {"$gte": (now - timedelta(hours=20)).strftime("%Y-%m-%d")}}, sort=[("date", -1)])
    if open_shift and (now - began(open_shift)) < timedelta(hours=20):
        return open_shift
    return mongo.db.attendance.find_one({"email": session["email"], "date": now.strftime("%Y-%m-%d")})


def began(r):
    return datetime.strptime(r["date"] + r["time_in"], "%Y-%m-%d%H:%M").replace(tzinfo=MANILA)


def state():
    r = today_record()
    return "none" if not r else "done" if r.get("time_out") else "in"


def employee_record():
    """Active employee row for the signed-in user (by employee_no, then email)."""
    no = (session.get("employee_no") or "").strip()
    if no:
        emp = mongo.db.employees.find_one({"employee_no": no, "archived": {"$ne": True}})
        if emp:
            return emp
    email = (session.get("email") or "").strip().lower()
    if email:
        return mongo.db.employees.find_one({"email": email, "archived": {"$ne": True}}) or {}
    return {}


def has_position():
    """Clock in/out requires an assigned position on the employee record."""
    pos = (employee_record().get("position") or "").strip()
    return bool(pos)


def shift():
    """(start, length) in minutes. An employee's own shift start overrides the company's."""
    s = mongo.db.settings.find_one({"_id": "work"}) or {"start": "08:00", "end": "17:00"}
    start, end = (int(t[:2]) * 60 + int(t[3:]) for t in (s["start"], s["end"]))
    emp = employee_record()
    own = emp.get("shift_start")
    return (int(own[:2]) * 60 + int(own[3:]) if own else start), end - start


def punch(action):
    if not has_position():
        return
    now, r = datetime.now(MANILA).replace(second=0, microsecond=0), today_record()
    start, length = shift()
    offset = lambda t: (t.hour * 60 + t.minute - start + 720) % 1440 - 720
    if action == "in" and not r:
        mongo.db.attendance.insert_one({"email": session["email"], "name": session["name"],
            "date": now.strftime("%Y-%m-%d"), "time_in": now.strftime("%H:%M"), "time_out": "",
            "late": max(0, offset(now)), "overtime": 0, "undertime": 0})
    elif action == "out" and r and not r["time_out"]:
        left = offset(began(r)) + int((now - began(r)).total_seconds() // 60)
        mongo.db.attendance.update_one({"_id": r["_id"]}, {"$set": {"time_out": now.strftime("%H:%M"),
            "overtime": max(0, left - length), "undertime": max(0, min(480, length - left))}})


def attendance_page(layout, page):
    history = mongo.db.attendance.find({"email": session["email"]}).sort("date", -1)
    return render_template("attendance.html", layout=layout, page=page, crumb="ATTENDANCE",
                           record=today_record(), clock=state(), history=list(history),
                           can_clock=has_position())
