"""The pages show the real weather and exchange rates, as the server has them. In a real browser.

The test server's values come from stand-ins (stand_in_values.py): 23 degrees and partly cloudy
in every city but "Nowhereville", which no weather service knows, and the same rates always.
"""
import copy
import json
from urllib.parse import parse_qs, urlparse

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from phone_editor_helpers import open_phone_editor, tap_cell  # noqa: E402
from stand_in_values import (  # noqa: E402
    CITY_THAT_CANNOT_BE_CHECKED, CITY_THAT_COMES_BACK, NO_SUCH_CITY, SLOW_CITY,
)

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

DESKTOP = {"width": 1366, "height": 768}
PHONE_HELD_SIDEWAYS = {"width": 800, "height": 360}
# Where the weather widget of the starting layout is, in grid cells.
THE_WEATHER = (1, 3.5)
TEMPERATURE = ".display__widgets .weather__temperature"
RATE = ".display__widgets .exchange__rate"


def server_starting_layout():
    """The layout the server starts with (data/default_layout.json)."""
    from server.config import ServerConfig
    return json.loads(ServerConfig().default_layout_path.read_text(encoding="utf-8"))


def asked_of_the_server(page):
    """Keeps every question the page asks about the widgets' values: a list of {"city": [...], "rate": [...]}."""
    asked = []
    page.on("request", lambda request: "api/widget-values" in request.url and asked.append(parse_qs(urlparse(request.url).query)))
    return asked


def open_editor(open_page):
    editor = open_page("/editor", DESKTOP)
    editor.wait_for_selector("body[data-ready]")
    return editor


def choose_the_weather(editor):
    display = editor.locator(".editor__stage .display").bounding_box()
    editor.mouse.click(display["x"] + display["width"] * 1 / 6, display["y"] + display["height"] * 3.5 / 4)
    return editor.locator("#setting-city")


def test_the_editor_shows_the_weather_and_the_rate_that_the_server_has(open_page):
    editor = open_editor(open_page)
    expect(editor.locator(TEMPERATURE)).to_have_text("23°")
    editor.get_by_role("button", name="Next screen").click()     # the second screen has the exchange rate
    expect(editor.locator(RATE)).to_have_text("3.70")


def test_a_city_is_asked_for_when_the_typing_stops_and_not_letter_by_letter(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    asked = asked_of_the_server(editor)
    city.fill("")
    city.press_sequentially("Tel Aviv")
    expect(editor.locator(TEMPERATURE)).to_have_text("23°")
    editor.wait_for_timeout(700)

    cities = {name for question in asked for name in question.get("city", [])}
    assert "Tel Aviv" in cities
    assert not cities & {"T", "Te", "Tel", "Tel ", "Tel A", "Tel Av", "Tel Avi"}, cities


def test_fahrenheit_is_the_same_weather_in_other_numbers(open_page):
    editor = open_editor(open_page)
    choose_the_weather(editor)
    asked = asked_of_the_server(editor)
    editor.click('[data-setting-key="units"] button[data-value="fahrenheit"]')
    expect(editor.locator(TEMPERATURE)).to_have_text("73°")
    editor.wait_for_timeout(600)
    assert asked == []                           # nothing new was needed from the server


def test_a_city_that_is_saved_shows_on_the_home_page_and_on_the_page_that_plays_the_device(open_page):
    home = open_page("/", DESKTOP)
    home.wait_for_selector("body[data-ready]")
    expect(home.locator(".display .weather__city")).to_have_text("Haifa")

    editor = open_editor(open_page)
    choose_the_weather(editor).fill("Tel Aviv")
    expect(editor.locator(".display__widgets .weather__city")).to_have_text("Tel Aviv")
    editor.click("#save-button")
    expect(editor.locator("#unsaved-mark")).to_be_hidden()

    expect(home.locator(".display .weather__city")).to_have_text("Tel Aviv")     # the open page followed
    expect(home.locator(".display .weather__temperature")).to_have_text("23°")
    device = open_page("/device", PHONE_HELD_SIDEWAYS)
    device.wait_for_selector(".display .widget")
    expect(device.locator(".display .weather__city")).to_have_text("Tel Aviv")
    expect(device.locator(".display .weather__temperature")).to_have_text("23°")


def test_a_value_that_is_not_known_shows_two_dashes_on_every_display(open_page, server):
    """An editor no longer lets such a city in, but a layout can come from elsewhere, or from
    before. Here the saved layout is written by hand, with a city that no service knows."""
    server.stop()
    layout = copy.deepcopy(server_starting_layout())
    for widget in layout["screens"][0]["widgets"]:
        if widget["type"] == "weather":
            widget["settings"]["city"] = NO_SUCH_CITY
    server.saved_layout_path.write_text(
        json.dumps({"layout": layout, "revision": 1, "saved_at": "2026-12-01T10:00:00Z"}), encoding="utf-8")
    server.start()

    home = open_page("/", DESKTOP)
    home.wait_for_selector("body[data-ready]")
    expect(home.locator(".display .weather__city")).to_have_text(NO_SUCH_CITY)
    expect(home.locator(".display .weather__temperature")).to_have_text("--")
    device = open_page("/device", PHONE_HELD_SIDEWAYS)
    device.wait_for_selector(".display .widget")
    expect(device.locator(".display .weather__temperature")).to_have_text("--")


def test_the_pictures_in_the_list_of_widgets_keep_their_example_values(open_page):
    """A picture of a kind of widget is no display: it asks the server for nothing."""
    editor = open_editor(open_page)
    expect(editor.locator('.palette-entry[data-widget-type="weather"] .weather__temperature').first).to_have_text("23°")
    expect(editor.locator('.palette-entry[data-widget-type="exchange_rate"] .exchange__rate').first).to_have_text("3.70")


# ---- A city is accepted only when the weather service knows it ---------------------------------------------

CITY_PROBLEM = '[data-setting-key="city"] .field__problem'
SHOWN_CITY = ".display__widgets .weather__city"


def test_a_city_that_is_found_becomes_the_widgets_city(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    city.fill("Tel Aviv")
    expect(editor.locator(SHOWN_CITY)).to_have_text("Tel Aviv")
    expect(editor.locator(CITY_PROBLEM)).to_be_hidden()
    expect(city).not_to_have_class("field__input field__input--invalid")
    expect(city).to_be_focused()
    expect(editor.locator("#unsaved-mark")).to_be_visible()


def test_a_city_that_is_not_found_is_refused_and_the_widget_keeps_its_city(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    problem = editor.locator(CITY_PROBLEM)

    city.fill(NO_SUCH_CITY)
    expect(problem).to_have_text("City not found")
    expect(city).to_have_class("field__input field__input--invalid")       # the box is red
    expect(city).to_have_value(NO_SUCH_CITY)                               # what was typed is still there, to correct
    expect(editor.locator(SHOWN_CITY)).to_have_text("Haifa")               # the widget did not take it
    expect(editor.locator(TEMPERATURE)).to_have_text("23°")
    expect(editor.locator("#unsaved-mark")).to_be_hidden()                 # and nothing changed in the layout

    city.blur()                                                            # leaving the box gives the city up
    expect(city).to_have_value("Haifa")
    expect(problem).to_be_hidden()
    expect(city).not_to_have_class("field__input field__input--invalid")


def test_a_city_that_could_not_be_checked_is_refused_too_and_says_that_it_is_not_the_citys_fault(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    city.fill(CITY_THAT_CANNOT_BE_CHECKED)
    expect(editor.locator(CITY_PROBLEM)).to_have_text("The city could not be checked: the weather service is not answering")
    expect(city).to_have_class("field__input field__input--invalid")
    expect(editor.locator(SHOWN_CITY)).to_have_text("Haifa")
    expect(editor.locator("#unsaved-mark")).to_be_hidden()


def test_while_a_city_is_being_checked_the_box_says_so_over_a_line_that_moves(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    problem = editor.locator(CITY_PROBLEM)

    city.fill(SLOW_CITY)                                                   # the stand-in takes a second and a half
    expect(problem).to_have_text("Checking the city...")
    expect(problem).to_have_class("field__problem field__problem--checking")
    expect(city).not_to_have_class("field__input field__input--invalid")   # nothing is wrong yet
    expect(editor.locator(SHOWN_CITY)).to_have_text("Haifa")               # and nothing is taken yet
    assert problem.evaluate("line => getComputedStyle(line, '::after').animationName") == "line-that-moves"

    expect(editor.locator(SHOWN_CITY)).to_have_text(SLOW_CITY)             # found: now it is the widget's city
    expect(problem).to_be_hidden()


# ---- "Try again", when the weather service did not answer -------------------------------------------------

TRY_AGAIN = '[data-setting-key="city"] .field__try-again'


def test_try_again_is_offered_only_when_the_city_could_not_be_checked(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    button = editor.locator(TRY_AGAIN)
    expect(button).to_be_hidden()                                # Haifa is fine

    city.fill(NO_SUCH_CITY)
    expect(editor.locator(CITY_PROBLEM)).to_have_text("City not found")
    expect(button).to_be_hidden()                                # trying again would find no more

    city.fill(CITY_THAT_CANNOT_BE_CHECKED)
    expect(editor.locator(CITY_PROBLEM)).to_contain_text("could not be checked")
    expect(button).to_be_visible()
    expect(button).to_have_text("Try again")


def test_try_again_checks_the_city_once_more_and_takes_it_when_the_service_is_back(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    city.fill(CITY_THAT_COMES_BACK)                              # the stand-in fails once for this city
    expect(editor.locator(CITY_PROBLEM)).to_contain_text("could not be checked")
    expect(editor.locator(SHOWN_CITY)).to_have_text("Haifa")

    editor.click(TRY_AGAIN)
    expect(editor.locator(SHOWN_CITY)).to_have_text(CITY_THAT_COMES_BACK)       # found this time, and taken
    expect(editor.locator(CITY_PROBLEM)).to_be_hidden()
    expect(editor.locator(TRY_AGAIN)).to_be_hidden()
    expect(city).to_have_value(CITY_THAT_COMES_BACK)
    expect(city).to_be_focused()                                 # the press did not take the cursor out of the box


def test_try_again_while_the_service_is_still_down_keeps_the_city_in_the_box_and_offers_it_again(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    city.fill(CITY_THAT_CANNOT_BE_CHECKED)
    expect(editor.locator(TRY_AGAIN)).to_be_visible()

    editor.click(TRY_AGAIN)
    editor.wait_for_timeout(600)
    expect(editor.locator(CITY_PROBLEM)).to_contain_text("could not be checked")
    expect(editor.locator(TRY_AGAIN)).to_be_visible()
    expect(city).to_have_value(CITY_THAT_CANNOT_BE_CHECKED)      # not given up: pressing the button is not leaving the box
    expect(editor.locator(SHOWN_CITY)).to_have_text("Haifa")


def test_the_phones_editor_offers_try_again_with_room_for_a_finger(open_page):
    editor = open_phone_editor(open_page)
    tap_cell(editor, *THE_WEATHER)
    editor.locator("#setting-city").fill(CITY_THAT_COMES_BACK)
    button = editor.locator(TRY_AGAIN)
    expect(button).to_be_visible()
    assert button.bounding_box()["height"] >= 44

    button.tap()
    expect(editor.locator(".preview .weather__city")).to_have_text(CITY_THAT_COMES_BACK)
    expect(button).to_be_hidden()


def test_a_correction_after_a_refusal_is_checked_again(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    city.fill(NO_SUCH_CITY)
    expect(editor.locator(CITY_PROBLEM)).to_have_text("City not found")
    city.fill("Tel Aviv")
    expect(editor.locator(SHOWN_CITY)).to_have_text("Tel Aviv")
    expect(editor.locator(CITY_PROBLEM)).to_be_hidden()


def test_typing_the_widgets_own_city_again_asks_nothing_and_says_nothing(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    city.fill(NO_SUCH_CITY)
    expect(editor.locator(CITY_PROBLEM)).to_be_visible()
    city.fill("Haifa")
    expect(editor.locator(CITY_PROBLEM)).to_be_hidden()
    expect(city).not_to_have_class("field__input field__input--invalid")


def test_what_was_erased_from_the_box_is_said_before_what_the_city_is(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    problem = editor.locator(CITY_PROBLEM)
    city.fill(NO_SUCH_CITY)
    expect(problem).to_have_text("City not found")

    city.press("End")
    city.press_sequentially("ש")                         # a Hebrew letter: erased, and the box says why
    expect(problem).to_have_text("English letters, numbers and signs only.")
    city.press_sequentially("x")                         # a new name, and it is checked
    expect(editor.locator(SHOWN_CITY)).to_have_text(NO_SUCH_CITY + "x")


def test_another_widget_that_is_chosen_gives_the_city_up(open_page):
    editor = open_editor(open_page)
    choose_the_weather(editor).fill(NO_SUCH_CITY)
    expect(editor.locator(CITY_PROBLEM)).to_be_visible()

    display = editor.locator(".editor__stage .display").bounding_box()
    editor.mouse.click(display["x"] + display["width"] * 3 / 6, display["y"] + display["height"] * 1 / 4)   # the clock
    city = choose_the_weather(editor)
    expect(city).to_have_value("Haifa")
    expect(editor.locator(CITY_PROBLEM)).to_be_hidden()


# ---- Save waits for a city that is still being checked ---------------------------------------------------

def saved_city(server):
    return next(widget["settings"]["city"] for widget in server.read_layout()["layout"]["screens"][0]["widgets"]
                if widget["type"] == "weather")


def test_save_waits_for_the_check_and_saves_the_new_city(open_page, server):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    editor.click('[data-setting-key="units"] button[data-value="fahrenheit"]')     # something to save
    expect(editor.locator("#save-button")).to_be_enabled()

    city.fill(SLOW_CITY)
    editor.click("#save-button")                                 # at once: the check is still on its way
    actions = editor.locator(".top-bar__actions")
    expect(actions).to_have_class("top-bar__actions is-waiting")                   # a line moves while it waits
    assert actions.evaluate("bar => getComputedStyle(bar, '::after').animationName") == "line-that-moves"
    expect(editor.locator(CITY_PROBLEM)).to_have_text("Checking the city...")

    expect(editor.locator("#unsaved-mark")).to_be_hidden()                         # saved
    expect(actions).to_have_class("top-bar__actions")
    assert saved_city(server) == SLOW_CITY                       # with the new city, not the old one


def test_a_city_that_was_refused_is_not_saved_with_the_rest(open_page, server):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    editor.click('[data-setting-key="units"] button[data-value="fahrenheit"]')
    city.fill(NO_SUCH_CITY)
    expect(editor.locator(CITY_PROBLEM)).to_have_text("City not found")

    editor.click("#save-button")                                 # leaving the box gives the city up
    expect(editor.locator("#unsaved-mark")).to_be_hidden()
    assert saved_city(server) == "Haifa"
    expect(city).to_have_value("Haifa")


# ---- The phone's editor ----------------------------------------------------------------------------------

def test_the_phones_editor_refuses_a_city_the_same_way(open_page):
    editor = open_phone_editor(open_page)
    tap_cell(editor, *THE_WEATHER)
    city = editor.locator("#setting-city")

    city.fill(NO_SUCH_CITY)
    expect(editor.locator(CITY_PROBLEM)).to_have_text("City not found")
    expect(editor.locator(".preview .weather__city")).to_have_text("Haifa")
    expect(editor.locator(".preview .weather__temperature")).to_have_text("23°")

    city.fill(SLOW_CITY)
    expect(editor.locator(CITY_PROBLEM)).to_have_text("Checking the city...")
    expect(editor.locator(".preview .weather__city")).to_have_text(SLOW_CITY)
    expect(editor.locator(CITY_PROBLEM)).to_be_hidden()


# ---- The picture of the sky -------------------------------------------------------------------------------
#
# The stand-in's sky is "partly cloudy", and its sun rises at six and sets at six in the evening.

THE_WEATHER_WIDGET = ".display .weather"


def home_page(open_page):
    home = open_page("/", DESKTOP)
    home.wait_for_selector("body[data-ready]")
    return home


def test_by_day_the_sun_is_behind_the_cloud(open_page):
    home = home_page(open_page)                               # the server's clock says 12:15
    expect(home.locator(THE_WEATHER_WIDGET).first).to_have_attribute("data-condition", "partly_cloudy")


@pytest.mark.device_time("2026-12-02 20:00")
def test_at_night_it_is_the_moon(open_page):
    home = home_page(open_page)
    expect(home.locator(THE_WEATHER_WIDGET).first).to_have_attribute("data-condition", "partly_cloudy_night")
    expect(home.locator(".display .weather__temperature").first).to_have_text("23°")


def test_the_picture_changes_at_sunset_on_a_page_that_stays_open(open_page, server):
    home = home_page(open_page)
    expect(home.locator(THE_WEATHER_WIDGET).first).to_have_attribute("data-condition", "partly_cloudy")
    server.set_device_time("2026-12-02 18:00")                # the stand-in's sunset
    home.evaluate("document.dispatchEvent(new Event('visibilitychange'))")    # the page asks again, as it does every minute
    expect(home.locator(THE_WEATHER_WIDGET).first).to_have_attribute("data-condition", "partly_cloudy_night")


def answer_the_page_with(page, **weather):
    """Have the page hear this about Haifa's weather, whatever the server would say."""
    entry = {"city": "Haifa", "found": True, "state": "found", "as_of": "2026-12-02T09:00:00",
             "temperature_celsius": 23.0, "high_celsius": 26.0, "low_celsius": 17.0,
             "condition": "partly_cloudy", "condition_label": "Partly cloudy", **weather}
    answer = {"weather": [entry], "exchange_rates": [], "ask_again_in_seconds": 60}
    page.route("**/api/widget-values*", lambda route: route.fulfill(json=answer))


def open_the_editor_with_a_large_weather(open_page, **weather):
    """The second screen of the starting layout has the weather in its large size, with its words."""
    editor = open_page("/editor", DESKTOP, prepare=lambda page: answer_the_page_with(page, **weather))
    editor.wait_for_selector("body[data-ready]")
    editor.get_by_role("button", name="Next screen").click()
    return editor.locator(".display__widgets .weather--2x2")


def test_a_weather_of_hours_ago_keeps_its_picture_says_uncertain_and_shows_no_number(open_page):
    large = open_the_editor_with_a_large_weather(
        open_page, condition="rainy", condition_label="Uncertain", temperature_celsius=None, high_celsius=None, low_celsius=None)
    expect(large).to_have_attribute("data-condition", "rainy")
    expect(large.locator(".weather__description")).to_have_text("Uncertain")
    expect(large.locator(".weather__temperature")).to_have_text("--")
    expect(large.locator(".weather__range")).to_have_text("")            # no "High --  Low --"


def test_a_weather_that_nobody_knows_is_a_cloud_with_a_question_mark(open_page):
    large = open_the_editor_with_a_large_weather(
        open_page, found=None, state="could_not_check", as_of=None, condition="unknown", condition_label="Unknown",
        temperature_celsius=None, high_celsius=None, low_celsius=None)
    expect(large).to_have_attribute("data-condition", "unknown")
    expect(large.locator(".weather__description")).to_have_text("Unknown")
    expect(large.locator(".weather__temperature")).to_have_text("--")


def test_a_weather_that_is_on_its_way_says_loading(open_page):
    large = open_the_editor_with_a_large_weather(
        open_page, found=None, state="checking", as_of=None, condition="loading", condition_label="Loading...",
        temperature_celsius=None, high_celsius=None, low_celsius=None)
    expect(large).to_have_attribute("data-condition", "loading")
    expect(large.locator(".weather__description")).to_have_text("Loading...")


@pytest.mark.parametrize("condition", ["sunny", "clear_night", "partly_cloudy", "partly_cloudy_night", "cloudy",
                                       "foggy", "rainy", "snowy", "stormy", "loading", "unknown"])
def test_every_picture_is_drawn_as_itself_and_not_as_the_cloud_of_a_picture_that_is_missing(open_page, condition):
    large = open_the_editor_with_a_large_weather(open_page, condition=condition)
    expect(large).to_have_attribute("data-condition", condition)
    drawn = large.locator(".weather__icon svg").inner_html()
    plain_cloud = open_page("/editor", DESKTOP).evaluate(
        """async () => (await import("./static/js/common/icons.js")).icon("weather_cloudy").querySelector("svg").innerHTML""")
    assert (drawn == plain_cloud) == (condition == "cloudy")


def test_a_sky_that_the_page_has_no_picture_for_is_drawn_as_a_cloud(open_page):
    """The rule for the device too: a name it does not know is "cloudy", and nothing breaks."""
    large = open_the_editor_with_a_large_weather(open_page, condition="raining_frogs", condition_label="Frogs")
    expect(large.locator(".weather__description")).to_have_text("Frogs")
    expect(large.locator(".weather__icon svg")).to_be_visible()

