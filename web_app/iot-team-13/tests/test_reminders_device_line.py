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
