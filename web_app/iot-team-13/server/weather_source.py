"""The weather in a city, from Open-Meteo (open-meteo.com).

It needs no key, and is free for use that is not commercial. Two questions are asked: where
the city is (by its name), and what the weather is there.

What it says about the sky is a number from its own list of 29 ("WMO Weather interpretation
codes", open-meteo.com/en/docs). SKIES below has every one of them, each with the kind of sky
it is and the words for it. A number that is not on the list is not guessed at: the whole
answer is thrown away as one that failed, and the weather that was known before stays.

Whether it is day or night is NOT taken from the answer. It changes while the answer is kept,
so the times of sunrise and sunset come along instead, for today and tomorrow, and whoever
shows the weather works out from the clock which side of sunset it is (widget_values.py).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import urlencode

from .outside_services import GetJson, OutsideServiceFailed, get_json

WHERE_IS_IT = "https://geocoding-api.open-meteo.com/v1/search"
THE_WEATHER_THERE = "https://api.open-meteo.com/v1/forecast"

# The kinds of sky there is a picture for.
CLEAR, PARTLY_CLOUDY, CLOUDY, FOGGY, RAINY, SNOWY, STORMY = (
    "clear", "partly_cloudy", "cloudy", "foggy", "rainy", "snowy", "stormy")

# The service's number for the sky -> (the kind of sky, the words for it by day).
SKIES = {
    0: (CLEAR, "Sunny"), 1: (CLEAR, "Mostly sunny"), 2: (PARTLY_CLOUDY, "Partly cloudy"), 3: (CLOUDY, "Cloudy"),
    45: (FOGGY, "Fog"), 48: (FOGGY, "Fog"),
    51: (RAINY, "Drizzle"), 53: (RAINY, "Drizzle"), 55: (RAINY, "Drizzle"), 56: (RAINY, "Freezing drizzle"),
    57: (RAINY, "Freezing drizzle"),
    61: (RAINY, "Light rain"), 63: (RAINY, "Rain"), 65: (RAINY, "Heavy rain"), 66: (RAINY, "Freezing rain"),
    67: (RAINY, "Freezing rain"),
    71: (SNOWY, "Light snow"), 73: (SNOWY, "Snow"), 75: (SNOWY, "Heavy snow"), 77: (SNOWY, "Snow"),
    80: (RAINY, "Showers"), 81: (RAINY, "Showers"), 82: (RAINY, "Heavy showers"),
    85: (SNOWY, "Snow showers"), 86: (SNOWY, "Snow showers"),
    95: (STORMY, "Thunderstorm"), 96: (STORMY, "Thunderstorm"), 97: (STORMY, "Thunderstorm"), 99: (STORMY, "Thunderstorm"),
}
# At night a sky with no clouds is not "sunny".
WORDS_AT_NIGHT = {"Sunny": "Clear", "Mostly sunny": "Mostly clear"}

NO_SUCH_CITY = None


class OpenMeteo:
    def __init__(self, ask: GetJson = get_json):
        self._ask = ask
        self._where: dict[str, Optional[tuple[float, float]]] = {}    # a city does not move: asked once

    def weather_in(self, city: str) -> Optional[dict[str, Any]]:
        """The weather now, today's high and low in Celsius, and when it is light:

            {"temperature_celsius": 18.2, "high_celsius": 21.5, "low_celsius": 12.7,
             "sky": "partly_cloudy", "words": "Partly cloudy",
             "daylight": [(sunrise, sunset), (tomorrow's sunrise, tomorrow's sunset)]}

        The times of "daylight" are moments in world time. NO_SUCH_CITY if the name is not a
        place that the service knows. Raises OutsideServiceFailed, also for a sky that is not
        on the list."""
        place = self._place_of(city)
        if place is None:
            return NO_SUCH_CITY
        answer = self._ask(THE_WEATHER_THERE + "?" + urlencode({
            "latitude": place[0], "longitude": place[1],
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,sunrise,sunset",
            "forecast_days": 2, "timezone": "auto",
        }))
        try:
            now, days = answer["current"], answer["daily"]
            code = int(now["weather_code"])
            # The service writes sunrise and sunset as the place's own clock shows them.
            the_places_clock = timezone(timedelta(seconds=int(answer["utc_offset_seconds"])))
            daylight = [
                (_moment(sunrise, the_places_clock), _moment(sunset, the_places_clock))
                for sunrise, sunset in zip(days["sunrise"], days["sunset"], strict=True)
            ]
            weather = {
                "temperature_celsius": float(now["temperature_2m"]),
                "high_celsius": float(days["temperature_2m_max"][0]),
                "low_celsius": float(days["temperature_2m_min"][0]),
                "daylight": daylight,
            }
        except (KeyError, IndexError, TypeError, ValueError) as problem:
            raise OutsideServiceFailed(f"The weather service answered in a way that was not expected: {problem!r}") from None
        if code not in SKIES or not daylight:
            raise OutsideServiceFailed(f"The weather service named a sky that is not on our list: {code}")
        weather["sky"], weather["words"] = SKIES[code]
        return weather

    def _place_of(self, city: str) -> Optional[tuple[float, float]]:
        if city not in self._where:
            answer = self._ask(WHERE_IS_IT + "?" + urlencode({"name": city, "count": 1, "language": "en", "format": "json"}))
            try:
                found = (answer.get("results") or [None])[0]
                self._where[city] = (float(found["latitude"]), float(found["longitude"])) if found else None
            except (AttributeError, KeyError, TypeError, ValueError) as problem:
                raise OutsideServiceFailed(f"The service that finds a city answered in a way that was not expected: {problem!r}") from None
        return self._where[city]


def _moment(written: str, the_places_clock: timezone) -> datetime:
    """ "2026-12-24T06:38", as a clock at the place shows it, as a moment in world time."""
    return datetime.fromisoformat(written).replace(tzinfo=the_places_clock).astimezone(timezone.utc)


def is_it_light(daylight: list[tuple[datetime, datetime]], now: datetime) -> bool:
    """Whether the sun is up at this moment, by the sunrises and sunsets that came with the
    weather. Outside every day that is known, it is night."""
    return any(sunrise <= now < sunset for sunrise, sunset in daylight)
