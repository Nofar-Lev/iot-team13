"""What the widgets of a layout show from the world, as the device gets it with every heartbeat."""
import pytest

from live_channel import save_as_an_editor
from reminder_helpers import ClockTheTestSets
from server.app import create_app
from server.widget_values import WidgetValues
from stand_in_values import NO_SUCH_CITY, THE_WEATHER, TheSameRatesAlways, TheSameWeatherEverywhere, at_once

NOT_KNOWN_WEATHER = {"temperature_celsius": None, "high_celsius": None, "low_celsius": None,
                     "condition": None, "condition_label": None}


def weather(city, units="celsius"):
    return {"type": "weather", "size": "2x1", "col": 0, "row": 0, "settings": {"city": city, "units": units}}


def rate(from_currency, to_currency):
    return {"type": "exchange_rate", "size": "2x1", "col": 2, "row": 0, "settings": {"from": from_currency, "to": to_currency}}


def layout_of(*screens):
    return {"version": 1, "screens": [{"background": "soft-hills", "widgets": list(widgets)} for widgets in screens]}


class Everything:
    def __init__(self, with_a_source=True):
        self.clock = ClockTheTestSets("2026-12-02 12:15")
        self.weather, self.rates = TheSameWeatherEverywhere(), TheSameRatesAlways()
        sources = {"weather": self.weather, "exchange_rates": self.rates} if with_a_source else {}
        self.values = WidgetValues(self.clock, "Asia/Jerusalem", run_aside=at_once, **sources)

    def of(self, *screens):
        return self.values.for_layout(layout_of(*screens))


@pytest.fixture
def it():
    return Everything()


def test_a_weather_widget_gets_the_weather_of_its_city(it):
    assert it.of([weather("Haifa")]) == {
        "weather": [{"city": "Haifa", "found": True, "state": "found", "as_of": "2026-12-02T12:15:00", **THE_WEATHER}],
        "exchange_rates": []}


def test_an_exchange_rate_widget_gets_the_rate_of_its_two_currencies(it):
    assert it.of([rate("USD", "ILS")]) == {
        "weather": [],
        "exchange_rates": [{"from": "USD", "to": "ILS", "as_of": "2026-12-02T12:15:00", "rate": 3.7037}]}


def test_the_same_pair_on_two_screens_is_one_entry_and_one_question(it):
    values = it.of([rate("USD", "ILS"), rate("EUR", "ILS")], [rate("USD", "ILS")])
    assert [(entry["from"], entry["to"]) for entry in values["exchange_rates"]] == [("USD", "ILS"), ("EUR", "ILS")]
    assert it.rates.asked == [("USD", "ILS"), ("EUR", "ILS")]


def test_the_two_directions_of_a_pair_are_two_rates(it):
    values = it.of([rate("USD", "EUR"), rate("EUR", "USD")])
    assert [entry["rate"] for entry in values["exchange_rates"]] == [0.9259, 1.08]


def test_a_rate_is_asked_for_again_after_an_hour_and_not_before(it):
    for minute in (15, 30, 45, 59):
        it.clock.set(f"2026-12-02 12:{minute}")
        it.of([rate("USD", "ILS")])
    it.clock.set("2026-12-02 13:14")
    it.of([rate("USD", "ILS")])
    assert it.rates.asked == [("USD", "ILS")]
    it.clock.set("2026-12-02 13:15")
    it.of([rate("USD", "ILS")])
    assert it.rates.asked == [("USD", "ILS")] * 2


def test_a_rate_lasts_over_the_weekend_and_not_for_ever(it):
    """The bank sets none on a Saturday or a Sunday: Friday's is still the rate on Monday."""
    it.of([rate("USD", "ILS")])
    it.rates.is_down = True
    it.clock.set("2026-12-05 12:15")          # three days later
    assert it.of([rate("USD", "ILS")])["exchange_rates"][0]["rate"] == 3.7037
    it.clock.set("2026-12-06 12:15")          # four days: too old to be true
    assert it.of([rate("USD", "ILS")])["exchange_rates"] == [{"from": "USD", "to": "ILS", "as_of": None, "rate": None}]


def test_a_layout_without_such_widgets_needs_nothing(it):
    clock = {"type": "clock", "size": "4x2", "col": 0, "row": 0, "settings": {"format": "24h", "show_seconds": False}}
    assert it.of([clock]) == {"weather": [], "exchange_rates": []}
    assert it.weather.asked == [] and it.rates.asked == []


def test_the_same_city_on_two_screens_is_one_entry_and_one_question(it):
    values = it.of([weather("Haifa")], [weather("Haifa", "fahrenheit"), weather("Tel Aviv")])
    assert [entry["city"] for entry in values["weather"]] == ["Haifa", "Tel Aviv"]
    assert it.weather.asked == ["Haifa", "Tel Aviv"]


def test_temperatures_are_in_celsius_whatever_the_widget_is_set_to(it):
    assert it.of([weather("Haifa", "fahrenheit")])["weather"][0]["temperature_celsius"] == 23.0


def test_a_city_that_the_service_does_not_know_is_said_so(it):
    assert it.of([weather(NO_SUCH_CITY)])["weather"] == [
        {"city": NO_SUCH_CITY, "found": False, "state": "not_found", "as_of": "2026-12-02T12:15:00", **NOT_KNOWN_WEATHER}]


def test_without_a_source_nothing_is_known():
    values = Everything(with_a_source=False).of([weather("Haifa"), rate("USD", "ILS")])
    assert values["weather"] == [{"city": "Haifa", "found": None, "state": "could_not_check", "as_of": None, **NOT_KNOWN_WEATHER}]
    assert values["exchange_rates"] == [{"from": "USD", "to": "ILS", "as_of": None, "rate": None}]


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
    assert it.of([weather("Haifa")])["weather"][0] == {"city": "Haifa", "found": True, "state": "found", "as_of": "2026-12-02T12:15:00", **THE_WEATHER}
    it.clock.set("2026-12-02 15:15")          # three hours old
    assert it.of([weather("Haifa")])["weather"][0] == {"city": "Haifa", "found": None, "state": "could_not_check", "as_of": None, **NOT_KNOWN_WEATHER}


# ---- Which of four things is true of a city ------------------------------------------------------------

def state_of(values, city="Haifa"):
    return values.for_layout(layout_of([weather(city)]))["weather"][0]["state"]


def test_a_city_is_being_checked_until_the_fetch_comes_back():
    clock, waiting = ClockTheTestSets("2026-12-02 12:15"), []
    values = WidgetValues(clock, "Asia/Jerusalem", weather=TheSameWeatherEverywhere(), run_aside=waiting.append)
    assert state_of(values) == "checking"
    assert state_of(values) == "checking"          # and still, while nothing came back
    waiting.pop()()                                # the fetch comes back
    assert state_of(values) == "found"


def test_a_city_that_the_service_does_not_know_is_not_found(it):
    assert state_of(it.values, NO_SUCH_CITY) == "not_found"


def test_when_the_service_does_not_answer_the_city_could_not_be_checked(it):
    it.weather.is_down = True
    assert state_of(it.values) == "could_not_check"
    it.clock.set("2026-12-02 12:16")               # it is tried again after a minute
    it.weather.is_down = False
    assert state_of(it.values) == "found"


def test_a_city_that_was_found_stays_found_while_the_service_is_down(it):
    assert state_of(it.values) == "found"
    it.weather.is_down = True
    it.clock.set("2026-12-02 13:00")
    assert state_of(it.values) == "found"          # its weather is 45 minutes old, and still handed out


def test_with_no_source_nobody_can_check():
    assert state_of(Everything(with_a_source=False).values) == "could_not_check"


@pytest.mark.parametrize("layout", [None, "a layout", {}, {"screens": "none"}, {"screens": [None, {"widgets": [None, {"type": "weather"}]}]},
                                    {"screens": [{"widgets": [{"type": "weather", "settings": {"city": 7}}]}]},
                                    {"screens": [{"widgets": [{"type": "exchange_rate", "settings": {"from": "USD"}}]}]}])
def test_something_that_is_not_a_layout_needs_nothing(it, layout):
    assert it.values.for_layout(layout) == {"weather": [], "exchange_rates": []}


# ---- In the answer to a heartbeat -------------------------------------------------------------------------

def test_every_heartbeat_carries_the_values_of_the_saved_layout(config):
    clock = ClockTheTestSets("2026-12-02 12:15")
    values = WidgetValues(clock, "Asia/Jerusalem", weather=TheSameWeatherEverywhere(),
                          exchange_rates=TheSameRatesAlways(), run_aside=at_once)
    client = create_app(config, clock=clock, widget_values=values).test_client()

    first = client.post("/api/device/heartbeat").get_json()["widget_values"]
    assert first == {
        "weather": [{"city": "Haifa", "found": True, "state": "found", "as_of": "2026-12-02T12:15:00", **THE_WEATHER}],
        "exchange_rates": [{"from": "USD", "to": "ILS", "as_of": "2026-12-02T12:15:00", "rate": 3.7037}]}
    assert client.post("/api/device/heartbeat").get_json()["widget_values"] == first      # and the next one too


def test_a_server_that_was_not_told_to_fetch_asks_nobody_and_says_not_known(config):
    assert config.fetch_widget_values is False       # so that no test asks a real service by accident
    values = create_app(config).test_client().post("/api/device/heartbeat").get_json()["widget_values"]
    assert values["weather"] == [{"city": "Haifa", "found": None, "state": "could_not_check", "as_of": None, **NOT_KNOWN_WEATHER}]
    assert values["exchange_rates"] == [{"from": "USD", "to": "ILS", "as_of": None, "rate": None}]


def test_the_values_follow_the_layout_that_is_saved(config, one_clock_layout):
    clock = ClockTheTestSets("2026-12-02 12:15")
    values = WidgetValues(clock, "Asia/Jerusalem", weather=TheSameWeatherEverywhere(), run_aside=at_once)
    app = create_app(config, clock=clock, widget_values=values)
    client = app.test_client()
    one_clock_layout["screens"][0]["widgets"].append(weather("Tel Aviv") | {"col": 4})
    save_as_an_editor(app, one_clock_layout)
    assert [entry["city"] for entry in client.post("/api/device/heartbeat").get_json()["widget_values"]["weather"]] == ["Tel Aviv"]
