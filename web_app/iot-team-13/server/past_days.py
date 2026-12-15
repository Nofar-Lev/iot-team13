"""What is written down about a day when it ends.

During a day, the home page shows today's items. At midnight they leave the page, and the
server writes the day down: every item that was due, and what became of it. Nothing shows
this record yet; it is kept for what comes later (a weekly report: "the pills were taken on
six days out of seven").

What became of an item is what the device reported last about it (item_reports_store.py). A
day's record keeps only an end: "done" or "missed". An item that the device said nothing
about, or that was still ringing or snoozed when the day ended, is written down as "unknown".
A report that arrives after the day was written down corrects its line (day_closing.py).

Nothing here reads the clock or a file, like todays_items.py.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Iterable, Optional

from .todays_items import DONE, MISSED, STATUS_OF_REPORT, UNKNOWN, is_due_on, last_report_about

Reminder = dict[str, Any]
RecordedItem = dict[str, Any]
Report = dict[str, Any]


def how_it_ended(last_report: Optional[Report]) -> str:
    """What a day's record says became of an item, from the last thing the device said
    about it: "done", "missed", or "unknown" for anything that is not an end."""
    status = STATUS_OF_REPORT.get(last_report["what"]) if last_report else None
    return status if status in (DONE, MISSED) else UNKNOWN


def recorded_item(reminder: Reminder, hidden: bool, reports_of_the_day: Iterable[Report] = ()) -> RecordedItem:
    """One line of a day's record. It copies the reminder's text, time and icon as they were
    that day, so that the record stays true after the reminder is changed or removed.

    hidden: the item was taken out of that day's list with the X.
    reports_of_the_day: what the device reported about that day, in the order things happened.
    """
    return {
        "reminder_id": reminder["id"],
        "time": reminder["time"],
        "text": reminder["text"],
        "icon": reminder["icon"],
        "status": how_it_ended(last_report_about(reminder, reports_of_the_day)),
        "hidden": hidden,
    }


def record_of_day(reminders: Iterable[Reminder], day: date, hidden_ids: Iterable[str] = (),
                  reports_of_the_day: Iterable[Report] = ()) -> list[RecordedItem]:
    """What is written down when a day has ended: every reminder that had an item on it
    (todays_items.is_due_on), as one line each, earliest first.

    hidden_ids: the reminders whose item was hidden from that day's list.
    reports_of_the_day: what the device reported about that day, in the order things happened.

    (A reminder that was removed during the day is not among the reminders any more. If its
    time had passed, its line was written at the moment it was removed: day_closing.py.)
    """
    hidden = set(hidden_ids)
    reports = list(reports_of_the_day)
    items = [
        recorded_item(reminder, reminder["id"] in hidden, reports)
        for reminder in reminders if is_due_on(reminder, day)
    ]
    return sorted(items, key=lambda item: (item["time"], item["text"].lower()))


def days_to_close(recorded_until: Optional[date], today: date) -> list[date]:
    """The days that have ended and are not written down yet, oldest first.

    recorded_until: the last day that was written down. None means that nothing ever was.
    Usually this is yesterday alone. After days in which nobody asked the server anything (or
    it was switched off), it is every one of those days.
    """
    if recorded_until is None:
        return []
    days = []
    day = recorded_until + timedelta(days=1)
    while day < today:
        days.append(day)
        day += timedelta(days=1)
    return days
