"""The small X on a line of the reminders card, in a real browser, as a laptop and as a phone.

The server's display clock is set by the test: Wednesday, 2 December 2026, at 12:15. With the
reminders of the mock-ups, today's list is then:

    08:00  Morning pills      missed    repeats every day
    10:30  Call the clinic    missed    one time
    13:00  Lunch                        repeats every day
    17:00  Water the plants             repeats on some days
    21:00  Evening pills                repeats every day
"""
import json
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import COMMON_PHONE, upright  # noqa: E402
from reminder_helpers import add_the_reminders_of_the_mockups, call_the_clinic  # noqa: E402

pytestmark = pytest.mark.display_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}
SMALLEST_FINGER_TARGET = 44

TODAY = "#reminders-today .reminder"
OTHER_DAYS = "#reminders-other-days .reminder"
FOLD = "#other-days-fold"
DIALOG = "#dialog"


def open_home(open_page, viewport=LAPTOP, as_phone=False):
    home = open_page("/", viewport, as_phone=as_phone)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state=shown]")
    return home


def texts(page, selector):
    """The text of every line of a list, without its time or its "when"."""
    return page.locator(f"{selector} .reminder__text").all_inner_texts()


def x_of(page, selector, text):
    return page.locator(selector, has_text=text).locator(".reminder__x")


def and_wait_for_the_card(page, press):
    """Do something that changes the reminders, and wait until the card shows the new list."""
    card = page.locator("#reminders-card")
    before = card.get_attribute("data-revision")
    press()
    expect(card).not_to_have_attribute("data-revision", before)


def what_the_server_has(server):
    with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2) as answer:
        return json.load(answer)


def reminders_on_the_server(server):
    return [reminder["text"] for reminder in what_the_server_has(server)["reminders"]]


@pytest.fixture
def home(open_page, server):
    add_the_reminders_of_the_mockups(server)
    return open_home(open_page)


# --- Every line has an X -------------------------------------------------------------------------

def test_every_line_of_both_lists_has_an_x_that_says_what_it_removes(home):
    home.click(FOLD)
    for selector, how_many in ((TODAY, 5), (OTHER_DAYS, 7)):
        expect(home.locator(f"{selector} .reminder__x")).to_have_count(how_many)
    expect(x_of(home, TODAY, "Lunch")).to_have_attribute("aria-label", 'Remove "Lunch"')
    expect(x_of(home, OTHER_DAYS, "Dentist")).to_have_attribute("aria-label", 'Remove "Dentist"')


def test_the_x_is_at_the_end_of_its_line_and_does_not_open_the_reminder(home):
    line = home.locator(TODAY, has_text="Lunch")
    x, opener = line.locator(".reminder__x").bounding_box(), line.locator(".reminder__open").bounding_box()
    assert x["x"] >= opener["x"] + opener["width"] - 1

    x_of(home, TODAY, "Lunch").click()
    expect(home.locator(DIALOG)).to_have_attribute("data-message", "remove_from_today")      # the question,
    expect(home.locator("#dialog .reminder-form")).to_have_count(0)                          # not the form


# --- Today's item whose time has passed: hidden, without a question ----------------------------------

def test_the_x_on_a_passed_item_of_a_repeating_reminder_hides_it_without_asking(home, server):
    and_wait_for_the_card(home, lambda: x_of(home, TODAY, "Morning pills").click())

    expect(home.locator(DIALOG)).to_be_hidden()
    assert texts(home, TODAY) == ["Call the clinic", "Lunch", "Water the plants", "Evening pills"]
    # The reminder itself stays, and is still listed under the other days.
    assert "Morning pills" in reminders_on_the_server(server)
    home.click(FOLD)
    assert "Morning pills" in texts(home, OTHER_DAYS)
    # No device is connected in this file, so the card says that the device will follow.
    expect(home.locator(".toast")).to_have_text("Cleared from today. The device will follow when it reconnects.")


def test_the_x_on_a_passed_one_time_item_clears_it_without_asking(home, server):
    and_wait_for_the_card(home, lambda: x_of(home, TODAY, "Call the clinic").click())
    expect(home.locator(DIALOG)).to_be_hidden()
    assert "Call the clinic" not in texts(home, TODAY)
    expect(home.locator(FOLD)).to_have_text("On other days(7)")       # it was never among the other days


def test_tomorrow_a_hidden_item_is_back(home, server):
    and_wait_for_the_card(home, lambda: x_of(home, TODAY, "Morning pills").click())
    server.set_display_time("2026-12-03 07:00")
    home.evaluate("document.dispatchEvent(new Event('visibilitychange'))")       # the page is looked at again
    expect(home.locator("#reminders-card")).to_have_attribute("data-date", "2026-12-03")
    assert texts(home, TODAY)[0] == "Morning pills"


# --- Today's item still to come, of a reminder that repeats: a question ----------------------------------

def test_the_x_on_an_item_still_to_come_of_a_repeating_reminder_asks(home, server):
    x_of(home, TODAY, "Evening pills").click()

    expect(home.locator(DIALOG)).to_have_attribute("data-message", "remove_from_today")
    expect(home.locator("#dialog .dialog__title")).to_have_text('Remove "Evening pills"?')
    expect(home.locator("#dialog .dialog__text")).to_have_text(
        "It repeats every day at 21:00. With Only today, it stays under On other days."
    )
    assert home.locator("#dialog .dialog__button").all_inner_texts() == ["Only today", "Remove completely", "Cancel"]
    # Asking changes nothing by itself.
    assert "Evening pills" in texts(home, TODAY)
    assert len(reminders_on_the_server(server)) == 8


def test_only_today_takes_it_out_of_today_and_keeps_the_reminder(home, server):
    x_of(home, TODAY, "Evening pills").click()
    and_wait_for_the_card(home, lambda: home.click("#dialog [data-action=only_today]"))

    expect(home.locator(DIALOG)).to_be_hidden()
    expect(home.locator(".toast")).to_have_text("Removed from today. The device will follow when it reconnects.")
    assert texts(home, TODAY) == ["Morning pills", "Call the clinic", "Lunch", "Water the plants"]
    assert "Evening pills" in reminders_on_the_server(server)
    home.click(FOLD)
    assert "Evening pills" in texts(home, OTHER_DAYS)                 # as the question said


def test_remove_completely_removes_the_reminder_from_both_lists(home, server):
    x_of(home, TODAY, "Evening pills").click()
    and_wait_for_the_card(home, lambda: home.click("#dialog [data-action=remove_completely]"))

    expect(home.locator(DIALOG)).to_be_hidden()
    expect(home.locator(".toast")).to_have_text("Removed. The device still has it until it reconnects.")
    assert "Evening pills" not in texts(home, TODAY)
    assert "Evening pills" not in reminders_on_the_server(server)
    expect(home.locator(FOLD)).to_have_text("On other days(6)")


def test_the_question_for_a_reminder_of_some_days_says_its_days(home):
    x_of(home, TODAY, "Water the plants").click()
    expect(home.locator("#dialog .dialog__text")).to_have_text(
        "It repeats every Sun, Wed, Thu and Sat at 17:00. With Only today, it stays under On other days."
    )


@pytest.mark.parametrize("leave", ["the Cancel button", "a click beside the question", "the Escape key"])
def test_leaving_the_question_about_today_changes_nothing(home, server, leave):
    x_of(home, TODAY, "Evening pills").click()
    if leave == "the Cancel button":
        home.click("#dialog [data-action=cancel]")
    elif leave == "a click beside the question":
        home.mouse.click(8, 8)
    else:
        home.keyboard.press("Escape")

    expect(home.locator(DIALOG)).to_be_hidden()
    assert texts(home, TODAY) == ["Morning pills", "Call the clinic", "Lunch", "Water the plants", "Evening pills"]
    assert len(reminders_on_the_server(server)) == 8
    # And the X works again afterwards.
    x_of(home, TODAY, "Evening pills").click()
    expect(home.locator(DIALOG)).to_be_visible()


# --- A reminder that repeats, in the list of the other days: a question ------------------------------------

def test_the_x_on_a_repeating_reminder_of_the_other_days_asks(home, server):
    home.click(FOLD)
    x_of(home, OTHER_DAYS, "Call grandma").click()

    expect(home.locator(DIALOG)).to_have_attribute("data-message", "delete_reminder")
    expect(home.locator("#dialog .dialog__title")).to_have_text('Delete "Call grandma"?')
    expect(home.locator("#dialog .dialog__text")).to_have_text("Every Friday at 11:00. It will not come up again.")
    assert home.locator("#dialog .dialog__button").all_inner_texts() == ["Delete", "Cancel"]
    assert "Call grandma" in reminders_on_the_server(server)


def test_delete_removes_the_reminder(home, server):
    home.click(FOLD)
    x_of(home, OTHER_DAYS, "Call grandma").click()
    and_wait_for_the_card(home, lambda: home.click("#dialog [data-action=delete]"))

    expect(home.locator(".toast")).to_have_text("Removed. The device still has it until it reconnects.")
    assert "Call grandma" not in texts(home, OTHER_DAYS)
    assert "Call grandma" not in reminders_on_the_server(server)
    expect(home.locator("#reminders-other-days")).to_be_visible()     # the list stays unfolded


def test_deleting_from_the_other_days_a_reminder_that_is_also_due_today_removes_todays_item_too(home, server):
    home.click(FOLD)
    x_of(home, OTHER_DAYS, "Lunch").click()
    and_wait_for_the_card(home, lambda: home.click("#dialog [data-action=delete]"))
    assert "Lunch" not in texts(home, TODAY)
    assert "Lunch" not in texts(home, OTHER_DAYS)


@pytest.mark.parametrize("leave", ["the Cancel button", "a click beside the question", "the Escape key"])
def test_leaving_the_question_about_deleting_changes_nothing(home, server, leave):
    home.click(FOLD)
    x_of(home, OTHER_DAYS, "Call grandma").click()
    if leave == "the Cancel button":
        home.click("#dialog [data-action=cancel]")
    elif leave == "a click beside the question":
        home.mouse.click(8, 8)
    else:
        home.keyboard.press("Escape")
    expect(home.locator(DIALOG)).to_be_hidden()
    assert "Call grandma" in texts(home, OTHER_DAYS)
    assert len(reminders_on_the_server(server)) == 8


# --- A one-time reminder: removed at once ---------------------------------------------------------------

def test_the_x_on_a_one_time_reminder_of_another_day_removes_it_at_once(home, server):
    home.click(FOLD)
    and_wait_for_the_card(home, lambda: x_of(home, OTHER_DAYS, "Dentist").click())

    expect(home.locator(DIALOG)).to_be_hidden()
    expect(home.locator(".toast")).to_have_text("Removed. The device still has it until it reconnects.")
    assert "Dentist" not in texts(home, OTHER_DAYS)
    assert "Dentist" not in reminders_on_the_server(server)


def test_the_x_on_a_one_time_item_still_to_come_today_removes_it_at_once(open_page, server):
    server.add_reminder({**call_the_clinic(), "time": "16:00"})       # later today
    home = open_home(open_page)
    and_wait_for_the_card(home, lambda: x_of(home, TODAY, "Call the clinic").click())

    expect(home.locator(DIALOG)).to_be_hidden()
    expect(home.locator("#reminders-summary")).to_have_text("No reminders yet.")
    assert reminders_on_the_server(server) == []


# --- The questions come from the keyboard too, and a question keeps the page behind it still --------------

def test_the_x_and_the_question_work_from_the_keyboard(home, server):
    x_of(home, TODAY, "Evening pills").focus()
    home.keyboard.press("Enter")
    expect(home.locator(DIALOG)).to_be_visible()
    assert home.evaluate("document.querySelector('.home').inert")

    home.locator("#dialog [data-action=only_today]").focus()
    and_wait_for_the_card(home, lambda: home.keyboard.press("Enter"))
    assert "Evening pills" not in texts(home, TODAY)
    assert home.evaluate("!document.querySelector('.home').inert")


# --- When removing goes wrong ----------------------------------------------------------------------------

def test_when_the_server_cannot_be_reached_the_card_says_so_and_nothing_is_removed(home, server):
    home.route("**/api/reminders/**", lambda route: route.abort())
    x_of(home, TODAY, "Evening pills").click()
    home.click("#dialog [data-action=remove_completely]")

    expect(home.locator(".toast")).to_have_text("It could not be removed. Check the connection and try again.")
    expect(home.locator(DIALOG)).to_be_hidden()
    assert "Evening pills" in reminders_on_the_server(server)

    # The connection is back: the line is still there, and its X works.
    home.unroute("**/api/reminders/**")
    expect(x_of(home, TODAY, "Evening pills")).to_be_enabled()
    x_of(home, TODAY, "Evening pills").click()
    and_wait_for_the_card(home, lambda: home.click("#dialog [data-action=remove_completely]"))
    assert "Evening pills" not in reminders_on_the_server(server)


def test_removing_a_reminder_that_was_already_removed_elsewhere_just_shows_the_real_list(open_page, server):
    add_the_reminders_of_the_mockups(server)

    def hear_no_news(page):
        # A page whose live channel does not get through, so it cannot know what others did.
        page.route("**/api/events*", lambda route: route.abort())

    home = open_page("/", LAPTOP, prepare=hear_no_news)
    home.wait_for_selector("#reminders-card[data-state=shown]")
    home.click(FOLD)

    dentist = next(one for one in what_the_server_has(server)["reminders"] if one["text"] == "Dentist")
    urllib.request.urlopen(urllib.request.Request(f"{server.address}/api/reminders/{dentist['id']}", method="DELETE"), timeout=2)
    home.wait_for_timeout(400)
    expect(home.locator(OTHER_DAYS, has_text="Dentist")).to_have_count(1)        # the page does not know

    x_of(home, OTHER_DAYS, "Dentist").click()
    expect(home.locator(OTHER_DAYS, has_text="Dentist")).to_have_count(0)        # now it shows the real list
    expect(home.locator(FOLD)).to_have_text("On other days(6)")
    expect(home.locator(".toast")).not_to_have_text("It could not be removed. Check the connection and try again.")


def test_two_fast_presses_on_an_x_send_one_request(home, server):
    asked = []
    home.on("request", lambda request: asked.append(request.method) if request.method in ("POST", "DELETE") else None)
    x = x_of(home, TODAY, "Morning pills")
    and_wait_for_the_card(home, lambda: x.dblclick())
    assert asked == ["POST"]


# --- On a phone -------------------------------------------------------------------------------------

def test_on_a_phone_the_x_is_large_enough_for_a_finger_and_stays_inside_the_card(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    home.locator(FOLD).tap()

    card = home.locator("#reminders-card").bounding_box()
    for x in home.locator(".reminder__x").all():
        box = x.bounding_box()
        assert box["width"] >= SMALLEST_FINGER_TARGET and box["height"] >= SMALLEST_FINGER_TARGET
        assert box["x"] + box["width"] <= card["x"] + card["width"]
    assert home.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


def test_on_a_phone_the_question_about_today_is_answered_with_a_tap(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    x_of(home, TODAY, "Evening pills").tap()

    buttons = home.locator("#dialog .dialog__button")
    assert buttons.all_inner_texts() == ["Only today", "Remove completely", "Cancel"]
    tops = [button.bounding_box()["y"] for button in buttons.all()]
    assert tops == sorted(tops) and len(set(tops)) == 3              # one under the other
    for button in buttons.all():
        assert button.bounding_box()["height"] >= SMALLEST_FINGER_TARGET

    and_wait_for_the_card(home, lambda: home.locator("#dialog [data-action=only_today]").tap())
    assert "Evening pills" not in texts(home, TODAY)


def test_on_a_phone_a_tap_beside_the_question_cancels_it(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    x_of(home, TODAY, "Evening pills").tap()
    expect(home.locator(DIALOG)).to_be_visible()
    home.touchscreen.tap(8, 8)
    expect(home.locator(DIALOG)).to_be_hidden()
    assert len(reminders_on_the_server(server)) == 8
