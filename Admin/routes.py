# Admin/routes.py - Admin screens 02 to 45 (sample data only, nothing is saved)
from flask import Blueprint, render_template, request
from HR.routes import ANA, NINA, from_form   # same sample employees as HR

admin_bp = Blueprint("admin", __name__, url_prefix="/admin",
                     template_folder="templates", static_folder="static")

PERMISSIONS = {"Admin": "Full system control", "HR Officer": "Company HR operations",
               "Manager": "Team records only", "Employee": "Own profile, attendance and payslips"}


def form(page, **words):        # shows the shared two-column form
    return render_template("admin/form.html", page=page, **words)


def result(page, **words):      # shows the shared success page
    return render_template("admin/result.html", page=page, **words)


@admin_bp.route("/")                                            # 02
def overview():
    return render_template("admin/overview.html", page="02")


@admin_bp.route("/settings", methods=["GET", "POST"])           # 03 and 04
def settings():
    if request.method == "POST":
        f = request.form                                        # what was typed
        return result("04", crumb="ADMINISTRATION", heading="System settings saved",
            sub="The company’s settings have been saved successfully.",
            message="Your system settings are up to date.",
            lines=[f["organization"], f["timezone"].split(" · ")[0] + " · " + f["currency"].split(" · ")[-1],
                   "Work hours: " + f["hours"] + " · " + f["break"].replace("1 hour", "1-hour") + " break",
                   "Payroll: " + f["schedule"].replace("Kinsenas · ", "") + " of each month",
                   "Role-based access: Enabled"],
            buttons=[("Back to settings", "admin.settings"), ("Back to overview", "admin.overview")])
    return form("03", crumb="ADMINISTRATION", heading="System settings",
        sub="Manage organization details, work hours and payroll schedule.",
        fields=[("organization", "Organization", "Ilocandia Pamilya Foods, Inc."),
                ("timezone", "Timezone", "Asia/Manila · UTC+08:00"),
                ("hours", "Work hours", "08:00 AM – 05:00 PM"), ("break", "Unpaid break", "1 hour"),
                ("schedule", "Payroll schedule", "Kinsenas · 15th and 30th"),
                ("currency", "Currency", "Philippine peso · PHP")],
        extra=["ROLE-BASED ACCESS", "Admin: full control · HR Officer: HR operations",
               "Manager: department-only · Employee: own records only"],
        button="Save settings", cancel="admin.overview")


# ----- User accounts -----
@admin_bp.route("/accounts")                                    # 05
def accounts():
    return render_template("admin/accounts.html", page="05", crumb="ADMINISTRATION")


def account_fields(person, email):
    return [("employee", "Linked employee", person), ("email", "Work email", email),
            ("role", "Assigned role", "Employee"), ("status", "Account status", "Active")]


ACCESS = ["EMPLOYEE ACCESS", "Own profile · Own attendance · Own payslips",
          "No employee administration, team records or payroll management."]


def account_result(page, heading, sub, ending, buttons):
    f = request.form
    return result(page, crumb="ADMINISTRATION", heading=heading, sub=sub,
        message=f["employee"].split(" · ")[0] + "’s account " + ending,
        lines=[f["employee"], f["email"], "Role: " + f["role"], "Status: " + f["status"],
               "Permissions: " + PERMISSIONS.get(f["role"], "Unknown role")],
        buttons=buttons)


@admin_bp.route("/accounts/create", methods=["GET", "POST"])    # 06 and 07
def create_account():
    if request.method == "POST":
        return account_result("07", "User account created",
            "Step 2 of 2 · Review the new account and assigned permissions.", "is ready.",
            [("Back to user accounts", "admin.accounts")])
    return form("06", crumb="ADMINISTRATION", heading="Create user account",
        sub="Step 1 of 2 · Link an employee record and assign a role.",
        fields=account_fields("Nina Garcia · EMP-061", "nina.garcia@ilocandiapamilya.ph"),
        extra=ACCESS, hint="Sample account details are prefilled for this walkthrough.",
        button="Create account", cancel="admin.accounts")


@admin_bp.route("/accounts/marco", methods=["GET", "POST"])     # 08 and 09
def edit_account():
    if request.method == "POST":
        return account_result("09", "Account changes saved",
            "The user account has been updated successfully.", "is up to date.",
            [("Back to user accounts", "admin.accounts"), ("Manage account", "admin.edit_account")])
    return form("08", crumb="ADMINISTRATION", heading="Edit user account",
        sub="Manage Marco Santos’s account and role assignment.",
        fields=account_fields("Marco Santos · EMP-031", "marco.santos@ilocandiapamilya.ph"),
        extra=ACCESS, hint="Sample account details are prefilled for this walkthrough.",
        button="Save account", cancel="admin.accounts", deactivate=True)


@admin_bp.route("/accounts/marco/deactivate", methods=["GET", "POST"])  # 10 and 11
def deactivate():
    if request.method == "POST":
        return result("11", crumb="ADMINISTRATION", heading="User account deactivated",
            sub="The account can no longer sign in to HRHub.",
            message="Marco Santos’s account is deactivated.",
            lines=["EMP-031 · Employee", "Account status: Inactive",
                   "Employee and payroll records have been retained."],
            buttons=[("Back to user accounts", "admin.accounts")])
    return render_template("admin/deactivate.html", page="10", crumb="ADMINISTRATION")


# ----- Departments and positions -----
@admin_bp.route("/departments")                                 # 12
def departments():
    return render_template("admin/departments.html", page="12")


def dept_fields(name, head, description):
    return [("name", "Department name", name), ("head", "Department head", head),
            ("status", "Status", "Active"), ("description", "Description", description)]


def dept_lines(last_label):
    f = request.form
    return ["Department: " + f["name"], "Head: " + f["head"], "Status: " + f["status"],
            last_label + ": " + f["description"]]


@admin_bp.route("/departments/create", methods=["GET", "POST"])  # 13 and 14
def create_department():
    if request.method == "POST":
        name = request.form["name"]
        return result("14", crumb="ORGANIZATION", heading="Department created",
            sub=name + " is ready for position assignments.",
            message=name + " department created.", lines=dept_lines("Purpose"),
            buttons=[("Create a position", "admin.create_position"), ("Back to departments", "admin.departments")])
    return form("13", crumb="ORGANIZATION", heading="Create department",
        sub="Define a new department for the company.",
        fields=dept_fields("Quality Assurance", "Carla Ramos", "Product quality and food safety"),
        hint="Sample fields are prefilled for this walkthrough.",
        button="Create department", cancel="admin.departments")


@admin_bp.route("/departments/production", methods=["GET", "POST"])  # 15 and 16
def edit_department():
    if request.method == "POST":
        return result("16", heading="Department saved",
            sub="The department record has been saved successfully.",
            message=request.form["name"] + " department saved.", lines=dept_lines("Description"),
            buttons=[("Back to departments", "admin.departments")])
    return form("15", heading="Department details",
        sub="Sample department information is prefilled for this walkthrough.",
        fields=dept_fields("Production", "Luis Dela Cruz", "Food production and packing operations"),
        hint="The sample department is prefilled. Save to confirm the record.",
        button="Save department", cancel="admin.departments")


@admin_bp.route("/positions")                                   # 17
def positions():
    return render_template("admin/positions.html", page="17")


# ----- Positions -----
def position_fields(title):
    return [("title", "Position title", title), ("department", "Department", "Production"),
            ("pay_type", "Pay type", "Daily"), ("base", "Base pay reference", "₱650.00 / day")]


def position_lines():
    f = request.form
    return ["Position: " + f["title"], "Department: " + f["department"],
            "Pay type: " + f["pay_type"], "Base pay reference: " + f["base"]]


@admin_bp.route("/positions/create", methods=["GET", "POST"])   # 18 and 19
def create_position():
    if request.method == "POST":
        title = request.form["title"]
        return result("19", crumb="ORGANIZATION", heading="Position created",
            sub=title + " is ready for employee assignments.", message=title + " position created.",
            lines=position_lines(),
            buttons=[("Back to positions", "admin.positions"), ("Back to departments", "admin.departments")])
    return form("18", crumb="ORGANIZATION", heading="Create position",
        sub="Add a job position and its base pay reference.",
        fields=position_fields("Quality assistant"),
        hint="Sample fields are prefilled for this walkthrough.",
        button="Create position", cancel="admin.positions")


@admin_bp.route("/positions/packing-staff", methods=["GET", "POST"])   # 20 and 21
def edit_position():
    if request.method == "POST":
        return result("21", heading="Position saved", sub="The job position has been saved successfully.",
            message=request.form["title"] + " position saved.", lines=position_lines(),
            buttons=[("Back to positions", "admin.positions")])
    return form("20", heading="Position details", sub="Review the base pay reference for this job position.",
        fields=position_fields("Packing staff"),
        hint="Individual salary and allowances are maintained in each employee’s record.",
        button="Save position", cancel="admin.positions")


# ----- Employees -----
@admin_bp.route("/employees")                                   # 22
def directory():
    return render_template("admin/directory.html", page="22")


@admin_bp.route("/employees/add", methods=["GET", "POST"])      # 23 and 24
def add():
    if request.method == "POST":
        return render_template("admin/employee_result.html", p=from_form(NINA), archived=False, page="24")
    return render_template("admin/employee_form.html", p=NINA, adding=True, page="23")


@admin_bp.route("/employees/ana")                               # 25
def record():
    return render_template("admin/record.html", p=ANA, saved=False, page="25")


@admin_bp.route("/employees/ana/edit", methods=["GET", "POST"])  # 26 and 27
def edit():
    if request.method == "POST":
        return render_template("admin/record.html", p=from_form(ANA), saved=True, page="27")
    return render_template("admin/employee_form.html", p=ANA, adding=False, page="26")


@admin_bp.route("/employees/ana/documents", methods=["GET", "POST"])   # 28
def documents():
    return render_template("admin/documents.html", attached=request.method == "POST", page="28")


@admin_bp.route("/employees/ana/documents/preview")             # 29
def preview():
    return render_template("admin/preview.html", page="29")


@admin_bp.route("/employees/ana/archive", methods=["GET", "POST"])     # 30 and 31
def archive():
    if request.method == "POST":
        return render_template("admin/employee_result.html", p=ANA, archived=True, page="31")
    return render_template("admin/archive.html", page="30")


# ----- Attendance and payroll -----
@admin_bp.route("/attendance")                                  # 32
def attendance():
    return render_template("admin/attendance.html", page="32")


@admin_bp.route("/attendance/ana")                              # 33
def attendance_detail():
    return render_template("admin/attendance_detail.html", page="33")


@admin_bp.route("/payroll")                                     # 34
def payroll():
    return render_template("admin/payroll.html", page="34")


@admin_bp.route("/payroll/review", methods=["GET", "POST"])     # 35
def payroll_review():
    return render_template("admin/payroll_review.html", page="35")


# ----- Payroll release and generated payslip (36 to 38) -----
ANA_SLIP = "Ana Reyes  ·  EMP-024  ·  Production / Packing staff"
MIGUEL_SLIP = "Miguel Ramos  ·  EMP-001  ·  Human Resources / Admin"


@admin_bp.route("/payroll/released", methods=["GET", "POST"])   # 36
def payroll_released():
    return render_template("admin/payroll_released.html", page="36")


def payslip(page, who, printing, button, target, preview=""):
    return render_template("admin/payslip.html", page=page, who=who, crumb="PAYSLIPS",
                           printing=printing, button=button, target=target, preview=preview)


@admin_bp.route("/payroll/payslip")                             # 37
def payroll_payslip():
    return payslip("37", ANA_SLIP, False, "Back to payroll release",
                   "admin.payroll_released", "admin.payroll_print")


@admin_bp.route("/payroll/payslip/print")                       # 38
def payroll_print():
    return payslip("38", ANA_SLIP, True, "Back to generated payslip", "admin.payroll_payslip")


# ----- My pages (39 to 45) -----
@admin_bp.route("/my-profile")                                  # 39
def profile():
    return render_template("admin/profile.html", page="39", crumb="PROFILE")


@admin_bp.route("/my-attendance", methods=["GET", "POST"])      # 40, 41 and 42
def my_attendance():
    action = request.form.get("action")     # "in", "out" or nothing
    page = {"in": "41", "out": "42"}.get(action, "40")
    return render_template("admin/my_attendance.html", page=page, crumb="ATTENDANCE")


@admin_bp.route("/my-payslips")                                 # 43
def my_payslips():
    return render_template("admin/my_payslips.html", page="43", crumb="PAYSLIPS")


@admin_bp.route("/my-payslips/november")                        # 44
def my_payslip():
    return payslip("44", MIGUEL_SLIP, False, "Back to payslips",
                   "admin.my_payslips", "admin.my_print")


@admin_bp.route("/my-payslips/november/print")                  # 45
def my_print():
    return payslip("45", MIGUEL_SLIP, True, "Back to payslip", "admin.my_payslip")


@admin_bp.route("/soon/<title>")
def soon(title):
    return render_template("admin/soon.html", page="--", title=title)
