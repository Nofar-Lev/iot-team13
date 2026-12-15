"""The page that plays the device reports what became of reminders, in a real browser.

It plays a device that nobody touches: it does not ring and has no Done. So of a reminder
whose time has passed it reports "missed", at the address the real device uses.

The server's device clock is set by the test: Wednesday, 2 December 2026, at 12:15.
"""
import json
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import eventually  # noqa: E402
from pretend_device import PretendDevice  # noqa: E402
from reminder_helpers import add_in_the_morning, evening_pills, lines_of, morning_pills, tea  # noqa: E402

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

DEVICE_WINDOW = {"width": 800, "height": 360}
LAPTOP = {"width": 1280, "height": 720}
TODAY = "#reminders-today .reminder"


def todays_items(server):
    with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2) as answer:
        return [(item["text"], item["status"]) for item in json.load(answer)["today"]]


def open_home(open_page):
    home = open_page("/", LAPTOP)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state=shown]")
    return home


def open_device(open_page, prepare=None):
    page = open_page("/device", DEVICE_WINDOW, prepare=prepare)
    page.wait_for_selector(".display .widget")
    return page


def test_with_no_device_an_item_whose_time_passed_stays_as_it_is(open_page, server):
    add_in_the_morning(server, morning_pills(), evening_pills())
    home = open_home(open_page)
    assert lines_of(home, TODAY) == ["08:00 Morning pills", "21:00 Evening pills"]
    expect(home.locator(TODAY).first).to_have_attribute("data-too-late-for-device", "true")


def test_the_device_page_reports_what_has_passed_as_missed(open_page, server):
    add_in_the_morning(server, morning_pills(), evening_pills())
    home = open_home(open_page)
    expect(home.locator(TODAY).first).to_have_attribute("data-too-late-for-device", "true")

    # The device comes: it takes the reminders, and then it is the device that says what
    # became of the one whose time has passed.
    open_device(open_page)
    expect(home.locator(TODAY).first.locator(".reminder__state")).to_have_text("Missed")
    assert todays_items(server) == [("Morning pills", "missed"), ("Evening pills", "waiting")]


def test_it_reports_at_the_address_of_the_real_device(open_page, server):
    add_in_the_morning(server, morning_pills())
    sent = []

    def listen(page):
        page.on("request", lambda request: sent.append(request) if request.url.endswith("/api/device/reports") else None)

    open_device(open_page, prepare=listen)
    eventually(lambda: todays_items(server) == [("Morning pills", "missed")])
    [report] = json.loads(sent[0].post_data)["reports"]
    assert sent[0].method == "POST"
    assert (report["what"], report["date"], report["at"]) == ("missed", "2026-12-02", "2026-12-02T08:00:00")


def test_an_item_whose_time_passes_while_the_device_page_is_open_turns_to_missed(open_page, server):
    add_in_the_morning(server, tea())                       # at 16:00
    device = open_device(open_page)
    assert todays_items(server) == [("Tea", "waiting")]

    server.set_device_time("2026-12-02 16:01")
    device.evaluate("document.dispatchEvent(new Event('visibilitychange'))")   # the page is looked at again
    eventually(lambda: todays_items(server) == [("Tea", "missed")])


def test_it_says_nothing_about_an_item_that_is_still_to_come(open_page, server):
    add_in_the_morning(server, evening_pills())
    sent = []

    def listen(page):
        page.on("request", lambda request: sent.append(request.url) if request.url.endswith("/api/device/reports") else None)

    device = open_device(open_page, prepare=listen)
    device.wait_for_timeout(700)
    assert sent == []
    assert todays_items(server) == [("Evening pills", "waiting")]


def test_it_leaves_alone_what_a_device_already_reported(open_page, server):
    [pills] = add_in_the_morning(server, morning_pills())
    real_device = PretendDevice(server.address)
    real_device.note(pills["id"], "done", "2026-12-02T08:02:10")
    real_device.send_its_reports()

    device = open_device(open_page)
    device.wait_for_timeout(700)
    assert todays_items(server) == [("Morning pills", "done")]


def test_what_a_real_device_reports_counts_over_the_pages_missed(open_page, server):
    [pills] = add_in_the_morning(server, morning_pills())
    open_device(open_page)
    eventually(lambda: todays_items(server) == [("Morning pills", "missed")])

    # A device with a Done button says what really happened, two minutes after the time.
    real_device = PretendDevice(server.address)
    real_device.note(pills["id"], "done", "2026-12-02T08:02:10")
    real_device.send_its_reports()
    assert todays_items(server) == [("Morning pills", "done")]


def test_an_item_that_was_cleared_from_today_is_not_reported(open_page, server):
    [pills] = add_in_the_morning(server, morning_pills())
    urllib.request.urlopen(urllib.request.Request(f"{server.address}/api/reminders/{pills['id']}/hide-today", method="POST"), timeout=2)
    device = open_device(open_page)
    device.wait_for_timeout(700)
    server.set_device_time("2026-12-03 00:00:05")
    with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2):
        pass
    # Nothing was reported about Wednesday: the page had no such item to speak of.
    real_device = PretendDevice(server.address)
    real_device.note(pills["id"], "done", "2026-12-02T08:02:10")
    assert real_device.send_its_reports()["received"] == ["report-1"]
