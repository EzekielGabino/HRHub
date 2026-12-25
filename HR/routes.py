# HR/routes.py - one function per screen.
# @hr_bp.route("...") is the web address. render_template shows the HTML file.
from flask import Blueprint, render_template, request

# A Blueprint is a group of pages. All addresses here start with /hr
hr_bp = Blueprint("hr", __name__, url_prefix="/hr",
                  template_folder="templates", static_folder="static")

# SAMPLE DATA (no database yet). These are just Python dictionaries.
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

@hr_bp.route("/")                                    # screen 02
def overview():
    return render_template("hr/overview.html", page="02")

@hr_bp.route("/employees")                           # screen 03
def directory():
    return render_template("hr/directory.html", page="03")

@hr_bp.route("/employees/ana")                       # screen 04
def record():
    return render_template("hr/record.html", p=ANA, saved=False, page="04")

# GET = open the page.  POST = a form button was pressed.
@hr_bp.route("/employees/ana/edit", methods=["GET", "POST"])   # 05 and 06
def edit():
    if request.method == "POST":
        return render_template("hr/record.html", p=from_form(ANA), saved=True, page="06")
    return render_template("hr/form.html", p=ANA, adding=False, page="05")

@hr_bp.route("/employees/add", methods=["GET", "POST"])        # 07 and 08
def add():
    if request.method == "POST":
        return render_template("hr/result.html", p=from_form(NINA), archived=False, page="08")
    return render_template("hr/form.html", p=NINA, adding=True, page="07")

@hr_bp.route("/employees/ana/documents", methods=["GET", "POST"])  # 09
def documents():
    attached = request.method == "POST"   # True after "Use sample document"
    return render_template("hr/documents.html", attached=attached, page="09")

@hr_bp.route("/employees/ana/documents/preview")     # screen 10
def preview():
    return render_template("hr/preview.html", page="10")

@hr_bp.route("/employees/ana/archive", methods=["GET", "POST"])  # 11 and 12
def archive():
    if request.method == "POST":
        return render_template("hr/result.html", p=ANA, archived=True, page="12")
    return render_template("hr/archive.html", page="11")

# Menu items that have no design yet share this one page
@hr_bp.route("/soon/<title>")
def soon(title):
    return render_template("hr/soon.html", title=title, page="--")


# ========== DEPARTMENTS AND POSITIONS (screens 13 to 22) ==========
# Sample data only. The "key" is also the name="..." of each input box.
PRODUCTION = {"name": "Production", "head": "Luis Dela Cruz", "status": "Active",
              "description": "Food production and packing operations"}
QUALITY = {"name": "Quality Assurance", "head": "Carla Ramos", "status": "Active",
           "description": "Product quality and food safety"}
PACKING = {"title": "Packing staff", "department": "Production", "pay_type": "Daily",
           "base": "₱650.00 / day"}
ASSISTANT = {"title": "Quality assistant", "department": "Production", "pay_type": "Daily",
             "base": "₱650.00 / day"}

# (key, label) pairs: they build the input boxes and the success page
DEPT_FIELDS = [("name", "Department name"), ("head", "Department head"),
               ("status", "Status"), ("description", "Description")]
POS_FIELDS = [("title", "Position title"), ("department", "Department"),
              ("pay_type", "Pay type"), ("base", "Base pay reference")]


@hr_bp.route("/departments")                                   # screen 13
def departments():
    return render_template("hr/departments.html", page="13")


@hr_bp.route("/departments/production", methods=["GET", "POST"])   # 14 and 15
def department_edit():
    if request.method == "POST":                # "Save department" was clicked
        d = {**PRODUCTION, **request.form}      # sample + what you typed
        return render_template("hr/org_result.html", page="15",
            heading="Department saved", sub="The department record has been saved successfully.",
            message=d["name"] + " department saved.",
            lines=[("Department", d["name"]), ("Head", d["head"]),
                   ("Status", d["status"]), ("Description", d["description"])],
            buttons=[("Back to departments", "hr.departments")])
    return render_template("hr/org_form.html", page="14", data=PRODUCTION, fields=DEPT_FIELDS,
        heading="Department details",
        sub="Sample department information is prefilled for this walkthrough.",
        hint="The sample department is prefilled. Save to confirm the record.",
        button="Save department", cancel="hr.departments")


@hr_bp.route("/departments/add", methods=["GET", "POST"])      # 16 and 17
def department_add():
    if request.method == "POST":
        d = {**QUALITY, **request.form}
        return render_template("hr/org_result.html", page="17", crumb="ORGANIZATION",
            heading="Department created", sub=d["name"] + " is ready for position assignments.",
            message=d["name"] + " department created.",
            lines=[("Department", d["name"]), ("Head", d["head"]),
                   ("Status", d["status"]), ("Purpose", d["description"])],
            buttons=[("Create a position", "hr.position_add"), ("Back to departments", "hr.departments")])
    return render_template("hr/org_form.html", page="16", crumb="ORGANIZATION",
        data=QUALITY, fields=DEPT_FIELDS, heading="Create department",
        sub="Define a new department for the company.",
        hint="Sample fields are prefilled for this walkthrough.",
        button="Create department", cancel="hr.departments")


@hr_bp.route("/positions")                                     # screen 20
def positions():
    return render_template("hr/positions.html", page="20")


@hr_bp.route("/positions/packing-staff", methods=["GET", "POST"])  # 21 and 22
def position_edit():
    if request.method == "POST":
        d = {**PACKING, **request.form}
        return render_template("hr/org_result.html", page="22",
            heading="Position saved", sub="The job position has been saved successfully.",
            message=d["title"] + " position saved.",
            lines=[("Position", d["title"]), ("Department", d["department"]),
                   ("Pay type", d["pay_type"]), ("Base pay reference", d["base"])],
            buttons=[("Back to positions", "hr.positions")])
    return render_template("hr/org_form.html", page="21", data=PACKING, fields=POS_FIELDS,
        heading="Position details", sub="Review the base pay reference for this job position.",
        hint="Individual salary and allowances are maintained in each employee’s record.",
        button="Save position", cancel="hr.positions")


@hr_bp.route("/positions/add", methods=["GET", "POST"])        # 18 and 19
def position_add():
    if request.method == "POST":
        d = {**ASSISTANT, **request.form}
        return render_template("hr/org_result.html", page="19", crumb="ORGANIZATION",
            heading="Position created", sub=d["title"] + " is ready for employee assignments.",
            message=d["title"] + " position created.",
            lines=[("Position", d["title"]), ("Department", d["department"]),
                   ("Pay type", d["pay_type"]), ("Base pay reference", d["base"])],
            buttons=[("Back to positions", "hr.positions"), ("Back to departments", "hr.departments")])
    return render_template("hr/org_form.html", page="18", crumb="ORGANIZATION",
        data=ASSISTANT, fields=POS_FIELDS, heading="Create position",
        sub="Add a job position and its base pay reference.",
        hint="Sample fields are prefilled for this walkthrough.",
        button="Create position", cancel="hr.positions")


# ========== ATTENDANCE AND PAYROLL (screens 23 to 29) ==========
@hr_bp.route("/attendance")                                   # screen 23
def attendance():
    return render_template("hr/attendance.html", page="23")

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
    # The button sends action="in" or action="out". Opening the page sends nothing.
    action = request.form.get("action")
    page = {"in": "32", "out": "33"}.get(action, "31")
    return render_template("hr/my_attendance.html", page=page, crumb="ATTENDANCE")

@hr_bp.route("/my-payslips")                                  # 34
def my_payslips():
    return render_template("hr/my_payslips.html", page="34", crumb="PAYSLIPS")

@hr_bp.route("/my-payslips/november")                         # 35
def my_payslip():
    return payslip("35", LUCIA_SLIP, False, "Back to payslips", "hr.my_payslips")

@hr_bp.route("/my-payslips/november/print")                   # 36
def my_print():
    return payslip("36", LUCIA_SLIP, True, "Back to payslip", "hr.my_payslip")
