"""From reminders to what is shown: today's items, and the reminders of other days.

The pretend day is Wednesday, 2 December 2026.
"""
from datetime import date, timedelta

import pytest

from reminder_helpers import (
    call_the_clinic, dentist, evening_pills, moment, morning_pills, take_out_the_bins, water_the_plants, with_ids,
)
from server.todays_items import (
    comes_up_on, is_over, last_report_about, next_day_it_comes_up, reminders_of_other_days,
    seconds_until_something_changes, todays_items,
)

TUESDAY, WEDNESDAY, THURSDAY, FRIDAY = (date(2026, 12, day) for day in (1, 2, 3, 4))


def everything():
    """The reminders of the mock-ups, with ids r1 to r6."""
    return with_ids(morning_pills(), call_the_clinic(), water_the_plants(), take_out_the_bins(), evening_pills(), dentist())


def summary(items):
    return [(item["time"], item["text"], item["status"]) for item in items]


# --- Which day a reminder comes up on ---------------------------------------------------------

def test_a_daily_reminder_comes_up_every_day():
    assert all(comes_up_on(morning_pills(), day) for day in (TUESDAY, WEDNESDAY, THURSDAY))


def test_a_one_time_reminder_comes_up_on_its_date_only():
    assert comes_up_on(call_the_clinic(), WEDNESDAY)
    assert not comes_up_on(call_the_clinic(), TUESDAY)
    assert not comes_up_on(call_the_clinic(), THURSDAY)


def test_a_weekly_reminder_comes_up_on_its_days():
    bins = take_out_the_bins()   # Monday and Thursday
    monday = date(2026, 11, 30)
    assert comes_up_on(bins, monday)
    assert [comes_up_on(bins, day) for day in (TUESDAY, WEDNESDAY, THURSDAY, FRIDAY)] == [False, False, True, False]


@pytest.mark.parametrize("day_of_december, day_id", [(6, "sun"), (7, "mon"), (8, "tue"), (9, "wed"), (10, "thu"), (11, "fri"), (12, "sat")])
def test_every_day_of_the_week_is_told_apart(day_of_december, day_id):
    reminder = {**morning_pills(), "repeat": {"kind": "weekly", "days": [day_id]}}
    for day in range(6, 13):
        assert comes_up_on(reminder, date(2026, 12, day)) is (day == day_of_december)


# --- Today's items ---------------------------------------------------------------------------

def test_todays_items_are_the_ones_due_today_earliest_first():
    assert summary(todays_items(everything(), moment("2026-12-02 12:15"))) == [
        ("08:00", "Morning pills", "unknown"),
        ("10:30", "Call the clinic", "unknown"),
        ("17:00", "Water the plants", "waiting"),
        ("21:00", "Evening pills", "waiting"),
    ]


def test_an_item_says_which_reminder_it_comes_from_and_carries_its_icon():
    first = todays_items(everything(), moment("2026-12-02 12:15"))[0]
    assert first == {"reminder_id": "r1", "time": "08:00", "text": "Morning pills", "icon": "pill", "status": "unknown"}


@pytest.mark.parametrize("now, status", [
    ("2026-12-02 07:59:59", "waiting"),
    ("2026-12-02 08:00:00", "waiting"),     # the minute it is set for is still to come
    ("2026-12-02 08:00:59", "waiting"),
    ("2026-12-02 08:01:00", "unknown"),
    ("2026-12-02 23:59:59", "unknown"),
])
def test_with_no_word_from_the_device_an_item_is_unknown_once_its_minute_is_over(now, status):
    assert summary(todays_items(with_ids(morning_pills()), moment(now))) == [("08:00", "Morning pills", status)]


def test_before_anything_is_due_everything_is_waiting():
    statuses = {item["status"] for item in todays_items(everything(), moment("2026-12-02 00:00"))}
    assert statuses == {"waiting"}


def test_another_day_has_its_own_items():
    assert summary(todays_items(everything(), moment("2026-12-03 12:15"))) == [
        ("08:00", "Morning pills", "unknown"),
        ("17:00", "Water the plants", "waiting"),
        ("19:00", "Take out the bins", "waiting"),
        ("21:00", "Evening pills", "waiting"),
    ]


def test_at_midnight_the_list_starts_fresh():
    last_minute = todays_items(everything(), moment("2026-12-02 23:59:59"))
    first_minute = todays_items(everything(), moment("2026-12-03 00:00:00"))
    assert {item["status"] for item in last_minute} == {"unknown"}
    assert {item["status"] for item in first_minute} == {"waiting"}
    assert "Call the clinic" not in [item["text"] for item in first_minute]


def test_an_item_hidden_for_today_is_left_out():
    items = todays_items(everything(), moment("2026-12-02 12:15"), hidden_ids={"r1", "r5"})
    assert [item["text"] for item in items] == ["Call the clinic", "Water the plants"]


def test_two_items_of_the_same_minute_are_in_the_order_of_their_text():
    lunch = {**morning_pills(), "text": "lunch"}
    assert [item["text"] for item in todays_items(with_ids(morning_pills(), lunch), moment("2026-12-02 12:15"))] == [
        "lunch", "Morning pills",
    ]


def test_no_reminders_no_items():
    assert todays_items([], moment("2026-12-02 12:15")) == []


# --- The reminders of other days ---------------------------------------------------------------

def test_other_days_hold_every_repeating_reminder_and_the_one_time_ones_still_ahead():
    assert [reminder["text"] for reminder in reminders_of_other_days(everything(), WEDNESDAY)] == [
        "Morning pills",       # tomorrow at 08:00
        "Water the plants",    # tomorrow at 17:00
        "Take out the bins",   # tomorrow at 19:00
        "Evening pills",       # tomorrow at 21:00
        "Dentist",             # in a week
    ]


def test_a_one_time_reminder_for_today_has_no_other_day():
    assert reminders_of_other_days(with_ids(call_the_clinic()), WEDNESDAY) == []


def test_a_repeating_reminder_that_is_due_today_is_among_the_other_days_too():
    assert reminders_of_other_days(with_ids(morning_pills()), WEDNESDAY) == with_ids(morning_pills())


def test_a_one_time_reminder_whose_day_has_passed_is_nowhere():
    assert reminders_of_other_days(with_ids(call_the_clinic()), THURSDAY) == []
    assert todays_items(with_ids(call_the_clinic()), moment("2026-12-03 09:00")) == []


def test_the_soonest_comes_first():
    friday_call = {**morning_pills(), "text": "Call grandma", "time": "11:00", "repeat": {"kind": "weekly", "days": ["fri"]}}
    in_order = reminders_of_other_days(with_ids(dentist(), friday_call, take_out_the_bins()), WEDNESDAY)
    assert [reminder["text"] for reminder in in_order] == ["Take out the bins", "Call grandma", "Dentist"]


def test_the_reminders_are_handed_back_whole():
    assert reminders_of_other_days(with_ids(dentist()), WEDNESDAY) == with_ids(dentist())


# --- The next day a reminder comes up -----------------------------------------------------------

def test_the_next_day_of_a_daily_reminder_is_tomorrow():
    assert next_day_it_comes_up(morning_pills(), WEDNESDAY) == THURSDAY


def test_the_next_day_of_a_weekly_reminder_is_its_next_day_of_the_week():
    assert next_day_it_comes_up(take_out_the_bins(), WEDNESDAY) == THURSDAY
    assert next_day_it_comes_up(take_out_the_bins(), THURSDAY) == date(2026, 12, 7)   # Monday


def test_a_reminder_of_one_day_a_week_that_is_due_today_comes_up_again_in_a_week():
    only_wednesdays = {**morning_pills(), "repeat": {"kind": "weekly", "days": ["wed"]}}
    assert next_day_it_comes_up(only_wednesdays, WEDNESDAY) == date(2026, 12, 9)


def test_the_next_day_of_a_one_time_reminder_is_its_date_if_that_is_still_ahead():
    assert next_day_it_comes_up(dentist(), WEDNESDAY) == date(2026, 12, 9)
    assert next_day_it_comes_up(call_the_clinic(), WEDNESDAY) is None    # today is not "another day"
    assert next_day_it_comes_up(call_the_clinic(), THURSDAY) is None     # it is over


# --- What is over --------------------------------------------------------------------------------

def test_only_a_one_time_reminder_whose_day_has_passed_is_over():
    assert is_over(call_the_clinic(), THURSDAY)
    assert not is_over(call_the_clinic(), WEDNESDAY)     # still today's, even after its time
    assert not is_over(dentist(), WEDNESDAY)
    assert not is_over(morning_pills(), date(2030, 1, 1))


# --- When to ask again -----------------------------------------------------------------------------

def test_the_next_change_is_when_the_next_items_minute_is_over():
    now = moment("2026-12-02 12:15:30")
    items = todays_items(everything(), now)                      # the next one is at 17:00
    until_17_01 = (17 - 12) * 3600 + (1 - 15) * 60 - 30
    assert seconds_until_something_changes(items, now) == until_17_01 + 1


def test_with_nothing_left_to_come_the_next_change_is_midnight():
    now = moment("2026-12-02 22:00:00")
    assert seconds_until_something_changes(todays_items(everything(), now), now) == 2 * 3600 + 1


def test_with_no_items_the_next_change_is_midnight():
    assert seconds_until_something_changes([], moment("2026-12-02 23:59:00")) == 61


def test_asking_again_then_really_shows_the_change():
    now = moment("2026-12-02 16:59:10")
    items = todays_items(with_ids(water_the_plants()), now)
    later = now + timedelta(seconds=seconds_until_something_changes(items, now))
    assert summary(todays_items(with_ids(water_the_plants()), later)) == [("17:00", "Water the plants", "unknown")]


def test_the_wait_is_never_shorter_than_a_second():
    now = moment("2026-12-02 23:59:59.900000")
    assert seconds_until_something_changes([], now) >= 1


# --- A reminder has no item for a time that came before it was set -----------------------------------

from server.todays_items import is_due_on  # noqa: E402


def set_at(reminder, moment_text):
    return {**reminder, "set_at": moment_text}


def test_a_reminder_set_in_the_evening_for_the_morning_has_nothing_for_that_morning():
    late = set_at(morning_pills(), "2026-12-02T22:00:00")            # 08:00 every day, set at 22:00
    assert not is_due_on(late, WEDNESDAY)
    assert is_due_on(late, THURSDAY)
    assert todays_items(with_ids(late), moment("2026-12-02 22:30")) == []
    assert summary(todays_items(with_ids(late), moment("2026-12-03 09:00"))) == [("08:00", "Morning pills", "unknown")]


def test_a_reminder_set_before_its_time_has_its_item_that_day():
    early = set_at(morning_pills(), "2026-12-02T07:59:59")
    assert is_due_on(early, WEDNESDAY)


@pytest.mark.parametrize("moment_it_was_set, has_an_item_today", [
    ("2026-12-02T07:00:00", True),
    ("2026-12-02T08:00:00", True),      # in the very minute it is for
    ("2026-12-02T08:00:59", True),
    ("2026-12-02T08:01:00", False),     # a minute too late: it starts tomorrow
    ("2026-12-02T23:59:59", False),
    ("2026-12-01T23:00:00", True),      # set yesterday
])
def test_the_minute_a_reminder_is_set_in_decides(moment_it_was_set, has_an_item_today):
    assert is_due_on(set_at(morning_pills(), moment_it_was_set), WEDNESDAY) is has_an_item_today


def test_a_reminder_with_no_such_moment_counts_as_having_always_been_there():
    assert is_due_on(morning_pills(), WEDNESDAY)
    assert is_due_on(set_at(morning_pills(), None), WEDNESDAY)


def test_the_day_must_still_be_one_of_its_days():
    bins = set_at(take_out_the_bins(), "2026-11-01T10:00:00")        # Monday and Thursday
    assert not is_due_on(bins, WEDNESDAY)
    assert is_due_on(bins, THURSDAY)


def test_it_is_still_listed_among_the_other_days_from_the_moment_it_is_set():
    late = set_at(morning_pills(), "2026-12-02T22:00:00")
    assert [reminder["text"] for reminder in reminders_of_other_days(with_ids(late), WEDNESDAY)] == ["Morning pills"]


# --- What the device reported ---------------------------------------------------------------------

def said(what, at, reminder_id="r1", until=None):
    """One report of the device about the pretend Wednesday."""
    return {"id": f"{reminder_id}-{at}", "reminder_id": reminder_id, "date": "2026-12-02", "what": what,
            "at": f"2026-12-02T{at}", "until": until}


def status_of_the_pills(now, reports):
    [item] = todays_items(with_ids(morning_pills()), moment(now), reports=reports)
    return item["status"]


@pytest.mark.parametrize("what, status", [("rang", "ringing"), ("done", "done"), ("missed", "missed")])
def test_an_item_says_what_the_device_reported(what, status):
    assert status_of_the_pills("2026-12-02 08:00:30", [said(what, "08:00:05")]) == status
    assert status_of_the_pills("2026-12-02 12:15", [said(what, "08:00:05")]) == status   # and goes on saying it


def test_a_snoozed_item_says_until_when():
    [item] = todays_items(with_ids(morning_pills()), moment("2026-12-02 08:05"), reports=[said("snoozed", "08:00:20", until="08:10")])
    assert (item["status"], item["until"]) == ("snoozed", "08:10")


def test_only_a_snoozed_item_has_an_until():
    for reports in ([], [said("rang", "08:00:05")], [said("done", "08:00:05")], [said("missed", "08:00:05")]):
        [item] = todays_items(with_ids(morning_pills()), moment("2026-12-02 12:15"), reports=reports)
        assert "until" not in item


def test_the_last_thing_that_happened_is_what_counts():
    morning = [said("rang", "08:00:01"), said("snoozed", "08:00:20", until="08:10"), said("rang", "08:10:00"), said("done", "08:10:30")]
    assert status_of_the_pills("2026-12-02 12:15", morning[:1]) == "ringing"
    assert status_of_the_pills("2026-12-02 12:15", morning[:2]) == "snoozed"
    assert status_of_the_pills("2026-12-02 12:15", morning[:3]) == "ringing"
    assert status_of_the_pills("2026-12-02 12:15", morning) == "done"


def test_a_report_about_another_reminder_changes_nothing():
    assert status_of_the_pills("2026-12-02 12:15", [said("done", "08:00:05", reminder_id="r2")]) == "unknown"


def test_with_no_report_the_clock_is_all_the_server_has():
    assert status_of_the_pills("2026-12-02 07:59", []) == "waiting"
    assert status_of_the_pills("2026-12-02 08:01", []) == "unknown"


def test_a_report_can_come_before_the_servers_clock_reaches_the_items_minute():
    # The device's clock is the one that rings. If it is a little ahead, the report is still true.
    assert status_of_the_pills("2026-12-02 07:59:50", [said("rang", "08:00:00")]) == "ringing"


def test_a_report_from_before_the_reminder_was_moved_is_not_about_the_new_item():
    # It rang at 08:00 and Done was pressed. At noon it was moved to 18:00: a new item.
    moved = {**with_ids(morning_pills())[0], "time": "18:00", "set_at": "2026-12-02T12:00:10"}
    reports = [said("done", "08:00:30")]
    [item] = todays_items([moved], moment("2026-12-02 12:15"), reports=reports)
    assert item["status"] == "waiting"
    assert last_report_about(moved, reports) is None
    [item] = todays_items([moved], moment("2026-12-02 18:05"), reports=reports + [said("done", "18:00:40")])
    assert item["status"] == "done"


def test_a_report_in_the_minute_the_reminder_was_set_in_counts():
    reminder = {**with_ids(morning_pills())[0], "time": "12:00", "set_at": "2026-12-02T12:00:40"}
    [item] = todays_items([reminder], moment("2026-12-02 12:15"), reports=[said("done", "12:00:10")])
    assert item["status"] == "done"


def test_an_item_that_is_ringing_or_snoozed_does_not_change_by_the_clock():
    items = todays_items(with_ids(morning_pills()), moment("2026-12-02 08:00:30"), reports=[said("rang", "08:00:05")])
    # Only midnight is ahead: what becomes of a ringing item is the device's to say.
    assert seconds_until_something_changes(items, moment("2026-12-02 08:00:30")) == 15 * 3600 + 59 * 60 + 31
