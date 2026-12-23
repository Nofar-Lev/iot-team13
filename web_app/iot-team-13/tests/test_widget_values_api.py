"""The address at which a web page gets the values of the widgets it shows."""
import pytest

from reminder_helpers import ClockTheTestSets
from server.app import create_app
from stand_in_values import NO_SUCH_CITY, THE_WEATHER, stand_in_widget_values

NOT_KNOWN_WEATHER = {"temperature_celsius": None, "high_celsius": None, "low_celsius": None,
                     "condition": None, "condition_label": None}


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
            {"city": "Haifa", "found": True, "as_of": "2026-12-02T12:15:00", **THE_WEATHER},
            {"city": "Tel Aviv", "found": True, "as_of": "2026-12-02T12:15:00", **THE_WEATHER},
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
    assert answer["weather"] == [{"city": NO_SUCH_CITY, "found": False, "as_of": "2026-12-02T12:15:00", **NOT_KNOWN_WEATHER}]
    assert answer["ask_again_in_seconds"] == 60


def test_while_a_value_is_still_being_fetched_the_page_is_told_to_come_back_soon(config):
    without_sources = create_app(config).test_client()       # nothing is ever fetched here
    answer = without_sources.get("/api/widget-values?city=Haifa&rate=USD-ILS").get_json()
    assert answer["weather"][0]["found"] is None and answer["exchange_rates"][0]["rate"] is None
    assert answer["ask_again_in_seconds"] == 2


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
