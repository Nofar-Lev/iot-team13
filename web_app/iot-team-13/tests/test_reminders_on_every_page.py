"""A change of the reminders made on one page shows on the others at once, with nobody
refreshing anything. Two pages are open in these tests: a laptop's and a phone's.

The server's display clock is set by the test: Wednesday, 2 December 2026, at 12:15.
"""
import json
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import COMMON_PHONE, upright  # noqa: E402
from reminder_helpers import add_in_the_morning, add_the_reminders_of_the_mockups, evening_pills, morning_pills  # noqa: E402

pytestmark = pytest.mark.display_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}

TODAY = "#reminders-today .reminder"
OTHER_DAYS = "#reminders-other-days .reminder"
FOLD = "#other-days-fold"
ADD = "#add-reminder-button"
SAVE = "#dialog [data-action=save]"


def open_home(open_page, viewport=LAPTOP, as_phone=False):
    home = open_page("/", viewport, as_phone=as_phone)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state=shown]")
    # The page is told about changes over its live channel, which it opens once it has loaded.
    expect(home.locator("#display-status")).not_to_have_attribute("data-state", "no-server")
    return home


@pytest.fixture
def laptop(open_page, server):
    return open_home(open_page)


@pytest.fixture
def phone(open_page, server):
    return open_home(open_page, upright(COMMON_PHONE), as_phone=True)


def texts(page, selector=TODAY):
    return page.locator(f"{selector} .reminder__text").all_inner_texts()


def add_with_the_form(page, text, hour, repeat="Every day"):
    page.click(ADD)
    page.fill("#reminder-text", text)
    page.select_option("#reminder-hour", hour)
    page.click(f".reminder-form__choice:has-text('{repeat}')")
    page.click(SAVE)


def remove_on_the_server(server, text):
    """Remove a reminder the way some other page would."""
    with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2) as answer:
        reminder = next(one for one in json.load(answer)["reminders"] if one["text"] == text)
    urllib.request.urlopen(urllib.request.Request(f"{server.address}/api/reminders/{reminder['id']}", method="DELETE"), timeout=2)


# --- From one page to the other -------------------------------------------------------------------

def test_a_reminder_added_on_the_phone_appears_on_the_laptop(laptop, phone):
    expect(laptop.locator("#reminders-summary")).to_have_text("No reminders yet.")
    add_with_the_form(phone, "Evening pills", "21")

    expect(laptop.locator(TODAY)).to_have_count(1)
    expect(laptop.locator(TODAY)).to_contain_text("21:00")
    expect(laptop.locator(TODAY)).to_contain_text("Evening pills")
    expect(laptop.locator("#reminders-summary")).to_have_text("Today: 1 still to come")
    expect(laptop.locator(FOLD)).to_have_text("On other days(1)")


def test_a_reminder_added_on_the_laptop_appears_on_the_phone(laptop, phone):
    add_with_the_form(laptop, "Evening pills", "21")
    expect(phone.locator(TODAY)).to_have_count(1)
    expect(phone.locator(TODAY)).to_contain_text("Evening pills")


def test_a_change_made_on_one_page_shows_on_the_other(laptop, phone, server):
    server.add_reminder(evening_pills())
    expect(laptop.locator(TODAY)).to_contain_text("Evening pills")

    phone.locator(f"{TODAY} .reminder__open").tap()
    phone.fill("#reminder-text", "Night pills")
    phone.select_option("#reminder-hour", "22")
    phone.locator(SAVE).tap()

    expect(laptop.locator(TODAY)).to_contain_text("Night pills")
    expect(laptop.locator(TODAY)).to_contain_text("22:00")
    expect(laptop.locator(TODAY)).to_have_count(1)


def test_an_item_cleared_on_one_page_is_cleared_on_the_other(open_page, server):
    add_in_the_morning(server, morning_pills(), evening_pills())     # by 12:15 the 08:00 item has passed
    laptop = open_home(open_page)
    phone = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    expect(laptop.locator(TODAY)).to_have_count(2)

    phone.locator(TODAY, has_text="Morning pills").locator(".reminder__x").tap()
    expect(laptop.locator(TODAY)).to_have_count(1)
    assert texts(laptop) == ["Evening pills"]
    expect(laptop.locator(FOLD)).to_have_text("On other days(2)")     # the reminder itself stays


def test_a_reminder_removed_on_one_page_is_gone_from_the_other(laptop, phone, server):
    server.add_reminder(evening_pills())
    expect(phone.locator(TODAY)).to_have_count(1)

    laptop.locator(f"{TODAY} .reminder__x").click()
    laptop.click("#dialog [data-action=remove_completely]")

    expect(phone.locator("#reminders-summary")).to_have_text("No reminders yet.")
    expect(phone.locator(TODAY)).to_have_count(0)


def test_a_change_made_by_anything_else_that_talks_to_the_server_shows_too(laptop, server):
    # Later, this is how a reminder that was said to the assistant, or added on the display
    # itself, will arrive.
    server.add_reminder(evening_pills())
    expect(laptop.locator(TODAY)).to_contain_text("Evening pills")
    remove_on_the_server(server, "Evening pills")
    expect(laptop.locator("#reminders-summary")).to_have_text("No reminders yet.")


def test_three_changes_in_a_row_all_arrive_and_the_page_ends_with_the_newest_list(laptop, server):
    for hour in ("18:00", "19:00", "20:00"):
        server.add_reminder({**evening_pills(), "text": f"Pills at {hour}", "time": hour})
    expect(laptop.locator(TODAY)).to_have_count(3)
    assert texts(laptop) == ["Pills at 18:00", "Pills at 19:00", "Pills at 20:00"]


# --- What the other page was doing stays as it was ---------------------------------------------------

def test_the_other_days_stay_unfolded_when_a_change_arrives(laptop, server):
    add_the_reminders_of_the_mockups(server)
    expect(laptop.locator(FOLD)).to_have_text("On other days(7)")
    laptop.click(FOLD)

    remove_on_the_server(server, "Call grandma")
    expect(laptop.locator(FOLD)).to_have_text("On other days(6)")
    expect(laptop.locator("#reminders-other-days")).to_be_visible()
    assert "Call grandma" not in texts(laptop, OTHER_DAYS)


def test_a_form_that_is_open_keeps_what_was_typed_while_the_list_behind_it_changes(laptop, server):
    laptop.click(ADD)
    laptop.fill("#reminder-text", "Still typing this")
    laptop.select_option("#reminder-hour", "18")

    server.add_reminder(evening_pills())
    expect(laptop.locator(TODAY)).to_have_count(1)                   # the card behind the form followed

    expect(laptop.locator("#dialog .reminder-form")).to_be_visible()
    expect(laptop.locator("#reminder-text")).to_have_value("Still typing this")
    expect(laptop.locator("#reminder-hour")).to_have_value("18")

    # And the form still saves what is in it.
    laptop.click(".reminder-form__choice:has-text('Every day')")
    laptop.click(SAVE)
    expect(laptop.locator(TODAY)).to_have_count(2)


def test_a_question_that_is_open_stays_open_and_its_answer_still_works(laptop, server):
    server.add_reminder(evening_pills())
    server.add_reminder({**evening_pills(), "text": "Tea", "time": "16:00"})
    expect(laptop.locator(TODAY)).to_have_count(2)
    laptop.locator(TODAY, has_text="Evening pills").locator(".reminder__x").click()
    expect(laptop.locator("#dialog")).to_have_attribute("data-message", "remove_from_today")

    remove_on_the_server(server, "Tea")                              # something else changes meanwhile
    expect(laptop.locator(TODAY)).to_have_count(1)
    expect(laptop.locator("#dialog .dialog__title")).to_have_text('Remove "Evening pills"?')

    laptop.click("#dialog [data-action=only_today]")
    expect(laptop.locator(TODAY)).to_have_count(0)
    expect(laptop.locator(FOLD)).to_have_text("On other days(1)")


def test_answering_a_question_about_a_reminder_that_was_removed_meanwhile_is_no_error(laptop, server):
    server.add_reminder(evening_pills())
    expect(laptop.locator(TODAY)).to_have_count(1)
    laptop.locator(f"{TODAY} .reminder__x").click()
    expect(laptop.locator("#dialog")).to_be_visible()

    remove_on_the_server(server, "Evening pills")
    expect(laptop.locator(TODAY)).to_have_count(0)                   # behind the question
    laptop.click("#dialog [data-action=remove_completely]")

    expect(laptop.locator("#dialog")).to_be_hidden()
    expect(laptop.locator("#reminders-summary")).to_have_text("No reminders yet.")
    expect(laptop.locator(".toast")).not_to_have_text("It could not be removed. Check the connection and try again.")


# --- The page does not ask more than it needs to -------------------------------------------------------

def test_a_page_asks_once_or_twice_about_its_own_change_and_not_more(laptop):
    asked = []
    laptop.on("request", lambda request: asked.append(request.url) if request.method == "GET" and request.url.endswith("/api/reminders") else None)

    add_with_the_form(laptop, "Evening pills", "21")
    expect(laptop.locator(TODAY)).to_have_count(1)
    laptop.wait_for_timeout(600)                                     # long enough for the news of it to arrive
    # Once after saving. A second time only if the news arrived before that answer did.
    assert 1 <= len(asked) <= 2


def test_a_page_asks_exactly_once_about_a_change_made_elsewhere(laptop, server):
    asked = []
    laptop.on("request", lambda request: asked.append(request.url) if request.url.endswith("/api/reminders") else None)

    server.add_reminder(evening_pills())
    expect(laptop.locator(TODAY)).to_have_count(1)
    laptop.wait_for_timeout(2500)                                    # heartbeats pass; nothing else changes
    assert len(asked) == 1


# --- After the connection was lost ---------------------------------------------------------------------

def test_a_page_catches_up_by_itself_when_the_server_is_back(laptop, server):
    server.add_reminder(evening_pills())
    server.add_reminder({**evening_pills(), "text": "Lunch", "time": "13:00"})
    expect(laptop.locator(TODAY)).to_have_count(2)

    server.stop()
    expect(laptop.locator("#display-status")).to_have_attribute("data-state", "no-server", timeout=15000)
    assert texts(laptop) == ["Lunch", "Evening pills"]               # what was shown stays

    # While the page could not hear, time went on and something changed.
    server.set_display_time("2026-12-02 13:30")
    server.start()
    remove_on_the_server(server, "Evening pills")

    expect(laptop.locator("#display-status")).not_to_have_attribute("data-state", "no-server", timeout=15000)
    expect(laptop.locator(TODAY)).to_have_count(1)
    expect(laptop.locator(TODAY)).to_have_attribute("data-status", "missed")     # lunch at 13:00 has passed
