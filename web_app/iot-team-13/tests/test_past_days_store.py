"""Keeping the record of the days that have ended, in the database."""
import sqlite3
from datetime import date

import pytest

from server.database import Database
from server.past_days_store import PastDaysStore

TUESDAY, WEDNESDAY, THURSDAY = date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)


def item(text, time="08:00", hidden=False):
    return {"reminder_id": "r1", "time": time, "text": text, "icon": "pill", "status": "missed", "hidden": hidden}


@pytest.fixture
def database_path(tmp_path):
    return tmp_path / "smart_screen.db"


@pytest.fixture
def store(database_path):
    return PastDaysStore(Database(database_path))


def test_a_new_store_has_recorded_nothing(store):
    assert store.recorded_until() is None
    assert store.days() == []


def test_starting_the_record_takes_the_days_until_then_as_written(store):
    store.start_after(TUESDAY)
    assert store.recorded_until() == TUESDAY
    assert store.days() == []


def test_the_record_is_started_only_once(store):
    store.start_after(TUESDAY)
    store.start_after(THURSDAY)
    assert store.recorded_until() == TUESDAY


def test_a_day_is_written_down_with_its_items(store):
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("Morning pills"), item("Evening pills", "21:00", hidden=True)])
    assert store.days() == [
        {"date": "2026-12-02", "items": [item("Morning pills"), item("Evening pills", "21:00", hidden=True)]},
    ]
    assert store.recorded_until() == WEDNESDAY


def test_hidden_comes_back_as_yes_or_no_and_not_as_a_number(store):
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("Morning pills", hidden=True), item("Lunch", "13:00")])
    assert [recorded["hidden"] for recorded in store.days()[0]["items"]] == [True, False]
    assert all(isinstance(recorded["hidden"], bool) for recorded in store.days()[0]["items"])


def test_a_day_with_nothing_due_counts_as_written_and_gets_no_entry(store):
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [])
    assert store.days() == []
    assert store.recorded_until() == WEDNESDAY


def test_days_are_handed_out_oldest_first_and_their_items_earliest_first(store):
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("Evening pills", "21:00"), item("Morning pills", "08:00")])
    store.record(THURSDAY, [item("Thursday's")])
    assert [day["date"] for day in store.days()] == ["2026-12-02", "2026-12-03"]
    assert [recorded["text"] for recorded in store.days()[0]["items"]] == ["Morning pills", "Evening pills"]


def test_writing_the_same_day_twice_keeps_the_first(store):
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("the first")])
    store.record(WEDNESDAY, [item("the second")])
    assert store.days() == [{"date": "2026-12-02", "items": [item("the first")]}]


def test_a_day_before_the_last_written_one_is_not_written(store):
    store.start_after(WEDNESDAY)
    store.record(TUESDAY, [item("too late")])
    assert store.days() == []
    assert store.recorded_until() == WEDNESDAY


def test_what_the_store_hands_out_can_be_changed_without_changing_the_store(store):
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("Morning pills")])
    store.days()[0]["items"][0]["text"] = "scribbled on"
    assert store.days()[0]["items"] == [item("Morning pills")]


# --- Items of reminders that were removed during the day ---------------------------------------------

def test_an_item_of_a_removed_reminder_is_not_handed_out_while_its_day_goes_on(store):
    store.start_after(TUESDAY)
    store.keep_item_of_removed_reminder(WEDNESDAY, item("Lunch", "13:00"))
    assert store.days() == []


def test_it_is_part_of_its_days_record_once_the_day_is_written_down(store):
    store.start_after(TUESDAY)
    store.keep_item_of_removed_reminder(WEDNESDAY, item("Lunch", "13:00"))
    store.record(WEDNESDAY, [item("Morning pills", "08:00"), item("Evening pills", "21:00")])
    assert [recorded["text"] for recorded in store.days()[0]["items"]] == ["Morning pills", "Lunch", "Evening pills"]


def test_it_makes_a_record_of_a_day_on_which_nothing_else_was_due(store):
    store.start_after(TUESDAY)
    store.keep_item_of_removed_reminder(WEDNESDAY, item("Lunch", "13:00"))
    store.record(WEDNESDAY, [])
    assert store.days() == [{"date": "2026-12-02", "items": [item("Lunch", "13:00")]}]


# --- The database ------------------------------------------------------------------------------------

def test_everything_survives_a_restart(store, database_path):
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("Morning pills")])

    after_restart = PastDaysStore(Database(database_path))
    assert after_restart.recorded_until() == WEDNESDAY
    assert after_restart.days() == [{"date": "2026-12-02", "items": [item("Morning pills")]}]


def test_two_stores_over_one_database_do_not_write_a_day_twice(store, database_path):
    # As two copies of the server would, both noticing after midnight that a day has ended.
    other = PastDaysStore(Database(database_path))
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("Morning pills")])
    other.record(WEDNESDAY, [item("Morning pills")])
    assert len(store.days()[0]["items"]) == 1


def test_a_day_that_fails_in_the_middle_of_being_written_leaves_no_trace(store, database_path):
    store.start_after(TUESDAY)
    broken = {"reminder_id": "r1", "time": "09:00", "text": None, "icon": "pill", "status": "missed", "hidden": False}
    with pytest.raises(sqlite3.IntegrityError):
        store.record(WEDNESDAY, [item("Morning pills"), broken])      # the first row went in, the second cannot
    assert store.recorded_until() == TUESDAY
    assert store.days() == []
    store.record(WEDNESDAY, [item("Morning pills")])                  # and the day can still be written
    assert len(store.days()[0]["items"]) == 1


def test_a_question_can_be_asked_of_the_record(store, database_path):
    # What the database is for: counting, with no code of ours doing the counting.
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("Morning pills"), item("Evening pills", "21:00")])
    store.record(THURSDAY, [item("Morning pills")])

    connection = sqlite3.connect(database_path)
    counts = connection.execute(
        "SELECT text, count(*) FROM past_items WHERE status = 'missed' GROUP BY text ORDER BY text"
    ).fetchall()
    connection.close()
    assert counts == [("Evening pills", 1), ("Morning pills", 2)]


def test_a_line_can_be_corrected_after_the_device_reported_late(store):
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("Morning pills"), {**item("Evening pills", "21:00"), "reminder_id": "r2"}])
    store.correct(WEDNESDAY, "r1", "done")
    [day] = store.days()
    assert [(line["text"], line["status"]) for line in day["items"]] == [("Morning pills", "done"), ("Evening pills", "missed")]


def test_correcting_a_line_that_is_not_there_does_nothing(store):
    store.start_after(TUESDAY)
    store.record(WEDNESDAY, [item("Morning pills")])
    store.correct(THURSDAY, "r1", "done")
    store.correct(WEDNESDAY, "r9", "done")
    assert [line["status"] for line in store.days()[0]["items"]] == ["missed"]

