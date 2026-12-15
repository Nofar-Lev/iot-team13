"""The rules a report from the device has to follow.

    {"id": "a1", "reminder_id": "eejpryZh", "date": "2026-12-04", "what": "done",
     "at": "2026-12-04T08:02:10"}
    {"id": "a2", "reminder_id": "Yy_B_FT_", "date": "2026-12-04", "what": "snoozed",
     "at": "2026-12-04T17:00:05", "until": "17:10"}

    id            any text the device makes up, different for every report
    reminder_id   which reminder
    date          which day's item it is about, in the device's date. A reminder repeats, so
                  the reminder alone does not say
    what          "rang", "done", "snoozed" or "missed"
    at            when it happened, on the device's clock
    until         only for "snoozed": the time of day it rings again

A report about a reminder the server does not have is kept all the same: the reminder may
have been removed while the report was on its way.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from .reminder_validation import time_of
from .todays_items import STATUS_OF_REPORT

LONGEST_ID = 64
WHAT_CAN_BE_REPORTED = tuple(STATUS_OF_REPORT)


def _is_a_short_text(value: Any) -> bool:
    return isinstance(value, str) and 0 < len(value) <= LONGEST_ID


def _is_a_date(value: Any) -> bool:
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _is_a_moment_on_the_devices_clock(value: Any) -> bool:
    """A date and a time of day to the second, as a clock on the wall shows them: with no
    time zone, like every time of the device."""
    try:
        moment = datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return False
    return moment is not None and moment.tzinfo is None and moment.isoformat(timespec="seconds") == value


def _is_a_time_of_day(value: Any) -> bool:
    return time_of(value) is not None


def problem_of_report(report: Any) -> Optional[str]:
    """What is wrong with a report, as a sentence for the device's programmer. None if it is good."""
    if not isinstance(report, dict):
        return 'A report holds names and values: {"id": ..., "reminder_id": ..., "date": ..., "what": ..., "at": ...}.'
    if not _is_a_short_text(report.get("id")):
        return f'"id" must be a text of 1 to {LONGEST_ID} characters, different for every report.'
    if not _is_a_short_text(report.get("reminder_id")):
        return '"reminder_id" must be the "id" of a reminder, as it came with the reminders.'
    if not _is_a_date(report.get("date")):
        return '"date" must be the day the item was due, like "2026-12-04".'
    if report.get("what") not in WHAT_CAN_BE_REPORTED:
        return '"what" must be one of: ' + ", ".join(f'"{what}"' for what in WHAT_CAN_BE_REPORTED) + "."
    if not _is_a_moment_on_the_devices_clock(report.get("at")):
        return '"at" must be when it happened, on the device\'s clock, like "2026-12-04T08:02:10".'
    if report["what"] == "snoozed" and not _is_a_time_of_day(report.get("until")):
        return 'A "snoozed" report must say when it rings again: "until", like "08:10".'
    return None


def tidied_report(report: dict[str, Any]) -> dict[str, Any]:
    """A good report with only what is kept. "until" means something for "snoozed" alone."""
    return {
        "id": report["id"],
        "reminder_id": report["reminder_id"],
        "date": report["date"],
        "what": report["what"],
        "at": report["at"],
        "until": report["until"] if report["what"] == "snoozed" else None,
    }
