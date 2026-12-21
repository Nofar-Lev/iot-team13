"""The Voice page of the page that plays the device, in a real browser.

The server's device clock is set by the test: Wednesday, 2 December 2026, at 12:15. The layout
is the one the app ships with: two screens, and the reminders widget is on the second.
"""
import json
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import COMMON_PHONE, finger_swipe, sideways  # noqa: E402

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

WINDOW = {"width": 844, "height": 390}
MESSAGE, TEXT = ".voice-page__message", ".voice-page__text"
YES, NO, DONE = '[data-answer="yes"]', '[data-answer="no"]', '[data-answer="done"]'
CHANGED = ".reminders__row--changed"
ADD_PILLS = "Add reminder: Take my pills, once, today at 21:00?"


def open_device(open_page, **how):
    device = open_page("/device", how.pop("viewport", WINDOW), **how)
    device.wait_for_selector(".display .widget")
    expect(device.locator(".connection-icon")).to_have_attribute("data-connected", "true")
    return device


def is_on(device, page, **how):
    expect(device.locator("body")).to_have_attribute("data-screen", page, **how)


@pytest.fixture
def say(server):
    """Send a sentence to the assistant, as the home page does."""
    def send(text):
        request = urllib.request.Request(
            f"{server.address}/api/assistant", data=json.dumps({"text": text}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=5) as answer:
            return json.load(answer)
    return send


def without_the_reminders_widget(page):
    """The device gets a layout in which no screen has the widget."""
    def take_it_out(route):
        answer = route.fetch()
        saved = answer.json()
        for screen in saved["layout"]["screens"]:
            screen["widgets"] = [widget for widget in screen["widgets"] if widget["type"] != "reminders"]
        route.fulfill(response=answer, json=saved)
    page.route("**/api/layout", take_it_out)


def test_a_command_opens_the_page_and_yes_leads_to_the_list_with_the_new_one_lit_up(open_page, say):
    device = open_device(open_page)
    is_on(device, "0")
    say("remind me to take my pills at nine")
    is_on(device, "voice")
    expect(device.locator(MESSAGE)).to_have_text(ADD_PILLS)
    expect(device.locator(".voice-page__seconds")).to_contain_text("seconds left")

    device.click(YES)
    expect(device.locator(MESSAGE)).to_have_text("Added ✓")
    is_on(device, "1")
    expect(device.locator(CHANGED)).to_contain_text("Take my pills")
    expect(device.locator(CHANGED)).to_have_count(0, timeout=12000)   # the light goes out, the page stays
    is_on(device, "1")


def test_a_changed_reminder_is_lit_up_at_its_new_time(open_page, say):
    device = open_device(open_page)
    for sentence in ("remind me to take my pills at nine", "yes", "move the last reminder to ten"):
        say(sentence)
    expect(device.locator(MESSAGE)).to_have_text('Change "Take my pills" from today at 21:00 to today at 22:00?')
    device.click(YES)
    is_on(device, "1")
    expect(device.locator(CHANGED)).to_contain_text("22:00")


def test_no_goes_back_to_the_page_that_was_on(open_page, say):
    device = open_device(open_page)
    device.keyboard.press("ArrowRight")
    is_on(device, "1")
    say("remind me to take my pills at nine")
    device.click(NO)
    expect(device.locator(MESSAGE)).to_have_text("Cancelled")
    is_on(device, "1")


def test_without_the_widget_a_temporary_page_shows_the_list_and_goes_away(open_page, say):
    device = open_device(open_page, prepare=without_the_reminders_widget)
    say("remind me to take my pills at nine")
    device.click(YES)
    is_on(device, "temporary")
    expect(device.locator(CHANGED)).to_contain_text("Take my pills")
    expect(device.locator(".temporary-note")).to_contain_text("Edit display")
    is_on(device, "0", timeout=12000)
    expect(device.locator(".temporary-note")).to_be_hidden()


def test_one_for_tomorrow_stays_and_says_when(open_page, say):
    device = open_device(open_page)
    say("remind me to stretch tomorrow at 9 am")
    device.click(YES)
    expect(device.locator(MESSAGE)).to_have_text("Added ✓ Once, tomorrow at 09:00")
    device.wait_for_timeout(2500)   # longer than a glance
    is_on(device, "voice")
    device.click(DONE)
    is_on(device, "0")


def test_an_answer_stays_until_done_is_pressed(open_page, say):
    device = open_device(open_page)
    say("What is the capital of France?")
    expect(device.locator(MESSAGE)).to_have_text("I can't answer questions yet.")
    device.wait_for_timeout(2500)
    is_on(device, "voice")
    device.click(DONE)
    is_on(device, "0")


def test_leaving_during_a_question_cancels_nothing(open_page, say):
    device = open_device(open_page)
    say("remind me to take my pills at nine")
    is_on(device, "voice")
    device.keyboard.press("ArrowLeft")
    is_on(device, "1")
    device.keyboard.press("ArrowRight")
    expect(device.locator(MESSAGE)).to_have_text(ADD_PILLS)
    device.click(YES)
    expect(device.locator(MESSAGE)).to_have_text("Added ✓")


def test_someone_who_came_with_a_swipe_stays_on_the_page(open_page, say):
    device = open_device(open_page)
    device.keyboard.press("ArrowRight")
    device.keyboard.press("ArrowRight")
    expect(device.locator(MESSAGE)).to_contain_text("on the website")
    say("What is the capital of France?")
    device.click(DONE)
    expect(device.locator(MESSAGE)).to_contain_text("on the website")
    is_on(device, "voice")


def test_a_device_opened_later_shows_what_waits_and_not_what_is_over(open_page, say):
    say("What is the capital of France?")
    device = open_device(open_page)
    device.wait_for_timeout(500)
    is_on(device, "0")
    say("remind me to take my pills at nine")
    is_on(open_device(open_page), "voice")


def test_an_answer_that_is_being_read_survives_a_lost_connection(open_page, server, say):
    device = open_device(open_page)
    say("What is the capital of France?")
    is_on(device, "voice")
    server.stop()
    expect(device.locator(".connection-icon")).to_have_attribute("data-connected", "false")
    server.start()
    expect(device.locator(".connection-icon")).to_have_attribute("data-connected", "true", timeout=15000)
    device.wait_for_timeout(500)
    expect(device.locator(MESSAGE)).to_have_text("I can't answer questions yet.")
    is_on(device, "voice")


def with_a_long_text(page):
    """Nothing says anything this long yet, so the conversation is made up here."""
    page.route("**/api/assistant", lambda route: route.fulfill(json={
        "revision": 5, "stage": "confirming", "heard": "a question", "message": "A long text. " * 60,
        "show": None, "changed": None, "seconds_left": 60}))


def test_on_a_phone_a_long_text_scrolls_up_and_down_and_a_sideways_swipe_leaves(open_page):
    device = open_device(open_page, viewport=sideways(COMMON_PHONE), as_phone=True, prepare=with_a_long_text)
    is_on(device, "voice")
    text = device.locator(TEXT)
    expect(text).to_have_class("voice-page__text voice-page__text--has-more")
    yes, display = device.locator(YES).bounding_box(), device.locator(".display-frame").bounding_box()
    assert yes["height"] >= 44
    assert yes["y"] + yes["height"] <= display["y"] + display["height"]   # in sight under a long text

    box = text.bounding_box()
    middle, top, bottom = box["x"] + box["width"] / 2, box["y"] + 10, box["y"] + box["height"] - 10
    for _ in range(12):
        finger_swipe(device, (middle, bottom), (middle, top))
    expect(text).to_have_class("voice-page__text")       # the end was reached
    assert text.evaluate("element => element.scrollTop") > 0
    is_on(device, "voice")                                # and scrolling was no swipe

    finger_swipe(device, (middle + 120, top + 40), (middle - 120, top + 42))   # nothing after this page
    is_on(device, "voice")
    finger_swipe(device, (middle - 120, top + 40), (middle + 120, top + 42))
    is_on(device, "1")
