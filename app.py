import hashlib
import os
import secrets
import sqlite3
from datetime import timedelta
from pathlib import Path

from flask import Flask, g, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

import weather
import confirmation
import accounts
import programs


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def create_app(test_config=None):
    app = Flask(__name__)
    default_db = Path(app.instance_path) / "events.sqlite3"
    app.config.from_mapping(DATABASE=os.environ.get("COLLEGE_DB", str(default_db)),
                            SESSION_COOKIE_SAMESITE="Strict", MAX_CONTENT_LENGTH=12 * 1024 * 1024)
    app.config.update(test_config or {})
    path = Path(app.config["DATABASE"]).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    forecasts = weather.Forecasts()

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(path, timeout=5)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys=ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    with app.app_context(), db() as conn:
        schema = Path(app.root_path, "schema.sql").read_text(encoding="utf-8")
        conn.executescript("BEGIN IMMEDIATE;\n" + schema)
        if not conn.execute("SELECT 1 FROM events LIMIT 1").fetchone():
            start = weather.today()
            rows = [
                (1, "Campus Code Night", "An evening of live coding and student demos.",
                 "Campus Auditorium", "Visakhapatnam", str(start + timedelta(days=1)),
                 "Indoor", 17.729, 83.317),
                (2, "Sunset Cultural Fest", "Music, dance and student performances under the open sky.",
                 "Open-Air Grounds", "Visakhapatnam", str(start + timedelta(days=2)),
                 "Outdoor", 17.731, 83.318),
            ]
            conn.executemany("INSERT INTO events (id,title,description,venue,city,date,setting,latitude,longitude) VALUES (?,?,?,?,?,?,?,?,?)", rows)
            conn.executemany("INSERT INTO seats VALUES (?,?)",
                             [(r[0], n) for r in rows for n in range(1, 6)])

        columns = {r["name"] for r in conn.execute("PRAGMA table_info(events)")}
        for field, default in (("college", "Campus College"), ("address", "Main campus"),
                               ("chief_guest", "To be announced"), ("guest_details", "Details to follow")):
            if field not in columns:
                conn.execute(f"ALTER TABLE events ADD COLUMN {field} TEXT NOT NULL DEFAULT '{default}'")
        if "total_seats" not in columns:
            conn.execute("ALTER TABLE events ADD COLUMN total_seats INTEGER NOT NULL DEFAULT 5")
            conn.execute("""UPDATE events SET total_seats=(SELECT MAX(seat_number)
                            FROM seats WHERE event_id=events.id)""")
        if "owner_id" not in {r["name"] for r in conn.execute("PRAGMA table_info(bookings)")}:
            conn.execute("ALTER TABLE bookings ADD COLUMN owner_id INTEGER REFERENCES accounts(id)")
        if "email" not in {r["name"] for r in conn.execute("PRAGMA table_info(accounts)")}:
            conn.execute("ALTER TABLE accounts ADD COLUMN email TEXT")
        if "price_paise" not in columns:
            conn.execute("ALTER TABLE events ADD COLUMN price_paise INTEGER NOT NULL DEFAULT 0")
        if "city_forecast" not in columns:
            conn.execute("ALTER TABLE events ADD COLUMN city_forecast INTEGER NOT NULL DEFAULT 0")
        if "price_paise" not in {r["name"] for r in conn.execute("PRAGMA table_info(bookings)")}:
            conn.execute("ALTER TABLE bookings ADD COLUMN price_paise INTEGER NOT NULL DEFAULT 0")
        conn.execute("""CREATE INDEX IF NOT EXISTS active_owner_event ON bookings(owner_id,event_id)
                        WHERE cancelled_at IS NULL""")
        conn.execute("INSERT OR IGNORE INTO settings VALUES ('session_key',?)", (secrets.token_hex(32),))
        app.secret_key = conn.execute("SELECT value FROM settings WHERE key='session_key'").fetchone()[0]

    accounts.install(app, db)
    programs.install(app, db)

    def error(code, message, status):
        return jsonify(error=code, message=message), status

    @app.errorhandler(HTTPException)
    def http_error(exc):
        if request.path.startswith("/api/"):
            return error(exc.name.lower().replace(" ", "_"), exc.description, exc.code)
        return exc

    @app.after_request
    def cache_policy(response):
        if request.path == "/" or request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def event_by_id(event_id):
        return db().execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()

    @app.get("/")
    def home():
        if not g.account:
            return render_template("login.html")
        return render_template("admin.html" if g.account["role"] == "admin" else "index.html")

    @app.get("/api/events")
    def events():
        rows = db().execute("""SELECT e.*, (SELECT COUNT(*) FROM event_images WHERE event_id=e.id)
                            AS image_count FROM events e ORDER BY id""")
        return jsonify(events=[dict(r) for r in rows])

    @app.get("/api/events/<int:event_id>/seats")
    def seats(event_id):
        if event_id > 2**63-1 or not event_by_id(event_id):
            return error("unknown_event", "Event not found.", 404)
        rows = db().execute("""SELECT s.seat_number, b.reference IS NULL AS available
            FROM seats s LEFT JOIN bookings b ON b.event_id=s.event_id
            AND b.seat_number=s.seat_number AND b.cancelled_at IS NULL
            WHERE s.event_id=? AND s.seat_number <= (SELECT total_seats FROM events WHERE id=s.event_id) ORDER BY s.seat_number""", (event_id,))
        return jsonify(event_id=event_id, seats=[dict(seat_number=r[0], available=bool(r[1])) for r in rows])

    @app.get("/api/events/<int:event_id>/forecast")
    def forecast(event_id):
        event = event_by_id(event_id) if event_id <= 2**63-1 else None
        if event is None:
            return error("unknown_event", "Event not found.", 404)
        return jsonify(forecasts.get(event))

    @app.post("/api/bookings")
    def book():
        accounts.require("user")
        data = request.get_json()
        if not isinstance(data, dict):
            return error("invalid_input", "Send a JSON object.", 400)
        event_id, seat, name = (data.get(k) for k in ("event_id", "seat_number", "attendee_name"))
        if not all(type(i) is int and 1 <= i <= 2**63-1 for i in (event_id, seat)):
            return error("invalid_input", "Choose an event and a numbered seat.", 400)
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
            return error("invalid_input", "Enter a name between 1 and 80 characters.", 400)
        name = name.strip()
        if not event_by_id(event_id):
            return error("unknown_event", "Event not found.", 404)
        email = g.account["email"]
        if not confirmation.valid_email(email):
            return error("invalid_email", "Add a receipt email to your account before booking.", 400)
        ref, token = secrets.token_hex(12), secrets.token_urlsafe(32)
        try:
            with db() as conn:
                conn.execute("BEGIN IMMEDIATE")
                if not conn.execute("""SELECT 1 FROM seats s JOIN events e ON e.id=s.event_id
                    WHERE s.event_id=? AND s.seat_number=? AND s.seat_number<=e.total_seats""",
                                    (event_id, seat)).fetchone():
                    return error("invalid_seat", "This seat is outside the current capacity.", 400)
                active_count = conn.execute("""SELECT count(*) FROM bookings WHERE owner_id=?
                    AND event_id=? AND cancelled_at IS NULL""", (g.account["id"],event_id)).fetchone()[0]
                if active_count >= 2:
                    return error("ticket_limit", "You already hold two tickets for this program.", 409)
                event = event_by_id(event_id)
                price = event["price_paise"]
                if "expected_price_paise" in data and data["expected_price_paise"] != price:
                    return error("price_changed", "The price has changed. Refresh this page before booking.", 409)
                conn.execute("""INSERT INTO bookings
                    (reference,token_hash,event_id,seat_number,attendee_name,owner_id,price_paise) VALUES (?,?,?,?,?,?,?)""",
                             (ref, digest(token), event_id, seat, name, g.account["id"], price))
        except sqlite3.IntegrityError as exc:
            if str(exc) == "UNIQUE constraint failed: bookings.event_id, bookings.seat_number":
                return error("seat_taken", "That seat was just booked. Please choose another seat.", 409)
            raise
        delivery = confirmation.send(email, g.account["username"], name, event, seat, ref, price)
        return jsonify(email_status=delivery, price_paise=price, reference=ref, management_token=token, event_id=event_id, seat_number=seat,
                       attendee_name=name, status="active"), 201

    @app.route("/api/bookings/<reference>", methods=["GET", "DELETE"])
    def manage(reference):
        accounts.require("user")
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return error("token_required", "A management token is required.", 401)
        row = db().execute("SELECT * FROM bookings WHERE reference=?", (reference,)).fetchone()
        if not row or row["owner_id"] not in (None, g.account["id"]) or not secrets.compare_digest(row["token_hash"], digest(token)):
            return error("not_found", "Booking or token not recognized.", 404)
        if row["owner_id"] is None:
            # A legacy token proves possession and binds the old ticket to its first authenticated holder.
            with db() as conn:
                changed = conn.execute("UPDATE bookings SET owner_id=? WHERE reference=? AND owner_id IS NULL",
                                       (g.account["id"], reference)).rowcount
                if not changed and conn.execute("SELECT owner_id FROM bookings WHERE reference=?", (reference,)).fetchone()[0] != g.account["id"]:
                    return error("not_found", "Booking or token not recognized.", 404)
        cancelled = row["cancelled_at"] is not None
        if request.method == "DELETE":
            with db() as conn:
                conn.execute("""UPDATE bookings SET cancelled_at=CURRENT_TIMESTAMP
                    WHERE reference=? AND cancelled_at IS NULL""", (reference,))
            cancelled = True
        return jsonify(price_paise=row["price_paise"], reference=reference, event_id=row["event_id"], seat_number=row["seat_number"],
                       attendee_name=row["attendee_name"], status="cancelled" if cancelled else "active")

    return app
