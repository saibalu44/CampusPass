import io
import json
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest
import weather


def test_cache(client, monkeypatch):
    event = client.get("/api/events").json["events"][1]
    day = event["date"]
    clock = [100]
    monkeypatch.setattr(weather, "time", Mock(monotonic=lambda: clock[0]))
    def fetch(url, timeout):
        params = parse_qs(urlsplit(url).query)
        assert params == dict(latitude=[str(event["latitude"])], longitude=[str(event["longitude"])],
                              start_date=[day], end_date=[day], timezone=["Asia/Kolkata"],
                              daily=["precipitation_probability_max"])
        assert 0 < timeout <= 5
        return io.BytesIO(json.dumps({"daily":{"time":[day], "precipitation_probability_max":[0]}}).encode())
    mock = Mock(side_effect=fetch)
    monkeypatch.setattr(weather, "urlopen", mock)
    for seconds, calls in [(100, 1), (1899, 1), (1900, 2)]:
        clock[0] = seconds
        assert client.get("/api/events/2/forecast").json == dict(status="available",date=day,rain_probability=0)
        assert mock.call_count == calls


@pytest.mark.parametrize("bad", [TimeoutError(), HTTPError("", 403, "", {}, None), b"{", b"{}",
                                  b'{"daily":{"time":["2000-01-01"],"precipitation_probability_max":[65]}}'])
def test_fallback(client, monkeypatch, bad):
    def fetch(*args, **kwargs):
        if isinstance(bad, Exception):
            raise bad
        return io.BytesIO(bad)
    monkeypatch.setattr(weather, "urlopen", fetch)
    assert client.get("/api/events/2/forecast").json["status"] == "unavailable"
    assert client.post("/api/bookings", json=dict(event_id=2, seat_number=1, attendee_name="Student")).status_code == 201


def test_skip_network(client, monkeypatch):
    assert client.get("/api/events/1/forecast").json["status"] == "indoor"
    initial = weather.today()
    for offset in (-30, 30):
        monkeypatch.setattr(weather, "today", lambda: initial + timedelta(days=offset))
        assert client.get("/api/events/2/forecast").json["status"] == "unavailable"
