"""The service the weather comes from, with a stand-in for its answers.

These tests say what is asked, and what becomes of each kind of answer. They never ask a real
service: tools/try_the_widget_values.py does that, by hand.
"""
from urllib.parse import parse_qs, urlparse

import pytest

from server.outside_services import OutsideServiceFailed
from server.weather_source import OpenMeteo

HAIFA_IS_HERE = {"results": [{"name": "Haifa", "latitude": 32.81303, "longitude": 34.99928, "country": "Israel"}]}


def the_weather(code=2, is_day=1, now=18.2, high=21.5, low=12.7):
    return {"current": {"temperature_2m": now, "weather_code": code, "is_day": is_day},
            "daily": {"temperature_2m_max": [high], "temperature_2m_min": [low]}}


class PretendService:
    """Answers each address with what the test chose for it, and keeps what it was asked."""

    def __init__(self, **answers):
        self.answers = answers       # a word of the address -> the JSON to answer with
        self.asked = []

    def __call__(self, address):
        self.asked.append(address)
        for word, answer in self.answers.items():
            if word in address:
                if isinstance(answer, Exception):
                    raise answer
                return answer
        raise AssertionError(f"Nobody expected {address}")

    def asked_for(self, word):
        return [parse_qs(urlparse(address).query) for address in self.asked if word in address]


# ---- The weather -------------------------------------------------------------------------------------

def test_the_city_is_found_and_then_its_weather_is_asked_for():
    service = PretendService(geocoding=HAIFA_IS_HERE, forecast=the_weather())
    assert OpenMeteo(service).weather_in("Haifa") == {
        "temperature_celsius": 18.2, "high_celsius": 21.5, "low_celsius": 12.7,
        "condition": "partly_cloudy", "condition_label": "Partly cloudy"}
    assert service.asked_for("geocoding")[0]["name"] == ["Haifa"]
    asked = service.asked_for("forecast")[0]
    assert (asked["latitude"], asked["longitude"]) == (["32.81303"], ["34.99928"])


def test_where_a_city_is_is_asked_only_once():
    service = PretendService(geocoding=HAIFA_IS_HERE, forecast=the_weather())
    weather = OpenMeteo(service)
    weather.weather_in("Haifa"), weather.weather_in("Haifa"), weather.weather_in("Haifa")
    assert len(service.asked_for("geocoding")) == 1 and len(service.asked_for("forecast")) == 3


@pytest.mark.parametrize("answer", [{}, {"results": []}, {"generationtime_ms": 0.4}])
def test_a_name_that_is_no_city_is_said_so_and_its_weather_is_not_asked_for(answer):
    service = PretendService(geocoding=answer)
    assert OpenMeteo(service).weather_in("Qqqzzxx") is None
    assert service.asked_for("forecast") == []


@pytest.mark.parametrize("code, picture, words", [
    (0, "sunny", "Sunny"), (1, "sunny", "Mostly sunny"), (2, "partly_cloudy", "Partly cloudy"), (3, "cloudy", "Cloudy"),
    (45, "cloudy", "Fog"), (53, "rainy", "Drizzle"), (63, "rainy", "Rain"), (65, "rainy", "Heavy rain"),
    (73, "rainy", "Snow"), (81, "rainy", "Showers"), (95, "rainy", "Thunderstorm"),
    (1234, "cloudy", "Cloudy"),          # a code that is not on the list
])
def test_every_sky_is_brought_to_one_of_the_four_pictures_with_its_own_words(code, picture, words):
    weather = OpenMeteo(PretendService(geocoding=HAIFA_IS_HERE, forecast=the_weather(code=code))).weather_in("Haifa")
    assert (weather["condition"], weather["condition_label"]) == (picture, words)


def test_at_night_a_sky_with_no_clouds_is_clear_and_not_sunny():
    weather = OpenMeteo(PretendService(geocoding=HAIFA_IS_HERE, forecast=the_weather(code=0, is_day=0))).weather_in("Haifa")
    assert weather["condition_label"] == "Clear"


@pytest.mark.parametrize("broken", [
    {}, {"current": {}}, {"current": {"temperature_2m": "warm", "weather_code": 2}, "daily": {}},
    {"current": {"temperature_2m": 18, "weather_code": 2}, "daily": {"temperature_2m_max": [], "temperature_2m_min": []}},
])
def test_an_answer_that_is_not_as_expected_is_a_failure_and_not_a_wrong_value(broken):
    with pytest.raises(OutsideServiceFailed):
        OpenMeteo(PretendService(geocoding=HAIFA_IS_HERE, forecast=broken)).weather_in("Haifa")


def test_a_service_that_cannot_be_reached_is_a_failure():
    with pytest.raises(OutsideServiceFailed):
        OpenMeteo(PretendService(geocoding=OutsideServiceFailed("no internet"))).weather_in("Haifa")
