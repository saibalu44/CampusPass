"""Short-lived forecast cache scoped to one Flask application."""
import json
import time
from datetime import date, datetime
from http.client import HTTPException
from threading import Lock
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo

ZONE = "Asia/Kolkata"


def today():
    return datetime.now(ZoneInfo(ZONE)).date()


class Forecasts:
    def __init__(self):
        self.cache = {}
        self.lock = Lock()

    def get(self, event):
        day = event["date"]
        unavailable = {"status": "unavailable", "date": day}
        if event["setting"] == "Indoor":
            return {"status": "indoor", "date": day}
        if not 0 <= (date.fromisoformat(day) - today()).days < 16:
            return unavailable
        location = event["city"] if event["city_forecast"] else (event["latitude"], event["longitude"])
        key = (location, day, ZONE)
        with self.lock:
            entry = self.cache.get(key)
            if entry and time.monotonic() < entry[0]:
                return entry[1]
        try:
            if event["city_forecast"]:
                query = urlencode(dict(name=location, countryCode="IN", count=5))
                with urlopen("https://geocoding-api.open-meteo.com/v1/search?" + query, timeout=3) as response:
                    matches = json.load(response)["results"]
                match = next((m for m in matches if m["name"].casefold() == location.casefold()
                              and m["country_code"] == "IN"), None)
                if not match:
                    return unavailable
                latitude, longitude = match["latitude"], match["longitude"]
            else:
                latitude, longitude = location
            query = urlencode(dict(latitude=latitude, longitude=longitude, timezone=ZONE,
                                   start_date=day, end_date=day, daily="precipitation_probability_max"))
            with urlopen("https://api.open-meteo.com/v1/forecast?" + query, timeout=3) as response:
                daily = json.load(response)["daily"]
            if daily["time"] != [day]:
                return unavailable
            value = daily["precipitation_probability_max"][0]
            if type(value) not in (int, float) or not 0 <= value <= 100:
                return unavailable
        except (OSError, HTTPException, ValueError, IndexError, KeyError, TypeError):
            return unavailable
        result = dict(status="available", date=day, rain_probability=value)
        with self.lock:
            self.cache[key] = (time.monotonic() + 1800, result)
        return result
