"""What the home page shows of today's items as the device reports what became of them, in a
real browser. The device is the pretend one (pretend_device.py): a program, not a page.

The server's device clock is set by the test: Wednesday, 2 December 2026, at 12:15.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from pretend_device import PretendDevice  # noqa: E402
from reminder_helpers import add_in_the_morning, evening_pills, lines_of, morning_pills  # noqa: E402

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}
TODAY = "#reminders-today .reminder"
WIDGET_ROWS = "#display-preview .widget--reminders .reminders__row"


def open_home(open_page):
    home = open_page("/", LAPTOP)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state=shown]")
    return home


@pytest.fixture
def pills(server):
    """Morning pills (08:00) and evening pills (21:00), set at seven in the morning."""
    [morning, evening] = add_in_the_morning(server, morning_pills(), evening_pills())
    return {"morning": morning, "evening": evening}


def test_an_item_whose_time_passed_says_unknown_in_grey(open_page, server, pills):
    home = open_home(open_page)
    assert lines_of(home, TODAY) == ["08:00 Morning pills Unknown", "21:00 Evening pills"]
    morning = home.locator(TODAY).first
    expect(morning).to_have_attribute("data-status", "unknown")
    expect(morning).to_have_attribute("data-picture", "reminder_unknown")
    # Grey: the three parts of its colour are close to each other.
    red, green, blue = (int(part) for part in morning.locator(".reminder__state").evaluate(
        "label => getComputedStyle(label).backgroundColor").strip("rgb()").split(","))
    assert max(red, green, blue) - min(red, green, blue) < 12


def test_the_page_follows_what_the_device_reports_without_being_touched(open_page, server, pills):
    home = open_home(open_page)
    device = PretendDevice(server.address)
    morning = home.locator(TODAY).first
    expect(morning).to_contain_text("Unknown")

    device.note(pills["morning"]["id"], "rang", "2026-12-02T08:00:01")
    device.send_its_reports()
    expect(morning).to_have_attribute("data-status", "ringing")
    expect(morning.locator(".reminder__state")).to_have_text("Ringing")

    device.note(pills["morning"]["id"], "snoozed", "2026-12-02T08:00:20", until="08:10")
    device.send_its_reports()
    expect(morning.locator(".reminder__state")).to_have_text("Snoozed until 08:10")
    expect(morning).to_have_attribute("data-picture", "reminder_snoozed")

    device.note(pills["morning"]["id"], "done", "2026-12-02T08:10:30")
    device.send_its_reports()
    expect(morning.locator(".reminder__state")).to_have_text("Done")
    expect(morning).to_have_attribute("data-status", "done")
    assert lines_of(home, TODAY) == ["08:00 Morning pills Done", "21:00 Evening pills"]


def test_missed_is_said_only_when_the_device_says_it(open_page, server, pills):
    home = open_home(open_page)
    expect(home.locator(TODAY).first).not_to_contain_text("Missed")
    device = PretendDevice(server.address)
    device.note(pills["morning"]["id"], "missed", "2026-12-02T08:05:00")
    device.send_its_reports()
    expect(home.locator(TODAY).first.locator(".reminder__state")).to_have_text("Missed")


def test_a_snoozed_item_still_counts_as_to_come(open_page, server, pills):
    device = PretendDevice(server.address)
    device.note(pills["morning"]["id"], "snoozed", "2026-12-02T08:00:20", until="12:30")
    device.send_its_reports()
    home = open_home(open_page)
    expect(home.locator("#reminders-summary")).to_have_text("Today: 2 still to come")


def test_the_picture_of_the_display_shows_what_became_of_an_item_too(open_page, server, pills):
    home = open_home(open_page)
    home.click("#display-screens [aria-label='Next screen']")   # the second screen, where the widget is
    row = home.locator(WIDGET_ROWS).first
    expect(row).to_have_class("reminders__row reminders__row--unknown")
    device = PretendDevice(server.address)
    device.note(pills["morning"]["id"], "done", "2026-12-02T08:00:30")
    device.send_its_reports()
    expect(row).to_have_class("reminders__row reminders__row--done")
    expect(row).to_have_attribute("data-picture", "reminder_done")


def test_the_x_clears_an_item_that_is_done_without_asking(open_page, server, pills):
    device = PretendDevice(server.address)
    device.note(pills["morning"]["id"], "done", "2026-12-02T08:00:30")
    device.send_its_reports()
    home = open_home(open_page)
    home.locator(TODAY).first.locator(".reminder__x").click()
    expect(home.locator(TODAY)).to_have_count(1)
    expect(home.locator(".dialog")).to_have_count(0)
    assert lines_of(home, TODAY) == ["21:00 Evening pills"]
