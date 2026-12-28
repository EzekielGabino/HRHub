# HR/routes.py - one function per screen.
# @hr_bp.route("...") is the web address. render_template shows the HTML file.
import re
from datetime import datetime

from bson import ObjectId
from flask import Blueprint, abort, redirect, render_template, request, url_for

from werkzeug.security import generate_password_hash

from backend import MANILA, attendance_page, punch
from db import mongo
from services import send_email

# A Blueprint is a group of pages. All addresses here start with /hr
hr_bp = Blueprint("hr", __name__, url_prefix="/hr",
                  template_folder="templates", static_folder="static")

# SAMPLE DATA still used by the Admin screens
ANA = {
    "short": "Ana Reyes", "name": "Ana Marie Reyes",
    "email": "ana.reyes@ilocandiapamilya.ph", "phone": "+63 917 555 0124",
    "emergency": "Maria Reyes · +63 918 555 0194",
    "dept": "Production / Packing staff", "job": "Regular / Jan 15, 2024",
    "pay": "Daily / ₱650.00", "allowance": "₱500.00",
}
NINA = {
    "short": "Nina Garcia", "name": "Nina Garcia",
    "email": "nina.garcia@ilocandiapamilya.ph", "phone": "+63 917 555 0188",
    "emergency": "Eva Garcia · +63 918 555 0177",
    "dept": "Production / Packing staff", "job": "Probationary / Nov 23, 2026",
    "pay": "Daily / ₱650.00", "allowance": "₱500.00",
}

def from_form(sample):
    """Copy the sample, then replace it with what was typed in the form."""
    person = {**sample, **request.form}
    if person["name"] != sample["name"]:
        person["short"] = person["name"]
    return person

# ========== DATABASE HELPERS ==========
EMPLOYEE_KEYS = ["name", "email", "phone", "emergency", "department", "position",
                 "status", "hire_date", "pay_type", "daily_rate", "allowance", "shift_start"]
DEPT_FIELDS = [("name", "Department name"), ("head", "Department head"),
               ("status", "Status"), ("description", "Description")]
POS_FIELDS = [("title", "Position title"), ("department", "Department"),
              ("pay_type", "Pay type"), ("base", "Base pay reference")]
ACTIVE = {"archived": {"$ne": True}}      # also matches records without this field


def find(collection, id):
    """One record by its id, or a 404 page."""
    if not ObjectId.is_valid(id):
        abort(404)
    return mongo.db[collection].find_one({"_id": ObjectId(id)}) or abort(404)


def clean(keys):
    """Keep only the expected boxes. Passwords are never copied to the record."""
    return {key: request.form.get(key, "").strip() for key in keys}


def employee_data():
    data = clean(EMPLOYEE_KEYS)
    try:
        for key in ("daily_rate", "allowance"):
            data[key] = float(data[key] or 0)
    except ValueError:
        abort(400)
    if not data["name"]:
        abort(400)
    return data


def next_number():
    numbers = [int(m.group(1)) for e in mongo.db.employees.find()
               if (m := re.fullmatch(r"EMP-(\d+)", e.get("employee_no", "")))]
    return f"EMP-{max(numbers, default=0) + 1:03d}"


def choices(kind, key, current):
    names = set(mongo.db[kind].distinct(key, {"status": {"$ne": "Inactive"}}))
    return sorted(names | ({current} if current else set()))


def employee_form(person, adding):
    return render_template("hr/form.html", p=person, adding=adding, page="07" if adding else "05",
        departments=choices("departments", "name", person.get("department")),
        positions=choices("positions", "title", person.get("position")))


@hr_bp.before_request
def add_starting_data():       # fills empty lists so the dropdowns have choices
    if request.endpoint == "hr.static":
        return
    if not mongo.db.departments.find_one():
        mongo.db.departments.insert_many([dict(PRODUCTION), dict(QUALITY)])
    if not mongo.db.positions.find_one():
        mongo.db.positions.insert_many([dict(PACKING), dict(ASSISTANT)])


# ========== EMPLOYEES ==========
@hr_bp.route("/")
def overview():
    return render_template("hr/overview.html", page="02",
                           total=mongo.db.employees.count_documents(ACTIVE))


@hr_bp.route("/employees")
def directory():
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    query = {"archived": True} if status == "Archived" else dict(ACTIVE)
    if status in ("Regular", "Probationary"):
        query["status"] = status
    if search:
        like = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"name": like}, {"department": like}, {"employee_no": like}]
    everyone = list(mongo.db.employees.find())
    active = [e for e in everyone if not e.get("archived")]
    counts = {"Active": len(active), "Regular": sum(e.get("status") == "Regular" for e in active),
              "Probationary": sum(e.get("status") == "Probationary" for e in active),
              "Archived": len(everyone) - len(active)}
    logins = set(mongo.db.users.distinct("employee_no", {"active": True}))
    return render_template("hr/directory.html", page="03", search=search, status=status, counts=counts,
                           logins=logins, employees=list(mongo.db.employees.find(query).sort("name")))


@hr_bp.route("/employees/ana")                 # old sample address
@hr_bp.route("/employees/<id>")
def record(id=None):
    if id is None:
        return redirect(url_for("hr.directory"))
    return render_template("hr/record.html", p=find("employees", id), page="04")


@hr_bp.route("/employees/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        person = {**employee_data(), "employee_no": next_number(), "archived": False}
        mongo.db.employees.insert_one(person)
        gmail = ""
        if request.form.get("send_login"):
            address = request.form.get("personal_email", "").strip().lower()
            password = request.form.get("temp_password", "")
            if "@" in address and len(password) >= 8 and not mongo.db.users.find_one({"email": address}):
                mongo.db.users.insert_one({"email": address, "name": person["name"], "role": "Employee",
                    "employee_no": person["employee_no"], "active": True, "must_change": True,
                    "password_hash": generate_password_hash(password)})
                gmail = address
                send_email(address, "Your HRHub account", f"Email: {address}\nTemporary password: {password}\n"
                           f"Sign in: {url_for('users.login', role='employee', _external=True)}")
        return render_template("hr/result.html", p=person, gmail=gmail, archived=False, page="08")
    return employee_form({}, True)


@hr_bp.route("/employees/<id>/edit", methods=["GET", "POST"])
def edit(id):
    person = find("employees", id)
    if request.method == "POST":
        mongo.db.employees.update_one({"_id": person["_id"]}, {"$set": employee_data()})
        return redirect(url_for("hr.record", id=id))
    return employee_form(person, False)


@hr_bp.route("/employees/<id>/archive", methods=["GET", "POST"])
def archive(id):
    person = find("employees", id)
    if request.method == "POST":               # archived, not deleted
        mongo.db.employees.update_one({"_id": person["_id"]}, {"$set": {"archived": True}})
        mongo.db.users.update_many({"employee_no": person["employee_no"]}, {"$set": {"active": False}})
        return render_template("hr/result.html", p=person, archived=True, page="12")
    return render_template("hr/archive.html", p=person, page="11")


# Documents are still sample screens (no file upload yet)
@hr_bp.route("/employees/ana/documents", methods=["GET", "POST"])
def documents():
    return render_template("hr/documents.html", attached=request.method == "POST", page="09")


@hr_bp.route("/employees/ana/documents/preview")
def preview():
    return render_template("hr/preview.html", page="10")


@hr_bp.route("/soon/<title>")
def soon(title):
    return render_template("hr/soon.html", title=title, page="--")


# ========== DEPARTMENTS AND POSITIONS ==========
PRODUCTION = {"name": "Production", "head": "Luis Dela Cruz", "status": "Active",
              "description": "Food production and packing operations"}
QUALITY = {"name": "Quality Assurance", "head": "Carla Ramos", "status": "Active",
           "description": "Product quality and food safety"}
PACKING = {"title": "Packing staff", "department": "Production", "pay_type": "Daily",
           "base": "₱650.00 / day"}
ASSISTANT = {"title": "Quality assistant", "department": "Production", "pay_type": "Daily",
             "base": "₱650.00 / day"}


def org_page(collection, fields, id, noun, back):
    """Add (no id) or edit (with id) a department or position."""
    old = find(collection, id) if id else {}
    if request.method == "POST":
        data = clean([key for key, label in fields])
        if not all(data.values()):
            abort(400)
        if id:
            mongo.db[collection].update_one({"_id": old["_id"]}, {"$set": data})
            key = fields[0][0]              # keep employee records matching a rename
            field = "department" if collection == "departments" else "position"
            if old.get(key) != data[key]:
                mongo.db.employees.update_many({field: old.get(key)}, {"$set": {field: data[key]}})
                if field == "department":
                    mongo.db.positions.update_many({field: old.get(key)}, {"$set": {field: data[key]}})
        else:
            mongo.db[collection].insert_one(dict(data))
        return render_template("hr/org_result.html", page="15" if collection == "departments" else "22", heading=noun + " saved",
            sub="The record has been saved to the database.", message=data[fields[0][0]] + " saved.",
            lines=[(label, data[key]) for key, label in fields],
            buttons=[("Back to " + collection, back)])
    return render_template("hr/org_form.html", page="14" if collection == "departments" else "21", data={key: old.get(key, "") for key, label in fields},
        fields=fields, heading=("Edit " if id else "Create ") + noun.lower(),
        sub="Fill in every box, then save.", hint="", button="Save " + noun.lower(), cancel=back)


def save_org(kind, fields, f):
    """Create, edit, activate/deactivate, or assign an employee. Returns a message."""
    box, key = mongo.db[kind], fields[0][0]
    field = "department" if kind == "departments" else "position"
    action = f.get("action")
    old = find(kind, f.get("id", "")) if action != "create" else {}
    if action == "toggle":
        status = "Inactive" if old.get("status", "Active") == "Active" else "Active"
        box.update_one({"_id": old["_id"]}, {"$set": {"status": status}})
        return f"{old[key]} is now {status.lower()}."
    if action == "assign":
        person = find("employees", f.get("employee", ""))
        change = {field: old[key]}
        if kind == "positions":
            change["department"] = old["department"]
        mongo.db.employees.update_one({"_id": person["_id"]}, {"$set": change})
        return f"{person['name']} assigned to {old[key]}."
    data = {k: f.get(k, "").strip() for k, label in fields if k != "status"}
    if not data[key]:
        return "Enter a name."
    same = box.find_one({key: {"$regex": "^" + re.escape(data[key]) + "$", "$options": "i"}})
    if same and same["_id"] != old.get("_id"):
        return data[key] + " already exists."
    if action == "create":
        box.insert_one({**data, "status": "Active"})
        return data[key] + " created."
    box.update_one({"_id": old["_id"]}, {"$set": data})
    if old.get(key) != data[key]:        # keep linked records matching a rename
        mongo.db.employees.update_many({field: old.get(key)}, {"$set": {field: data[key]}})
        if kind == "departments":
            mongo.db.positions.update_many({field: old.get(key)}, {"$set": {field: data[key]}})
    return data[key] + " saved."


def org_list(kind, noun, fields):
    message = save_org(kind, fields, request.form) if request.method == "POST" else ""
    key = fields[0][0]
    field = "department" if kind == "departments" else "position"
    people = list(mongo.db.employees.find(ACTIVE).sort("name"))
    rows = list(mongo.db[kind].find().sort(key))
    for r in rows:
        r["people"] = [p for p in people if p.get(field) == r[key]]
        r["active"] = r.get("status", "Active") == "Active"
    return render_template("hr/org.html", rows=rows, people=people, noun=noun, key=key, message=message,
                           fields=[x for x in fields if x[0] != "status"],
                           departments=mongo.db.departments.distinct("name"), page="13")


@hr_bp.route("/departments", methods=["GET", "POST"])
def departments():
    return org_list("departments", "Department", DEPT_FIELDS)


@hr_bp.route("/departments/add")
@hr_bp.route("/departments/<id>")
def department_edit(id=None):
    return redirect(url_for("hr.departments"))


@hr_bp.route("/positions", methods=["GET", "POST"])
def positions():
    return org_list("positions", "Position", POS_FIELDS)


@hr_bp.route("/positions/add")
@hr_bp.route("/positions/<id>")
def position_edit(id=None):
    return redirect(url_for("hr.positions"))


# ========== ATTENDANCE AND PAYROLL (screens 23 to 29) ==========
@hr_bp.route("/attendance")                                   # screen 23
def attendance():
    day = request.args.get("date") or datetime.now(MANILA).strftime("%Y-%m-%d")
    return render_template("hr/attendance.html", page="23", day=day,
                           records=list(mongo.db.attendance.find({"date": day}).sort("time_in")))

@hr_bp.route("/attendance/ana")                               # screen 24
def attendance_detail():
    return render_template("hr/attendance_detail.html", page="24")

@hr_bp.route("/payroll")                                      # screen 25
def payroll():
    return render_template("hr/payroll.html", page="25")

@hr_bp.route("/payroll/review", methods=["GET", "POST"])      # screen 26
def payroll_review():
    return render_template("hr/payroll_review.html", page="26")

@hr_bp.route("/payroll/released", methods=["GET", "POST"])    # screen 27
def payroll_released():
    return render_template("hr/payroll_released.html", page="27")


# ========== PAYSLIPS (one template for screens 28, 29, 35, 36) ==========
ANA_SLIP = "Ana Reyes  ·  EMP-024  ·  Production / Packing staff"
LUCIA_SLIP = "Lucia Santos  ·  EMP-003  ·  Human Resources / HR Officer"

def payslip(page, who, printing, button, target):
    return render_template("hr/payslip.html", page=page, who=who, crumb="PAYSLIPS",
                           printing=printing, button=button, target=target)

@hr_bp.route("/payroll/payslip")                              # 28
def payroll_payslip():
    return payslip("28", ANA_SLIP, False, "Back to payroll release", "hr.payroll_released")

@hr_bp.route("/payroll/payslip/print")                        # 29
def payroll_print():
    return payslip("29", ANA_SLIP, True, "Back to generated payslip", "hr.payroll_payslip")


# ========== MY PAGES (screens 30 to 36) ==========
@hr_bp.route("/my-profile")                                   # 30
def profile():
    return render_template("hr/profile.html", page="30", crumb="PROFILE")

@hr_bp.route("/my-attendance", methods=["GET", "POST"])       # 31, 32, 33
def my_attendance():
    if request.method == "POST":
        punch(request.form.get("action"))
    return attendance_page("hr/layout.html", "31")

@hr_bp.route("/my-payslips")                                  # 34
def my_payslips():
    return render_template("hr/my_payslips.html", page="34", crumb="PAYSLIPS")

@hr_bp.route("/my-payslips/november")                         # 35
def my_payslip():
    return payslip("35", LUCIA_SLIP, False, "Back to payslips", "hr.my_payslips")

@hr_bp.route("/my-payslips/november/print")                   # 36
def my_print():
    return payslip("36", LUCIA_SLIP, True, "Back to payslip", "hr.my_payslip")
