"""Keeping the reminders, in the database."""
import sqlite3
from datetime import date

import pytest

from reminder_helpers import call_the_clinic, dentist, evening_pills, morning_pills, water_the_plants
from server.database import Database
from server.reminder_store import ReminderStore

WEDNESDAY, THURSDAY = date(2026, 12, 2), date(2026, 12, 3)


def everything_is_good(_reminder):
    return True


@pytest.fixture
def database_path(tmp_path):
    return tmp_path / "smart_screen.db"


@pytest.fixture
def store(database_path):
    return ReminderStore(Database(database_path), is_good=everything_is_good)


def opened_again(database_path, is_good=everything_is_good):
    """A new store over the same database, as after a restart of the server."""
    return ReminderStore(Database(database_path), is_good=is_good)


def rows(database_path, table):
    """How many rows a table of the database holds, read past the store."""
    connection = sqlite3.connect(database_path)
    try:
        return connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    finally:
        connection.close()


# --- Adding and reading --------------------------------------------------------------------------

def test_a_new_store_is_empty(store):
    assert store.all() == []
    assert store.revision() == 0


def test_adding_gives_the_reminder_an_id(store):
    added = store.add(morning_pills())
    assert added == {"id": added["id"], **morning_pills()}
    assert isinstance(added["id"], str) and added["id"]
    assert store.get(added["id"]) == added


def test_every_reminder_gets_an_id_of_its_own(store):
    ids = {store.add(morning_pills())["id"] for _ in range(50)}
    assert len(ids) == 50


def test_reminders_stay_in_the_order_they_were_added(store):
    for reminder in (morning_pills(), dentist(), evening_pills()):
        store.add(reminder)
    assert [reminder["text"] for reminder in store.all()] == ["Morning pills", "Dentist", "Evening pills"]


def test_there_is_no_reminder_with_an_id_nobody_gave(store):
    assert store.get("nobody") is None


def test_what_the_store_hands_out_can_be_changed_without_changing_the_store(store):
    added = store.add(morning_pills())
    added["text"] = "scribbled on"
    store.all()[0]["repeat"]["kind"] = "scribbled on"
    store.get(added["id"])["time"] = "scribbled on"
    assert store.all() == [{"id": added["id"], **morning_pills()}]


def test_the_store_keeps_its_own_copy_of_what_it_was_given(store):
    given = morning_pills()
    added = store.add(given)
    given["repeat"]["kind"] = "scribbled on"
    assert store.get(added["id"])["repeat"] == {"kind": "daily"}


# --- Changing and removing -------------------------------------------------------------------------

def test_changing_replaces_the_reminder_and_keeps_its_id_and_its_place(store):
    first, second = store.add(morning_pills()), store.add(dentist())
    changed = store.change(first["id"], evening_pills())
    assert changed == {"id": first["id"], **evening_pills()}
    assert store.all() == [changed, second]


def test_changing_a_reminder_that_is_not_there_does_nothing(store):
    store.add(morning_pills())
    assert store.change("nobody", evening_pills()) is None
    assert store.revision() == 1


def test_removing_takes_the_reminder_out(store):
    first, second = store.add(morning_pills()), store.add(dentist())
    assert store.remove(first["id"]) is True
    assert store.all() == [second]


def test_every_kind_of_repeat_comes_back_as_it_went_in(store):
    for reminder in (morning_pills(), call_the_clinic(), water_the_plants()):
        added = store.add(reminder)
        assert store.get(added["id"]) == {"id": added["id"], **reminder}


def test_a_reminder_changed_to_another_kind_of_repeat_keeps_nothing_of_the_old_one(store):
    added = store.add(water_the_plants())                 # weekly, with days
    assert store.change(added["id"], call_the_clinic())["repeat"] == {"kind": "once", "date": "2026-12-02"}
    assert store.change(added["id"], morning_pills())["repeat"] == {"kind": "daily"}


def test_removing_a_reminder_that_is_not_there_does_nothing(store):
    store.add(morning_pills())
    assert store.remove("nobody") is False
    assert store.revision() == 1


# --- Hiding for today ----------------------------------------------------------------------------

def test_hiding_for_today_keeps_the_reminder(store):
    added = store.add(morning_pills())
    assert store.hide_for_today(added["id"], WEDNESDAY) is True
    assert store.hidden_ids(WEDNESDAY) == {added["id"]}
    assert store.all() == [added]


def test_what_is_hidden_today_is_not_hidden_on_another_day(store):
    added = store.add(morning_pills())
    store.hide_for_today(added["id"], WEDNESDAY)
    assert store.hidden_ids(THURSDAY) == set()


def test_every_hidden_item_belongs_to_its_own_day(store):
    morning, evening = store.add(morning_pills()), store.add(evening_pills())
    store.hide_for_today(morning["id"], WEDNESDAY)
    store.hide_for_today(evening["id"], THURSDAY)
    assert store.hidden_ids(THURSDAY) == {evening["id"]}
    # Wednesday's stays true until Wednesday has been written down and tidied away.
    assert store.hidden_ids(WEDNESDAY) == {morning["id"]}


def test_a_reminder_hidden_again_on_a_later_day_is_hidden_on_that_day_only(store):
    morning = store.add(morning_pills())
    store.hide_for_today(morning["id"], WEDNESDAY)
    store.hide_for_today(morning["id"], THURSDAY)
    assert store.hidden_ids(THURSDAY) == {morning["id"]}
    assert store.hidden_ids(WEDNESDAY) == set()


def test_hiding_twice_is_the_same_as_once(store):
    added = store.add(morning_pills())
    store.hide_for_today(added["id"], WEDNESDAY)
    store.hide_for_today(added["id"], WEDNESDAY)
    assert store.hidden_ids(WEDNESDAY) == {added["id"]}


def test_a_reminder_that_is_not_there_cannot_be_hidden(store):
    assert store.hide_for_today("nobody", WEDNESDAY) is False
    assert store.hidden_ids(WEDNESDAY) == set()
    assert store.revision() == 0


def test_a_removed_reminder_is_no_longer_among_the_hidden(store, database_path):
    added = store.add(morning_pills())
    store.hide_for_today(added["id"], WEDNESDAY)
    store.remove(added["id"])
    assert store.hidden_ids(WEDNESDAY) == set()
    assert rows(database_path, "hidden_items") == 0


# --- The revision number ---------------------------------------------------------------------------

def test_every_change_gets_the_next_revision_number(store):
    added = store.add(morning_pills())
    assert store.revision() == 1
    store.change(added["id"], evening_pills())
    assert store.revision() == 2
    store.hide_for_today(added["id"], WEDNESDAY)
    assert store.revision() == 3
    store.remove(added["id"])
    assert store.revision() == 4


# --- What is over ----------------------------------------------------------------------------------

def test_a_one_time_reminder_whose_day_has_passed_is_forgotten(store):
    clinic, pills, later = store.add(call_the_clinic()), store.add(morning_pills()), store.add(dentist())
    store.forget_what_is_over(WEDNESDAY)
    assert store.all() == [clinic, pills, later]     # its day is today: it stays
    store.forget_what_is_over(THURSDAY)
    assert store.all() == [pills, later]


def test_what_was_hidden_on_an_earlier_day_is_forgotten(store, database_path):
    added = store.add(morning_pills())
    store.hide_for_today(added["id"], WEDNESDAY)
    store.forget_what_is_over(WEDNESDAY)
    assert store.hidden_ids(WEDNESDAY) == {added["id"]}
    store.forget_what_is_over(THURSDAY)
    assert store.hidden_ids(WEDNESDAY) == set()
    assert rows(database_path, "hidden_items") == 0


def test_forgetting_is_housekeeping_and_not_a_change(store):
    store.add(call_the_clinic())
    store.forget_what_is_over(THURSDAY)
    assert store.all() == []
    assert store.revision() == 1


def test_forgetting_reaches_the_database(store, database_path):
    store.add(call_the_clinic())
    store.forget_what_is_over(THURSDAY)
    assert opened_again(database_path).all() == []
    assert rows(database_path, "reminders") == 0


# --- The database ------------------------------------------------------------------------------------

def test_everything_survives_a_restart(store, database_path):
    morning, clinic = store.add(morning_pills()), store.add(call_the_clinic())
    store.hide_for_today(morning["id"], WEDNESDAY)

    after_restart = opened_again(database_path)
    assert after_restart.all() == [morning, clinic]
    assert after_restart.hidden_ids(WEDNESDAY) == {morning["id"]}
    assert after_restart.revision() == 3


def test_the_revision_goes_on_counting_after_a_restart(store, database_path):
    store.add(morning_pills())
    after_restart = opened_again(database_path)
    after_restart.add(evening_pills())
    assert after_restart.revision() == 2


def test_two_stores_over_one_database_see_each_others_changes_at_once(store, database_path):
    # As two copies of the server would, running side by side.
    other = opened_again(database_path)
    added = store.add(morning_pills())
    assert other.all() == [added]
    other.remove(added["id"])
    assert store.all() == []
    assert store.revision() == other.revision() == 2


def test_a_reminder_in_the_database_that_breaks_the_rules_is_left_out(store, database_path):
    morning, evening = store.add(morning_pills()), store.add(evening_pills())

    only_morning_is_good = lambda reminder: reminder["text"] == "Morning pills"
    after_the_rules_changed = opened_again(database_path, is_good=only_morning_is_good)
    assert after_the_rules_changed.all() == [morning]
    assert after_the_rules_changed.get(evening["id"]) is None


def test_the_check_sees_a_reminder_without_its_id(store, database_path):
    store.add(morning_pills())
    seen = []
    opened_again(database_path, is_good=lambda reminder: seen.append(reminder) or True).all()
    assert seen == [morning_pills()]


def test_a_change_that_fails_in_the_middle_leaves_no_trace(store, database_path, monkeypatch):
    store.add(morning_pills())

    def fail(_connection):
        raise RuntimeError("the power went out")

    monkeypatch.setattr(ReminderStore, "_next_revision", staticmethod(fail))
    with pytest.raises(RuntimeError):
        store.add(evening_pills())           # the row was written, the revision was not
    monkeypatch.undo()

    assert [reminder["text"] for reminder in store.all()] == ["Morning pills"]
    assert store.revision() == 1
