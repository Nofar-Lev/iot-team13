"""The pages show the real weather and exchange rates, as the server has them. In a real browser.

The test server's values come from stand-ins (stand_in_values.py): 23 degrees and partly cloudy
in every city but "Nowhereville", which no weather service knows, and the same rates always.
"""
from urllib.parse import parse_qs, urlparse

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from stand_in_values import NO_SUCH_CITY  # noqa: E402

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

DESKTOP = {"width": 1366, "height": 768}
PHONE_HELD_SIDEWAYS = {"width": 800, "height": 360}
TEMPERATURE = ".display__widgets .weather__temperature"
RATE = ".display__widgets .exchange__rate"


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


def test_a_city_that_no_weather_service_knows_shows_no_number(open_page):
    editor = open_editor(open_page)
    city = choose_the_weather(editor)
    city.fill(NO_SUCH_CITY)
    expect(editor.locator(".display__widgets .weather__city")).to_have_text(NO_SUCH_CITY)
    expect(editor.locator(TEMPERATURE)).to_have_text("--")

    city.fill("Tel Aviv")                        # and a real one brings the numbers back
    expect(editor.locator(TEMPERATURE)).to_have_text("23°")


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


def test_what_is_saved_shows_on_the_home_page_and_on_the_page_that_plays_the_device(open_page):
    editor = open_editor(open_page)
    choose_the_weather(editor).fill(NO_SUCH_CITY)
    expect(editor.locator(TEMPERATURE)).to_have_text("--")
    editor.click("#save-button")
    expect(editor.locator("#unsaved-mark")).to_be_hidden()

    home = open_page("/", DESKTOP)
    home.wait_for_selector("body[data-ready]")
    expect(home.locator(".display .weather__city")).to_have_text(NO_SUCH_CITY)
    expect(home.locator(".display .weather__temperature")).to_have_text("--")

    device = open_page("/device", PHONE_HELD_SIDEWAYS)
    device.wait_for_selector(".display .widget")
    expect(device.locator(".display .weather__temperature")).to_have_text("--")


def test_a_page_that_is_open_follows_a_layout_that_is_saved_elsewhere(open_page):
    home = open_page("/", DESKTOP)
    home.wait_for_selector("body[data-ready]")
    expect(home.locator(".display .weather__temperature")).to_have_text("23°")

    editor = open_editor(open_page)
    choose_the_weather(editor).fill(NO_SUCH_CITY)
    editor.click("#save-button")
    expect(editor.locator("#unsaved-mark")).to_be_hidden()
    expect(home.locator(".display .weather__temperature")).to_have_text("--")


def test_the_pictures_in_the_list_of_widgets_keep_their_example_values(open_page):
    """A picture of a kind of widget is no display: it asks the server for nothing."""
    editor = open_editor(open_page)
    expect(editor.locator('.palette-entry[data-widget-type="weather"] .weather__temperature').first).to_have_text("23°")
    expect(editor.locator('.palette-entry[data-widget-type="exchange_rate"] .exchange__rate').first).to_have_text("3.70")
