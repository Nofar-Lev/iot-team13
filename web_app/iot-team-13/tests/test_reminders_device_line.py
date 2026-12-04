"""The line on the reminders card that says what the device does not have yet, in a real
browser. The device page plays the device.

The server's display clock is set by the test: Wednesday, 2 December 2026, at 12:15.
"""
import json
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import COMMON_PHONE, eventually, upright  # noqa: E402
from reminder_helpers import evening_pills, tea  # noqa: E402

pytestmark = pytest.mark.display_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}
DEVICE_WINDOW = {"width": 800, "height": 360}

LINE = "#reminders-device-line"
ADD = "#add-reminder-button"
SAVE = "#dialog [data-action=save]"


def open_home(open_page, viewport=LAPTOP, as_phone=False):
    home = open_page("/", viewport, as_phone=as_phone)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state=shown]")
    return home


def open_device(open_page, server, prepare=None):
    """Open the device page, and wait until the server has heard from it."""
    device_page = open_page("/device", DEVICE_WINDOW, prepare=prepare)
    device_page.wait_for_selector(".display .widget")
    eventually(lambda: device(server)["connected"])
    return device_page


def device(server):
    with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2) as answer:
        return json.load(answer)["device"]


def remove(server, reminder):
    urllib.request.urlopen(urllib.request.Request(f"{server.address}/api/reminders/{reminder['id']}", method="DELETE"), timeout=2)


def add_with_the_form(page, text, hour):
    page.click(ADD)
    page.fill("#reminder-text", text)
    page.select_option("#reminder-hour", hour)
    page.click(".reminder-form__choice:has-text('Every day')")
    page.click(SAVE)


# --- A device that is away -----------------------------------------------------------------------

def test_with_no_reminders_there_is_no_line(open_page, server):
    home = open_home(open_page)
    expect(home.locator(LINE)).to_be_hidden()


def test_reminders_that_the_device_never_took_are_waiting_for_it(open_page, server):
    server.add_reminder(evening_pills())
    server.add_reminder(tea())
    home = open_home(open_page)

    line = home.locator(LINE)
    expect(line).to_be_visible()
    expect(line).to_have_text("2 changes waiting for the device to reconnect")
    expect(line).to_have_attribute("data-kind", "waiting")
    expect(line).to_have_attribute("role", "status")


def test_one_change_is_said_as_one(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    expect(home.locator(LINE)).to_have_text("1 change waiting for the device to reconnect")


def test_the_line_sits_between_the_summary_and_todays_list(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    summary, line, today = (home.locator(selector).bounding_box() for selector in ("#reminders-summary", LINE, "#reminders-today"))
    assert summary["y"] + summary["height"] <= line["y"]
    assert line["y"] + line["height"] <= today["y"]


def test_a_reminder_added_while_the_device_is_away_is_counted_as_soon_as_it_is_saved(open_page, server):
    home = open_home(open_page)
    expect(home.locator(LINE)).to_be_hidden()
    add_with_the_form(home, "Evening pills", "21")
    expect(home.locator(LINE)).to_have_text("1 change waiting for the device to reconnect")
    add_with_the_form(home, "Tea", "16")
    expect(home.locator(LINE)).to_have_text("2 changes waiting for the device to reconnect")


# --- The device comes, and goes ---------------------------------------------------------------------

def test_when_the_device_connects_and_takes_the_reminders_the_line_goes_away_by_itself(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    expect(home.locator(LINE)).to_be_visible()

    open_device(open_page, server)
    expect(home.locator(LINE)).to_be_hidden()        # nobody refreshed the home page
    assert device(server)["changes_waiting"] == 0


def test_a_change_made_after_the_device_went_away_waits_for_it(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    device_page = open_device(open_page, server)
    expect(home.locator(LINE)).to_be_hidden()

    device_page.close()                              # the device goes away
    eventually(lambda: device(server)["connected"] is False)
    add_with_the_form(home, "Tea", "16")
    expect(home.locator(LINE)).to_have_text("1 change waiting for the device to reconnect")

    open_device(open_page, server)                   # and comes back
    expect(home.locator(LINE)).to_be_hidden()


def test_a_reminder_removed_while_the_device_is_away_is_counted_too(open_page, server):
    evening = server.add_reminder(evening_pills())
    server.add_reminder(tea())
    home = open_home(open_page)
    device_page = open_device(open_page, server)
    expect(home.locator(LINE)).to_be_hidden()
    device_page.close()
    eventually(lambda: device(server)["connected"] is False)

    remove(server, evening)
    expect(home.locator("#reminders-today .reminder")).to_have_count(1)
    # Nothing on the card is left of that reminder, and the line still knows of it.
    expect(home.locator(LINE)).to_have_text("1 change waiting for the device to reconnect")


def test_a_reminder_changed_several_times_while_the_device_is_away_is_one_change(open_page, server):
    evening = server.add_reminder(evening_pills())
    home = open_home(open_page)
    device_page = open_device(open_page, server)
    device_page.close()
    eventually(lambda: device(server)["connected"] is False)

    for text in ("One", "Two", "Three"):
        request = urllib.request.Request(
            f"{server.address}/api/reminders/{evening['id']}", data=json.dumps({**evening_pills(), "text": text}).encode(),
            headers={"Content-Type": "application/json"}, method="PUT",
        )
        urllib.request.urlopen(request, timeout=2)
    expect(home.locator("#reminders-today .reminder")).to_contain_text("Three")
    expect(home.locator(LINE)).to_have_text("1 change waiting for the device to reconnect")


# --- A device that is connected ----------------------------------------------------------------------

def test_with_the_device_connected_a_save_makes_no_line_flash_on_the_card(open_page, server):
    home = open_home(open_page)
    open_device(open_page, server)

    seen = home.evaluate_handle("""() => {
      const line = document.getElementById('reminders-device-line');
      const seen = { shown: false };
      new MutationObserver(() => { if (!line.hidden) seen.shown = true; }).observe(line, { attributes: true });
      return seen;
    }""")
    add_with_the_form(home, "Evening pills", "21")
    expect(home.locator("#reminders-today .reminder")).to_have_count(1)
    eventually(lambda: device(server)["changes_waiting"] == 0)
    home.wait_for_timeout(2200)                      # longer than "Sending" waits before it is said
    assert seen.evaluate("seen => seen.shown") is False
    expect(home.locator(LINE)).to_be_hidden()


def test_a_connected_device_that_does_not_take_the_changes_is_said_after_a_while(open_page, server):
    def cannot_say_what_it_has(page):
        page.route("**/api/device/reminders-received", lambda route: route.abort())

    server.add_reminder(evening_pills())
    home = open_home(open_page)
    expect(home.locator(LINE)).to_have_attribute("data-kind", "waiting")

    open_device(open_page, server, prepare=cannot_say_what_it_has)
    line = home.locator(LINE)
    expect(line).to_be_hidden()                      # connected now: "waiting to reconnect" is no longer true
    expect(line).to_have_text("Sending 1 change to the device", timeout=4000)     # and it does not arrive
    expect(line).to_be_visible()
    expect(line).to_have_attribute("data-kind", "sending")

    # One more change while it shows: the count follows at once.
    server.add_reminder(tea())
    expect(line).to_have_text("Sending 2 changes to the device")


# --- Two pages, and a phone -----------------------------------------------------------------------------

def test_a_laptop_and_a_phone_say_the_same(open_page, server):
    server.add_reminder(evening_pills())
    laptop = open_home(open_page)
    phone = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    for page in (laptop, phone):
        expect(page.locator(LINE)).to_have_text("1 change waiting for the device to reconnect")

    open_device(open_page, server)
    for page in (laptop, phone):
        expect(page.locator(LINE)).to_be_hidden()


def test_on_a_phone_the_line_fits_the_card(open_page, server):
    for hour in range(12, 22):                       # ten reminders: a two-digit count, the longest the line gets
        server.add_reminder({**evening_pills(), "text": f"Pills at {hour}", "time": f"{hour}:30"})
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)

    line = home.locator(LINE)
    expect(line).to_have_text("10 changes waiting for the device to reconnect")
    card, box = home.locator("#reminders-card").bounding_box(), line.bounding_box()
    assert card["x"] <= box["x"] and box["x"] + box["width"] <= card["x"] + card["width"]
    assert home.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


# --- The mark on a reminder that the device does not have yet --------------------------------------------

MARK = ".reminder__device-mark"
TODAY = "#reminders-today .reminder"
OTHER_DAYS = "#reminders-other-days .reminder"
FOLD = "#other-days-fold"


def marked(page, selector):
    """The texts of the lines that carry the mark, and show it."""
    return page.evaluate(
        """selector => [...document.querySelectorAll(selector)]
             .filter((line) => { const mark = line.querySelector('.reminder__device-mark'); return mark && mark.getClientRects().length > 0; })
             .map((line) => line.querySelector('.reminder__text').textContent)""",
        selector,
    )


def test_a_reminder_the_device_does_not_have_is_marked_in_both_lists(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    device_page = open_device(open_page, server)
    expect(home.locator(LINE)).to_be_hidden()
    device_page.close()
    eventually(lambda: device(server)["connected"] is False)

    server.add_reminder(tea())                       # added while the device is away
    expect(home.locator(LINE)).to_be_visible()
    assert marked(home, TODAY) == ["Tea"]            # and not the one the device has
    home.click(FOLD)
    assert marked(home, OTHER_DAYS) == ["Tea"]


def test_the_mark_says_what_it_means(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    mark = home.locator(f"{TODAY} {MARK}")
    expect(mark).to_be_visible()
    expect(mark).to_have_attribute("aria-label", "The device does not have this yet")
    expect(mark).to_have_attribute("title", "The device does not have this yet")
    expect(mark).to_have_attribute("role", "img")
    assert mark.locator("svg").bounding_box()["width"] >= 12


def test_the_mark_sits_between_the_line_and_its_x_and_pressing_it_opens_nothing(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    line = home.locator(TODAY)
    opener, mark, x = (line.locator(part).bounding_box() for part in (".reminder__open", MARK, ".reminder__x"))
    assert opener["x"] + opener["width"] <= mark["x"] + 1
    assert mark["x"] + mark["width"] <= x["x"] + 1

    line.locator(MARK).click()
    expect(home.locator("#dialog")).to_be_hidden()


def test_when_the_device_takes_the_reminders_the_marks_go_away_by_themselves(open_page, server):
    server.add_reminder(evening_pills())
    server.add_reminder(tea())
    home = open_home(open_page)
    assert marked(home, TODAY) == ["Tea", "Evening pills"]

    open_device(open_page, server)
    expect(home.locator(LINE)).to_be_hidden()
    expect(home.locator(MARK)).to_have_count(0)


def test_a_changed_reminder_is_marked_and_an_untouched_one_is_not(open_page, server):
    evening = server.add_reminder(evening_pills())
    server.add_reminder(tea())
    home = open_home(open_page)
    device_page = open_device(open_page, server)
    expect(home.locator(MARK)).to_have_count(0)
    device_page.close()
    eventually(lambda: device(server)["connected"] is False)

    request = urllib.request.Request(
        f"{server.address}/api/reminders/{evening['id']}", data=json.dumps({**evening_pills(), "text": "Night pills"}).encode(),
        headers={"Content-Type": "application/json"}, method="PUT",
    )
    urllib.request.urlopen(request, timeout=2)
    expect(home.locator(TODAY, has_text="Night pills")).to_have_count(1)
    assert marked(home, TODAY) == ["Night pills"]


def test_with_the_device_connected_a_save_makes_no_mark_flash(open_page, server):
    home = open_home(open_page)
    open_device(open_page, server)

    seen = home.evaluate_handle("""() => {
      const seen = { shown: false };
      const look = () => {
        for (const mark of document.querySelectorAll('.reminder__device-mark')) {
          if (mark.getClientRects().length > 0) seen.shown = true;
        }
      };
      new MutationObserver(look).observe(document.getElementById('reminders-card'), { attributes: true, childList: true, subtree: true });
      return seen;
    }""")
    add_with_the_form(home, "Evening pills", "21")
    expect(home.locator(TODAY)).to_have_count(1)
    eventually(lambda: device(server)["changes_waiting"] == 0)
    home.wait_for_timeout(2200)
    assert seen.evaluate("seen => seen.shown") is False
    expect(home.locator(MARK)).to_have_count(0)


def test_a_connected_device_that_does_not_take_the_changes_gets_its_marks_with_the_line(open_page, server):
    def cannot_say_what_it_has(page):
        page.route("**/api/device/reminders-received", lambda route: route.abort())

    server.add_reminder(evening_pills())
    home = open_home(open_page)
    open_device(open_page, server, prepare=cannot_say_what_it_has)
    expect(home.locator(LINE)).to_have_text("Sending 1 change to the device", timeout=4000)
    assert marked(home, TODAY) == ["Evening pills"]


def test_on_a_phone_the_mark_fits_the_line_and_the_x_stays_in_the_card(open_page, server):
    server.add_reminder({**evening_pills(), "text": "Take the blue pill at ten"})        # the longest text there can be
    server.add_reminder({**tea(), "repeat": {"kind": "weekly", "days": ["sun", "mon", "tue", "wed", "thu", "fri"]}})
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    home.locator(FOLD).tap()

    card = home.locator("#reminders-card").bounding_box()
    for line in home.locator(f"{TODAY}, {OTHER_DAYS}").all():
        mark, x = line.locator(MARK).bounding_box(), line.locator(".reminder__x").bounding_box()
        assert mark is not None and mark["width"] > 0
        assert mark["x"] + mark["width"] <= x["x"] + 1
        assert x["x"] + x["width"] <= card["x"] + card["width"]
    assert home.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


# --- The words at the moment of saving -------------------------------------------------------------------
#
# With the device connected the card says what was done. With the device away it says what
# that means for the device.

TOAST = ".toast--showing"


def press_x(page, selector, text):
    page.locator(selector, has_text=text).locator(".reminder__x").click()


def change_text_with_the_form(page, selector, old_text, new_text):
    page.locator(selector, has_text=old_text).locator(".reminder__open").click()
    page.fill("#reminder-text", new_text)
    page.click(SAVE)


def test_with_the_device_connected_the_card_says_what_was_done(open_page, server):
    home = open_home(open_page)
    open_device(open_page, server)

    add_with_the_form(home, "Evening pills", "21")
    expect(home.locator(TOAST)).to_have_text("Reminder added.")

    change_text_with_the_form(home, TODAY, "Evening pills", "Night pills")
    expect(home.locator(TOAST)).to_have_text("Reminder changed.")

    press_x(home, TODAY, "Night pills")
    home.click("#dialog [data-action=only_today]")
    expect(home.locator(TOAST)).to_have_text("Removed from today. It is back tomorrow.")

    home.click(FOLD)
    press_x(home, OTHER_DAYS, "Night pills")
    home.click("#dialog [data-action=delete]")
    expect(home.locator(TOAST)).to_have_text("Reminder removed.")


def test_with_the_device_away_adding_and_changing_say_that_the_device_will_get_it(open_page, server):
    home = open_home(open_page)                      # no device page is open
    add_with_the_form(home, "Evening pills", "21")
    expect(home.locator(TOAST)).to_have_text("Saved. The device will get it when it reconnects.")

    home.wait_for_timeout(300)
    change_text_with_the_form(home, TODAY, "Evening pills", "Night pills")
    expect(home.locator(TODAY)).to_contain_text("Night pills")
    expect(home.locator(TOAST)).to_have_text("Saved. The device will get it when it reconnects.")


def test_with_the_device_away_removing_says_that_the_device_still_has_it(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    device_page = open_device(open_page, server)     # the device takes the reminder,
    expect(home.locator(LINE)).to_be_hidden()
    device_page.close()                              # and goes away
    eventually(lambda: device(server)["connected"] is False)

    press_x(home, TODAY, "Evening pills")
    home.click("#dialog [data-action=remove_completely]")
    expect(home.locator(TOAST)).to_have_text("Removed. The device still has it until it reconnects.")
    expect(home.locator(LINE)).to_have_text("1 change waiting for the device to reconnect")


def test_with_the_device_away_taking_an_item_out_of_today_says_that_the_device_will_follow(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    press_x(home, TODAY, "Evening pills")
    home.click("#dialog [data-action=only_today]")
    expect(home.locator(TOAST)).to_have_text("Removed from today. The device will follow when it reconnects.")


def test_clearing_a_passed_item_says_nothing_with_the_device_connected_and_says_so_with_it_away(open_page, server):
    from reminder_helpers import add_in_the_morning, morning_pills

    add_in_the_morning(server, morning_pills(), {**morning_pills(), "text": "Breakfast", "time": "09:00"})
    home = open_home(open_page)
    device_page = open_device(open_page, server)
    expect(home.locator(LINE)).to_be_hidden()

    press_x(home, TODAY, "Morning pills")            # the device is connected
    expect(home.locator(TODAY)).to_have_count(1)
    home.wait_for_timeout(500)
    expect(home.locator(TOAST)).to_have_count(0)     # it only cleared clutter: nothing to say

    device_page.close()
    eventually(lambda: device(server)["connected"] is False)
    press_x(home, TODAY, "Breakfast")                # the device is away
    expect(home.locator(TOAST)).to_have_text("Cleared from today. The device will follow when it reconnects.")


def test_the_words_follow_the_device_as_the_server_sees_it_at_the_moment_of_saving(open_page, server):
    # The page asks the server after every save, so the words are right even if the device
    # connected or went away since the page last heard.
    home = open_home(open_page)
    add_with_the_form(home, "Evening pills", "21")
    expect(home.locator(TOAST)).to_have_text("Saved. The device will get it when it reconnects.")

    open_device(open_page, server)
    expect(home.locator(LINE)).to_be_hidden()
    add_with_the_form(home, "Tea", "16")
    expect(home.locator(TOAST)).to_have_text("Reminder added.")
