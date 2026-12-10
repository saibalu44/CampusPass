import io
import json
import smtplib
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import MagicMock

import confirmation
import weather
from test_bookings import auth, create, login
from test_roles import PROGRAM


def admin_client(app):
    assert app.test_cli_runner().invoke(args=["create-admin", "host"], input="1234567890\n1234567890\n").exit_code == 0
    admin = app.test_client()
    admin.post("/api/login", json=dict(username="host", password="1234567890", role="admin"))
    return admin


def test_quota_serializes_across_clients(app, client):
    first = create(client).json
    barrier = Barrier(2)
    def attempt(n):
        with app.test_client() as c:
            login(c)
            barrier.wait(timeout=5)
            response = create(c, seat_number=n)
            return response.status_code, response.json
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(attempt, [2, 3]))
    assert sorted(status for status, _ in results) == [201,409]
    assert next(data for code,data in results if code == 409)["error"] == "ticket_limit"
    assert create(client,event_id=2).status_code == 201
    client.delete("/api/bookings/"+first["reference"], headers=auth(first))
    assert create(client,seat_number=4).status_code == 201


def test_saved_price_email_and_location(app, client, monkeypatch):
    admin = admin_client(app)
    data = {k:v for k,v in PROGRAM.items() if k not in ("latitude","longitude")}
    data["price_paise"] = 12550
    event = admin.post("/api/admin/programs", json=data).json["event_id"]
    assert admin.put(f"/api/admin/programs/{event}",json=data | {"price_paise":-1}).status_code == 400
    assert create(client,event_id=event,expected_price_paise=100).json["error"] == "price_changed"
    smtp = MagicMock()
    monkeypatch.setenv("CAMPUS_MAIL_USER","host@example.org")
    monkeypatch.setenv("CAMPUS_MAIL_PASSWORD","test-fixture")
    monkeypatch.setattr(confirmation.smtplib,"SMTP_SSL",smtp)
    b = create(client,event_id=event,attendee_name="Sai",email="different@example.org").json
    assert b["email_status"] == "accepted"
    mail = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
    body = mail.get_content()
    assert mail["To"] == "student@example.org"
    for item in ["Seat number: 1","Attendee: Sai","Account: student","INR 125.50",b["reference"]]:
        assert item in body
    assert b["management_token"] not in body
    assert admin.put(f"/api/admin/programs/{event}",json=data | {"price_paise":20000}).status_code == 200
    assert client.get("/api/bookings/"+b["reference"],headers=auth(b)).json["price_paise"] == 12550
    smtp.side_effect = smtplib.SMTPException("unavailable")
    result = create(client,event_id=event,seat_number=2)
    assert result.status_code == 201 and result.json["email_status"] == "failed"


def test_legacy_account_adds_email_once(app):
    c = app.test_client()
    creds = dict(username="legacy",password="password12345")
    c.post("/api/register",json=creds)
    c.post("/api/login",json=creds | {"role":"user"})
    assert create(c).json["error"] == "invalid_email"
    assert c.post("/api/account/email",json={"email":"invalid"}).status_code == 400
    assert c.post("/api/account/email",json={"email":"legacy@example.org"}).status_code == 200
    assert c.post("/api/account/email",json={"email":"another@example.org"}).status_code == 409
    assert create(c).json["email_status"] == "unconfigured"


def test_city_weather(monkeypatch):
    day = str(weather.today())
    event = dict(date=day,city_forecast=1,city="Visakhapatnam",setting="Outdoor")
    calls = []
    def fetch(url,timeout):
        calls.append(url)
        if "geocoding-api" in url:
            data = {"results":[{"name":event["city"],"country_code":"IN","latitude":17.7,"longitude":83.3}]}
        else:
            data = {"daily":{"time":[day],"precipitation_probability_max":[22]}}
        return io.BytesIO(json.dumps(data).encode())
    monkeypatch.setattr(weather,"urlopen",fetch)
    service = weather.Forecasts()
    assert service.get(event)["rain_probability"] == 22
    assert service.get(event)["rain_probability"] == 22 and len(calls) == 2
