# seed.py - run once: python seed.py  (creates/resets the four accounts)
from werkzeug.security import generate_password_hash
from app import app
from db import mongo

TEMP = "Sarap@2026!"
PEOPLE = [("EMP-001", "Miguel Ramos", "Admin", "Human Resources", "Admin", "Monthly", 35000),
          ("EMP-003", "Lucia Santos", "HR Officer", "Human Resources", "HR Officer", "Monthly", 28000),
          ("EMP-010", "Luis Dela Cruz", "Manager", "Production", "Supervisor", "Monthly", 30000),
          ("EMP-024", "Ana Reyes", "Employee", "Production", "Packing staff", "Daily", 650)]

with app.app_context():
    for d in ("Production", "Warehouse", "Sales", "Human Resources", "Accounting", "Quality Assurance"):
        mongo.db.departments.update_one({"name": d}, {"$setOnInsert": {"head": "To be assigned",
            "status": "Active", "description": d + " department"}}, upsert=True)
    for no, name, role, dept, position, pay_type, rate in PEOPLE:
        first, last = name.split(" ", 1)
        email = f"{first}.{last.replace(' ', '')}@ilocandiapamilya.ph".lower()
        mongo.db.employees.update_one({"employee_no": no}, {"$setOnInsert": {
            "name": name, "email": email, "department": dept, "position": position, "status": "Regular",
            "pay_type": pay_type, "daily_rate": rate, "allowance": 500, "archived": False}}, upsert=True)
        mongo.db.users.update_one({"email": email}, {"$set": {
            "name": name, "role": role, "employee_no": no, "active": True, "must_change": True,
            "password_hash": generate_password_hash(TEMP)}}, upsert=True)
        print(f"{role:11} {email:36} {TEMP}")
