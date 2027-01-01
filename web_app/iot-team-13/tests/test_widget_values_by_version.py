"""The widgets' values have a version, and a device that says which one it has gets only the
version with a heartbeat.

Why: the answer to a heartbeat has to stay short. With the values in every answer it was
about 1,800 bytes for a display with six cities, and the device's program was restarted by
its watchdog every minute or two while reading it (Documentation/the_device_glitches.md).
With the version alone it is the same few hundred bytes whatever is on the display, and the
device fetches the values from an address of their own, when its version is another one.

A device with a program from before the versions says none. It gets the values with the
heartbeat, as it always did.
"""
from datetime import timedelta

import pytest

from live_channel import save_as_an_editor
from reminder_helpers import ClockTheTestSets
from server.app import create_app
from server import device_answers
from server.device_answers import version_of, widget_values_for_the_device
from server.widget_values import (
    A_RATE_IS_TOO_OLD_AFTER, WEATHER_IS_UNCERTAIN_AFTER, WEATHER_IS_UNKNOWN_AFTER, WidgetValues,
)
from stand_in_values import NO_SUCH_CITY, TheSameRatesAlways, TheSameWeatherEverywhere, at_once

SIX_CITIES = ["Haifa", "Tel Aviv", "Eilat", "Jerusalem", "Nesher", "Modiin"]
FOUR_PAIRS = [("USD", "ILS"), ("EUR", "ILS"), ("GBP", "USD"), ("EUR", "USD")]


def weather(city, col, row):
    return {"type": "weather", "size": "2x1", "col": col, "row": row, "settings": {"city": city, "units": "celsius"}}


def rate(pair, col, row):
    return {"type": "exchange_rate", "size": "2x1", "col": col, "row": row, "settings": {"from": pair[0], "to": pair[1]}}


def a_full_display():
    """Six weather widgets and four exchange rates, on two screens: the display on which the
    device's restarts were counted."""
    places = [(col, row) for row in range(4) for col in (0, 2, 4)]
    first = [weather(city, *places[at]) for at, city in enumerate(SIX_CITIES)]
    second = [rate(pair, *places[at]) for at, pair in enumerate(FOUR_PAIRS)]
    return {"version": 1, "grid": {"columns": 6, "rows": 4},
            "screens": [{"background": "calm-sea", "widgets": first}, {"background": "soft-hills", "widgets": second}]}


class Server:
    def __init__(self, config, layout=None):
        self.clock = ClockTheTestSets("2026-12-02 12:15")
        self.weather, self.rates = TheSameWeatherEverywhere(self.clock), TheSameRatesAlways()
        values = WidgetValues(self.clock, "Asia/Jerusalem", weather=self.weather, exchange_rates=self.rates,
                              run_aside=at_once)
        self.app = create_app(config, clock=self.clock, widget_values=values)
        self.client = self.app.test_client()
        if layout is not None:
            self.save(layout)

    def save(self, layout):
        status, answer = save_as_an_editor(self.app, layout)["save"]
        assert status == 200, answer

    def heartbeat(self, **has):
        return self.client.post("/api/device/heartbeat", json={"has": has})

    def version_in_a_heartbeat(self):
        return self.heartbeat(widget_values_version=None).get_json()["widget_values"]["version"]

    def the_values(self):
        answer = self.client.get("/api/device/widget-values")
        assert answer.status_code == 200
        return answer.get_json()

    def later(self, **how_much):
        """The clock moves on. The test's clock is set as the device's clock would show it."""
        self.clock.set((self.clock.device_time() + timedelta(**how_much)).isoformat(sep=" "))


@pytest.fixture
def server(config):
    return Server(config)


# ---- A device that says a version gets only the version -----------------------------------------------------

def test_a_device_that_says_its_version_gets_only_the_version(server):
    answer = server.heartbeat(widget_values_version="what-it-has").get_json()
    assert list(answer["widget_values"]) == ["version"]
    assert isinstance(answer["widget_values"]["version"], str) and answer["widget_values"]["version"]


def test_a_device_that_has_none_yet_says_so_with_null_and_gets_only_the_version_too(server):
    assert list(server.heartbeat(widget_values_version=None).get_json()["widget_values"]) == ["version"]


def test_the_rest_of_the_heartbeats_answer_is_as_it_was(server):
    with_version = server.heartbeat(widget_values_version=None).get_json()
    without = server.heartbeat().get_json()
    del with_version["widget_values"], without["widget_values"]
    assert with_version == without


def test_the_answer_is_short_however_much_is_on_the_display(config):
    """The whole point: one network packet carries some 1,400 bytes, and the answer has to
    arrive in one."""
    full = Server(config, a_full_display())
    by_version = full.heartbeat(widget_values_version=None)
    as_before = full.heartbeat()
    assert len(as_before.get_data()) > 1400, "this display is one whose values do not fit in a packet"
    assert len(by_version.get_data()) < 500

    empty = Server(config, {**a_full_display(), "screens": [{"background": "calm-sea", "widgets": []}]})
    assert abs(len(empty.heartbeat(widget_values_version=None).get_data()) - len(by_version.get_data())) < 10


# ---- A device that says no version is answered as before ----------------------------------------------------

def test_a_device_that_says_no_version_gets_the_values_with_the_heartbeat_as_before(server):
    values = server.heartbeat(layout_revision=0).get_json()["widget_values"]
    assert set(values) == {"weather", "exchange_rates"}
    assert values["weather"][0]["city"] == "Haifa" and values["weather"][0]["temperature_celsius"] == 23.0
    assert "as_of" in values["weather"][0], "exactly what it got before, with nothing taken out"


def test_an_empty_heartbeat_gets_the_values_too(server):
    assert set(server.client.post("/api/device/heartbeat").get_json()["widget_values"]) == {"weather", "exchange_rates"}


# ---- The address of the values ---------------------------------------------------------------------------

def test_the_values_are_at_an_address_of_their_own_with_the_version_the_heartbeat_names(server):
    values = server.the_values()
    assert values["version"] == server.version_in_a_heartbeat()
    assert values["weather"] == [{"city": "Haifa", "condition": "partly_cloudy", "condition_label": "Partly cloudy",
                                  "temperature_celsius": 23.0, "high_celsius": 26.0, "low_celsius": 17.0}]
    assert values["exchange_rates"] == [{"from": "USD", "to": "ILS", "rate": 3.7037}]


def test_the_device_gets_what_it_shows_and_nothing_else(server):
    values = server.the_values()
    assert set(values) == {"version", "weather", "exchange_rates", "when_out_of_step"}
    for entry in values["weather"]:
        assert set(entry) == {"city", "condition", "condition_label", "temperature_celsius", "high_celsius", "low_celsius"}
    for entry in values["exchange_rates"]:
        assert set(entry) == {"from", "to", "rate"}


def test_a_city_that_is_not_found_and_a_rate_that_is_not_known_are_there_like_any_other(config):
    layout = a_full_display()
    layout["screens"][0]["widgets"] = [weather(NO_SUCH_CITY, 0, 0)]
    server = Server(config, layout)
    server.rates.is_down = True
    server.later(days=5)
    values = server.the_values()
    assert values["weather"] == [{"city": NO_SUCH_CITY, "condition": "unknown", "condition_label": "City not found",
                                  "temperature_celsius": None, "high_celsius": None, "low_celsius": None}]
    assert all(entry["rate"] is None for entry in values["exchange_rates"])


# ---- The version is of the data, not of the time ------------------------------------------------------------

def test_the_same_values_fetched_again_keep_their_version(server):
    before = server.version_in_a_heartbeat()
    asked_before = len(server.weather.asked)
    server.later(minutes=20)                       # the weather is fetched again: the same weather
    assert server.version_in_a_heartbeat() == before
    assert len(server.weather.asked) > asked_before, "it really was fetched again"


def test_asking_twice_gives_the_same_version(server):
    assert server.version_in_a_heartbeat() == server.version_in_a_heartbeat() == server.the_values()["version"]


def test_another_temperature_is_another_version(server):
    before = server.version_in_a_heartbeat()
    server.weather.sky["temperature_celsius"] = 24.0
    server.later(minutes=20)
    assert server.version_in_a_heartbeat() != before
    assert server.the_values()["weather"][0]["temperature_celsius"] == 24.0


def test_another_sky_is_another_version(server):
    before = server.version_in_a_heartbeat()
    server.weather.sky["sky"], server.weather.sky["words"] = "rainy", "Light rain"
    server.later(minutes=20)
    assert server.version_in_a_heartbeat() != before


def test_another_rate_is_another_version(server):
    before = server.version_in_a_heartbeat()
    server.rates.rate = lambda from_currency, to_currency: 3.5
    server.later(hours=2)
    assert server.version_in_a_heartbeat() != before


def test_nightfall_is_another_version_because_the_picture_is_another_one(server):
    before = server.version_in_a_heartbeat()
    assert server.the_values()["weather"][0]["condition"] == "partly_cloudy"
    server.later(hours=7)                          # past six in the evening, where the device is
    assert server.the_values()["weather"][0]["condition"] == "partly_cloudy_night"
    assert server.version_in_a_heartbeat() != before


def test_weather_that_grew_old_is_another_version_because_the_widget_shows_something_else(server):
    before = server.version_in_a_heartbeat()
    server.weather.is_down = True
    server.later(hours=4)
    assert server.the_values()["weather"][0]["condition_label"] == "Uncertain"
    assert server.version_in_a_heartbeat() != before


def test_another_city_on_the_display_is_another_version(server, config):
    before = server.version_in_a_heartbeat()
    layout = a_full_display()
    layout["screens"][0]["widgets"] = [weather("Eilat", 0, 0)]
    server.save(layout)
    assert server.version_in_a_heartbeat() != before
    assert [entry["city"] for entry in server.the_values()["weather"]] == ["Eilat"]


def test_the_version_is_short_and_made_of_plain_letters_and_digits(server):
    version = server.version_in_a_heartbeat()
    assert len(version) == 12 and version.isalnum() and version.isascii()


def test_the_version_does_not_depend_on_the_order_of_the_names_inside_an_entry():
    one = {"weather": [{"city": "Haifa", "condition": "sunny"}], "exchange_rates": []}
    other = {"exchange_rates": [], "weather": [{"condition": "sunny", "city": "Haifa"}]}
    assert version_of(one) == version_of(other)


def test_when_the_value_was_fetched_is_not_part_of_what_the_device_gets():
    values = {"weather": [{"city": "Haifa", "found": True, "state": "found", "as_of": "2026-12-02T12:15:00",
                           "condition": "sunny", "condition_label": "Sunny", "temperature_celsius": 23.0,
                           "high_celsius": 26.0, "low_celsius": 17.0}],
              "exchange_rates": [{"from": "USD", "to": "ILS", "as_of": "2026-12-02T12:15:00", "rate": 3.7}]}
    later = {"weather": [{**values["weather"][0], "as_of": "2026-12-02T12:30:00"}],
             "exchange_rates": [{**values["exchange_rates"][0], "as_of": "2026-12-02T13:15:00"}]}
    assert widget_values_for_the_device(values) == widget_values_for_the_device(later)
    assert "as_of" not in str(widget_values_for_the_device(values))


# ---- For how long a value may be shown by a device that is out of step ------------------------------------
#
# A device that has no connection, or was only just switched on, shows what it kept. It counts
# by itself from the last heartbeat at which its version was the server's. The two lengths of
# time for the weather, and the one for a rate, are the server's own rule, handed over with
# the values so that the rule is written in one place.

def test_the_values_come_with_how_long_they_may_be_shown_out_of_step(server):
    assert server.the_values()["when_out_of_step"] == {
        "weather_uncertain_after_seconds": 3 * 60 * 60,
        "weather_unknown_after_seconds": 24 * 60 * 60,
        "rate_unknown_after_seconds": 4 * 24 * 60 * 60,
    }


def test_they_are_the_servers_own_rule_for_a_value_that_grew_old(server):
    lengths = server.the_values()["when_out_of_step"]
    assert lengths["weather_uncertain_after_seconds"] == WEATHER_IS_UNCERTAIN_AFTER.total_seconds()
    assert lengths["weather_unknown_after_seconds"] == WEATHER_IS_UNKNOWN_AFTER.total_seconds()
    assert lengths["rate_unknown_after_seconds"] == A_RATE_IS_TOO_OLD_AFTER.total_seconds()


def test_they_are_whole_numbers_of_seconds(server):
    for seconds in server.the_values()["when_out_of_step"].values():
        assert isinstance(seconds, int) and not isinstance(seconds, bool) and seconds > 0


def test_uncertain_comes_before_unknown(server):
    lengths = server.the_values()["when_out_of_step"]
    assert lengths["weather_uncertain_after_seconds"] < lengths["weather_unknown_after_seconds"]


def test_a_heartbeat_does_not_carry_them(server):
    answer = server.heartbeat(widget_values_version=None).get_json()
    assert answer["widget_values"] == {"version": server.the_values()["version"]}


def test_when_the_rule_changes_the_version_changes_so_every_device_fetches_again(server, monkeypatch):
    before = server.the_values()["version"]
    monkeypatch.setattr(device_answers, "WEATHER_IS_UNCERTAIN_AFTER", timedelta(hours=2))
    after = server.the_values()
    assert after["when_out_of_step"]["weather_uncertain_after_seconds"] == 2 * 60 * 60
    assert after["version"] != before
    assert server.version_in_a_heartbeat() == after["version"]       # and the heartbeat names the new one


# ---- What a device may say ---------------------------------------------------------------------------------

@pytest.mark.parametrize("not_a_version", [12, True, "", "x" * 41, ["abc"], {"version": "abc"}])
def test_a_version_that_cannot_be_one_is_refused_with_a_sentence(server, not_a_version):
    answer = server.heartbeat(widget_values_version=not_a_version)
    assert answer.status_code == 400
    assert "widget_values_version" in answer.get_json()["errors"][0]


def test_a_version_the_server_never_gave_is_no_mistake(server):
    """The values changed since, or the server was started again: the device simply has an old one."""
    assert server.heartbeat(widget_values_version="000000000000").status_code == 200
