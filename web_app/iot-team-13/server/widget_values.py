"""What the widgets show that comes from the world: the weather, and an exchange rate.

The server knows from the layout what the device needs: which cities, and which pairs of
currencies. It fetches each from a service on the internet when it sees fit, keeps it
(value_keeper.py), and between fetches hands out the last value it has. The device gets all
of it with the answer to every heartbeat, and never asks such a service itself.

    {
      "weather": [
        {"city": "Haifa", "found": true, "as_of": "2026-12-22T17:45:00",
         "temperature_celsius": 18.2, "high_celsius": 21.5, "low_celsius": 12.7,
         "condition": "partly_cloudy", "condition_label": "Partly cloudy"}
      ],
      "exchange_rates": [{"from": "USD", "to": "ILS", "as_of": "2026-12-22T09:00:00", "rate": 3.35}]
    }

One entry for each thing the layout asks for. A widget finds its entry by what it is set to:
the city, or the two currencies. A value that is not known is null, and the widget shows "--": nothing was fetched
yet, the service does not answer and what was kept is too old, or there is no source for it.
"found" is false when the service knows no such city.

A city's entry also says, in "state", which of four things is true of it. An editor needs
all four, to accept a city only when it is one, and to say why when it does not:

    "found"             these are its values
    "not_found"         the weather service was asked, and knows no city of this name
    "checking"          the first answer is on its way: ask again in a moment
    "could_not_check"   the weather service does not answer, so nobody knows

The sky ("condition", the name of a picture, and "condition_label", its words)

    The weather that is kept says what kind of sky it is, and when the sun rises and sets. It
    does not say "day" or "night": that is worked out from the clock with every answer, so a
    sun is never shown at night or a moon by day, however old the weather is.

    The last good answer is          picture                   words          temperatures
    less than 3 hours old            its sky, by day or night  its sky's      as they were
    3 hours to a day old             the same                  "Uncertain"    null
    a day old or more, or there      "unknown"                 "Unknown"      null
    was none in the first 10 seconds
    still on its way (10 seconds)    "loading"                 "Loading..."   null

    The weather does not change by a lot in a few hours, so for three hours it is shown as it
    is. After that the sky is still a fair guess, and the widget says that it is one; a number
    of hours ago is not, and looks as certain as a fresh one. After a day it is no guess.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from .local_time import in_device_time
from .value_keeper import Kept, RunAside, ValueKeeper, in_a_thread_of_its_own
from .weather_source import CLEAR, PARTLY_CLOUDY, WORDS_AT_NIGHT, is_it_light

# The weather is asked for again when it is this old.
WEATHER_IS_FRESH_FOR = timedelta(minutes=15)
# From this age on, the sky is a guess and the temperatures are not shown.
WEATHER_IS_UNCERTAIN_AFTER = timedelta(hours=3)
# From this age on, it is no guess any more.
WEATHER_IS_UNKNOWN_AFTER = timedelta(days=1)
# How long the first answer for a city may be on its way before the weather is "unknown".
THE_FIRST_ANSWER_MAY_TAKE = timedelta(seconds=10)
# The bank sets a rate once on a working day, and none at the weekend: Friday's rate is still
# the rate on Monday morning.
A_RATE_IS_FRESH_FOR, A_RATE_IS_TOO_OLD_AFTER = timedelta(hours=1), timedelta(days=4)

NOT_KNOWN_WEATHER = {"temperature_celsius": None, "high_celsius": None, "low_celsius": None,
                     "condition": None, "condition_label": None}
FOUND, NOT_FOUND, CHECKING, COULD_NOT_CHECK = "found", "not_found", "checking", "could_not_check"

# The pictures that are not a sky.
LOADING, UNKNOWN = "loading", "unknown"
# The picture of each kind of sky. Two kinds look different at night; the rest have one picture.
PICTURES_BY_DAY_AND_NIGHT = {CLEAR: ("sunny", "clear_night"), PARTLY_CLOUDY: ("partly_cloudy", "partly_cloudy_night")}


_STILL_LOADING = {"state": CHECKING, "condition": LOADING, "condition_label": "Loading..."}
_NOBODY_KNOWS = {"state": COULD_NOT_CHECK, "condition": UNKNOWN, "condition_label": "Unknown"}


class WidgetValues:
    def __init__(self, clock: Callable[[], datetime], device_time_zone: str, weather: Any = None,
                 exchange_rates: Any = None, run_aside: RunAside = in_a_thread_of_its_own):
        """clock: the moment it is now, in world time.
        weather: has weather_in(city). exchange_rates: has rate(from, to). Each may be left
        out: its values are then not known.
        run_aside: how a fetch is run beside the request. The tests run it when they say."""
        self._device_time_zone = device_time_zone
        self._clock = clock

        def keeper(fetch: Optional[Callable[[Any], Any]], fresh_for: timedelta, too_old_after: timedelta):
            if fetch is None:
                return None
            return ValueKeeper(fetch, clock, fresh_for, too_old_after, run_aside=run_aside)

        self._weather = keeper(weather and weather.weather_in, WEATHER_IS_FRESH_FOR, WEATHER_IS_UNKNOWN_AFTER)
        self._rates = keeper(exchange_rates and (lambda pair: exchange_rates.rate(*pair)),
                             A_RATE_IS_FRESH_FOR, A_RATE_IS_TOO_OLD_AFTER)

    def for_layout(self, layout: Any) -> dict[str, list[dict[str, Any]]]:
        """The values for every widget of the layout, each thing once. Answers at once."""
        return self.of(_cities_of(layout), _pairs_of(layout))

    def try_again(self, cities: list[str]) -> None:
        """A person asked to have these cities checked again now. It changes something only
        for a city whose last check failed because the weather service did not answer."""
        if self._weather:
            for city in cities:
                self._weather.try_again_now(city)

    def of(self, cities: list[str], pairs: list[tuple[str, str]]) -> dict[str, list[dict[str, Any]]]:
        """The values for these cities and pairs of currencies. Answers at once."""
        return {
            "weather": [self._weather_in(city) for city in cities],
            "exchange_rates": [self._rate(*pair) for pair in pairs],
        }

    def _weather_in(self, city: str) -> dict[str, Any]:
        kept = self._weather.latest(city) if self._weather else None
        now = self._clock()
        if kept is None:
            return {"city": city, "found": None, "as_of": None, **NOT_KNOWN_WEATHER,
                    **(_STILL_LOADING if self._is_the_first_answer_on_its_way(city, now) else _NOBODY_KNOWS)}
        if kept.value is None:    # the service knows no such city
            return {"city": city, "found": False, "state": NOT_FOUND, "as_of": self._as_of(kept), **NOT_KNOWN_WEATHER,
                    "condition": UNKNOWN, "condition_label": "City not found"}

        weather = kept.value
        is_light = is_it_light(weather["daylight"], now)
        by_day, by_night = PICTURES_BY_DAY_AND_NIGHT.get(weather["sky"], (weather["sky"], weather["sky"]))
        entry = {"city": city, "found": True, "state": FOUND, "as_of": self._as_of(kept),
                 "condition": by_day if is_light else by_night}
        if now - kept.fetched_at >= WEATHER_IS_UNCERTAIN_AFTER:
            # Hours old: the sky is still a fair guess, and the numbers are not.
            return {**entry, "temperature_celsius": None, "high_celsius": None, "low_celsius": None,
                    "condition_label": "Uncertain"}
        words = weather["words"] if is_light else WORDS_AT_NIGHT.get(weather["words"], weather["words"])
        return {**entry, "temperature_celsius": weather["temperature_celsius"], "high_celsius": weather["high_celsius"],
                "low_celsius": weather["low_celsius"], "condition_label": words}

    def _is_the_first_answer_on_its_way(self, city: str, now: datetime) -> bool:
        """Whether a city with no weather yet may still get its first one any moment: it was
        asked for less than ten seconds ago, and the try has not failed."""
        if self._weather is None or self._weather.could_not_fetch(city):
            return False
        asked_at = self._weather.first_asked_at(city)
        return asked_at is not None and now - asked_at < THE_FIRST_ANSWER_MAY_TAKE

    def _rate(self, from_currency: str, to_currency: str) -> dict[str, Any]:
        kept = self._rates.latest((from_currency, to_currency)) if self._rates else None
        return {"from": from_currency, "to": to_currency, "as_of": self._as_of(kept) if kept else None,
                "rate": kept.value if kept else None}

    def _as_of(self, kept: Kept) -> str:
        """When the value was fetched, as the device's clock would show it."""
        return in_device_time(kept.fetched_at, self._device_time_zone).isoformat(timespec="seconds")


def _widgets_of(layout: Any) -> list[dict[str, Any]]:
    """Every widget of a layout that has settings. A layout that is not shaped like one has none."""
    found = []
    screens = layout.get("screens") if isinstance(layout, dict) else None
    for screen in screens if isinstance(screens, list) else []:
        widgets = screen.get("widgets") if isinstance(screen, dict) else None
        for widget in widgets if isinstance(widgets, list) else []:
            if isinstance(widget, dict) and isinstance(widget.get("settings"), dict):
                found.append(widget)
    return found


def _cities_of(layout: Any) -> list[str]:
    """The cities of a layout's weather widgets, each once, in the order they come in."""
    cities: list[str] = []
    for widget in _widgets_of(layout):
        city = widget["settings"].get("city")
        if widget.get("type") == "weather" and isinstance(city, str) and city not in cities:
            cities.append(city)
    return cities


def _pairs_of(layout: Any) -> list[tuple[str, str]]:
    """The pairs of currencies of a layout's exchange rate widgets, each once, in the order they come in."""
    pairs: list[tuple[str, str]] = []
    for widget in _widgets_of(layout):
        pair = (widget["settings"].get("from"), widget["settings"].get("to"))
        if widget.get("type") == "exchange_rate" and all(isinstance(currency, str) for currency in pair) and pair not in pairs:
            pairs.append(pair)
    return pairs

