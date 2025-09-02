from flask import Flask, jsonify, request
from flask_restful import Api, Resource
from pymongo import MongoClient
import bcrypt
import spacy

# --- Setup ---
app = Flask(__name__)
api = Api(app)

client = MongoClient("mongodb://db:27017")
db = client.SimilarityDB
users = db["Users"]

# Load spaCy model once (not on every request)
# Make sure you ran: python -m spacy download en_core_web_sm
nlp = spacy.load("en_core_web_sm")


def UserExist(username: str) -> bool:
    """Return True if user exists, False otherwise."""
    return users.count_documents({"Username": username}) > 0


class Register(Resource):
    def post(self):
        postedData = request.get_json(force=True)
        username = postedData.get("username")
        password = postedData.get("password")

        if not username or not password:
            return jsonify({"status": 400, "msg": "username and password required"})

        if UserExist(username):
            return jsonify({"status": 301, "msg": "Igama okungesilo - asilazi lapha kwa-API"})

        # Hash password (bcrypt.hashpw returns bytes)
        hashed_pw = bcrypt.hashpw(password.encode("utf8"), bcrypt.gensalt())
        # Store as utf-8 string (bcrypt hash uses ASCII-safe chars)
        users.insert_one({
            "Username": username,
            "Password": hashed_pw.decode("utf8"),
            "Tokens": 6
        })

        return jsonify({"status": 200, "msg": "Wenze kahle, siyakwamukela kwa-API"})


def verifyPw(username: str, password: str) -> bool:
    """Return True if password matches stored bcrypt hash."""
    if not UserExist(username):
        return False

    user = users.find_one({"Username": username})
    stored_hash = user.get("Password", "")
    try:
        # bcrypt.checkpw expects bytes for both args
        return bcrypt.checkpw(password.encode("utf8"), stored_hash.encode("utf8"))
    except ValueError:
        # If stored_hash is malformed, deny access but log/debug it
        # (avoid leaking too much info in the response)
        return False


def countTokens(username: str) -> int:
    user = users.find_one({"Username": username})
    return user.get("Tokens", 0)


class Detect(Resource):
    def post(self):
        postedData = request.get_json()

        username = postedData.get("username")
        password = postedData.get("password")
        text1 = postedData.get("text1")
        text2 = postedData.get("text2")

        if not UserExist(username):
            return jsonify({"status": 301, "msg": "Hlolisisa igama lakho"})
        
        correct_pw = verifyPw(username, password)

        if not correct_pw:
            return jsonify({"status": 302, "msg": "Hlolisisa inombolo fihlo yakho"})

        num_tokens = countTokens(username)

        if num_tokens <= 0:
            return jsonify({"status": 303, "msg": "Asikho isibalo esanele, gcwalisa inani longena kwa-API"})
        
        # decrement token count (atomic)
        users.update_one({"Username": username}, {"$inc": {"Tokens": -1}})

        #Calculate the edit distance
        # nlp = natural language processing
        nlp = spacy.load('en_core_web_sm')

        # Use spaCy to compute similarity
        text1 = nlp(text1)
        text2 = nlp(text2)
        ratio = text1.similarity(text2)

        return jsonify({"status": 200, "similarity": float(ratio), "msg": "Ukwefaniswa kwemibhalo sekuphothuliwe"})

class Refill(Resource):
    def post(self):
        postedData = request.get_json()

        username = postedData["username"]
        password = postedData["admin_pw"]
        refill_amount = postedData["refill"]

        if not UserExist(username):
            return jsonify({"status": 301, "msg": "Hlolisisa igama lakho"})

        # use a safer admin password check in real apps
        correct_pw = "absaRUN"
        if  not password == correct_pw:
            return jsonify({"status": 304, "msg": "Inombolofihlo yongumnini akusiyo"})

        users.update_one({"Username": username}, {"$set": {"Tokens": refill_amount}})

        return jsonify({"status": 200, "msg": "Sekugcwaliselekile usungangena kwa-API futhi"})

api.add_resource(Register, "/register")
api.add_resource(Detect, "/detect")
api.add_resource(Refill, "/refill")

if __name__ == "__main__":
    app.run(host="0.0.0.0")