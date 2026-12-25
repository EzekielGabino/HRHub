# app.py - the file you RUN
from datetime import datetime, timezone
import os

from dotenv import load_dotenv
from flask import Flask, render_template
from flask_pymongo import PyMongo

from HR.routes import hr_bp          # NEW: all the HR pages
from Employee.routes import employee_bp   # all the Employee pages
from Manager.routes import manager_bp     # all the Manager pages
from UserManagement.routes import users_bp  # the login page
from Admin.routes import admin_bp         # all the Admin pages

load_dotenv()                        # reads your .env file

app = Flask(__name__)
app.config["MONGO_URI"] = os.getenv("MONGO_URI")
mongo = PyMongo(app)

app.register_blueprint(hr_bp)        # NEW: plug in the HR pages
app.register_blueprint(employee_bp)
app.register_blueprint(manager_bp)
app.register_blueprint(users_bp)
app.register_blueprint(admin_bp)


@app.route("/")                      # start page
def index():
    return render_template("index.html")


@app.route("/test-db")               # checks that MongoDB really answers
def test_db():
    mongo.cx.admin.command("ping")   # shows an error page if it cannot connect
    return "Flask is connected to MongoDB"


@app.route("/add")                   # your test route (adds one task per visit)
def add_task():
    mongo.db.tasks.insert_one({
        "content": "First Task from Flask",
        "completed": False,
        "date_created": datetime.now(timezone.utc)
    })
    return "Task Added Successfully"


if __name__ == "__main__":
    app.run(debug=True)
