"""What the home page shows of a device that only sends heartbeats, in a real browser.

The device is the pretend one (pretend_device.py): a program, not a page. The server asks it
for a heartbeat every 0.2 seconds, so that its silence is noticed within a second.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from pretend_device import PretendDevice  # noqa: E402
from reminder_helpers import evening_pills, tea  # noqa: E402

pytestmark = [pytest.mark.device_time("2026-12-02 12:15"), pytest.mark.device_heartbeat_seconds(0.2)]

LAPTOP = {"width": 1280, "height": 720}
STATUS = "#device-status"
LINE = "#reminders-device-line"


def open_home(open_page):
    home = open_page("/", LAPTOP)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state=shown]")
    return home


def test_the_home_page_follows_the_devices_heartbeats(open_page, server):
    home = open_home(open_page)
    expect(home.locator(STATUS)).to_have_text("Device offline")

    with PretendDevice(server.address).switched_on():
        expect(home.locator(STATUS)).to_have_text("Device online")
        home.wait_for_timeout(1500)   # it stays online for as long as the heartbeats come
        expect(home.locator(STATUS)).to_have_text("Device online")

    # Switched off. Nobody says so: the heartbeats simply stop.
    expect(home.locator(STATUS)).to_have_text("Device offline")


def test_the_home_page_stops_saying_that_changes_wait_once_the_device_took_them(open_page, server):
    server.add_reminder(evening_pills())
    server.add_reminder(tea())
    home = open_home(open_page)
    expect(home.locator(LINE)).to_have_text("2 changes waiting for the device to reconnect")

    device = PretendDevice(server.address)
    with device.switched_on():
        expect(home.locator(LINE)).to_be_hidden()
    assert device.texts() == ["Evening pills", "Tea"]
