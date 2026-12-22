"""What the widgets of a layout show from the world, as the device gets it with every heartbeat."""
import pytest

from live_channel import save_as_an_editor
from reminder_helpers import ClockTheTestSets
from server.app import create_app
from server.widget_values import WidgetValues
from stand_in_values import NO_SUCH_CITY, THE_WEATHER, TheSameWeatherEverywhere, at_once

NOT_KNOWN_WEATHER = {"temperature_celsius": None, "high_celsius": None, "low_celsius": None,
                     "condition": None, "condition_label": None}


def weather(city, units="celsius"):
    return {"type": "weather", "size": "2x1", "col": 0, "row": 0, "settings": {"city": city, "units": units}}


def layout_of(*screens):
    return {"version": 1, "screens": [{"background": "soft-hills", "widgets": list(widgets)} for widgets in screens]}


class Everything:
    def __init__(self, with_a_source=True):
        self.clock = ClockTheTestSets("2026-12-02 12:15")
        self.weather = TheSameWeatherEverywhere()
        sources = {"weather": self.weather} if with_a_source else {}
        self.values = WidgetValues(self.clock, "Asia/Jerusalem", run_aside=at_once, **sources)

    def of(self, *screens):
        return self.values.for_layout(layout_of(*screens))


@pytest.fixture
def it():
    return Everything()


def test_a_weather_widget_gets_the_weather_of_its_city(it):
    assert it.of([weather("Haifa")]) == {
        "weather": [{"city": "Haifa", "found": True, "as_of": "2026-12-02T12:15:00", **THE_WEATHER}]}


def test_a_layout_without_such_widgets_needs_nothing(it):
    clock = {"type": "clock", "size": "4x2", "col": 0, "row": 0, "settings": {"format": "24h", "show_seconds": False}}
    assert it.of([clock]) == {"weather": []}
    assert it.weather.asked == []


def test_the_same_city_on_two_screens_is_one_entry_and_one_question(it):
    values = it.of([weather("Haifa")], [weather("Haifa", "fahrenheit"), weather("Tel Aviv")])
    assert [entry["city"] for entry in values["weather"]] == ["Haifa", "Tel Aviv"]
    assert it.weather.asked == ["Haifa", "Tel Aviv"]


def test_temperatures_are_in_celsius_whatever_the_widget_is_set_to(it):
    assert it.of([weather("Haifa", "fahrenheit")])["weather"][0]["temperature_celsius"] == 23.0


def test_a_city_that_the_service_does_not_know_is_said_so(it):
    assert it.of([weather(NO_SUCH_CITY)])["weather"] == [
        {"city": NO_SUCH_CITY, "found": False, "as_of": "2026-12-02T12:15:00", **NOT_KNOWN_WEATHER}]


def test_without_a_source_the_weather_is_not_known():
    values = Everything(with_a_source=False).of([weather("Haifa")])
    assert values["weather"] == [{"city": "Haifa", "found": None, "as_of": None, **NOT_KNOWN_WEATHER}]


def test_the_weather_is_asked_for_again_after_a_quarter_of_an_hour_and_not_before(it):
    for minutes in range(0, 15, 2):
        it.clock.set(f"2026-12-02 12:{15 + minutes}")
        it.of([weather("Haifa")])
    assert it.weather.asked == ["Haifa"]
    it.clock.set("2026-12-02 12:30")
    it.of([weather("Haifa")])
    assert it.weather.asked == ["Haifa", "Haifa"]


def test_when_the_service_is_down_the_last_weather_stays_with_its_time_until_it_is_too_old(it):
    it.of([weather("Haifa")])
    it.weather.is_down = True
    it.clock.set("2026-12-02 14:00")
    assert it.of([weather("Haifa")])["weather"][0] == {"city": "Haifa", "found": True, "as_of": "2026-12-02T12:15:00", **THE_WEATHER}
    it.clock.set("2026-12-02 15:15")          # three hours old
    assert it.of([weather("Haifa")])["weather"][0] == {"city": "Haifa", "found": None, "as_of": None, **NOT_KNOWN_WEATHER}


@pytest.mark.parametrize("layout", [None, "a layout", {}, {"screens": "none"}, {"screens": [None, {"widgets": [None, {"type": "weather"}]}]},
                                    {"screens": [{"widgets": [{"type": "weather", "settings": {"city": 7}}]}]}])
def test_something_that_is_not_a_layout_needs_nothing(it, layout):
    assert it.values.for_layout(layout) == {"weather": []}


# ---- In the answer to a heartbeat -------------------------------------------------------------------------

def test_every_heartbeat_carries_the_weather_of_the_saved_layout(config):
    clock = ClockTheTestSets("2026-12-02 12:15")
    values = WidgetValues(clock, "Asia/Jerusalem", weather=TheSameWeatherEverywhere(), run_aside=at_once)
    client = create_app(config, clock=clock, widget_values=values).test_client()

    first = client.post("/api/device/heartbeat").get_json()["widget_values"]
    assert first == {"weather": [{"city": "Haifa", "found": True, "as_of": "2026-12-02T12:15:00", **THE_WEATHER}]}
    assert client.post("/api/device/heartbeat").get_json()["widget_values"] == first      # and the next one too


def test_a_server_that_was_not_told_to_fetch_asks_nobody_and_says_not_known(config):
    assert config.fetch_widget_values is False       # so that no test asks a real service by accident
    values = create_app(config).test_client().post("/api/device/heartbeat").get_json()["widget_values"]
    assert values["weather"] == [{"city": "Haifa", "found": None, "as_of": None, **NOT_KNOWN_WEATHER}]


def test_the_values_follow_the_layout_that_is_saved(config, one_clock_layout):
    clock = ClockTheTestSets("2026-12-02 12:15")
    values = WidgetValues(clock, "Asia/Jerusalem", weather=TheSameWeatherEverywhere(), run_aside=at_once)
    app = create_app(config, clock=clock, widget_values=values)
    client = app.test_client()
    one_clock_layout["screens"][0]["widgets"].append(weather("Tel Aviv") | {"col": 4})
    save_as_an_editor(app, one_clock_layout)
    assert [entry["city"] for entry in client.post("/api/device/heartbeat").get_json()["widget_values"]["weather"]] == ["Tel Aviv"]
