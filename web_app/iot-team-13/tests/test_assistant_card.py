"""The box "Tell it what to remember" of the home page, in a real browser.

The server's device clock is set by the test: Wednesday, 2 December 2026, at 12:15.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import SMALL_PHONE, upright  # noqa: E402

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}
SMALLEST_FINGER_TARGET = 44
CONVERSATION = "#assistant-conversation"
MESSAGE = ".assistant-conversation__message"
YES, NO, CANCEL = '[data-answer="yes"]', '[data-answer="no"]', '[data-answer="cancel"]'
ADD_PILLS = "Add reminder: Take my pills, once, today at 21:00?"


def open_home(open_page, viewport=LAPTOP, as_phone=False):
    home = open_page("/", viewport, as_phone=as_phone)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state]")
    # The box has asked the server what is going on, once the live channel connected.
    home.wait_for_selector(f"{CONVERSATION}[data-stage]", state="attached")
    return home


def say(page, text):
    page.fill("#assistant-input", text)
    page.press("#assistant-input", "Enter")


def test_a_sentence_and_yes_add_a_reminder_that_shows_at_once(open_page):
    home = open_home(open_page)
    expect(home.locator(CONVERSATION)).to_be_hidden()

    home.fill("#assistant-input", "remind me to take my pills at nine")
    home.click("#assistant-send-button")
    expect(home.locator(MESSAGE)).to_have_text(ADD_PILLS)
    expect(home.locator(".assistant-conversation__heard")).to_have_text("You said: remind me to take my pills at nine")
    expect(home.locator(".assistant-conversation__seconds")).to_contain_text("seconds left")
    expect(home.locator("#assistant-input")).to_have_value("")
    expect(home.locator("#reminders-today .reminder")).to_have_count(0)

    home.click(YES)
    expect(home.locator(MESSAGE)).to_have_text("Added ✓")
    expect(home.locator("#reminders-today .reminder")).to_contain_text("Take my pills")


def test_no_adds_nothing(open_page):
    home = open_home(open_page)
    say(home, "remind me to take my pills at nine")
    home.click(NO)
    expect(home.locator(MESSAGE)).to_have_text("Cancelled")
    expect(home.locator("#reminders-today .reminder")).to_have_count(0)


def test_a_missing_detail_is_asked_for_and_yes_may_be_typed(open_page):
    home = open_home(open_page)
    say(home, "remind me to take my pills")
    expect(home.locator(MESSAGE)).to_have_text("At what time?")
    say(home, "at nine")
    expect(home.locator(MESSAGE)).to_have_text(ADD_PILLS)
    say(home, "Yes")
    expect(home.locator(MESSAGE)).to_have_text("Added ✓")


def test_a_question_can_be_cancelled(open_page):
    home = open_home(open_page)
    say(home, "remind me to take my pills")
    home.click(CANCEL)
    expect(home.locator(MESSAGE)).to_have_text("Cancelled")


def test_a_laptop_and_a_phone_show_the_same_question_and_either_answers(open_page):
    laptop = open_home(open_page)
    phone = open_home(open_page, upright(SMALL_PHONE), as_phone=True)
    say(laptop, "remind me to take my pills at nine")
    expect(phone.locator(MESSAGE)).to_have_text(ADD_PILLS)

    for button in (YES, NO):
        assert phone.locator(button).bounding_box()["height"] >= SMALLEST_FINGER_TARGET
    phone.tap(YES)
    expect(laptop.locator(MESSAGE)).to_have_text("Added ✓")
    expect(laptop.locator(YES)).to_have_count(0)


def test_a_page_opened_later_shows_what_waits_and_not_what_is_over(open_page):
    first = open_home(open_page)
    say(first, "remind me to take my pills at nine")
    expect(first.locator(MESSAGE)).to_have_text(ADD_PILLS)
    expect(open_home(open_page).locator(MESSAGE)).to_have_text(ADD_PILLS)

    first.click(NO)
    expect(first.locator(MESSAGE)).to_have_text("Cancelled")
    expect(open_home(open_page).locator(CONVERSATION)).to_be_hidden()


def test_what_was_typed_stays_when_the_server_cannot_be_reached(open_page, server):
    home = open_home(open_page)
    server.stop()
    say(home, "remind me to take my pills at nine")
    expect(home.locator(".toast")).to_contain_text("could not be reached")
    expect(home.locator("#assistant-input")).to_have_value("remind me to take my pills at nine")


def test_after_the_server_restarts_the_box_works_again(open_page, server):
    """The server's revisions begin again from 0, lower than the one the page had."""
    home = open_home(open_page)
    say(home, "remind me to take my pills at nine")
    home.click(NO)
    expect(home.locator(MESSAGE)).to_have_text("Cancelled")
    server.stop()
    home.wait_for_selector(f'{CONVERSATION}[data-stage="cancelled"]', state="attached")
    server.start()
    home.wait_for_selector(f'{CONVERSATION}[data-stage="idle"]', state="attached", timeout=15000)
    say(home, "remind me to take my pills")
    expect(home.locator(MESSAGE)).to_have_text("At what time?")


def test_what_looks_like_code_for_a_page_is_shown_as_it_was_typed(open_page):
    home = open_home(open_page)
    say(home, "remind me to <b>stretch</b> at nine")
    expect(home.locator(MESSAGE)).to_contain_text("<b>stretch</b>")
