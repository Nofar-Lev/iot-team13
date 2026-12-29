"""The address at which a web page gets the values of the widgets it shows."""
import pytest

from reminder_helpers import ClockTheTestSets
from server.app import create_app
from server.widget_values import WidgetValues
from stand_in_values import (
    CITY_THAT_CANNOT_BE_CHECKED, CITY_THAT_COMES_BACK, NO_SUCH_CITY, THE_WEATHER, TheSameWeatherEverywhere, stand_in_widget_values,
)

NOT_KNOWN_WEATHER = {"temperature_celsius": None, "high_celsius": None, "low_celsius": None}
NOT_FOUND = {**NOT_KNOWN_WEATHER, "condition": "unknown", "condition_label": "City not found"}
NOBODY_KNOWS = {**NOT_KNOWN_WEATHER, "condition": "unknown", "condition_label": "Unknown"}


@pytest.fixture
def client(config):
    clock = ClockTheTestSets("2026-12-02 12:15")
    return create_app(config, clock=clock, widget_values=stand_in_widget_values(clock)).test_client()


def test_a_page_asks_for_the_cities_and_the_rates_that_it_shows(client):
    answer = client.get("/api/widget-values?city=Haifa&city=Tel+Aviv&rate=USD-ILS&rate=EUR-USD")
    assert answer.status_code == 200
    assert answer.headers["Cache-Control"] == "no-store"
    assert answer.get_json() == {
        "weather": [
            {"city": "Haifa", "found": True, "state": "found", "as_of": "2026-12-02T12:15:00", **THE_WEATHER},
            {"city": "Tel Aviv", "found": True, "state": "found", "as_of": "2026-12-02T12:15:00", **THE_WEATHER},
        ],
        "exchange_rates": [
            {"from": "USD", "to": "ILS", "as_of": "2026-12-02T12:15:00", "rate": 3.7037},
            {"from": "EUR", "to": "USD", "as_of": "2026-12-02T12:15:00", "rate": 1.08},
        ],
        "ask_again_in_seconds": 60,
    }


def test_it_can_be_a_city_that_is_in_no_saved_layout(client):
    """An editor shows the weather of a city while it is being chosen."""
    assert client.get("/api/widget-values?city=Reykjavik").get_json()["weather"][0]["found"] is True


def test_asking_for_nothing_gives_nothing(client):
    assert client.get("/api/widget-values").get_json() == {"weather": [], "exchange_rates": [], "ask_again_in_seconds": 60}


def test_the_same_thing_asked_twice_is_answered_once(client):
    answer = client.get("/api/widget-values?city=Haifa&city=Haifa&rate=USD-ILS&rate=USD-ILS").get_json()
    assert len(answer["weather"]) == 1 and len(answer["exchange_rates"]) == 1


def test_a_city_that_is_not_found_is_said_so_and_is_no_reason_to_hurry(client):
    answer = client.get(f"/api/widget-values?city={NO_SUCH_CITY}").get_json()
    assert answer["weather"] == [{"city": NO_SUCH_CITY, "found": False, "state": "not_found", "as_of": "2026-12-02T12:15:00", **NOT_FOUND}]
    assert answer["ask_again_in_seconds"] == 60


def test_while_a_city_is_being_checked_the_page_is_told_to_come_back_soon(config):
    clock, waiting = ClockTheTestSets("2026-12-02 12:15"), []
    values = WidgetValues(clock, "Asia/Jerusalem", weather=TheSameWeatherEverywhere(), run_aside=waiting.append)
    client = create_app(config, clock=clock, widget_values=values).test_client()

    answer = client.get("/api/widget-values?city=Haifa").get_json()
    assert (answer["weather"][0]["state"], answer["ask_again_in_seconds"]) == ("checking", 2)
    waiting.pop()()                                # the fetch comes back
    answer = client.get("/api/widget-values?city=Haifa").get_json()
    assert (answer["weather"][0]["state"], answer["ask_again_in_seconds"]) == ("found", 60)


def test_a_city_that_could_not_be_checked_is_told_apart_from_one_that_is_not_found(client):
    answer = client.get(f"/api/widget-values?city={CITY_THAT_CANNOT_BE_CHECKED}&city={NO_SUCH_CITY}").get_json()
    assert [entry["state"] for entry in answer["weather"]] == ["could_not_check", "not_found"]
    assert [entry["found"] for entry in answer["weather"]] == [None, False]
    # The service is tried again after a minute: the page looks in more often than usual.
    assert answer["ask_again_in_seconds"] == 15


def test_try_again_has_the_weather_service_asked_now_and_not_after_a_minute(client):
    address = f"/api/widget-values?city={CITY_THAT_COMES_BACK}"
    assert client.get(address).get_json()["weather"][0]["state"] == "could_not_check"
    assert client.get(address).get_json()["weather"][0]["state"] == "could_not_check"      # asking alone changes nothing
    assert client.get(address + "&try_again=1").get_json()["weather"][0]["state"] == "found"


def test_try_again_while_the_service_is_still_down_says_so_again(client):
    address = f"/api/widget-values?city={CITY_THAT_CANNOT_BE_CHECKED}&try_again=1"
    assert client.get(address).get_json()["weather"][0]["state"] == "could_not_check"
    assert client.get(address).get_json()["weather"][0]["state"] == "could_not_check"


def test_a_server_with_no_source_says_that_it_could_not_check(config):
    answer = create_app(config).test_client().get("/api/widget-values?city=Haifa&rate=USD-ILS").get_json()
    assert answer["weather"][0]["state"] == "could_not_check" and answer["exchange_rates"][0]["rate"] is None
    assert answer["ask_again_in_seconds"] == 15


@pytest.mark.parametrize("asked, words", [
    ("city=", "A city is a name"),                                   # an empty name
    ("city=%20%20", "A city is a name"),
    ("city=" + "x" * 25, "A city is a name"),                        # longer than the widget's box takes
    ("city=%D7%97%D7%99%D7%A4%D7%94", "A city is a name"),           # Hebrew: the display could not show it
    ("rate=USD", 'A rate is asked for as "USD-ILS"'),
    ("rate=USD-ILS-EUR", 'A rate is asked for as "USD-ILS"'),
    ("rate=ILS-USD", 'A rate is asked for as "USD-ILS"'),            # not a pair that the widget offers
    ("rate=usd-ils", 'A rate is asked for as "USD-ILS"'),
    ("rate=BTC-USD", 'A rate is asked for as "USD-ILS"'),
])
def test_only_what_a_widget_could_be_set_to_is_passed_on(client, asked, words):
    answer = client.get(f"/api/widget-values?{asked}")
    assert answer.status_code == 400
    assert words in answer.get_json()["errors"][0]


def test_more_than_any_display_holds_is_refused(client):
    many = "&".join(f"city=City{number}" for number in range(31))
    assert client.get(f"/api/widget-values?{many}").status_code == 400
    assert client.get("/api/widget-values?" + "&".join(f"city=City{number}" for number in range(30))).status_code == 200
