"""What is written down about a day when it ends, and which days are waiting to be written."""
from datetime import date

from reminder_helpers import (
    call_the_clinic, dentist, evening_pills, morning_pills, take_out_the_bins, water_the_plants, with_ids,
)
from server.past_days import days_to_close, how_it_ended, record_of_day, recorded_item

TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SATURDAY = (date(2026, 12, day) for day in (1, 2, 3, 4, 5))


def everything():
    return with_ids(morning_pills(), call_the_clinic(), water_the_plants(), take_out_the_bins(), evening_pills(), dentist())


def summary(items):
    return [(item["time"], item["text"], item["status"], item["hidden"]) for item in items]


# --- One line of the record -----------------------------------------------------------------------

def test_a_line_copies_what_the_reminder_was_that_day():
    reminder = with_ids(morning_pills())[0]
    assert recorded_item(reminder, hidden=False) == {
        "reminder_id": "r1", "time": "08:00", "text": "Morning pills", "icon": "pill", "status": "unknown", "hidden": False,
    }


def test_a_line_does_not_keep_the_rule_only_what_happened():
    assert "repeat" not in recorded_item(with_ids(morning_pills())[0], hidden=False)


# --- What became of an item, at the end ----------------------------------------------------------

def said(what, at="08:00:30", reminder_id="r1"):
    return {"id": f"{reminder_id}-{what}", "reminder_id": reminder_id, "date": "2026-12-02", "what": what,
            "at": f"2026-12-02T{at}", "until": "08:10" if what == "snoozed" else None}


def test_a_days_record_keeps_only_an_end():
    assert how_it_ended(None) == "unknown"
    assert how_it_ended(said("done")) == "done"
    assert how_it_ended(said("missed")) == "missed"
    # Still ringing, or snoozed, when the day ended: nobody knows how it ended.
    assert how_it_ended(said("rang")) == "unknown"
    assert how_it_ended(said("snoozed")) == "unknown"


def test_a_line_says_what_the_device_reported_last():
    reminder = with_ids(morning_pills())[0]
    reports = [said("rang", "08:00:01"), said("snoozed", "08:00:20"), said("done", "08:10:30")]
    assert recorded_item(reminder, hidden=False, reports_of_the_day=reports)["status"] == "done"
    assert recorded_item(reminder, hidden=False, reports_of_the_day=reports[:2])["status"] == "unknown"


def test_the_record_of_a_day_uses_the_reports_of_that_day():
    reports = [said("done", "08:00:30", "r1"), said("missed", "10:35:00", "r2"), said("rang", "21:00:02", "r5")]
    assert summary(record_of_day(everything(), WEDNESDAY, reports_of_the_day=reports)) == [
        ("08:00", "Morning pills", "done", False),
        ("10:30", "Call the clinic", "missed", False),
        ("17:00", "Water the plants", "unknown", False),
        ("21:00", "Evening pills", "unknown", False),
    ]


# --- The record of a day ---------------------------------------------------------------------------

def test_the_record_holds_everything_that_was_due_that_day_earliest_first():
    assert summary(record_of_day(everything(), WEDNESDAY)) == [
        ("08:00", "Morning pills", "unknown", False),
        ("10:30", "Call the clinic", "unknown", False),
        ("17:00", "Water the plants", "unknown", False),
        ("21:00", "Evening pills", "unknown", False),
    ]


def test_another_day_has_its_own_record():
    assert [item["text"] for item in record_of_day(everything(), THURSDAY)] == [
        "Morning pills", "Water the plants", "Take out the bins", "Evening pills",
    ]


def test_with_no_word_from_the_device_everything_of_a_finished_day_is_unknown():
    assert {item["status"] for item in record_of_day(everything(), WEDNESDAY)} == {"unknown"}


def test_an_item_that_was_hidden_is_written_down_and_marked():
    assert summary(record_of_day(everything(), WEDNESDAY, hidden_ids={"r1"}))[0] == ("08:00", "Morning pills", "unknown", True)
    assert len(record_of_day(everything(), WEDNESDAY, hidden_ids={"r1"})) == 4


def test_a_day_on_which_nothing_was_due_has_an_empty_record():
    assert record_of_day(with_ids(dentist()), WEDNESDAY) == []
    assert record_of_day([], WEDNESDAY) == []


# --- Which days are waiting to be written down --------------------------------------------------------

def test_usually_only_yesterday_is_waiting():
    assert days_to_close(recorded_until=TUESDAY, today=THURSDAY) == [WEDNESDAY]


def test_during_a_day_nothing_is_waiting():
    assert days_to_close(recorded_until=WEDNESDAY, today=THURSDAY) == []


def test_after_days_in_which_nobody_asked_every_one_of_them_is_waiting_oldest_first():
    assert days_to_close(recorded_until=TUESDAY, today=SATURDAY) == [WEDNESDAY, THURSDAY, FRIDAY]


def test_today_itself_is_never_among_them():
    assert WEDNESDAY not in days_to_close(recorded_until=TUESDAY, today=WEDNESDAY)
    assert days_to_close(recorded_until=TUESDAY, today=WEDNESDAY) == []


def test_before_any_record_was_begun_nothing_is_waiting():
    assert days_to_close(recorded_until=None, today=THURSDAY) == []


def test_a_clock_that_went_back_makes_nothing_wait():
    assert days_to_close(recorded_until=FRIDAY, today=WEDNESDAY) == []


def test_days_across_the_end_of_a_month_and_a_year():
    assert days_to_close(recorded_until=date(2026, 12, 30), today=date(2027, 1, 2)) == [date(2026, 12, 31), date(2027, 1, 1)]


def test_a_reminder_that_was_set_after_its_time_that_day_has_no_line_in_the_days_record():
    late = {**with_ids(morning_pills())[0], "set_at": "2026-12-02T22:00:00"}      # 08:00, set at 22:00 on Wednesday
    assert record_of_day([late], WEDNESDAY) == []
    assert [item["text"] for item in record_of_day([late], THURSDAY)] == ["Morning pills"]
