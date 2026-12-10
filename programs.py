from datetime import date
from event_images import decode_gallery
from flask import Response, abort, jsonify, request
from accounts import require


FIELDS = {"title":120, "description":1000, "college":160, "venue":160, "address":250,
          "city":100, "chief_guest":120, "guest_details":500}


def install(app, db):
    @app.get("/api/events/<int:event_id>/images/<int:position>")
    def image(event_id, position):
        if event_id > 2**63-1 or position >= 4:
            abort(404)
        row = db().execute("SELECT image FROM event_images WHERE event_id=? AND position=?",
                           (event_id, position)).fetchone()
        if not row:
            abort(404)
        return Response(row[0], mimetype="image/jpeg", headers={"X-Content-Type-Options":"nosniff"})

    @app.post("/api/admin/programs")
    @app.put("/api/admin/programs/<int:event_id>")
    def save_program(event_id=None):
        require("admin")
        data = request.get_json()
        if not isinstance(data, dict):
            abort(400, "Send a program object.")
        values = {}
        for field, limit in FIELDS.items():
            value = data.get(field)
            if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
                abort(400, f"Enter {field.replace('_', ' ')} (1–{limit} characters).")
            values[field] = value.strip()
        try:
            values["date"] = date.fromisoformat(data["date"]).isoformat()
        except (KeyError, ValueError, TypeError):
            abort(400, "Choose a valid date.")
        if data.get("setting") not in ("Indoor", "Outdoor"):
            abort(400, "Choose Indoor or Outdoor.")
        values["setting"] = data["setting"]
        if "price_paise" in data:
            price = data["price_paise"]
            if type(price) is not int or not 0 <= price <= 99999999:
                abort(400, "Enter a ticket price between ₹0 and ₹999,999.99.")
            values["price_paise"] = price
        # Older API clients may continue to supply a precise location.
        if "latitude" in data or "longitude" in data:
            for field, limit in (("latitude", 90), ("longitude", 180)):
                v = data.get(field)
                if type(v) not in (float, int) or not -limit <= v <= limit:
                    abort(400, f"Enter a valid {field}.")
                values[field] = v
            values["city_forecast"] = 0
        if "total_seats" in data:
            capacity = data["total_seats"]
            if type(capacity) is not int or not 1 <= capacity <= 500:
                abort(400, "Choose between 1 and 500 seats.")
            values["total_seats"] = capacity
        photos = decode_gallery(data["images"]) if "images" in data else None
        creating = event_id is None
        with db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if creating:
                if "latitude" not in values:
                    values.update(latitude=0, longitude=0, city_forecast=1)
                values.setdefault("total_seats", 5)
                fields = ",".join(values)
                params = ",".join(":" + k for k in values)
                event_id = conn.execute(f"INSERT INTO events ({fields}) VALUES ({params})", values).lastrowid
            else:
                if event_id > 2**63-1 or not conn.execute("SELECT id FROM events WHERE id=?", (event_id,)).fetchone():
                    abort(404, "Program not found.")
                previous = conn.execute("SELECT city,venue,address FROM events WHERE id=?", (event_id,)).fetchone()
                if "latitude" not in values and any(previous[k] != values[k] for k in previous.keys()):
                    values.update(latitude=0, longitude=0, city_forecast=1)
                if "total_seats" in values and conn.execute("""SELECT 1 FROM bookings WHERE event_id=?
                        AND seat_number>? AND cancelled_at IS NULL LIMIT 1""", (event_id, values["total_seats"])).fetchone():
                    abort(409, "A booked seat is above this capacity. Choose a higher total.")
                assignments = ",".join(k + "=:" + k for k in values)
                conn.execute(f"UPDATE events SET {assignments} WHERE id=:id", values | {"id":event_id})
            if "total_seats" in values:
                # Keep retired rows for cancelled bookings and possible later expansion.
                conn.executemany("INSERT OR IGNORE INTO seats VALUES (?,?)",
                                 [(event_id, n) for n in range(1, values["total_seats"]+1)])
            if photos is not None:
                conn.execute("DELETE FROM event_images WHERE event_id=?", (event_id,))
                conn.executemany("INSERT INTO event_images VALUES (?,?,?)",
                                 [(event_id, i, photo) for i, photo in enumerate(photos)])
        return jsonify(event_id=event_id), 201 if creating else 200
