"""The service the weather comes from, with a stand-in for its answers.

These tests say what is asked, and what becomes of each kind of answer. They never ask the
real service: tools/try_the_widget_values.py does that, by hand.
"""
from datetime import datetime, timezone

import pytest

from pretend_service import PretendService
from server.outside_services import OutsideServiceFailed
from server.weather_source import SKIES, OpenMeteo, is_it_light

HAIFA_IS_HERE = {"results": [{"name": "Haifa", "latitude": 32.81303, "longitude": 34.99928, "country": "Israel"}]}

# Every sky the service can name: the list on its own page ("WMO Weather interpretation codes",
# open-meteo.com/en/docs, read on 24 December 2026), each with the kind of sky it is for us.
THE_SERVICES_LIST = {
    0: "clear", 1: "clear", 2: "partly_cloudy", 3: "cloudy",
    45: "foggy", 48: "foggy",
    51: "rainy", 53: "rainy", 55: "rainy", 56: "rainy", 57: "rainy",
    61: "rainy", 63: "rainy", 65: "rainy", 66: "rainy", 67: "rainy",
    71: "snowy", 73: "snowy", 75: "snowy", 77: "snowy",
    80: "rainy", 81: "rainy", 82: "rainy",
    85: "snowy", 86: "snowy",
    95: "stormy", 96: "stormy", 97: "stormy", 99: "stormy",
}


def the_weather(code=2, now=18.2, high=21.5, low=12.7):
    """An answer as the service gives it for a place two hours ahead of world time."""
    return {
        "utc_offset_seconds": 7200,
        "current": {"temperature_2m": now, "weather_code": code},
        "daily": {"temperature_2m_max": [high, 20.0], "temperature_2m_min": [low, 11.0],
                  "sunrise": ["2026-12-24T06:39", "2026-12-25T06:40"], "sunset": ["2026-12-24T16:39", "2026-12-25T16:39"]},
    }


def weather_for(code):
    return OpenMeteo(PretendService(geocoding=HAIFA_IS_HERE, forecast=the_weather(code=code))).weather_in("Haifa")


def at(hours, minutes=0, day=24):
    return datetime(2026, 12, day, hours, minutes, tzinfo=timezone.utc)


def test_the_city_is_found_and_then_its_weather_is_asked_for():
    service = PretendService(geocoding=HAIFA_IS_HERE, forecast=the_weather())
    assert OpenMeteo(service).weather_in("Haifa") == {
        "temperature_celsius": 18.2, "high_celsius": 21.5, "low_celsius": 12.7,
        "sky": "partly_cloudy", "words": "Partly cloudy",
        # The place's clock is two hours ahead: 06:39 there is 04:39 in world time.
        "daylight": [(at(4, 39), at(14, 39)), (at(4, 40, day=25), at(14, 39, day=25))],
    }
    assert service.asked_for("geocoding")[0]["name"] == ["Haifa"]
    asked = service.asked_for("forecast")[0]
    assert (asked["latitude"], asked["longitude"]) == (["32.81303"], ["34.99928"])
    assert asked["daily"] == ["temperature_2m_max,temperature_2m_min,sunrise,sunset"] and asked["forecast_days"] == ["2"]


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


# ---- Every sky has its kind ---------------------------------------------------------------------------

def test_our_table_has_every_sky_on_the_services_list_and_no_other():
    assert {code: kind for code, (kind, _) in SKIES.items()} == THE_SERVICES_LIST


@pytest.mark.parametrize("code", sorted(THE_SERVICES_LIST))
def test_every_sky_of_the_list_gives_its_kind_and_words(code):
    weather = weather_for(code)
    assert weather["sky"] == THE_SERVICES_LIST[code]
    assert weather["words"] and weather["words"][0].isupper()


@pytest.mark.parametrize("code, words", [
    (0, "Sunny"), (1, "Mostly sunny"), (2, "Partly cloudy"), (3, "Cloudy"), (45, "Fog"), (53, "Drizzle"),
    (63, "Rain"), (65, "Heavy rain"), (67, "Freezing rain"), (73, "Snow"), (81, "Showers"), (86, "Snow showers"),
    (95, "Thunderstorm"), (97, "Thunderstorm"), (99, "Thunderstorm"),
])
def test_skies_that_share_a_picture_keep_their_own_words(code, words):
    assert weather_for(code)["words"] == words


@pytest.mark.parametrize("code", [4, 50, 98, 100, 1234, -1])
def test_a_sky_that_is_not_on_the_list_is_no_answer_at_all(code):
    """Not the nearest picture, and not a guess: the whole answer is thrown away, and whoever
    keeps the weather goes on with the last one that was understood."""
    with pytest.raises(OutsideServiceFailed, match=f"not on our list: {code}"):
        weather_for(code)


# ---- Day and night -------------------------------------------------------------------------------------

def test_it_is_light_between_sunrise_and_sunset_and_dark_outside():
    daylight = weather_for(2)["daylight"]             # light from 04:39 to 14:39, world time
    assert not is_it_light(daylight, at(4, 38))
    assert is_it_light(daylight, at(4, 39))           # the minute of the sunrise is day
    assert is_it_light(daylight, at(12))
    assert is_it_light(daylight, at(14, 38))
    assert not is_it_light(daylight, at(14, 39))      # the minute of the sunset is night
    assert not is_it_light(daylight, at(23))


def test_tomorrows_sunrise_is_known_too_and_after_that_it_is_night():
    daylight = weather_for(2)["daylight"]
    assert not is_it_light(daylight, at(2, day=25))   # the small hours of tomorrow
    assert is_it_light(daylight, at(9, day=25))       # tomorrow by day
    assert not is_it_light(daylight, at(9, day=26))   # past everything that is known: night


# ---- Answers that are not as expected ------------------------------------------------------------------

def broken(**changes):
    answer = the_weather()
    for part, value in changes.items():
        if value is None:
            del answer[part]
        else:
            answer[part] = value
    return answer


@pytest.mark.parametrize("answer", [
    {}, broken(current={}), broken(utc_offset_seconds=None), broken(daily={}),
    broken(current={"temperature_2m": "warm", "weather_code": 2}),
    broken(daily={"temperature_2m_max": [], "temperature_2m_min": [], "sunrise": [], "sunset": []}),
    broken(daily={"temperature_2m_max": [21.5], "temperature_2m_min": [12.7], "sunrise": ["2026-12-24T06:39"], "sunset": []}),
    broken(daily={"temperature_2m_max": [21.5], "temperature_2m_min": [12.7], "sunrise": ["soon"], "sunset": ["later"]}),
])
def test_an_answer_that_is_not_as_expected_is_a_failure_and_not_a_wrong_value(answer):
    with pytest.raises(OutsideServiceFailed):
        OpenMeteo(PretendService(geocoding=HAIFA_IS_HERE, forecast=answer)).weather_in("Haifa")


def test_a_service_that_cannot_be_reached_is_a_failure():
    with pytest.raises(OutsideServiceFailed):
        OpenMeteo(PretendService(geocoding=OutsideServiceFailed("no internet"))).weather_in("Haifa")
