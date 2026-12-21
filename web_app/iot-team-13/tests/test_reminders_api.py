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


@pytest.fixture
def add_in_the_morning(client, clock):
    """Add a reminder as if it had been set at seven that morning, and put the clock back.
    A reminder has no item for a time of day that came before it was set, so a test that wants
    today's 08:00 item has to have set the reminder before 08:00."""
    def add_it(reminder):
        now = clock.device_time()
        clock.set("2026-12-02 07:00")
        added = add(client, reminder)
        clock.set(now.isoformat(sep=" "))
        return added
    return add_it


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
        "complete_up_to": "",                                # nothing was ever modified
        "device": {"connected": False, "has_up_to": None, "changes_waiting": 0, "waiting_reminder_ids": []},
    }


def test_the_catalog_of_reminders_is_handed_out(client):
    catalog = client.get("/api/reminder-catalog").get_json()
    assert catalog["longest_text"] == 25
    assert [icon["id"] for icon in catalog["icons"]][:2] == ["bell", "pill"]
    assert catalog["days"][0] == {"id": "sun", "name": "Sunday", "short_name": "Sun"}


def test_the_page_gets_today_the_other_days_and_every_reminder(client, clock):
    clock.set("2026-12-02 07:00")        # added in the morning, while the clinic's 10:30 is still ahead
    for reminder in (morning_pills(), call_the_clinic(), water_the_plants(), take_out_the_bins(), evening_pills(), dentist()):
        add(client, reminder)
    clock.set("2026-12-02 12:15")

    assert today(client) == [
        ("08:00", "Morning pills", "unknown"),
        ("10:30", "Call the clinic", "unknown"),
        ("17:00", "Water the plants", "waiting"),
        ("21:00", "Evening pills", "waiting"),
    ]
    assert other_days(client) == ["Morning pills", "Water the plants", "Take out the bins", "Evening pills", "Dentist"]
    assert len(shown(client)["reminders"]) == 6
    assert shown(client)["revision"] == 6


def test_an_item_of_today_leads_to_its_reminder(client, add_in_the_morning):
    added = add_in_the_morning(morning_pills())
    item = shown(client)["today"][0]
    assert item["reminder_id"] == added["id"]
    assert shown(client)["reminders"] == [added]


def test_the_page_is_told_when_to_ask_again(client, clock):
    add(client, water_the_plants())                          # 17:00
    clock.set("2026-12-02 16:59:30")
    assert shown(client)["ask_again_in_seconds"] == 91       # at 17:01:00 it turns to "unknown"
    clock.set("2026-12-02 17:01:01")
    assert today(client) == [("17:00", "Water the plants", "unknown")]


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


def test_a_text_in_hebrew_is_refused_and_says_which_letters_to_use(client):
    response = client.post("/api/reminders", json={**morning_pills(), "text": "כדורים של הבוקר"})
    assert response.status_code == 400
    assert response.get_json()["problems"] == {
        "text": "English letters, numbers and signs only."}
    assert shown(client)["reminders"] == []


def test_a_curly_apostrophe_is_kept_as_a_plain_one(client):
    assert add(client, {**morning_pills(), "text": "Mom\u2019s pills"})["text"] == "Mom's pills"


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


def test_a_repeating_reminder_whose_hour_has_passed_today_is_accepted_and_starts_tomorrow(client, clock):
    add(client, morning_pills())                             # 08:00 every day, set at 12:15
    assert today(client) == []                               # nothing was missed: at 08:00 it did not exist
    assert other_days(client) == ["Morning pills"]

    clock.set("2026-12-03 09:00")
    assert today(client) == [("08:00", "Morning pills", "unknown")]


def test_a_reminder_set_for_later_today_has_its_item_today(client):
    add(client, evening_pills())                             # 21:00, set at 12:15
    assert today(client) == [("21:00", "Evening pills", "waiting")]


def test_a_reminder_set_in_the_very_minute_it_is_for_still_counts_for_today(client, clock):
    clock.set("2026-12-02 21:00:40")
    add(client, evening_pills())
    assert today(client) == [("21:00", "Evening pills", "waiting")]
    clock.set("2026-12-02 21:01:00")
    assert today(client) == [("21:00", "Evening pills", "unknown")]


def test_a_reminder_set_a_minute_after_its_time_has_nothing_for_today(client, clock):
    clock.set("2026-12-02 21:01:00")
    add(client, evening_pills())
    assert today(client) == []


def test_a_weekly_reminder_set_after_its_time_on_one_of_its_days_starts_on_the_next_of_them(client, clock):
    add(client, {**water_the_plants(), "time": "09:00"})     # Sun, Wed, Thu, Sat; set on Wednesday at 12:15
    assert today(client) == []
    clock.set("2026-12-03 10:00")                            # Thursday
    assert today(client) == [("09:00", "Water the plants", "unknown")]


def test_nothing_that_was_never_due_is_written_down_about_the_day_a_reminder_was_set(config, client, clock):
    add(client, morning_pills())                             # set at 12:15 for 08:00
    add(client, evening_pills())
    clock.set("2026-12-04 09:00")
    shown(client)
    assert recorded(config) == {
        "2026-12-02": [("21:00", "Evening pills", "unknown", False)],
        "2026-12-03": [("08:00", "Morning pills", "unknown", False), ("21:00", "Evening pills", "unknown", False)],
    }


def test_an_item_that_does_not_exist_today_cannot_be_hidden_for_today(client):
    morning = add(client, morning_pills())                   # set at 12:15: no item today
    assert client.post(f"/api/reminders/{morning['id']}/hide-today").status_code == 400


def test_the_times_the_server_keeps_with_a_reminder_are_not_handed_to_a_page(client):
    added = add(client, evening_pills())
    assert set(added) == {"id", "text", "time", "repeat", "icon"}
    answer = shown(client)
    assert all(set(reminder) == {"id", "text", "time", "repeat", "icon"} for reminder in answer["reminders"] + answer["other_days"])
    # And a page cannot set it.
    response = client.post("/api/reminders", json={**evening_pills(), "set_at": "2020-01-01T00:00:00"})
    assert response.status_code == 400


def test_the_clock_that_counts_is_the_devices_and_not_the_machines(config):
    # 23:30 on the device's clock. Whatever the hour is on the machine the tests run on,
    # 23:00 today has passed and 23:45 has not.
    client = create_app(config, clock=ClockTheTestSets("2026-12-02 23:30")).test_client()
    assert client.post("/api/reminders", json={**call_the_clinic(), "time": "23:00"}).status_code == 400
    assert client.post("/api/reminders", json={**call_the_clinic(), "time": "23:45"}).status_code == 201


# --- Changing -----------------------------------------------------------------------------------

def test_changing_a_reminder_replaces_it_and_keeps_its_id(client):
    added = add(client, evening_pills())
    response = client.put(f"/api/reminders/{added['id']}", json={**evening_pills(), "time": "20:30", "text": "Pills"})
    assert response.status_code == 200
    assert response.get_json() == {"revision": 2, "reminder": {"id": added["id"], **evening_pills(), "time": "20:30", "text": "Pills"}}
    assert today(client) == [("20:30", "Pills", "waiting")]


def test_a_time_changed_to_one_that_has_passed_today_starts_tomorrow(client, clock):
    added = add(client, evening_pills())                     # 21:00
    clock.set("2026-12-02 22:00")
    assert today(client) == [("21:00", "Evening pills", "unknown")]

    # At ten in the evening it is moved to seven in the morning.
    assert client.put(f"/api/reminders/{added['id']}", json={**evening_pills(), "time": "07:00"}).status_code == 200
    assert today(client) == []                               # no "unknown 07:00": this morning it was not for 07:00

    clock.set("2026-12-03 08:00")
    assert today(client) == [("07:00", "Evening pills", "unknown")]


def test_a_changed_repeat_starts_from_now_too(client, add_in_the_morning):
    bins = add_in_the_morning({**take_out_the_bins(), "time": "09:00"})          # Monday and Thursday: not today
    assert today(client) == []
    # At 12:15 on Wednesday it becomes "every day": 09:00 has passed, so it starts tomorrow.
    client.put(f"/api/reminders/{bins['id']}", json={**take_out_the_bins(), "time": "09:00", "repeat": {"kind": "daily"}})
    assert today(client) == []


def test_changing_only_the_text_or_the_icon_leaves_todays_item_where_it_is(client, add_in_the_morning):
    morning = add_in_the_morning(morning_pills())
    assert today(client) == [("08:00", "Morning pills", "unknown")]

    client.put(f"/api/reminders/{morning['id']}", json={**morning_pills(), "text": "Vitamins", "icon": "heart"})
    assert today(client) == [("08:00", "Vitamins", "unknown")]


def test_a_change_that_breaks_the_rules_is_refused_and_the_reminder_stays_as_it_was(client):
    added = add(client, morning_pills())
    response = client.put(f"/api/reminders/{added['id']}", json={**morning_pills(), "text": "x" * 26})
    assert response.status_code == 400
    assert list(response.get_json()["problems"]) == ["text"]
    assert shown(client)["reminders"] == [added]
    assert shown(client)["revision"] == 1


def test_a_reminder_cannot_be_changed_into_a_one_time_reminder_in_the_past(client):
    added = add(client, morning_pills())
    response = client.put(f"/api/reminders/{added['id']}", json={**morning_pills(), "repeat": {"kind": "once", "date": WEDNESDAY}})
    assert response.status_code == 400
    assert response.get_json() == {"problems": {"time": "This time has already passed."}}


def test_the_text_and_icon_of_a_one_time_reminder_can_be_changed_after_its_time_has_passed(client, clock):
    clock.set("2026-12-02 09:00")
    clinic = add(client, call_the_clinic())                  # today at 10:30
    clock.set("2026-12-02 12:15")

    response = client.put(f"/api/reminders/{clinic['id']}", json={**call_the_clinic(), "text": "Call the dentist", "icon": "calendar"})
    assert response.status_code == 200
    assert today(client) == [("10:30", "Call the dentist", "unknown")]


def test_a_passed_one_time_reminder_cannot_be_moved_to_another_moment_that_has_passed(client, clock):
    clock.set("2026-12-02 09:00")
    clinic = add(client, call_the_clinic())                  # today at 10:30
    clock.set("2026-12-02 12:15")

    response = client.put(f"/api/reminders/{clinic['id']}", json={**call_the_clinic(), "time": "11:00"})
    assert response.status_code == 400
    assert response.get_json() == {"problems": {"time": "This time has already passed."}}


def test_a_passed_one_time_reminder_can_be_moved_to_a_moment_still_to_come(client, clock):
    clock.set("2026-12-02 09:00")
    clinic = add(client, call_the_clinic())
    clock.set("2026-12-02 12:15")

    assert client.put(f"/api/reminders/{clinic['id']}", json={**call_the_clinic(), "time": "16:00"}).status_code == 200
    assert today(client) == [("16:00", "Call the clinic", "waiting")]


def test_changing_a_reminder_that_is_not_there_is_refused(client):
    response = client.put("/api/reminders/nobody", json=morning_pills())
    assert response.status_code == 404
    assert response.get_json() == {"errors": ["There is no such reminder. It may have been removed elsewhere."]}
    assert shown(client)["reminders"] == []


# --- Removing -----------------------------------------------------------------------------------

def test_removing_a_reminder_takes_it_out_of_both_lists(client, add_in_the_morning):
    morning, _evening = add_in_the_morning(morning_pills()), add(client, evening_pills())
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

def test_hiding_for_today_takes_the_item_out_of_today_and_keeps_the_reminder(client, add_in_the_morning):
    morning, _evening = add_in_the_morning(morning_pills()), add(client, evening_pills())
    response = client.post(f"/api/reminders/{morning['id']}/hide-today")
    assert response.status_code == 200
    assert response.get_json() == {"revision": 3}
    assert today(client) == [("21:00", "Evening pills", "waiting")]
    assert other_days(client) == ["Morning pills", "Evening pills"]      # it stays listed there
    assert len(shown(client)["reminders"]) == 2


def test_tomorrow_a_hidden_reminder_is_back(client, clock, add_in_the_morning):
    morning = add_in_the_morning(morning_pills())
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

def test_at_midnight_today_starts_fresh(client, clock, add_in_the_morning):
    add_in_the_morning(morning_pills())
    add(client, {**call_the_clinic(), "time": "18:00"})      # one time, this Wednesday

    clock.set("2026-12-02 23:59:59")
    assert today(client) == [("08:00", "Morning pills", "unknown"), ("18:00", "Call the clinic", "unknown")]

    clock.set("2026-12-03 00:00:00")
    answer = shown(client)
    assert answer["date"] == "2026-12-03"
    assert today(client) == [("08:00", "Morning pills", "waiting")]
    assert [reminder["text"] for reminder in answer["reminders"]] == ["Morning pills"]   # the one-time one is over


def test_a_one_time_reminder_stays_all_of_its_day_even_after_its_time(client, clock):
    add(client, {**call_the_clinic(), "time": "18:00"})
    clock.set("2026-12-02 23:00")
    assert today(client) == [("18:00", "Call the clinic", "unknown")]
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

def test_reminders_are_kept_in_a_database_next_to_the_saved_layout(config, client):
    add(client, morning_pills())
    assert config.database_path == config.saved_layout_path.with_name("smart_screen.db")
    assert config.database_path.exists()


def test_reminders_survive_a_restart_of_the_server(config, clock, client, add_in_the_morning):
    added = add_in_the_morning(morning_pills())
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
    assert (elsewhere / "smart_screen.db").exists()
    assert not ServerConfig().database_path.exists() or ServerConfig().database_path != elsewhere / "smart_screen.db"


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


# --- The days that have ended are written down --------------------------------------------------------
#
# Nothing shows this record. The tests read it from the database the server keeps it in.

def past_days(config):
    from server.database import Database
    from server.past_days_store import PastDaysStore
    return PastDaysStore(Database(config.database_path))


def recorded(config):
    """Every recorded day as {date: [(time, text, status, hidden), ...]}."""
    return {
        day["date"]: [(item["time"], item["text"], item["status"], item["hidden"]) for item in day["items"]]
        for day in past_days(config).days()
    }


def test_the_record_begins_on_the_day_the_server_is_first_asked(config, client):
    from datetime import date
    shown(client)
    assert past_days(config).recorded_until() == date(2026, 12, 1)       # the day before the pretend Wednesday
    assert recorded(config) == {}


def test_during_the_day_nothing_is_written_down(config, client, clock, add_in_the_morning):
    add_in_the_morning(morning_pills())
    clock.set("2026-12-02 23:59:59")
    shown(client)
    assert recorded(config) == {}


def test_after_midnight_the_day_is_written_down_with_what_became_of_each_item(config, client, clock):
    clock.set("2026-12-02 07:00")
    for reminder in (morning_pills(), call_the_clinic(), take_out_the_bins(), evening_pills()):
        add(client, reminder)

    clock.set("2026-12-03 00:00:01")
    shown(client)
    assert recorded(config) == {"2026-12-02": [
        ("08:00", "Morning pills", "unknown", False),
        ("10:30", "Call the clinic", "unknown", False),
        ("21:00", "Evening pills", "unknown", False),
    ]}
    assert past_days(config).recorded_until().isoformat() == "2026-12-02"


def test_a_one_time_reminder_is_written_down_before_it_is_dropped(config, client, clock):
    add(client, {**call_the_clinic(), "time": "18:00"})
    clock.set("2026-12-03 09:00")
    assert shown(client)["reminders"] == []                              # it is gone from the reminders
    assert recorded(config) == {"2026-12-02": [("18:00", "Call the clinic", "unknown", False)]}


def test_an_item_hidden_with_the_x_is_written_down_and_marked_as_hidden(config, client, clock, add_in_the_morning):
    morning, _evening = add_in_the_morning(morning_pills()), add(client, evening_pills())
    client.post(f"/api/reminders/{morning['id']}/hide-today")
    clock.set("2026-12-03 09:00")
    shown(client)
    assert recorded(config) == {"2026-12-02": [
        ("08:00", "Morning pills", "unknown", True),
        ("21:00", "Evening pills", "unknown", False),
    ]}


def test_a_day_is_written_down_only_once_however_often_the_server_is_asked(config, client, clock, add_in_the_morning):
    add_in_the_morning(morning_pills())
    clock.set("2026-12-03 09:00")
    for _ in range(5):
        shown(client)
    assert list(recorded(config)) == ["2026-12-02"]


def test_days_in_which_nobody_asked_are_all_written_down(config, client, clock, add_in_the_morning):
    add_in_the_morning(morning_pills())
    add(client, take_out_the_bins())                 # Monday and Thursday
    clock.set("2026-12-05 10:00")                    # Saturday: nobody asked on Thursday or Friday
    shown(client)
    assert recorded(config) == {
        "2026-12-02": [("08:00", "Morning pills", "unknown", False)],
        "2026-12-03": [("08:00", "Morning pills", "unknown", False), ("19:00", "Take out the bins", "unknown", False)],
        "2026-12-04": [("08:00", "Morning pills", "unknown", False)],
    }


def test_a_change_made_the_next_day_does_not_alter_what_was_written_about_yesterday(config, client, clock, add_in_the_morning):
    added = add_in_the_morning(morning_pills())
    clock.set("2026-12-03 09:00")
    # The first thing the server hears on Thursday is the change itself.
    client.put(f"/api/reminders/{added['id']}", json={**morning_pills(), "text": "Vitamins", "time": "09:30"})
    assert recorded(config) == {"2026-12-02": [("08:00", "Morning pills", "unknown", False)]}


def test_a_reminder_added_the_next_day_is_not_in_yesterdays_record(config, client, clock, add_in_the_morning):
    add_in_the_morning(morning_pills())
    clock.set("2026-12-03 09:00")
    add(client, evening_pills())
    assert recorded(config) == {"2026-12-02": [("08:00", "Morning pills", "unknown", False)]}


def test_a_reminder_removed_the_next_day_is_still_in_yesterdays_record(config, client, clock, add_in_the_morning):
    added = add_in_the_morning(morning_pills())
    clock.set("2026-12-03 07:00")
    client.delete(f"/api/reminders/{added['id']}")
    assert recorded(config) == {"2026-12-02": [("08:00", "Morning pills", "unknown", False)]}


def test_a_reminder_removed_after_its_time_today_keeps_todays_item_for_the_record(config, client, clock, add_in_the_morning):
    morning, _evening = add_in_the_morning(morning_pills()), add(client, evening_pills())
    client.delete(f"/api/reminders/{morning['id']}")         # at 12:15: its 08:00 has passed
    assert today(client) == [("21:00", "Evening pills", "waiting")]

    clock.set("2026-12-03 09:00")
    shown(client)
    assert recorded(config) == {"2026-12-02": [
        ("08:00", "Morning pills", "unknown", False),
        ("21:00", "Evening pills", "unknown", False),
    ]}


def test_the_item_of_a_removed_reminder_is_not_in_the_record_before_its_day_has_ended(config, client, clock, add_in_the_morning):
    morning = add_in_the_morning(morning_pills())
    client.delete(f"/api/reminders/{morning['id']}")
    clock.set("2026-12-02 23:00")
    shown(client)
    assert recorded(config) == {}


def test_a_reminder_removed_before_its_time_today_leaves_nothing_for_the_record(config, client, clock, add_in_the_morning):
    morning, evening = add_in_the_morning(morning_pills()), add(client, evening_pills())
    client.delete(f"/api/reminders/{evening['id']}")         # at 12:15: its 21:00 never came
    clock.set("2026-12-03 09:00")
    shown(client)
    assert recorded(config) == {"2026-12-02": [("08:00", "Morning pills", "unknown", False)]}


def test_a_hidden_item_whose_reminder_is_then_removed_is_recorded_as_hidden(config, client, clock, add_in_the_morning):
    morning = add_in_the_morning(morning_pills())
    client.post(f"/api/reminders/{morning['id']}/hide-today")
    client.delete(f"/api/reminders/{morning['id']}")
    clock.set("2026-12-03 09:00")
    shown(client)
    assert recorded(config) == {"2026-12-02": [("08:00", "Morning pills", "unknown", True)]}


def test_the_record_goes_on_after_a_restart_of_the_server(config, clock, client, add_in_the_morning):
    add_in_the_morning(morning_pills())
    clock.set("2026-12-03 09:00")
    shown(client)

    after_restart = create_app(config, clock=clock).test_client()
    clock.set("2026-12-04 09:00")
    shown(after_restart)
    assert list(recorded(config)) == ["2026-12-02", "2026-12-03"]


def test_days_that_passed_while_the_server_was_off_are_written_down_when_it_is_back(config, clock, client, add_in_the_morning):
    add_in_the_morning(morning_pills())
    clock.set("2026-12-05 09:00")                    # it was off from Wednesday to Saturday
    shown(create_app(config, clock=clock).test_client())
    assert list(recorded(config)) == ["2026-12-02", "2026-12-03", "2026-12-04"]


def test_nothing_of_the_record_is_handed_to_a_page(client, clock, add_in_the_morning):
    add_in_the_morning(morning_pills())
    clock.set("2026-12-03 09:00")
    answer = shown(client)
    assert set(answer) == {
        "revision", "date", "time", "today", "other_days", "reminders", "ask_again_in_seconds", "complete_up_to", "device",
    }
    assert answer["date"] == "2026-12-03"
    assert len(answer["today"]) == 1                         # today's item of the reminder, and nothing of yesterday's


def test_writing_a_day_down_is_not_a_change_that_pages_hear_of(app, client, clock, add_in_the_morning):
    add_in_the_morning(morning_pills())
    home = Channel(app, "home")
    home.next_news()
    clock.set("2026-12-03 09:00")
    shown(client)                                    # the day is written down here
    add(client, evening_pills())
    assert home.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": 2})
    home.close()


def test_a_server_told_to_keep_its_files_elsewhere_keeps_the_record_there(tmp_path, clock):
    from run_server import read_command_line

    elsewhere = tmp_path / "kept" / "by-the-machine"
    config = read_command_line(ServerConfig(), ["--port", "23634", "--saved-layouts-folder", str(elsewhere)])
    client = create_app(config, clock=clock).test_client()
    add(client, evening_pills())                     # 21:00, still ahead when it is set
    clock.set("2026-12-03 09:00")
    shown(client)
    assert list(recorded(config)) == ["2026-12-02"]
    assert config.database_path == elsewhere / "smart_screen.db"


# --- What the device has -------------------------------------------------------------------------------
#
# The device says up to when it has the reminders; the server works out what it lacks.

def device_says_it_has(client, up_to):
    response = client.post("/api/device/reminders-received", json={"up_to": up_to})
    assert response.status_code == 200, response.get_json()
    return response.get_json()["has_up_to"]


def device_takes_the_list(client):
    """What the device does: fetch the reminders, and say back up to when the list is complete."""
    return device_says_it_has(client, shown(client)["complete_up_to"])


def device(client):
    return shown(client)["device"]


def test_the_list_says_up_to_when_it_is_complete_in_the_servers_time(client, clock):
    assert shown(client)["complete_up_to"] == ""             # before anything was ever modified
    add(client, evening_pills())                             # at 12:15 in Israel, which is 10:15 in world time
    assert shown(client)["complete_up_to"] == "2026-12-02T10:15:00.000000Z"

    clock.set("2026-12-02 13:00")
    add(client, tea_at_four())
    assert shown(client)["complete_up_to"] == "2026-12-02T11:00:00.000000Z"


def tea_at_four():
    return {"text": "Tea", "time": "16:00", "repeat": {"kind": "daily"}, "icon": "meal"}


def test_a_device_that_has_never_said_anything_lacks_every_reminder(client):
    evening, tea = add(client, evening_pills()), add(client, tea_at_four())
    assert device(client) == {
        "connected": False, "has_up_to": None, "changes_waiting": 2, "waiting_reminder_ids": [evening["id"], tea["id"]],
    }


def test_after_the_device_takes_the_list_nothing_is_waiting(client):
    add(client, evening_pills())
    kept = device_takes_the_list(client)
    assert kept == shown(client)["complete_up_to"]
    assert device(client) == {"connected": False, "has_up_to": kept, "changes_waiting": 0, "waiting_reminder_ids": []}


def test_a_reminder_added_after_the_device_last_took_the_list_is_waiting(client, clock):
    add(client, evening_pills())
    device_takes_the_list(client)
    clock.set("2026-12-02 13:00")
    tea = add(client, tea_at_four())
    assert device(client)["changes_waiting"] == 1
    assert device(client)["waiting_reminder_ids"] == [tea["id"]]

    device_takes_the_list(client)
    assert device(client)["changes_waiting"] == 0


def test_a_reminder_changed_three_times_is_one_change_waiting(client, clock):
    evening = add(client, evening_pills())
    device_takes_the_list(client)
    for minute, text in enumerate(("One", "Two", "Three"), start=1):
        clock.set(f"2026-12-02 13:0{minute}")
        client.put(f"/api/reminders/{evening['id']}", json={**evening_pills(), "text": text})
    assert device(client)["changes_waiting"] == 1
    assert device(client)["waiting_reminder_ids"] == [evening["id"]]


def test_a_removed_reminder_is_a_change_waiting_with_no_reminder_to_mark(client, clock):
    evening, tea = add(client, evening_pills()), add(client, tea_at_four())
    device_takes_the_list(client)
    clock.set("2026-12-02 13:00")
    client.delete(f"/api/reminders/{tea['id']}")

    assert [reminder["text"] for reminder in shown(client)["reminders"]] == ["Evening pills"]    # it is gone from every list
    assert device(client)["changes_waiting"] == 1
    assert device(client)["waiting_reminder_ids"] == []

    device_takes_the_list(client)                            # the device hears that it is gone
    assert device(client)["changes_waiting"] == 0


def test_a_reminder_added_and_removed_while_the_device_is_away_leaves_nothing_waiting(client, clock):
    add(client, evening_pills())
    device_takes_the_list(client)
    clock.set("2026-12-02 13:00")
    tea = add(client, tea_at_four())
    client.delete(f"/api/reminders/{tea['id']}")
    assert device(client)["changes_waiting"] == 0


def test_clearing_an_item_from_today_is_a_change_the_device_has_to_hear_of(client, add_in_the_morning):
    morning = add_in_the_morning(morning_pills())
    device_takes_the_list(client)
    client.post(f"/api/reminders/{morning['id']}/hide-today")
    assert device(client)["waiting_reminder_ids"] == [morning["id"]]


def test_a_day_ending_is_not_a_change(client, clock):
    add(client, evening_pills())
    add(client, {**call_the_clinic(), "time": "18:00"})      # one time, today
    device_takes_the_list(client)
    clock.set("2026-12-03 09:00")                            # the one-time reminder is over and was dropped
    assert shown(client)["reminders"][0]["text"] == "Evening pills"
    assert device(client)["changes_waiting"] == 0


def test_a_device_that_claims_a_time_that_has_not_come_is_believed_only_up_to_now(client, clock):
    add(client, evening_pills())
    kept = device_says_it_has(client, "2099-01-01T00:00:00.000000Z")
    assert kept == shown(client)["complete_up_to"]

    clock.set("2026-12-02 13:00")
    add(client, tea_at_four())                               # so this one is still waiting
    assert device(client)["changes_waiting"] == 1


def test_a_device_that_was_reset_says_that_it_has_nothing_and_lacks_everything_again(client):
    evening = add(client, evening_pills())
    device_takes_the_list(client)
    assert device_says_it_has(client, "") == ""              # "the beginning": it has nothing
    assert device(client)["waiting_reminder_ids"] == [evening["id"]]


@pytest.mark.parametrize("body", [None, {}, {"up_to": None}, {"up_to": 12}, {"up_to": "yesterday"}, {"up_to": "2026-12-02 10:15"}, "soon"])
def test_what_the_device_says_must_be_a_time_the_server_gave(client, body):
    add(client, evening_pills())
    response = client.post("/api/device/reminders-received", json=body)
    assert response.status_code == 400
    assert device(client)["has_up_to"] is None


def test_what_the_device_has_survives_a_restart_of_the_server(config, clock, client):
    add(client, evening_pills())
    kept = device_takes_the_list(client)
    after_restart = create_app(config, clock=clock).test_client()
    assert device(after_restart)["has_up_to"] == kept
    assert device(after_restart)["changes_waiting"] == 0


def test_every_page_hears_when_the_device_says_what_it_has(app, client):
    add(client, evening_pills())
    home = Channel(app, "home")
    home.next_news()
    kept = device_takes_the_list(client)
    assert home.next_news_that_is_not_a_heartbeat() == ("device_reminders", {"has_up_to": kept})
    home.close()


def test_the_answer_says_whether_the_device_is_connected(app, client):
    assert device(client)["connected"] is False
    connected_device = Channel(app, "device")
    connected_device.next_news()
    assert device(client)["connected"] is True
    connected_device.close()


def test_the_devices_address_is_under_the_apps_path(config):
    plain = Client(create_app(config))
    assert plain.post("/api/device/reminders-received", json={"up_to": ""}).status_code == 404
    assert plain.post("/iot-team-13/api/device/reminders-received", json={"up_to": ""}).status_code == 200
