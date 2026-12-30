"""Stand-ins for the services that the widgets' values come from. The tests never ask a real one.

Their values are the example values the pages always showed (data/demo_data.json): 23 degrees
and partly cloudy, whatever the city, and the same rates every day. The sun of the stand-in
rises at six in the morning and sets at six in the evening, where the device is.
"""
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from server.outside_services import OutsideServiceFailed
from server.widget_values import WidgetValues

# What a widget is given for a city, in the daytime, while the weather is fresh.
THE_WEATHER = {"temperature_celsius": 23.0, "high_celsius": 26.0, "low_celsius": 17.0,
               "condition": "partly_cloudy", "condition_label": "Partly cloudy"}
# And as the weather service's part of the server hands it on (server/weather_source.py).
THE_SKY = {"temperature_celsius": 23.0, "high_celsius": 26.0, "low_celsius": 17.0,
           "sky": "partly_cloudy", "words": "Partly cloudy"}
WHERE_THE_DEVICE_IS = ZoneInfo("Asia/Jerusalem")
SUNRISE_HOUR, SUNSET_HOUR = 6, 18
A_DAY_OF_THE_TESTS = datetime(2026, 12, 2, 10, 15, tzinfo=timezone.utc)
NO_SUCH_CITY = "Nowhereville"
# For this city the weather service does not answer at all.
CITY_THAT_CANNOT_BE_CHECKED = "Unreachable"
# For this one it does not answer the first time, and does after that.
CITY_THAT_COMES_BACK = "Comeback"
# And for this one it takes its time, so that a page can be seen waiting.
SLOW_CITY = "Slowville"
SLOW_CITY_TAKES_SECONDS = 1.5
WORTH_IN_DOLLARS = {"USD": 1.0, "EUR": 1.08, "GBP": 1.27, "ILS": 0.27}


class TheSameWeatherEverywhere:
    def __init__(self, clock=None):
        """clock: the moment it is now, for "today's sunrise". Left out, it is the day most
        tests are set on, 2 December 2026."""
        self._clock = clock or (lambda: A_DAY_OF_THE_TESTS)
        self.asked = []          # every city that was asked about, in order
        self.is_down = False     # the test can take the service away
        self.sky = dict(THE_SKY)  # the test can change the weather: it.weather.sky["sky"] = "clear"
        self.names_a_sky_nobody_knows = False

    def _daylight(self):
        """Today's and tomorrow's sunrise and sunset where the device is, as moments in world time."""
        today = self._clock().astimezone(WHERE_THE_DEVICE_IS).date()
        days = [today, today + timedelta(days=1)]
        at = lambda day, hour: datetime(day.year, day.month, day.day, hour, tzinfo=WHERE_THE_DEVICE_IS).astimezone(timezone.utc)  # noqa: E731
        return [(at(day, SUNRISE_HOUR), at(day, SUNSET_HOUR)) for day in days]

    def weather_in(self, city):
        self.asked.append(city)
        if self.is_down or city == CITY_THAT_CANNOT_BE_CHECKED:
            raise OutsideServiceFailed("the stand-in weather service is down")
        if city == CITY_THAT_COMES_BACK and self.asked.count(city) == 1:
            raise OutsideServiceFailed("the stand-in weather service is down, this once")
        if self.names_a_sky_nobody_knows:
            raise OutsideServiceFailed("The weather service named a sky that is not on our list: 1234")
        if city == SLOW_CITY:
            time.sleep(SLOW_CITY_TAKES_SECONDS)
        return None if city == NO_SUCH_CITY else {**self.sky, "daylight": self._daylight()}


class TheSameRatesAlways:
    def __init__(self):
        self.asked = []          # every pair that was asked about, in order
        self.is_down = False

    def rate(self, from_currency, to_currency):
        self.asked.append((from_currency, to_currency))
        if self.is_down:
            raise OutsideServiceFailed("the stand-in exchange rates service is down")
        return round(WORTH_IN_DOLLARS[from_currency] / WORTH_IN_DOLLARS[to_currency], 4)


def at_once(work):
    """In place of a thread of its own: the fetch is done before the request is answered."""
    work()


def stand_in_widget_values(clock, device_time_zone="Asia/Jerusalem"):
    return WidgetValues(clock, device_time_zone, weather=TheSameWeatherEverywhere(clock),
                        exchange_rates=TheSameRatesAlways(), run_aside=at_once)
