import sqlite3
from app import create_app

PROGRAM = dict(title="Robotics Day", description="Student robots on stage", college="Coastal College",
               venue="Innovation Hall", address="Gate 2", city="Visakhapatnam", date="2027-03-05",
               setting="Indoor", chief_guest="A. Rao", guest_details="Professor of Robotics",
               latitude=17.7, longitude=83.3)

def test_roles_and_edit(app, client):
    anonymous = app.test_client()
    assert anonymous.post("/api/admin/programs", json=PROGRAM).status_code == 401
    assert anonymous.post("/api/bookings", json={}).status_code == 401
    assert anonymous.post("/api/register", json=dict(username="intruder",password="1234567890",role="admin")).status_code == 400
    assert client.post("/api/admin/programs", json=PROGRAM).status_code == 403
    assert client.put("/api/admin/programs/1", json=PROGRAM).status_code == 403
    credentials = dict(username="organizer",password="1234567890")
    assert app.test_cli_runner().invoke(args=["create-admin","organizer"],input="1234567890\n1234567890\n").exit_code == 0
    assert anonymous.post("/api/login", json=credentials | {"role":"user"}).status_code == 401
    assert anonymous.post("/api/login", json=credentials | {"role":"admin"}).status_code == 200
    assert b"Manage programs" in anonymous.get("/").data
    assert anonymous.post("/api/bookings", json={}).status_code == 403
    assert anonymous.post("/api/admin/programs", json=PROGRAM | {"college":""}).status_code == 400
    response = anonymous.post("/api/admin/programs", json=PROGRAM)
    assert response.status_code == 201
    event = response.json["event_id"]
    seats = client.get(f"/api/events/{event}/seats").json["seats"]
    assert len(seats) == 5 and all(s["available"] for s in seats)
    ticket = client.post("/api/bookings", json=dict(event_id=event,seat_number=1,attendee_name="Student")).json
    updated = PROGRAM | {"address":"Gate 3", "chief_guest":"M. Devi"}
    assert anonymous.put(f"/api/admin/programs/{event}", json=updated).status_code == 200
    assert client.get("/api/events").json["events"][-1] == updated | {"id":event, "total_seats":5, "image_count":0,"price_paise":0,"city_forecast":0}
    assert not client.get(f"/api/events/{event}/seats").json["seats"][0]["available"]
    assert anonymous.post("/api/logout", json={}).status_code == 200
    assert anonymous.put(f"/api/admin/programs/{event}", json=updated).status_code == 401
    other = dict(username="other",password="abcdefghijk")
    anonymous.post("/api/register", json=other)
    anonymous.post("/api/login", json=other | {"role":"user"})
    for method in (anonymous.get, anonymous.delete):
        assert method("/api/bookings/"+ticket["reference"], headers={"Authorization":"Bearer "+ticket["management_token"]}).status_code == 404

def test_old_database_migration(tmp_path):
    from hashlib import sha256
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.executescript("""
        CREATE TABLE events(id INTEGER PRIMARY KEY,title,description,venue,city,date,setting,latitude,longitude);
        CREATE TABLE seats(event_id INTEGER,seat_number INTEGER, PRIMARY KEY(event_id,seat_number));
        CREATE TABLE bookings(reference TEXT PRIMARY KEY, token_hash,event_id,seat_number,attendee_name,cancelled_at);
        INSERT INTO events VALUES(1,'Legacy','Sample','Hall','Vizag','2026-12-01','Indoor',17,83);
        INSERT INTO seats VALUES(1,1);
        """)
        db.execute("INSERT INTO bookings VALUES('legacy',?,1,1,'Student',NULL)", (sha256(b"oldtoken").hexdigest(),))
    client = create_app({"DATABASE":str(path)}).test_client()
    login = dict(username="legacyuser", password="abcdefghijk")
    client.post("/api/register",json=login)
    client.post("/api/login",json=login | {"role":"user"})
    assert client.get("/api/events").json["events"][0]["title"] == "Legacy"
    assert client.get("/api/bookings/legacy", headers={"Authorization":"Bearer oldtoken"}).json["status"] == "active"
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT owner_id FROM bookings").fetchone()[0] is not None
