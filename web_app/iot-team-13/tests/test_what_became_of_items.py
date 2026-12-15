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
    """Morning pills (08:00) and evening pills (21:00), set at seven in the morning, and a
    device that has them: it took the list, and said so in its next heartbeat. What it has
    not done is report what became of the morning's."""
    [morning, evening] = add_in_the_morning(server, morning_pills(), evening_pills())
    device = PretendDevice(server.address)
    device.beat()
    device.beat()
    return {"morning": morning, "evening": evening}


def test_an_item_whose_time_passed_says_unknown_in_grey(open_page, server, pills):
    home = open_home(open_page)
    assert lines_of(home, TODAY) == ["08:00 Morning pills Unknown", "21:00 Evening pills"]
    morning = home.locator(TODAY).first
    expect(morning).to_have_attribute("data-status", "unknown")
    expect(morning).to_have_attribute("data-picture", "reminder_unknown")
    # The label carries the mark of no communication with the device, and says why in words.
    label = morning.locator(".reminder__state")
    expect(label.locator(".icon")).to_have_count(1)
    expect(label).to_have_attribute("title", "The device has not said what became of this")
    assert label.locator(".icon").bounding_box()["width"] < 16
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
    expect(morning.locator(".reminder__state .icon")).to_have_count(0)   # the mark belongs to "Unknown" alone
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


# ---- A reminder that never reached the device before its time passed ---------------------------------

TOO_LATE_MARK = ".reminder__device-mark--too-late"


def colour_of(element):
    """The colour of an element as (red, green, blue)."""
    return tuple(int(part) for part in element.evaluate("it => getComputedStyle(it).color").strip("rgb()").split(","))


def test_a_reminder_the_device_never_got_in_time_shows_a_dark_red_mark_and_not_unknown(open_page, server):
    add_in_the_morning(server, morning_pills(), evening_pills())   # no device ever takes them
    home = open_home(open_page)

    morning = home.locator(TODAY).first
    assert lines_of(home, TODAY) == ["08:00 Morning pills", "21:00 Evening pills"]
    expect(morning.locator(".reminder__state")).to_have_count(0)            # it does not say "Unknown"
    expect(morning).to_have_attribute("data-picture", "reminder_icon_pill")  # nor show the question mark

    mark = morning.locator(TOO_LATE_MARK)
    expect(mark).to_be_visible()
    expect(mark).to_have_attribute("title", "The device did not get this before its time passed")
    expect(mark).to_have_attribute("aria-label", "The device did not get this before its time passed")
    red, green, blue = colour_of(mark)
    assert red > 120 and green < 60 and blue < 80, (red, green, blue)       # dark red


def test_a_reminder_still_to_come_keeps_the_ordinary_mark(open_page, server):
    add_in_the_morning(server, morning_pills(), evening_pills())
    home = open_home(open_page)
    evening = home.locator(TODAY).nth(1)
    expect(evening.locator(TOO_LATE_MARK)).to_have_count(0)
    mark = evening.locator(".reminder__device-mark")
    expect(mark).to_be_visible()
    expect(mark).to_have_attribute("title", "The device does not have this yet")   # there is still time
    # Grey, so that the dark red one is told apart at a glance: its three parts are close to
    # each other, and the red one's are far apart.
    red, green, blue = colour_of(mark)
    assert max(red, green, blue) - min(red, green, blue) < 40, (red, green, blue)
    too_late = colour_of(home.locator(TODAY).first.locator(TOO_LATE_MARK))
    assert max(too_late) - min(too_late) > 90, too_late


def test_once_the_device_has_the_reminder_it_is_the_device_that_says_what_became_of_it(open_page, server):
    [morning_pill, _] = add_in_the_morning(server, morning_pills(), evening_pills())
    home = open_home(open_page)
    morning = home.locator(TODAY).first
    expect(morning.locator(TOO_LATE_MARK)).to_be_visible()

    # A device comes, takes the list, and says so. It has not said what became of anything.
    device = PretendDevice(server.address)
    device.beat()
    device.beat()
    expect(morning.locator(".reminder__state")).to_have_text("Unknown")
    expect(morning.locator(TOO_LATE_MARK)).to_have_count(0)
    expect(morning).to_have_attribute("data-picture", "reminder_unknown")

    device.note(morning_pill["id"], "missed", "2026-12-02T08:00:00")
    device.send_its_reports()
    expect(morning.locator(".reminder__state")).to_have_text("Missed")


def test_what_the_device_reported_is_shown_also_while_it_lacks_a_later_change(open_page, server):
    [morning_pill, _] = add_in_the_morning(server, morning_pills(), evening_pills())
    device = PretendDevice(server.address)
    device.beat()
    device.beat()
    device.note(morning_pill["id"], "done", "2026-12-02T08:00:30")
    device.send_its_reports()
    # The device is away, and the reminder's text is corrected in the web app: the device
    # does not have the reminder as it is now. But what became of this morning's is known.
    PretendDevice(server.address)._ask("PUT", f"api/reminders/{morning_pill['id']}", {**morning_pills(), "text": "Vitamins"})
    home = open_home(open_page)
    morning = home.locator(TODAY).first
    expect(morning.locator(".reminder__state")).to_have_text("Done")
    expect(morning.locator(TOO_LATE_MARK)).to_have_count(0)
