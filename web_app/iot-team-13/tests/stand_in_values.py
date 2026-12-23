"""Stand-ins for the services that the widgets' values come from. The tests never ask a real one.

Their values are the example values the pages always showed (data/demo_data.json): 23 degrees
and partly cloudy, whatever the city, and the same rates every day.
"""
import time

from server.outside_services import OutsideServiceFailed
from server.widget_values import WidgetValues

THE_WEATHER = {"temperature_celsius": 23.0, "high_celsius": 26.0, "low_celsius": 17.0,
               "condition": "partly_cloudy", "condition_label": "Partly cloudy"}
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
    def __init__(self):
        self.asked = []          # every city that was asked about, in order
        self.is_down = False     # the test can take the service away

    def weather_in(self, city):
        self.asked.append(city)
        if self.is_down or city == CITY_THAT_CANNOT_BE_CHECKED:
            raise OutsideServiceFailed("the stand-in weather service is down")
        if city == CITY_THAT_COMES_BACK and self.asked.count(city) == 1:
            raise OutsideServiceFailed("the stand-in weather service is down, this once")
        if city == SLOW_CITY:
            time.sleep(SLOW_CITY_TAKES_SECONDS)
        return None if city == NO_SUCH_CITY else dict(THE_WEATHER)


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
    return WidgetValues(clock, device_time_zone, weather=TheSameWeatherEverywhere(),
                        exchange_rates=TheSameRatesAlways(), run_aside=at_once)
