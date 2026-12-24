from flask import Flask, render_template, request, redirect
from flask_pymongo import PyMongo
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()

app = Flask(__name__)

app.config["MONGO_URI"] = os.getenv("MONGO_URI")
mongo = PyMongo(app)

@app.route('/', methods=['GET'])
def index():
    return "Flask is connected to MongoDB"

@app.route('/add')
def add_task():
    mongo.db.tasks.insert_one({
        "content": "First Task from Flask",
        "completed": False,
        "date_created": datetime.utcnow()
    })
    return "Task Added Successfully"

if __name__ == "__main__":
    app.run(debug=True)
