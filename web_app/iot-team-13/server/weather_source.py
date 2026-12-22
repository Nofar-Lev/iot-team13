"""The weather in a city, from Open-Meteo (open-meteo.com).

It needs no key, and is free for use that is not commercial. Two questions are asked: where
the city is (by its name), and what the weather is there.

What it says about the sky is a number, of the World Meteorological Organization's list. The
widgets have a picture for four skies, so each number is brought to one of those, with a word
or two that say what it really is ("Fog", "Snow").
"""
from __future__ import annotations

from typing import Any, Optional
from urllib.parse import urlencode

from .outside_services import GetJson, OutsideServiceFailed, get_json

WHERE_IS_IT = "https://geocoding-api.open-meteo.com/v1/search"
THE_WEATHER_THERE = "https://api.open-meteo.com/v1/forecast"

# The pictures there are (static/js/common/icons.js, and on the device).
SUNNY, PARTLY_CLOUDY, CLOUDY, RAINY = "sunny", "partly_cloudy", "cloudy", "rainy"

# The code of the sky -> (the nearest picture, the words). Snow, fog and a storm have no
# picture of their own yet.
SKIES = {
    0: (SUNNY, "Sunny"), 1: (SUNNY, "Mostly sunny"), 2: (PARTLY_CLOUDY, "Partly cloudy"), 3: (CLOUDY, "Cloudy"),
    45: (CLOUDY, "Fog"), 48: (CLOUDY, "Fog"),
    51: (RAINY, "Drizzle"), 53: (RAINY, "Drizzle"), 55: (RAINY, "Drizzle"), 56: (RAINY, "Drizzle"), 57: (RAINY, "Drizzle"),
    61: (RAINY, "Light rain"), 63: (RAINY, "Rain"), 65: (RAINY, "Heavy rain"), 66: (RAINY, "Freezing rain"),
    67: (RAINY, "Freezing rain"),
    71: (RAINY, "Light snow"), 73: (RAINY, "Snow"), 75: (RAINY, "Heavy snow"), 77: (RAINY, "Snow"),
    80: (RAINY, "Showers"), 81: (RAINY, "Showers"), 82: (RAINY, "Heavy showers"),
    85: (RAINY, "Snow showers"), 86: (RAINY, "Snow showers"),
    95: (RAINY, "Thunderstorm"), 96: (RAINY, "Thunderstorm"), 99: (RAINY, "Thunderstorm"),
}
# At night the sky with no clouds is not "sunny" in words. Its picture is the same for now.
AT_NIGHT = {"Sunny": "Clear", "Mostly sunny": "Mostly clear"}

NO_SUCH_CITY = None


class OpenMeteo:
    def __init__(self, ask: GetJson = get_json):
        self._ask = ask
        self._where: dict[str, Optional[tuple[float, float]]] = {}    # a city does not move: asked once

    def weather_in(self, city: str) -> Optional[dict[str, Any]]:
        """The weather now and today's high and low, in Celsius. NO_SUCH_CITY if the name is
        not a place that the service knows. Raises OutsideServiceFailed."""
        place = self._place_of(city)
        if place is None:
            return NO_SUCH_CITY
        answer = self._ask(THE_WEATHER_THERE + "?" + urlencode({
            "latitude": place[0], "longitude": place[1],
            "current": "temperature_2m,weather_code,is_day",
            "daily": "temperature_2m_max,temperature_2m_min",
            "forecast_days": 1, "timezone": "auto",
        }))
        try:
            now, today = answer["current"], answer["daily"]
            picture, words = SKIES.get(int(now["weather_code"]), (CLOUDY, "Cloudy"))
            if not now.get("is_day", 1):
                words = AT_NIGHT.get(words, words)
            return {
                "temperature_celsius": float(now["temperature_2m"]),
                "high_celsius": float(today["temperature_2m_max"][0]),
                "low_celsius": float(today["temperature_2m_min"][0]),
                "condition": picture,
                "condition_label": words,
            }
        except (KeyError, IndexError, TypeError, ValueError) as problem:
            raise OutsideServiceFailed(f"The weather service answered in a way that was not expected: {problem!r}") from None

    def _place_of(self, city: str) -> Optional[tuple[float, float]]:
        if city not in self._where:
            answer = self._ask(WHERE_IS_IT + "?" + urlencode({"name": city, "count": 1, "language": "en", "format": "json"}))
            try:
                found = (answer.get("results") or [None])[0]
                self._where[city] = (float(found["latitude"]), float(found["longitude"])) if found else None
            except (AttributeError, KeyError, TypeError, ValueError) as problem:
                raise OutsideServiceFailed(f"The service that finds a city answered in a way that was not expected: {problem!r}") from None
        return self._where[city]
