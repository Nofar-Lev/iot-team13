"""A stand-in for the service that the weather comes from. The tests never ask a real one.

Its values are the example values the pages always showed (data/demo_data.json): 23 degrees
and partly cloudy, whatever the city.
"""
from server.outside_services import OutsideServiceFailed
from server.widget_values import WidgetValues

THE_WEATHER = {"temperature_celsius": 23.0, "high_celsius": 26.0, "low_celsius": 17.0,
               "condition": "partly_cloudy", "condition_label": "Partly cloudy"}
NO_SUCH_CITY = "Nowhereville"


class TheSameWeatherEverywhere:
    def __init__(self):
        self.asked = []          # every city that was asked about, in order
        self.is_down = False     # the test can take the service away

    def weather_in(self, city):
        self.asked.append(city)
        if self.is_down:
            raise OutsideServiceFailed("the stand-in weather service is down")
        return None if city == NO_SUCH_CITY else dict(THE_WEATHER)


def at_once(work):
    """In place of a thread of its own: the fetch is done before the request is answered."""
    work()


def stand_in_widget_values(clock, device_time_zone="Asia/Jerusalem"):
    return WidgetValues(clock, device_time_zone, weather=TheSameWeatherEverywhere(), run_aside=at_once)
