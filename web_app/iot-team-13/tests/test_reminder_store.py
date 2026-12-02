"""Keeping the reminders: in memory, and in a file that survives a restart."""
import json
from datetime import date

import pytest

from reminder_helpers import call_the_clinic, dentist, evening_pills, morning_pills
from server.reminder_store import ReminderStore

WEDNESDAY, THURSDAY = date(2026, 12, 2), date(2026, 12, 3)


def everything_is_good(_reminder):
    return True


@pytest.fixture
def reminders_path(tmp_path):
    return tmp_path / "reminders.json"


@pytest.fixture
def store(reminders_path):
    return ReminderStore(reminders_path, is_good=everything_is_good)


def opened_again(reminders_path, is_good=everything_is_good):
    """A new store over the same file, as after a restart of the server."""
    return ReminderStore(reminders_path, is_good=is_good)


# --- Adding and reading --------------------------------------------------------------------------

def test_a_new_store_is_empty_and_writes_no_file(store, reminders_path):
    assert store.all() == []
    assert store.revision() == 0
    assert not reminders_path.exists()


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


def test_hiding_on_a_new_day_starts_a_new_list(store):
    morning, evening = store.add(morning_pills()), store.add(evening_pills())
    store.hide_for_today(morning["id"], WEDNESDAY)
    store.hide_for_today(evening["id"], THURSDAY)
    assert store.hidden_ids(THURSDAY) == {evening["id"]}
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


def test_a_removed_reminder_is_no_longer_among_the_hidden(store):
    added = store.add(morning_pills())
    store.hide_for_today(added["id"], WEDNESDAY)
    store.remove(added["id"])
    assert store.hidden_ids(WEDNESDAY) == set()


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


def test_what_was_hidden_on_an_earlier_day_is_forgotten(store, reminders_path):
    added = store.add(morning_pills())
    store.hide_for_today(added["id"], WEDNESDAY)
    store.forget_what_is_over(WEDNESDAY)
    assert store.hidden_ids(WEDNESDAY) == {added["id"]}
    store.forget_what_is_over(THURSDAY)
    assert json.loads(reminders_path.read_text())["hidden"] == {"day": None, "reminder_ids": []}


def test_forgetting_is_housekeeping_and_not_a_change(store):
    store.add(call_the_clinic())
    store.forget_what_is_over(THURSDAY)
    assert store.all() == []
    assert store.revision() == 1


def test_forgetting_reaches_the_file(store, reminders_path):
    store.add(call_the_clinic())
    store.forget_what_is_over(THURSDAY)
    assert opened_again(reminders_path).all() == []


def test_with_nothing_to_forget_the_file_is_left_alone(store, reminders_path):
    store.add(morning_pills())
    written_at = reminders_path.stat().st_mtime_ns
    store.forget_what_is_over(THURSDAY)
    assert reminders_path.stat().st_mtime_ns == written_at


# --- The file --------------------------------------------------------------------------------------

def test_everything_survives_a_restart(store, reminders_path):
    morning, clinic = store.add(morning_pills()), store.add(call_the_clinic())
    store.hide_for_today(morning["id"], WEDNESDAY)

    after_restart = opened_again(reminders_path)
    assert after_restart.all() == [morning, clinic]
    assert after_restart.hidden_ids(WEDNESDAY) == {morning["id"]}
    assert after_restart.revision() == 3


def test_the_revision_goes_on_counting_after_a_restart(store, reminders_path):
    store.add(morning_pills())
    after_restart = opened_again(reminders_path)
    after_restart.add(evening_pills())
    assert after_restart.revision() == 2


def test_no_temporary_file_is_left_behind(store, reminders_path):
    store.add(morning_pills())
    assert [path.name for path in reminders_path.parent.iterdir()] == ["reminders.json"]


def test_the_folder_is_made_if_it_is_not_there(tmp_path):
    path = tmp_path / "kept" / "elsewhere" / "reminders.json"
    ReminderStore(path, is_good=everything_is_good).add(morning_pills())
    assert path.exists()


@pytest.mark.parametrize("damaged", [
    "", "not json at all", "[]", "{}", '{"revision": 1}',
    '{"revision": "one", "reminders": [], "hidden": {}}',
    '{"revision": -1, "reminders": [], "hidden": {}}',
    '{"revision": true, "reminders": [], "hidden": {}}',
    '{"revision": 1, "reminders": "none", "hidden": {}}',
])
def test_a_damaged_file_means_no_reminders(reminders_path, damaged):
    reminders_path.write_text(damaged, encoding="utf-8")
    store = opened_again(reminders_path)
    assert store.all() == []
    assert store.revision() == 0
    store.add(morning_pills())                       # and the store works on
    assert len(opened_again(reminders_path).all()) == 1


def test_a_reminder_in_the_file_that_breaks_the_rules_is_left_out(store, reminders_path):
    morning, evening = store.add(morning_pills()), store.add(evening_pills())
    store.hide_for_today(evening["id"], WEDNESDAY)

    only_morning_is_good = lambda reminder: reminder["text"] == "Morning pills"
    after_restart = opened_again(reminders_path, is_good=only_morning_is_good)
    assert after_restart.all() == [morning]
    assert after_restart.hidden_ids(WEDNESDAY) == set()      # what was hidden is no longer there


def test_the_check_sees_a_reminder_without_its_id(store, reminders_path):
    store.add(morning_pills())
    seen = []
    opened_again(reminders_path, is_good=lambda reminder: seen.append(reminder) or True)
    assert seen == [morning_pills()]


def test_odd_things_among_the_reminders_in_the_file_are_left_out(reminders_path):
    twice = {"id": "same", **morning_pills()}
    reminders_path.write_text(json.dumps({
        "revision": 4,
        "reminders": ["a string", {"no": "id"}, {"id": 7, **morning_pills()}, twice, twice],
        "hidden": "nothing",
    }), encoding="utf-8")
    store = opened_again(reminders_path)
    assert store.all() == [twice]
    assert store.hidden_ids(WEDNESDAY) == set()
    assert store.revision() == 4
