"""Every request of the device shows that it is there, not only a heartbeat.

The device makes one request at a time. While it fetches its layout, a picture or its
widgets' values, or sends a recording, no heartbeat can come; it is there all the same, and
the web app must not say "Device offline" (Documentation/the_device_glitches.md).

A request says that it is the device's with a header. Without the header only a heartbeat
counts, as before: a person who tries an address in a browser is not the device.
"""
import pytest

from live_channel import Channel
from server.app import create_app
from server.config import ServerConfig
from server.device_api import DEVICE_HEADER

FROM_THE_DEVICE = {DEVICE_HEADER: "yes"}


@pytest.fixture
def app(config):
    return create_app(config)


def is_the_device_online(app) -> bool:
    """What a home page that opens now is told."""
    channel = Channel(app, "home")
    online = channel.next_news()[1]["device_online"]
    channel.close()
    return online


def test_the_device_is_offline_to_begin_with(app):
    assert is_the_device_online(app) is False


@pytest.mark.parametrize("address", [
    "/api/device/layout", "/api/device/reminders", "/api/device/widget-values", "/api/device/backgrounds",
    "/static/backgrounds/calm-sea.jpg", "/api/assistant",
])
def test_whatever_the_device_asks_for_shows_that_it_is_there(app, address):
    answer = app.test_client().get(address, headers=FROM_THE_DEVICE)
    assert answer.status_code == 200
    assert is_the_device_online(app) is True


def test_a_report_of_the_device_shows_it_too(app):
    app.test_client().post("/api/device/reports", json={"reports": []}, headers=FROM_THE_DEVICE)
    assert is_the_device_online(app) is True


def test_a_request_that_the_server_refuses_shows_it_as_well(app):
    """Whatever it asked, and however wrongly, it came from the device."""
    answer = app.test_client().get("/api/device/no-such-thing", headers=FROM_THE_DEVICE)
    assert answer.status_code == 404
    assert is_the_device_online(app) is True


def test_a_heartbeat_shows_it_with_no_header_as_it_always_did(app):
    app.test_client().post("/api/device/heartbeat")
    assert is_the_device_online(app) is True


def test_a_heartbeat_that_was_not_understood_shows_it_too(app):
    answer = app.test_client().post("/api/device/heartbeat", json={"has": "nothing"})
    assert answer.status_code == 400
    assert is_the_device_online(app) is True


@pytest.mark.parametrize("address", [
    "/api/device/layout", "/api/device/reminders", "/api/device/widget-values", "/api/device/backgrounds",
    "/static/backgrounds/calm-sea.jpg", "/api/assistant", "/api/device/heartbeat",
])
def test_somebody_who_tries_an_address_in_a_browser_is_not_the_device(app, address):
    """The document for the device's programmers tells them to try the addresses in a browser
    first. That must not make the web app say "Device online"."""
    app.test_client().get(address)
    assert is_the_device_online(app) is False


def test_a_header_with_nothing_in_it_says_nothing(app):
    app.test_client().get("/api/device/layout", headers={DEVICE_HEADER: "  "})
    assert is_the_device_online(app) is False


def test_the_header_has_a_name_of_our_own():
    assert DEVICE_HEADER == "X-Smart-Screen-Device"


def test_one_heartbeat_is_counted_once(app):
    """The app counts every request of the device in one place. A heartbeat with the header on
    it is still one sign of life, and one wait for the next."""
    home = Channel(app, "home")
    home.next_news()
    app.test_client().post("/api/device/heartbeat", headers=FROM_THE_DEVICE)
    assert home.next_news_that_is_not_a_heartbeat() == ("device", {"online": True})
    home.close()


def test_the_server_waits_eight_seconds_before_it_says_that_the_device_is_gone():
    """Measured on 57 minutes of a real device (Documentation/the_device_glitches.md): with
    five seconds a working device would have shown as offline five times, with eight never."""
    settings = ServerConfig()
    assert settings.device_gone_after_seconds == 8.0
    assert settings.device_gone_after_seconds > 2 * settings.device_heartbeat_seconds
