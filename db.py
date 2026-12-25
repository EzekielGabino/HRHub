# db.py - one shared MongoDB connection
from flask_pymongo import PyMongo

mongo = PyMongo()
