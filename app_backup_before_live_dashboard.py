import os
import csv
import sqlite3
import io
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify, Response
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY", "change-this-secret-key"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "zoo_management.db")


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    # Existing database-compatible staff table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS staff_user (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'staff'
        )
    """)

    # Existing database-compatible device table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS device (
            device_id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_name TEXT NOT NULL,
            device_type TEXT,
            location TEXT,
            status TEXT DEFAULT 'Online'
        )
    """)

    # Existing database-compatible sensor table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sensor_reading (
            reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER,
            temperature REAL,
            humidity REAL,
            ldr_value INTEGER,
            recorded_at TEXT NOT NULL
        )
    """)

    # Existing database-compatible lighting table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS light_event (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id TEXT NOT NULL,
            state TEXT NOT NULL,
            trigger_source TEXT NOT NULL,
            recorded_at TEXT NOT NULL
        )
    """)

    # Create people-count table if it does not exist
    cur.execute("""
        CREATE TABLE IF NOT EXISTS people_count (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            camera_id TEXT,
            count_value INTEGER,
            recorded_at TEXT
        )
    """)

    # Create alert table if it does not exist
    cur.execute("""
        CREATE TABLE IF NOT EXISTS alert (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_type TEXT,
            message TEXT,
            severity TEXT DEFAULT 'Warning',
            status TEXT DEFAULT 'Active',
            created_at TEXT
        )
    """)

    # Create enclosure table if it does not exist
    cur.execute("""
        CREATE TABLE IF NOT EXISTS enclosure (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            enclosure_name TEXT,
            animal_type TEXT,
            temperature REAL,
            humidity REAL,
            status TEXT
        )
    """)

    # Create default staff account only if it is missing
    user = cur.execute(
        "SELECT user_id FROM staff_user WHERE username = ?",
        ("staff",)
    ).fetchone()

    if not user:
        cur.execute("""
            INSERT INTO staff_user
            (username, password_hash, role)
            VALUES (?, ?, ?)
        """, (
            "staff",
            generate_password_hash("staff123"),
            "staff"
        ))

    # Create default ESP32 device only if it is missing
    device = cur.execute(
        "SELECT device_id FROM device WHERE device_id = 1"
    ).fetchone()

    if not device:
        cur.execute("""
            INSERT INTO device
            (device_name, device_type, location, status)
            VALUES (?, ?, ?, ?)
        """, (
            "ESP32 Office Sensor",
            "ESP32",
            "Zoo Office",
            "Online"
        ))

    conn.commit()
    conn.close()


# --------------------------------------------------
# LOGIN PROTECTION
# --------------------------------------------------

def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# --------------------------------------------------
# LOGIN AND LOGOUT
# --------------------------------------------------

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db()

        user = conn.execute("""
            SELECT * FROM staff_user
            WHERE username = ?
        """, (username,)).fetchone()

        conn.close()

        if user:
            stored_hash = user["password_hash"]

            try:
                valid_password = check_password_hash(
                    stored_hash, password
                )
            except (ValueError, TypeError):
                valid_password = False

            if valid_password:
                session["user_id"] = user["user_id"]
                session["username"] = user["username"]

                return redirect(url_for("dashboard"))

        flash("Invalid username or password", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    conn = get_db()

    latest = conn.execute("""
        SELECT * FROM sensor_reading
        ORDER BY reading_id DESC
        LIMIT 1
    """).fetchone()

    people = conn.execute("""
        SELECT * FROM people_count
        ORDER BY count_id DESC
        LIMIT 1
    """).fetchone()

    alert_count = conn.execute("""
        SELECT COUNT(*)
        FROM alert
        WHERE status = 'Active'
    """).fetchone()[0]

    reading_count = conn.execute("""
        SELECT COUNT(*)
        FROM sensor_reading
    """).fetchone()[0]

    conn.close()

    return render_template(
        "dashboard.html",
        latest=latest,
        people=people,
        alert_count=alert_count,
        reading_count=reading_count
    )


# --------------------------------------------------
# SENSOR MONITORING
# --------------------------------------------------

@app.route("/monitoring")
@login_required
def monitoring():

    conn = get_db()

    readings = conn.execute("""
        SELECT * FROM sensor_reading
        ORDER BY reading_id DESC
        LIMIT 100
    """).fetchall()

    latest = conn.execute("""
        SELECT * FROM sensor_reading
        ORDER BY reading_id DESC
        LIMIT 1
    """).fetchone()

    conn.close()

    return render_template(
        "monitoring.html",
        readings=readings,
        latest=latest
    )


# --------------------------------------------------
# LIGHTING
# --------------------------------------------------

@app.route("/lighting", methods=["GET", "POST"])
@login_required
def lighting():

    conn = get_db()

    if request.method == "POST":
        state = request.form.get("state", "").upper()

        if state in ("ON", "OFF"):
            conn.execute("""
                INSERT INTO light_event
                (room_id, state, trigger_source, recorded_at)
                VALUES (?, ?, ?, ?)
            """, (
                "Staff Office",
                state,
                "Manual Override",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))
            conn.commit()
            flash(f"Office light switched {state} successfully.", "success")

        conn.close()
        return redirect(url_for("lighting"))

    events = conn.execute("""
        SELECT * FROM light_event
        ORDER BY event_id DESC
        LIMIT 100
    """).fetchall()

    latest = conn.execute("""
        SELECT * FROM light_event
        ORDER BY event_id DESC
        LIMIT 1
    """).fetchone()

    conn.close()

    return render_template(
        "lighting.html",
        events=events,
        latest=latest
    )


# PEOPLE COUNTING
# --------------------------------------------------

@app.route("/people")
@login_required
def people():

    conn = get_db()

    records = conn.execute("""
        SELECT * FROM people_count
        ORDER BY count_id DESC
        LIMIT 100
    """).fetchall()

    latest = conn.execute("""
        SELECT * FROM people_count
        ORDER BY count_id DESC
        LIMIT 1
    """).fetchone()

    conn.close()

    return render_template(
        "people.html",
        records=records,
        latest=latest
    )


# --------------------------------------------------
# ALERTS
# --------------------------------------------------

@app.route("/alerts")
@login_required
def alerts():

    conn = get_db()

    records = conn.execute("""
        SELECT * FROM alert
        ORDER BY alert_id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "alerts.html",
        alerts=records
    )


@app.route("/alerts/acknowledge/<int:alert_id>", methods=["POST"])
@login_required
def acknowledge_alert(alert_id):

    conn = get_db()

    conn.execute("""
        UPDATE alert
        SET status = 'Acknowledged'
        WHERE alert_id = ?
    """, (alert_id,))

    conn.commit()
    conn.close()

    flash("Alert acknowledged successfully", "success")

    return redirect(url_for("alerts"))


# --------------------------------------------------
# REPORTS
# --------------------------------------------------

@app.route("/reports")
@login_required
def reports():

    conn = get_db()

    readings = conn.execute("""
        SELECT * FROM sensor_reading
        ORDER BY reading_id DESC
        LIMIT 100
    """).fetchall()

    people_records = conn.execute("""
        SELECT * FROM people_count
        ORDER BY count_id DESC
        LIMIT 100
    """).fetchall()

    conn.close()

    return render_template(
        "reports.html",
        readings=readings,
        people_records=people_records
    )


@app.route("/reports/export")
@login_required
def export_reports():

    conn = get_db()

    records = conn.execute("""
        SELECT reading_id, device_id, temperature,
               humidity, ldr_value, recorded_at
        FROM sensor_reading
        ORDER BY reading_id DESC
    """).fetchall()

    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Reading ID",
        "Device ID",
        "Temperature",
        "Humidity",
        "LDR Value",
        "Recorded At"
    ])

    for row in records:
        writer.writerow([
            row["reading_id"],
            row["device_id"],
            row["temperature"],
            row["humidity"],
            row["ldr_value"],
            row["recorded_at"]
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=zoo_sensor_report.csv"
        }
    )


# --------------------------------------------------
# AUTOMATIC ALERT CREATION
# --------------------------------------------------

def create_alert(conn, alert_type, message, severity="Warning"):

    conn.execute("""
        INSERT INTO alert
        (alert_type, message, severity, status, created_at)
        VALUES (?, ?, ?, 'Active', ?)
    """, (
        alert_type,
        message,
        severity,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))


# --------------------------------------------------
# ESP32 SENSOR API
# --------------------------------------------------

@app.route("/api/device-reading", methods=["POST"])
def device_reading():

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            "ok": False,
            "message": "Send valid JSON data"
        }), 400

    device_id = payload.get("device_id", 1)
    temperature = payload.get("temperature")
    humidity = payload.get("humidity")
    ldr_value = payload.get("ldr_value")

    try:
        device_id = int(device_id)

        if temperature is not None:
            temperature = float(temperature)

        if humidity is not None:
            humidity = float(humidity)

        if ldr_value is not None:
            ldr_value = int(ldr_value)

    except (ValueError, TypeError):
        return jsonify({
            "ok": False,
            "message": "Invalid sensor values"
        }), 400

    if temperature is None and humidity is None and ldr_value is None:
        return jsonify({
            "ok": False,
            "message": "No sensor readings provided"
        }), 400

    if temperature is not None and not -50 <= temperature <= 100:
        return jsonify({
            "ok": False,
            "message": "Invalid temperature"
        }), 400

    if humidity is not None and not 0 <= humidity <= 100:
        return jsonify({
            "ok": False,
            "message": "Invalid humidity"
        }), 400

    if ldr_value is not None and ldr_value < 0:
        return jsonify({
            "ok": False,
            "message": "Invalid LDR value"
        }), 400

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()

    try:
        device = conn.execute("""
            SELECT device_id FROM device
            WHERE device_id = ?
        """, (device_id,)).fetchone()

        if not device:
            conn.close()
            return jsonify({
                "ok": False,
                "message": "Device not found"
            }), 404

        conn.execute("""
            INSERT INTO sensor_reading
            (device_id, temperature, humidity, ldr_value, recorded_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            device_id,
            temperature,
            humidity,
            ldr_value,
            now
        ))

        if temperature is not None and temperature > 32:
            create_alert(
                conn,
                "High Temperature",
                f"Office temperature is {temperature} °C",
                "Critical"
            )

        if humidity is not None and humidity > 85:
            create_alert(
                conn,
                "High Humidity",
                f"Office humidity is {humidity}%",
                "Warning"
            )

        if ldr_value is not None:

            light_status = "ON" if ldr_value < 500 else "OFF"

            conn.execute("""
                INSERT INTO light_event
                (room_id, state, trigger_source, recorded_at)
                VALUES (?, ?, ?, ?)
            """, (
                "Zoo Office",
                light_status,
                "LDR Sensor",
                now
            ))

        conn.commit()

    except Exception:
        conn.rollback()
        conn.close()
        app.logger.exception("Unable to save sensor reading")

        return jsonify({
            "ok": False,
            "message": "Database error while saving reading"
        }), 500

    conn.close()

    return jsonify({
        "ok": True,
        "message": "Reading stored successfully",
        "recorded_at": now
    }), 201


# --------------------------------------------------
# ESP32 / CAMERA PEOPLE COUNT API
# --------------------------------------------------

@app.route("/api/people-count", methods=["POST"])
def api_people_count():

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            "ok": False,
            "message": "Send valid JSON data"
        }), 400

    camera_id = str(payload.get("camera_id", "CAM001"))

    try:
        count_value = int(payload.get("count_value"))
    except (ValueError, TypeError):
        return jsonify({
            "ok": False,
            "message": "count_value must be an integer"
        }), 400

    if count_value < 0:
        return jsonify({
            "ok": False,
            "message": "Count cannot be negative"
        }), 400

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()

    try:
        conn.execute("""
            INSERT INTO people_count
            (camera_id, count_value, recorded_at)
            VALUES (?, ?, ?)
        """, (
            camera_id,
            count_value,
            now
        ))

        conn.commit()

    except Exception:
        conn.rollback()
        conn.close()
        app.logger.exception("Unable to save people count")

        return jsonify({
            "ok": False,
            "message": "Database error while saving people count"
        }), 500

    conn.close()

    return jsonify({
        "ok": True,
        "message": "People count stored successfully",
        "camera_id": camera_id,
        "count_value": count_value,
        "recorded_at": now
    }), 201


# --------------------------------------------------
# START APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    init_db()

    app.run(
        debug=True,
        host="0.0.0.0",
        port=5000
    )
