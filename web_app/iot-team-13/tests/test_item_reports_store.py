"""Keeping what the device reported about items, in the database."""
from datetime import date, datetime, timezone

import pytest

from server.database import Database, read_fact
from server.item_reports_store import ItemReportsStore
from server.server_time import NEWEST_STAMP

WEDNESDAY, THURSDAY = date(2026, 12, 2), date(2026, 12, 3)
NOW = datetime(2026, 12, 2, 10, 15, tzinfo=timezone.utc)


def report(report_id, what="done", at="2026-12-02T08:02:10", reminder_id="r1", day="2026-12-02", until=None):
    return {"id": report_id, "reminder_id": reminder_id, "date": day, "what": what, "at": at, "until": until}


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "smart_screen.db")


@pytest.fixture
def store(database):
    return ItemReportsStore(database)


def fact(database, name):
    with database.reading() as connection:
        return read_fact(connection, name)


def test_a_new_store_has_no_reports(store):
    assert store.of_day(WEDNESDAY) == []


def test_reports_are_kept_and_handed_back_as_they_came(store):
    sent = [report("a1", "rang", "2026-12-02T08:00:01"), report("a2", "snoozed", "2026-12-02T08:00:20", until="08:10")]
    assert store.add(sent, NOW) == sent
    assert store.of_day(WEDNESDAY) == sent


def test_reports_are_in_the_order_things_happened_not_the_order_they_arrived(store):
    store.add([report("a3", "done", "2026-12-02T08:10:30")], NOW)
    store.add([report("a1", "rang", "2026-12-02T08:00:01")], NOW)
    store.add([report("a2", "snoozed", "2026-12-02T08:00:20", until="08:10")], NOW)
    assert [kept["id"] for kept in store.of_day(WEDNESDAY)] == ["a1", "a2", "a3"]


def test_two_things_reported_for_the_same_second_are_in_the_order_they_arrived(store):
    store.add([report("a1", "rang", "2026-12-02T08:00:00"), report("a2", "done", "2026-12-02T08:00:00")], NOW)
    assert [kept["what"] for kept in store.of_day(WEDNESDAY)] == ["rang", "done"]


def test_a_report_that_is_sent_twice_counts_once(store):
    first = [report("a1"), report("a2", "rang", "2026-12-02T08:00:01")]
    store.add(first, NOW)
    assert store.add([report("a1"), report("a3", "missed", "2026-12-02T21:05:00", "r2")], NOW) == [
        report("a3", "missed", "2026-12-02T21:05:00", "r2"),
    ]
    assert len(store.of_day(WEDNESDAY)) == 3


def test_a_device_that_counts_its_ids_again_from_the_start_loses_nothing(store):
    store.add([report("1", "done", "2026-12-02T08:02:10")], NOW)
    # The device was switched off and on, and its next report is "1" again.
    assert len(store.add([report("1", "done", "2026-12-02T21:03:00", "r2")], NOW)) == 1
    assert len(store.of_day(WEDNESDAY)) == 2


def test_each_day_has_its_own_reports(store):
    store.add([report("a1"), report("b1", at="2026-12-03T08:01:00", day="2026-12-03")], NOW)
    assert [kept["id"] for kept in store.of_day(WEDNESDAY)] == ["a1"]
    assert [kept["id"] for kept in store.of_day(THURSDAY)] == ["b1"]


def test_a_report_about_yesterday_that_arrives_today_belongs_to_yesterday(store):
    store.add([report("a1", at="2026-12-02T21:02:00")], datetime(2026, 12, 3, 6, 0, tzinfo=timezone.utc))
    assert [kept["id"] for kept in store.of_day(WEDNESDAY)] == ["a1"]
    assert store.of_day(THURSDAY) == []


def test_a_new_report_moves_the_revision_so_that_the_pages_ask_again(store, database):
    assert fact(database, "reminders_revision") is None
    store.add([report("a1")], NOW)
    assert fact(database, "reminders_revision") == "1"
    store.add([report("a1")], NOW)   # the same one again: nothing new to show
    assert fact(database, "reminders_revision") == "1"
    store.add([], NOW)
    assert fact(database, "reminders_revision") == "1"


def test_a_report_does_not_touch_the_times_the_device_compares(store, database):
    store.add([report("a1")], NOW)
    assert fact(database, NEWEST_STAMP) is None   # for the device, nothing about the reminders changed


def test_reports_survive_a_restart(tmp_path):
    ItemReportsStore(Database(tmp_path / "smart_screen.db")).add([report("a1")], NOW)
    assert [kept["id"] for kept in ItemReportsStore(Database(tmp_path / "smart_screen.db")).of_day(WEDNESDAY)] == ["a1"]
