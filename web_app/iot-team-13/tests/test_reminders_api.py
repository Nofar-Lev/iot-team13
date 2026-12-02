"""The addresses for reminders, through the whole server, with a clock the test sets.

The pretend moment is Wednesday, 2 December 2026, at 12:15.
"""
from dataclasses import replace

import pytest
from werkzeug.test import Client

from live_channel import Channel
from reminder_helpers import (
    WEDNESDAY, ClockTheTestSets, call_the_clinic, dentist, evening_pills, morning_pills, take_out_the_bins,
    water_the_plants,
)
from server.app import create_app
from server.config import ServerConfig


@pytest.fixture
def clock():
    return ClockTheTestSets("2026-12-02 12:15")


@pytest.fixture
def app(config, clock):
    return create_app(config, clock=clock)


@pytest.fixture
def client(app):
    return app.test_client()


def add(client, reminder):
    """Add a reminder and hand back the one the server kept, with its id."""
    response = client.post("/api/reminders", json=reminder)
    assert response.status_code == 201, response.get_json()
    return response.get_json()["reminder"]


def shown(client):
    return client.get("/api/reminders").get_json()


def today(client):
    return [(item["time"], item["text"], item["status"]) for item in shown(client)["today"]]


def other_days(client):
    return [reminder["text"] for reminder in shown(client)["other_days"]]


# --- Reading -----------------------------------------------------------------------------------

def test_with_no_reminders_there_is_nothing_to_show(client):
    assert shown(client) == {
        "revision": 0,
        "date": WEDNESDAY,
        "time": "12:15",
        "today": [],
        "other_days": [],
        "reminders": [],
        "ask_again_in_seconds": 11 * 3600 + 45 * 60 + 1,     # until midnight
    }


def test_the_catalog_of_reminders_is_handed_out(client):
    catalog = client.get("/api/reminder-catalog").get_json()
    assert catalog["longest_text"] == 40
    assert [icon["id"] for icon in catalog["icons"]][:2] == ["bell", "pill"]
    assert catalog["days"][0] == {"id": "sun", "name": "Sunday", "short_name": "Sun"}


def test_the_page_gets_today_the_other_days_and_every_reminder(client, clock):
    clock.set("2026-12-02 07:00")        # added in the morning, while the clinic's 10:30 is still ahead
    for reminder in (morning_pills(), call_the_clinic(), water_the_plants(), take_out_the_bins(), evening_pills(), dentist()):
        add(client, reminder)
    clock.set("2026-12-02 12:15")

    assert today(client) == [
        ("08:00", "Morning pills", "missed"),
        ("10:30", "Call the clinic", "missed"),
        ("17:00", "Water the plants", "waiting"),
        ("21:00", "Evening pills", "waiting"),
    ]
    assert other_days(client) == ["Morning pills", "Water the plants", "Take out the bins", "Evening pills", "Dentist"]
    assert len(shown(client)["reminders"]) == 6
    assert shown(client)["revision"] == 6


def test_an_item_of_today_leads_to_its_reminder(client):
    added = add(client, morning_pills())
    item = shown(client)["today"][0]
    assert item["reminder_id"] == added["id"]
    assert shown(client)["reminders"] == [added]


def test_the_page_is_told_when_to_ask_again(client, clock):
    add(client, water_the_plants())                          # 17:00
    clock.set("2026-12-02 16:59:30")
    assert shown(client)["ask_again_in_seconds"] == 91       # at 17:01:00 it turns to "missed"
    clock.set("2026-12-02 17:01:01")
    assert today(client) == [("17:00", "Water the plants", "missed")]


# --- Adding -------------------------------------------------------------------------------------

def test_adding_a_reminder_answers_with_it_and_its_id(client):
    response = client.post("/api/reminders", json=morning_pills())
    assert response.status_code == 201
    answer = response.get_json()
    assert answer["revision"] == 1
    assert answer["reminder"] == {"id": answer["reminder"]["id"], **morning_pills()}


def test_what_is_added_is_kept_in_its_tidy_form(client):
    untidy = {"text": "  Water the plants ", "time": "17:00", "icon": "water",
              "repeat": {"kind": "weekly", "days": ["sat", "wed", "sun", "thu"]}}
    added = add(client, untidy)
    assert added["text"] == "Water the plants"
    assert added["repeat"]["days"] == ["sun", "wed", "thu", "sat"]


def test_a_reminder_that_breaks_the_rules_is_refused_with_each_problem_by_its_field(client):
    response = client.post("/api/reminders", json={"text": "", "time": "soon", "repeat": {"kind": "daily"}, "icon": "pill"})
    assert response.status_code == 400
    assert response.get_json() == {"problems": {"text": "Write what to remember.", "time": "Choose a time."}}
    assert shown(client)["reminders"] == []
    assert shown(client)["revision"] == 0


@pytest.mark.parametrize("body", [None, "Morning pills", [], 12])
def test_a_request_that_holds_no_reminder_is_refused(client, body):
    response = client.post("/api/reminders", json=body)
    assert response.status_code == 400
    assert "problems" in response.get_json()


def test_a_request_that_is_not_json_is_refused(client):
    response = client.post("/api/reminders", data="remind me", content_type="text/plain")
    assert response.status_code == 400
    assert shown(client)["reminders"] == []


def test_a_one_time_reminder_whose_time_has_passed_is_refused(client):
    earlier_today = {**call_the_clinic(), "time": "09:00"}
    response = client.post("/api/reminders", json=earlier_today)
    assert response.status_code == 400
    assert response.get_json() == {"problems": {"time": "This time has already passed."}}
    assert shown(client)["reminders"] == []


def test_a_one_time_reminder_later_today_is_accepted(client):
    add(client, {**call_the_clinic(), "time": "12:15"})      # this very minute
    add(client, {**call_the_clinic(), "time": "18:00"})
    assert [status for _time, _text, status in today(client)] == ["waiting", "waiting"]


def test_a_repeating_reminder_whose_hour_has_passed_today_is_accepted(client):
    add(client, morning_pills())
    assert today(client) == [("08:00", "Morning pills", "missed")]


def test_the_clock_that_counts_is_the_displays_and_not_the_machines(config):
    # 23:30 on the display's clock. Whatever the hour is on the machine the tests run on,
    # 23:00 today has passed and 23:45 has not.
    client = create_app(config, clock=ClockTheTestSets("2026-12-02 23:30")).test_client()
    assert client.post("/api/reminders", json={**call_the_clinic(), "time": "23:00"}).status_code == 400
    assert client.post("/api/reminders", json={**call_the_clinic(), "time": "23:45"}).status_code == 201


# --- Changing -----------------------------------------------------------------------------------

def test_changing_a_reminder_replaces_it_and_keeps_its_id(client):
    added = add(client, morning_pills())
    response = client.put(f"/api/reminders/{added['id']}", json={**morning_pills(), "time": "07:30", "text": "Pills"})
    assert response.status_code == 200
    assert response.get_json() == {"revision": 2, "reminder": {"id": added["id"], **morning_pills(), "time": "07:30", "text": "Pills"}}
    assert today(client) == [("07:30", "Pills", "missed")]


def test_a_change_that_breaks_the_rules_is_refused_and_the_reminder_stays_as_it_was(client):
    added = add(client, morning_pills())
    response = client.put(f"/api/reminders/{added['id']}", json={**morning_pills(), "text": "x" * 41})
    assert response.status_code == 400
    assert list(response.get_json()["problems"]) == ["text"]
    assert shown(client)["reminders"] == [added]
    assert shown(client)["revision"] == 1


def test_a_reminder_cannot_be_changed_into_a_one_time_reminder_in_the_past(client):
    added = add(client, morning_pills())
    response = client.put(f"/api/reminders/{added['id']}", json={**morning_pills(), "repeat": {"kind": "once", "date": WEDNESDAY}})
    assert response.status_code == 400
    assert response.get_json() == {"problems": {"time": "This time has already passed."}}


def test_changing_a_reminder_that_is_not_there_is_refused(client):
    response = client.put("/api/reminders/nobody", json=morning_pills())
    assert response.status_code == 404
    assert response.get_json() == {"errors": ["There is no such reminder. It may have been removed elsewhere."]}
    assert shown(client)["reminders"] == []


# --- Removing -----------------------------------------------------------------------------------

def test_removing_a_reminder_takes_it_out_of_both_lists(client):
    morning, _evening = add(client, morning_pills()), add(client, evening_pills())
    response = client.delete(f"/api/reminders/{morning['id']}")
    assert response.status_code == 200
    assert response.get_json() == {"revision": 3}
    assert today(client) == [("21:00", "Evening pills", "waiting")]
    assert other_days(client) == ["Evening pills"]


def test_removing_a_reminder_that_is_not_there_is_refused(client):
    assert client.delete("/api/reminders/nobody").status_code == 404


def test_removing_twice_is_refused_the_second_time(client):
    added = add(client, morning_pills())
    assert client.delete(f"/api/reminders/{added['id']}").status_code == 200
    assert client.delete(f"/api/reminders/{added['id']}").status_code == 404


# --- Hiding for today ----------------------------------------------------------------------------

def test_hiding_for_today_takes_the_item_out_of_today_and_keeps_the_reminder(client):
    morning, _evening = add(client, morning_pills()), add(client, evening_pills())
    response = client.post(f"/api/reminders/{morning['id']}/hide-today")
    assert response.status_code == 200
    assert response.get_json() == {"revision": 3}
    assert today(client) == [("21:00", "Evening pills", "waiting")]
    assert other_days(client) == ["Morning pills", "Evening pills"]      # it stays listed there
    assert len(shown(client)["reminders"]) == 2


def test_tomorrow_a_hidden_reminder_is_back(client, clock):
    morning = add(client, morning_pills())
    client.post(f"/api/reminders/{morning['id']}/hide-today")
    assert today(client) == []
    clock.set("2026-12-03 07:00")
    assert today(client) == [("08:00", "Morning pills", "waiting")]


def test_a_reminder_that_is_not_due_today_cannot_be_hidden_for_today(client):
    bins = add(client, take_out_the_bins())          # Monday and Thursday
    response = client.post(f"/api/reminders/{bins['id']}/hide-today")
    assert response.status_code == 400
    assert shown(client)["revision"] == 1


def test_hiding_a_reminder_that_is_not_there_is_refused(client):
    assert client.post("/api/reminders/nobody/hide-today").status_code == 404


# --- Midnight ------------------------------------------------------------------------------------

def test_at_midnight_today_starts_fresh(client, clock):
    add(client, morning_pills())
    add(client, {**call_the_clinic(), "time": "18:00"})      # one time, this Wednesday

    clock.set("2026-12-02 23:59:59")
    assert today(client) == [("08:00", "Morning pills", "missed"), ("18:00", "Call the clinic", "missed")]

    clock.set("2026-12-03 00:00:00")
    answer = shown(client)
    assert answer["date"] == "2026-12-03"
    assert today(client) == [("08:00", "Morning pills", "waiting")]
    assert [reminder["text"] for reminder in answer["reminders"]] == ["Morning pills"]   # the one-time one is over


def test_a_one_time_reminder_stays_all_of_its_day_even_after_its_time(client, clock):
    add(client, {**call_the_clinic(), "time": "18:00"})
    clock.set("2026-12-02 23:00")
    assert today(client) == [("18:00", "Call the clinic", "missed")]
    assert other_days(client) == []


def test_the_day_passing_does_not_count_as_a_change(client, clock):
    add(client, {**call_the_clinic(), "time": "18:00"})
    clock.set("2026-12-03 09:00")
    assert shown(client)["reminders"] == []
    assert shown(client)["revision"] == 1


# --- Everyone hears of a change -------------------------------------------------------------------

def test_every_change_is_announced_on_the_live_channel(app, client):
    home = Channel(app, "home")
    home.next_news()                                         # the hello

    added = add(client, morning_pills())
    assert home.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": 1})
    client.put(f"/api/reminders/{added['id']}", json=evening_pills())
    assert home.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": 2})
    client.post(f"/api/reminders/{added['id']}/hide-today")
    assert home.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": 3})
    client.delete(f"/api/reminders/{added['id']}")
    assert home.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": 4})
    home.close()


def test_the_display_and_an_editor_hear_of_it_too(app, client):
    device, editor = Channel(app, "device"), Channel(app, "editor")
    device.next_news()
    editor.next_news()
    add(client, morning_pills())
    assert device.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": 1})
    assert editor.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": 1})
    device.close()
    editor.close()


def test_what_is_refused_or_only_read_is_not_announced(app, client):
    home = Channel(app, "home")
    home.next_news()

    client.post("/api/reminders", json={**morning_pills(), "text": ""})      # refused
    client.put("/api/reminders/nobody", json=morning_pills())                # not there
    client.delete("/api/reminders/nobody")
    client.post("/api/reminders/nobody/hide-today")
    shown(client)                                                            # only read
    add(client, morning_pills())

    # The first news after all of that is the one real change.
    assert home.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": 1})
    home.close()


def test_a_change_of_reminders_leaves_the_layout_alone(client, default_layout):
    before = client.get("/api/layout").get_json()
    add(client, morning_pills())
    assert client.get("/api/layout").get_json() == before


# --- Where they are kept, and where they answer ------------------------------------------------------

def test_reminders_are_kept_next_to_the_saved_layout(config, client):
    add(client, morning_pills())
    assert config.reminders_path == config.saved_layout_path.with_name("reminders.json")
    assert config.reminders_path.exists()


def test_reminders_survive_a_restart_of_the_server(config, clock, client):
    added = add(client, morning_pills())
    client.post(f"/api/reminders/{added['id']}/hide-today")

    after_restart = create_app(config, clock=clock).test_client()
    assert shown(after_restart)["reminders"] == [added]
    assert today(after_restart) == []
    assert shown(after_restart)["revision"] == 2


def test_a_server_told_to_keep_its_files_elsewhere_keeps_the_reminders_there(tmp_path, clock):
    from run_server import read_command_line

    elsewhere = tmp_path / "kept" / "by-the-machine"
    config = read_command_line(ServerConfig(), ["--port", "23634", "--saved-layouts-folder", str(elsewhere)])
    add(create_app(config, clock=clock).test_client(), morning_pills())
    assert (elsewhere / "reminders.json").exists()


def test_the_real_clock_is_used_when_no_other_is_given(config):
    answer = shown(create_app(config).test_client())
    assert answer["today"] == []
    assert len(answer["date"]) == 10 and len(answer["time"]) == 5


@pytest.mark.parametrize("address", ["/api/reminders", "/api/reminder-catalog"])
def test_the_addresses_are_under_the_apps_path_and_nowhere_else(config, address):
    plain = Client(create_app(config))
    assert plain.get(address).status_code == 404
    assert plain.get("/iot-team-13" + address).status_code == 200


def test_the_answers_are_never_kept_by_a_browser(client):
    assert "no-store" in client.get("/api/reminders").headers.get("Cache-Control", "")
