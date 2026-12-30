"""The device's side of the conversation, played by a program that is not a browser
(pretend_device.py), against the real server over the network.

The server's device clock is set by the test: Wednesday, 2 December 2026, at 12:15. The
server asks for a heartbeat every 0.2 seconds, so that a silent device is noticed within a
second.
"""
import json
import time
import urllib.request

import pytest

from browser_fixtures import eventually
from pretend_device import PretendDevice
from reminder_helpers import evening_pills, tea

pytestmark = [pytest.mark.device_time("2026-12-02 12:15"), pytest.mark.device_heartbeat_seconds(0.2)]

HEARTBEAT = "POST api/device/heartbeat"
LAYOUT = "GET api/device/layout"
REMINDERS = "GET api/device/reminders"


@pytest.fixture
def device(server):
    return PretendDevice(server.address)


def as_the_pages_see_it(server):
    """What the web app is told about the device, with the reminders."""
    with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2) as answer:
        return json.load(answer)["device"]


def send(server, method, address, body=None):
    request = urllib.request.Request(
        f"{server.address}/{address}", method=method,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=2) as answer:
        return json.load(answer)


def save_a_layout(server, layout):
    """Save a layout the way an editor page does: open the live channel, become the editor
    in use, send the layout as the draft, and save."""
    with urllib.request.urlopen(f"{server.address}/api/events?role=editor", timeout=5) as channel:
        hello = next(line for line in iter(channel.readline, b"") if line.startswith(b"data: "))
        editor = json.loads(hello[len(b"data: "):])["editor"]
        send(server, "POST", "api/editing/enter", {"editor": editor})
        send(server, "PUT", "api/editing/draft", {"editor": editor, "layout": layout})
        return send(server, "POST", "api/editing/save", {"editor": editor})


# ---- The loop ----------------------------------------------------------------------------------

def test_a_new_device_fetches_everything_with_its_first_heartbeat(server, device):
    server.add_reminder(evening_pills())
    device.beat()

    assert device.asked_since(0)[:3] == [HEARTBEAT, LAYOUT, "GET " + device.layout["screens"][0]["background"]["address"]]
    assert device.asked_since(0)[-1] == REMINDERS
    assert device.layout["screens"] and device.layout["grid"] == {"columns": 6, "rows": 4, "cell_pixels": 80}
    assert device.texts() == ["Evening pills"]
    assert device.cleared_today == {"date": "2026-12-02", "reminder_ids": []}


def test_when_nothing_is_new_a_turn_is_one_small_request(server, device):
    server.add_reminder(evening_pills())
    device.beat()
    so_far = len(device.asked)
    for _ in range(3):
        device.beat()
    assert device.asked_since(so_far) == [HEARTBEAT] * 3
    # Small, with the weather and the rate of the layout's widgets in it.
    assert all(asked.length < 1000 for asked in device.asked[so_far:])


def test_the_heartbeat_tells_the_device_the_time(server, device):
    device.beat()
    assert device.clock == {
        "server_time": "2026-12-02T10:15:00.000000Z",
        "device_date": "2026-12-02", "device_time": "12:15:00", "device_weekday": "wed",
        "utc_offset_minutes": 120,
    }
    server.set_device_time("2026-12-05 23:59:58")
    device.beat()
    assert (device.clock["device_date"], device.clock["device_time"], device.clock["device_weekday"]) == (
        "2026-12-05", "23:59:58", "sat")


def test_the_server_says_how_long_to_wait_and_the_device_follows(server, device):
    assert device.beat()["ask_again_in_seconds"] == 0.2
    assert device.wait_seconds == 0.2


# ---- Reminders: from the web app to the device, and the web app knowing it ------------------------

def test_a_reminder_added_in_the_web_app_reaches_the_device_in_two_heartbeats(server, device):
    device.beat()
    device.beat()
    assert as_the_pages_see_it(server)["changes_waiting"] == 0

    added = server.add_reminder(evening_pills())
    assert as_the_pages_see_it(server)["waiting_reminder_ids"] == [added["id"]]

    # The first heartbeat after the change: the device hears of it and fetches it. It said
    # what it had before it fetched, so the server does not know yet.
    so_far = len(device.asked)
    device.beat()
    assert device.asked_since(so_far) == [HEARTBEAT, REMINDERS]
    assert device.texts() == ["Evening pills"]
    assert as_the_pages_see_it(server)["changes_waiting"] == 1

    # The next one says that it has it.
    device.beat()
    seen = as_the_pages_see_it(server)
    assert (seen["changes_waiting"], seen["waiting_reminder_ids"]) == (0, [])
    assert seen["has_up_to"] == device.reminders_up_to


def test_a_removed_reminder_leaves_the_devices_list(server, device):
    pills = server.add_reminder(evening_pills())
    server.add_reminder(tea())
    device.beat()
    assert device.texts() == ["Evening pills", "Tea"]

    send(server, "DELETE", f"api/reminders/{pills['id']}")
    device.beat()
    assert device.texts() == ["Tea"]
    device.beat()
    assert as_the_pages_see_it(server)["changes_waiting"] == 0


def test_an_item_cleared_from_today_in_the_web_app_reaches_the_device(server, device):
    pills = server.add_reminder(evening_pills())
    device.beat()
    send(server, "POST", f"api/reminders/{pills['id']}/hide-today")
    device.beat()
    assert device.cleared_today == {"date": "2026-12-02", "reminder_ids": [pills["id"]]}
    assert device.texts() == ["Evening pills"]


# ---- The layout ----------------------------------------------------------------------------------

def test_a_saved_layout_reaches_the_device_with_its_background(server, device, one_clock_layout):
    device.beat()
    assert device.layout["revision"] == 0
    pictures_before = set(device.backgrounds)

    one_clock_layout["screens"][0]["background"] = "night-sky"
    assert "static/backgrounds/night-sky.jpg" not in pictures_before
    save_a_layout(server, one_clock_layout)

    so_far = len(device.asked)
    device.beat()
    assert device.asked_since(so_far) == [HEARTBEAT, LAYOUT, "GET static/backgrounds/night-sky.jpg"]
    assert device.layout["revision"] == 1
    assert device.layout["screens"][0]["widgets"] == one_clock_layout["screens"][0]["widgets"]
    picture = device.backgrounds["static/backgrounds/night-sky.jpg"]
    assert picture[:2] == b"\xff\xd8" and len(picture) < 20_000   # a JPEG, and a small one


def test_a_background_the_device_already_has_is_not_fetched_again(server, device, one_clock_layout):
    device.beat()
    one_clock_layout["screens"][0]["background"] = device.layout["screens"][0]["background"]["id"]
    save_a_layout(server, one_clock_layout)
    so_far = len(device.asked)
    device.beat()
    assert device.asked_since(so_far) == [HEARTBEAT, LAYOUT]


# ---- "Device online" -----------------------------------------------------------------------------

def test_the_device_is_online_while_its_heartbeats_keep_coming(server, device):
    assert as_the_pages_see_it(server)["connected"] is False
    with device.switched_on():
        eventually(lambda: as_the_pages_see_it(server)["connected"])
        time.sleep(1.5)   # three times the time after which a silent device is gone
        assert as_the_pages_see_it(server)["connected"] is True
    eventually(lambda: not as_the_pages_see_it(server)["connected"], seconds=3)


def test_a_device_that_comes_back_is_online_again(server, device):
    device.beat()
    eventually(lambda: not as_the_pages_see_it(server)["connected"], seconds=3)
    device.beat()
    assert as_the_pages_see_it(server)["connected"] is True


# ---- When the server is away ---------------------------------------------------------------------

def test_the_device_keeps_what_it_has_while_the_server_is_away_and_goes_on_afterwards(server, device):
    server.add_reminder(evening_pills())
    device.beat()
    device.beat()
    kept = (device.layout, device.texts(), device.reminders_up_to)

    server.stop()
    with pytest.raises(OSError):
        device.beat()
    assert (device.layout, device.texts(), device.reminders_up_to) == kept

    server.start()
    so_far = len(device.asked)
    device.beat()
    # Nothing changed meanwhile, and the server kept what the device had said: one request.
    assert device.asked_since(so_far) == [HEARTBEAT]
    seen = as_the_pages_see_it(server)
    assert (seen["connected"], seen["changes_waiting"], seen["has_up_to"]) == (True, 0, device.reminders_up_to)


def test_a_change_made_while_the_device_was_off_reaches_it_when_it_is_back(server, device):
    device.beat()
    device.beat()
    server.add_reminder(evening_pills())
    server.add_reminder(tea())
    assert as_the_pages_see_it(server)["changes_waiting"] == 2
    with device.switched_on():
        eventually(lambda: as_the_pages_see_it(server)["changes_waiting"] == 0)
    assert device.texts() == ["Evening pills", "Tea"]


# ---- Reports: what became of an item -----------------------------------------------------------------

def todays_items(server):
    with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2) as answer:
        return [(item["text"], item["status"], item.get("until")) for item in json.load(answer)["today"]]


def test_the_web_app_shows_what_the_device_reports(server, device):
    pills = server.add_reminder(tea())   # 16:00
    server.set_device_time("2026-12-02 16:00:10")
    device.beat()
    assert todays_items(server) == [("Tea", "waiting", None)]

    device.note(pills["id"], "rang", "2026-12-02T16:00:00")
    device.send_its_reports()
    assert todays_items(server) == [("Tea", "ringing", None)]

    device.note(pills["id"], "snoozed", "2026-12-02T16:00:20", until="16:10")
    device.send_its_reports()
    assert todays_items(server) == [("Tea", "snoozed", "16:10")]

    server.set_device_time("2026-12-02 16:10:30")
    device.note(pills["id"], "rang", "2026-12-02T16:10:00")
    device.note(pills["id"], "done", "2026-12-02T16:10:25")
    device.send_its_reports()
    assert todays_items(server) == [("Tea", "done", None)]
    assert device.unsent_reports == []


def test_an_item_the_device_said_nothing_about_is_unknown_once_its_time_has_passed(server, device):
    server.add_reminder(tea())
    device.beat()
    server.set_device_time("2026-12-02 16:01:00")
    assert todays_items(server) == [("Tea", "unknown", None)]


def test_reports_made_while_the_server_was_away_arrive_when_it_is_back(server, device):
    pills = server.add_reminder(tea())
    device.beat()

    server.stop()
    device.note(pills["id"], "rang", "2026-12-02T16:00:00")
    device.note(pills["id"], "done", "2026-12-02T16:00:40")
    with pytest.raises(OSError):
        device.send_its_reports()
    assert len(device.unsent_reports) == 2   # kept

    server.start()
    server.set_device_time("2026-12-02 19:00")
    assert todays_items(server) == [("Tea", "unknown", None)]
    device.beat()                            # the next turn of the loop sends what is waiting
    assert device.unsent_reports == []
    assert todays_items(server) == [("Tea", "done", None)]


def test_a_report_whose_answer_was_lost_is_sent_again_and_counts_once(server, device):
    pills = server.add_reminder(tea())
    report = device.note(pills["id"], "done", "2026-12-02T16:00:40")
    device.send_its_reports()
    # The device never saw the answer, so it still has the report, and sends it again.
    device.unsent_reports = [report]
    assert device.send_its_reports() == {"received": [report["id"]], "refused": []}
    assert device.unsent_reports == []
    server.set_device_time("2026-12-02 19:00")
    assert todays_items(server) == [("Tea", "done", None)]


def test_a_report_the_server_does_not_understand_is_dropped_not_sent_forever(server, device):
    pills = server.add_reminder(tea())
    device.note(pills["id"], "eaten", "2026-12-02T16:00:40")
    good = device.note(pills["id"], "done", "2026-12-02T16:00:50")
    answer = device.send_its_reports()
    assert answer["received"] == [good["id"]] and len(answer["refused"]) == 1
    assert device.unsent_reports == []


# ---- What an ESP32 handles easily ------------------------------------------------------------------

def test_every_answer_is_an_ordinary_one_with_its_length_given(server, device, one_clock_layout):
    for _ in range(8):
        server.add_reminder({**evening_pills(), "text": "A text of 25 characters.."})
    save_a_layout(server, one_clock_layout)
    device.beat()
    device.beat()

    device.note("any-reminder", "done", "2026-12-02T08:00:30")
    device.send_its_reports()

    assert {asked.address for asked in device.asked} >= {
        "api/device/heartbeat", "api/device/layout", "api/device/reminders", "api/device/reports",
    }
    for asked in device.asked:
        assert asked.status == 200                                  # no forwarding to follow
        assert int(asked.headers["content-length"]) == asked.length  # the length is given at the start
        assert "transfer-encoding" not in asked.headers             # and the answer comes in one piece
        assert "set-cookie" not in asked.headers
        assert "date" in asked.headers                              # the server's time, in every answer
        if asked.address.startswith("api/"):
            assert asked.headers["content-type"] == "application/json"
            assert asked.length < 4096
        else:
            assert asked.headers["content-type"] == "image/jpeg"
