import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
import weather
from app import create_app

BOOK = {"attendee_name": "  O'Brien సాయి  ", "event_id": 1, "seat_number": 1}


def create(client, **changes):
    return client.post("/api/bookings", json=BOOK | changes)


def auth(b):
    return {"Authorization": "Bearer " + b["management_token"]}


def login(client):
    assert client.post("/api/login", json=dict(username="student", password="sample-pass-123", role="user")).status_code == 200


def test_seed_booking_and_restart(client, config, monkeypatch):
    events = client.get("/api/events").json
    indoor, outdoor = events["events"]
    assert [indoor["setting"], outdoor["setting"]] == ["Indoor", "Outdoor"]
    initial = weather.today()
    assert outdoor["date"] == str(initial + timedelta(days=2))
    for event in (indoor, outdoor):
        seats = client.get(f"/api/events/{event['id']}/seats").json["seats"]
        assert seats == [{"available": True, "seat_number": i} for i in range(1, 6)]
    result = create(client)
    assert result.status_code == 201
    b = result.json
    monkeypatch.setattr(weather, "today", lambda: initial + timedelta(days=30))
    restarted = create_app(config).test_client()
    login(restarted)
    assert restarted.get("/api/events").json == events
    view = restarted.get("/api/bookings/" + b["reference"], headers=auth(b)).json
    assert view["status"] == "active" and view["attendee_name"] == BOOK["attendee_name"].strip()
    assert "management_token" not in view
    assert not restarted.get("/api/events/1/seats").json["seats"][0]["available"]
    for endpoint in ("/api/events", "/api/events/1/seats"):
        body = restarted.get(endpoint).get_data(as_text=True)
        assert all(v not in body for v in ("attendee_name", b["reference"], b["management_token"], "token_hash"))


@pytest.mark.parametrize("changes", [
    {"attendee_name": ""}, {"attendee_name": " "}, {"attendee_name": "x"*81},
    {"attendee_name": 123}, {"event_id": True}, {"seat_number": 1.5},
    {"seat_number": 0}, {"seat_number": 6}, {"seat_number": "1"}, {"event_id": 2**80},
])
def test_invalid(client, changes):
    assert create(client, **changes).status_code == 400


def test_invalid_body_and_events(client):
    for body in ("{", "null", "[]", "{}"):
        assert client.post("/api/bookings", data=body, content_type="application/json").status_code == 400
    assert client.post("/api/bookings", data="bad").status_code == 415
    assert create(client, event_id=555).status_code == 404
    for suffix in ("seats", "forecast"):
        assert client.get("/api/events/555/" + suffix).status_code == 404


def test_management_and_release(client, config):
    first = create(client).json
    path = "/api/bookings/" + first["reference"]
    assert create(client).status_code == 409
    other = create(client, event_id=2).json
    for method in (client.get, client.delete):
        assert method(path).status_code == 401
        for token in ("wrong", other["management_token"]):
            assert method(path, headers={"Authorization":"Bearer " + token}).status_code == 404
    assert client.delete(path, headers=auth(first)).json["status"] == "cancelled"
    new = create(client)
    assert new.status_code == 201
    assert client.delete(path, headers=auth(first)).json["status"] == "cancelled"
    after = create_app(config).test_client()
    login(after)
    assert after.get(path, headers=auth(first)).json["status"] == "cancelled"
    assert after.get("/api/bookings/" + new.json["reference"], headers=auth(new.json)).json["status"] == "active"


def test_simultaneous_requests(app, config, client):
    barrier = Barrier(2)
    def attempt():
        with app.test_client() as client:
            login(client)
            barrier.wait(timeout=5)
            return create(client).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(attempt) for _ in range(2)]
        assert sorted(j.result() for j in jobs) == [201, 409]
    with sqlite3.connect(config["DATABASE"]) as db:
        assert db.execute("""SELECT count(*) FROM bookings WHERE event_id=1 AND
            seat_number=1 AND cancelled_at IS NULL""").fetchone()[0] == 1
