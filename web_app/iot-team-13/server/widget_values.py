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
    "checking"          it is being fetched right now: ask again in a moment
    "could_not_check"   the weather service does not answer, so nobody knows

Temperatures are in Celsius. A widget that is set to Fahrenheit turns them itself.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from .local_time import in_device_time
from .value_keeper import Kept, RunAside, ValueKeeper, in_a_thread_of_its_own

# How long a value is good for, and when it is too old to show.
WEATHER_IS_FRESH_FOR, WEATHER_IS_TOO_OLD_AFTER = timedelta(minutes=15), timedelta(hours=3)
# The bank sets a rate once on a working day, and none at the weekend: Friday's rate is still
# the rate on Monday morning.
A_RATE_IS_FRESH_FOR, A_RATE_IS_TOO_OLD_AFTER = timedelta(hours=1), timedelta(days=4)

NOT_KNOWN_WEATHER = {"temperature_celsius": None, "high_celsius": None, "low_celsius": None,
                     "condition": None, "condition_label": None}
FOUND, NOT_FOUND, CHECKING, COULD_NOT_CHECK = "found", "not_found", "checking", "could_not_check"


class WidgetValues:
    def __init__(self, clock: Callable[[], datetime], device_time_zone: str, weather: Any = None,
                 exchange_rates: Any = None, run_aside: RunAside = in_a_thread_of_its_own):
        """clock: the moment it is now, in world time.
        weather: has weather_in(city). exchange_rates: has rate(from, to). Each may be left
        out: its values are then not known.
        run_aside: how a fetch is run beside the request. The tests run it when they say."""
        self._device_time_zone = device_time_zone

        def keeper(fetch: Optional[Callable[[Any], Any]], fresh_for: timedelta, too_old_after: timedelta):
            if fetch is None:
                return None
            return ValueKeeper(fetch, clock, fresh_for, too_old_after, run_aside=run_aside)

        self._weather = keeper(weather and weather.weather_in, WEATHER_IS_FRESH_FOR, WEATHER_IS_TOO_OLD_AFTER)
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
        if kept is None:
            # With no source at all, nobody will ever know: that is "could not check" too.
            is_on_its_way = self._weather is not None and not self._weather.could_not_fetch(city)
            return {"city": city, "found": None, "state": CHECKING if is_on_its_way else COULD_NOT_CHECK,
                    "as_of": None, **NOT_KNOWN_WEATHER}
        if kept.value is None:    # the service knows no such city
            return {"city": city, "found": False, "state": NOT_FOUND, "as_of": self._as_of(kept), **NOT_KNOWN_WEATHER}
        return {"city": city, "found": True, "state": FOUND, "as_of": self._as_of(kept), **kept.value}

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

