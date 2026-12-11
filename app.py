import os
import sqlite3

from flask import Flask, jsonify, request, render_template

import joblib
import pandas as pd

from advisor import analyze, forecast_advice

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")
MODEL_PATH = os.path.join(BASE_DIR, "model.pkl")
FEATURES = ["hour", "dayofweek", "month", "lag1", "lag24"]

_model = {"obj": None, "mtime": None}

PENALTY_RATE = 12   # Rs per excess kWh (normal rate is Rs 6, so penalty = 2x)


# ---------- Database helpers ----------

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables (first run only) and add sample data."""
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS rooms (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            type TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS appliances (
            id     INTEGER PRIMARY KEY AUTOINCREMENT,
            name   TEXT NOT NULL,
            room   TEXT NOT NULL,
            power  REAL NOT NULL,
            hours  REAL NOT NULL,
            status TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS readings (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            ts       TEXT,
            data_ts  TEXT,
            power_kw REAL
        );
    """)

    if conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO rooms (name, type) VALUES (?, ?)",
            [("Classroom 101", "Classroom"),
             ("Computer Lab", "Laboratory"),
             ("Hostel Block A", "Hostel")],
        )
        conn.executemany(
            "INSERT INTO appliances (name, room, power, hours, status) VALUES (?, ?, ?, ?, ?)",
            [("Fan", "Classroom 101", 75, 8, "ON"),
             ("Tube Light", "Classroom 101", 40, 6, "ON"),
             ("Computer", "Computer Lab", 200, 9, "ON"),
             ("AC", "Hostel Block A", 1500, 10, "ON")],
        )

    # add the limit column (runs only once)
    cols = [c["name"] for c in conn.execute("PRAGMA table_info(appliances)")]
    if "limit_kwh" not in cols:
        conn.execute("ALTER TABLE appliances ADD COLUMN limit_kwh REAL NOT NULL DEFAULT 5")
        conn.execute("UPDATE appliances SET limit_kwh = ROUND(power * hours / 1000 * 1.5, 2)")

    conn.commit()
    conn.close()


# ---------- Live data + model ----------

def load_model():
    """Load model.pkl (reloads automatically if the file is retrained)."""
    if not os.path.exists(MODEL_PATH):
        return None
    mtime = os.path.getmtime(MODEL_PATH)
    if _model["mtime"] != mtime:
        _model["obj"] = joblib.load(MODEL_PATH)
        _model["mtime"] = mtime
    return _model["obj"]


def get_forecast():
    """Predict next-hour usage from the latest simulated readings. None if not available yet."""
    model = load_model()
    conn = get_db()
    rows = conn.execute("SELECT data_ts, power_kw FROM readings ORDER BY id DESC LIMIT 48").fetchall()
    conn.close()
    if model is None or len(rows) < 25:
        return None

    rows = rows[::-1]                                   # oldest -> newest
    powers = [r["power_kw"] for r in rows]
    next_time = pd.Timestamp(rows[-1]["data_ts"]) + pd.Timedelta(hours=1)
    x = pd.DataFrame([{
        "hour": next_time.hour, "dayofweek": next_time.dayofweek, "month": next_time.month,
        "lag1": powers[-1], "lag24": powers[-24],
    }])[FEATURES]

    predicted = float(model.predict(x)[0])
    recent_avg = sum(powers) / len(powers)
    level, advice = forecast_advice(predicted, recent_avg)
    return {"current": round(powers[-1], 3), "predicted": round(predicted, 3),
            "average": round(recent_avg, 3), "level": level, "advice": advice}


# ---------- Pages ----------

@app.route("/")
def home():
    return render_template("index.html")


# ---------- API ----------

@app.route("/api/summary")
def summary():
    """Everything the dashboard needs, in one call."""
    conn = get_db()

    # AUTO TURN OFF: any ON appliance above its limit is switched OFF
    for a in conn.execute("SELECT * FROM appliances WHERE status = 'ON'").fetchall():
        if a["power"] * a["hours"] / 1000 > a["limit_kwh"]:
            conn.execute("UPDATE appliances SET status = 'OFF' WHERE id = ?", (a["id"],))
    conn.commit()

    rooms = [dict(r) for r in conn.execute("SELECT * FROM rooms ORDER BY id")]
    appliances = [dict(a) for a in conn.execute("SELECT * FROM appliances ORDER BY id")]
    conn.close()

    result = analyze(rooms, appliances, get_forecast())

    # MD PENALTY: excess units x penalty rate
    source = {a["id"]: a for a in appliances}
    total_penalty = 0
    for item in result["appliances"]:
        a = source[item["id"]]
        excess = max(0, a["power"] * a["hours"] / 1000 - a["limit_kwh"])
        item["limit_kwh"] = a["limit_kwh"]
        item["penalty"] = round(excess * PENALTY_RATE, 2)
        total_penalty += item["penalty"]

    # BILLING: energy charge + penalty
    result["energy_bill"] = result["daily_bill"]
    result["penalty"] = round(total_penalty, 2)
    result["daily_bill"] = round(result["energy_bill"] + total_penalty, 2)
    result["monthly_bill"] = round(result["daily_bill"] * 30, 2)

    return jsonify(result)


@app.route("/api/live")
def live():
    """Latest readings written by simulator.py."""
    conn = get_db()
    rows = conn.execute("SELECT ts, power_kw FROM readings ORDER BY id DESC LIMIT 20").fetchall()
    conn.close()
    return jsonify(readings=[{"ts": r["ts"], "power_kw": round(r["power_kw"], 3)} for r in rows[::-1]])


@app.route("/api/forecast")
def forecast():
    result = get_forecast()
    if result is None:
        return jsonify(available=False,
                       message="Waiting for data. Run train_model.py and simulator.py first.")
    return jsonify(available=True, **result)


@app.route("/api/rooms", methods=["POST"])
def add_room():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    room_type = str(data.get("type", "")).strip()

    if not name:
        return jsonify(error="Please enter a room name."), 400
    if not room_type:
        return jsonify(error="Please choose a room type."), 400

    conn = get_db()
    try:
        conn.execute("INSERT INTO rooms (name, type) VALUES (?, ?)", (name, room_type))
        conn.commit()
    except sqlite3.IntegrityError:
        return jsonify(error="This room already exists."), 400
    finally:
        conn.close()

    return jsonify(message="Room added"), 201


@app.route("/api/appliances", methods=["POST"])
def add_appliance():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    room = str(data.get("room", "")).strip()
    status = str(data.get("status", "ON")).upper()

    try:
        power = float(data.get("power"))
        hours = float(data.get("hours"))
    except (TypeError, ValueError):
        return jsonify(error="Power and hours must be numbers."), 400

    try:
        limit = float(data.get("limit_kwh"))
    except (TypeError, ValueError):
        return jsonify(error="Please enter a limit in kWh."), 400
    if limit <= 0:
        return jsonify(error="Limit must be greater than 0."), 400

    if not name:
        return jsonify(error="Please enter an appliance name."), 400
    if power <= 0:
        return jsonify(error="Please enter a valid power rating."), 400
    if hours < 0 or hours > 24:
        return jsonify(error="Usage hours must be between 0 and 24."), 400
    if status not in ("ON", "OFF"):
        return jsonify(error="Status must be ON or OFF."), 400

    conn = get_db()
    if not conn.execute("SELECT 1 FROM rooms WHERE name = ?", (room,)).fetchone():
        conn.close()
        return jsonify(error="Please select a valid room."), 400

    conn.execute(
        "INSERT INTO appliances (name, room, power, hours, status, limit_kwh) VALUES (?, ?, ?, ?, ?, ?)",
        (name, room, power, hours, status, limit),
    )
    conn.commit()
    conn.close()
    return jsonify(message="Appliance added"), 201


@app.route("/api/appliances/<int:appliance_id>/toggle", methods=["PATCH"])
def toggle_appliance(appliance_id):
    conn = get_db()
    a = conn.execute("SELECT * FROM appliances WHERE id = ?", (appliance_id,)).fetchone()

    if a and a["status"] == "OFF" and a["power"] * a["hours"] / 1000 > a["limit_kwh"]:
        conn.close()
        return jsonify(error="Limit exceeded! Cannot turn ON this appliance."), 400

    conn.execute(
        "UPDATE appliances SET status = CASE WHEN status = 'ON' THEN 'OFF' ELSE 'ON' END WHERE id = ?",
        (appliance_id,),
    )
    conn.commit()
    conn.close()
    return jsonify(message="Status changed")

@app.route("/api/appliances/<int:appliance_id>/limit", methods=["PATCH"])
def update_limit(appliance_id):
    data = request.get_json(silent=True) or {}
    try:
        limit = float(data.get("limit_kwh"))
    except (TypeError, ValueError):
        return jsonify(error="Please enter a valid limit."), 400
    if limit <= 0:
        return jsonify(error="Limit must be greater than 0."), 400

    conn = get_db()
    conn.execute("UPDATE appliances SET limit_kwh = ? WHERE id = ?", (limit, appliance_id))
    conn.commit()
    conn.close()
    return jsonify(message="Limit updated")


@app.route("/api/appliances/<int:appliance_id>", methods=["DELETE"])
def delete_appliance(appliance_id):
    conn = get_db()
    conn.execute("DELETE FROM appliances WHERE id = ?", (appliance_id,))
    conn.commit()
    conn.close()
    return jsonify(message="Appliance deleted")


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)