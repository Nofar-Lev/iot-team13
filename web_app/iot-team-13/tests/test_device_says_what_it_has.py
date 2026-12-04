"""The device page tells the server up to when it has the reminders, in a real browser.

The server's display clock is set by the test: Wednesday, 2 December 2026, at 12:15.
"""
import json
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")

from browser_fixtures import eventually  # noqa: E402
from reminder_helpers import evening_pills, tea  # noqa: E402

pytestmark = pytest.mark.display_time("2026-12-02 12:15")

DEVICE_WINDOW = {"width": 800, "height": 360}
LAPTOP = {"width": 1280, "height": 720}


def reminders_answer(server):
    with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2) as answer:
        return json.load(answer)


def device(server):
    return reminders_answer(server)["device"]


def the_device_has_everything(server):
    answer = reminders_answer(server)
    return answer["device"]["has_up_to"] == answer["complete_up_to"] and answer["device"]["changes_waiting"] == 0


def open_device(open_page, prepare=None):
    page = open_page("/device", DEVICE_WINDOW, prepare=prepare)
    page.wait_for_selector(".display .widget")
    return page


def remove(server, reminder):
    urllib.request.urlopen(urllib.request.Request(f"{server.address}/api/reminders/{reminder['id']}", method="DELETE"), timeout=2)


def test_with_no_device_page_open_the_server_is_told_nothing(server):
    server.add_reminder(evening_pills())
    assert device(server)["has_up_to"] is None
    assert device(server)["changes_waiting"] == 1


def test_a_device_page_that_opens_says_that_it_has_the_reminders(open_page, server):
    server.add_reminder(evening_pills())
    server.add_reminder(tea())
    open_device(open_page)
    eventually(lambda: the_device_has_everything(server))
    assert device(server)["connected"] is True


def test_it_says_so_even_when_there_are_no_reminders_at_all(open_page, server):
    open_device(open_page)
    eventually(lambda: device(server)["has_up_to"] == "")          # "the beginning": the empty list is what it has


def test_it_follows_every_change_made_while_it_is_open(open_page, server):
    open_device(open_page)
    eventually(lambda: the_device_has_everything(server))

    added = server.add_reminder(evening_pills())
    eventually(lambda: the_device_has_everything(server))
    assert device(server)["has_up_to"] != ""

    remove(server, added)
    eventually(lambda: the_device_has_everything(server))


def test_changes_made_while_the_device_page_is_closed_wait_and_are_taken_when_it_opens(open_page, server):
    kept = server.add_reminder(evening_pills())
    device_page = open_device(open_page)
    eventually(lambda: the_device_has_everything(server))
    device_page.close()
    eventually(lambda: device(server)["connected"] is False)

    added = server.add_reminder(tea())                             # the device is away
    remove(server, kept)
    assert device(server)["changes_waiting"] == 2
    assert device(server)["waiting_reminder_ids"] == [added["id"]]  # the removed one has no reminder to name

    open_device(open_page)                                         # it is back
    eventually(lambda: the_device_has_everything(server))


def test_it_tells_the_server_once_for_each_list_and_not_over_and_over(open_page, server):
    told = []

    def count(page):
        page.on("request", lambda request: told.append(request.post_data) if request.url.endswith("/api/device/reminders-received") else None)

    device_page = open_device(open_page, prepare=count)
    eventually(lambda: the_device_has_everything(server))
    server.add_reminder(evening_pills())
    eventually(lambda: the_device_has_everything(server))
    device_page.wait_for_timeout(2500)                             # heartbeats pass; nothing else happens

    assert 1 <= len(told) <= 3                                     # the first list, and the one after the change
    assert len(set(told)) == len(told)                             # never the same thing twice


def test_if_telling_fails_it_tells_again_when_the_next_list_arrives(open_page, server):
    def lose_what_it_says(page):
        page.route("**/api/device/reminders-received", lambda route: route.abort())

    device_page = open_device(open_page, prepare=lose_what_it_says)
    server.add_reminder(evening_pills())
    device_page.wait_for_timeout(800)
    assert device(server)["has_up_to"] is None                     # nothing got through

    device_page.unroute("**/api/device/reminders-received")
    server.add_reminder(tea())                                     # the next list
    eventually(lambda: the_device_has_everything(server))


def test_the_home_page_and_the_editor_are_not_the_device_and_say_nothing(open_page, server):
    server.add_reminder(evening_pills())
    home = open_page("/", LAPTOP)
    home.wait_for_selector("#reminders-card[data-state=shown]")
    editor = open_page("/editor", LAPTOP)
    editor.wait_for_selector("body[data-ready]")
    home.wait_for_timeout(1200)
    assert device(server)["has_up_to"] is None
