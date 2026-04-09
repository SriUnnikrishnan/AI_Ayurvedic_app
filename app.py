from flask import Flask, render_template, request, redirect, session, jsonify
import sqlite3
import os
import pandas as pd
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "secret123"

# ---------------- DATABASE ---------------- #
def init_db():
    conn = sqlite3.connect("users.db")
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (id INTEGER PRIMARY KEY, username TEXT, password TEXT)''')

    c.execute('''CREATE TABLE IF NOT EXISTS history
                 (id INTEGER PRIMARY KEY,
                  username TEXT,
                  symptoms TEXT,
                  response TEXT)''')

    conn.commit()
    conn.close()

init_db()

# ---------------- HOME ---------------- #
@app.route("/")
def home():
    if "user" in session:
        return render_template("index.html")
    return redirect("/login")

# ---------------- SIGNUP ---------------- #
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        user = request.form["username"]
        pwd = request.form["password"]

        hashed = generate_password_hash(pwd)

        conn = sqlite3.connect("users.db")
        c = conn.cursor()
        c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (user, hashed))
        conn.commit()
        conn.close()

        return redirect("/login")

    # 🔥 THIS LINE WAS MISSING
    return render_template("signup.html")
# ---------------- LOGIN ---------------- #
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = request.form["username"]
        pwd = request.form["password"]

        conn = sqlite3.connect("users.db")
        c = conn.cursor()

        c.execute("SELECT * FROM users WHERE username=?", (user,))
        data = c.fetchone()
        conn.close()

        if data and check_password_hash(data[2], pwd):
            session["user"] = user
            return redirect("/")
        else:
            return "Invalid login"

    return render_template("login.html")

# ---------------- LOGOUT ---------------- #
@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect("/login")

# ---------------- CORE LOGIC (NO AI) ---------------- #
@app.route("/get_response", methods=["POST"])
def get_response():
    try:
        if "user" not in session:
            return jsonify({"reply": "⚠️ Please login again"})

        user_input = request.json.get("message", "").lower()
        user_words = user_input.split()

        if not os.path.exists("data.csv"):
            return jsonify({"reply": "⚠️ Upload dataset first"})

        df = pd.read_csv("data.csv")

        results = []

        for i in range(len(df)):
            symptoms = str(df.loc[i, "symptoms"]).lower().replace(",", " ").split()

            score = sum(1 for s in symptoms for w in user_words if s in w)

            if score > 0:
                results.append((score, df.loc[i]))

        if results:
            results.sort(reverse=True, key=lambda x: x[0])

            reply = "🧠 Top Predictions:\n\n"

            for score, row in results[:3]:
                percent = int((score / len(row["symptoms"].split())) * 100)

                reply += f"""
🩺 Disease: {row['disease']} ({percent}% match)
🌿 Remedy: {row['remedy']}
🍲 Food: {row['food']}

"""

        else:
            reply = "❌ No strong match found."

        # Save history
        conn = sqlite3.connect("users.db")
        c = conn.cursor()
        c.execute(
            "INSERT INTO history (username, symptoms, response) VALUES (?, ?, ?)",
            (session["user"], user_input, reply)
        )
        conn.commit()
        conn.close()

        return jsonify({"reply": reply})

    except Exception as e:
        print("ERROR:", e)
        return jsonify({"reply": "❌ Server error"})
@app.route("/dashboard")
def dashboard():
    conn = sqlite3.connect("users.db")
    c = conn.cursor()

    c.execute("SELECT symptoms FROM history WHERE username=?", (session["user"],))
    data = c.fetchall()
    conn.close()

    words = []
    for row in data:
        words.extend(row[0].split())

    from collections import Counter
    count = Counter(words)

    labels = list(count.keys())[:5]
    values = list(count.values())[:5]

    return render_template("dashboard.html", labels=labels, values=values)
# ---------------- HISTORY ---------------- #
@app.route("/history")
def history():
    conn = sqlite3.connect("users.db")
    c = conn.cursor()

    c.execute("SELECT symptoms, response FROM history WHERE username=?",
              (session["user"],))

    data = c.fetchall()
    conn.close()

    return render_template("history.html", data=data)

# ---------------- CSV UPLOAD ---------------- #
@app.route("/upload", methods=["GET", "POST"])
def upload():
    if request.method == "POST":
        file = request.files["file"]

        if file:
            file.save("data.csv")

            df = pd.read_csv("data.csv")
            data = df.to_html(index=False)

            return render_template("upload.html", data=data)

    return render_template("upload.html", data=None)

# ---------------- RUN ---------------- #
if __name__ == "__main__":
    app.run(debug=True)