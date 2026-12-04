"""What is written down about a day when it ends.

During a day, the home page shows today's items. At midnight they leave the page, and the
server writes the day down: every item that was due, and what became of it. Nothing shows
this record yet; it is kept for what comes later (a weekly report: "the pills were taken on
six days out of seven").

For now nothing rings, so nobody can press Done, and every item of a finished day is written
down as missed. When Done exists, an item that was confirmed will be written down as done,
and this file is the place where that is decided.

Nothing here reads the clock or a file, like todays_items.py.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Iterable, Optional

from .todays_items import MISSED, is_due_on

Reminder = dict[str, Any]
RecordedItem = dict[str, Any]


def recorded_item(reminder: Reminder, hidden: bool) -> RecordedItem:
    """One line of a day's record. It copies the reminder's text, time and icon as they were
    that day, so that the record stays true after the reminder is changed or removed.

    hidden: the item was taken out of that day's list with the X.
    """
    return {
        "reminder_id": reminder["id"],
        "time": reminder["time"],
        "text": reminder["text"],
        "icon": reminder["icon"],
        "status": MISSED,
        "hidden": hidden,
    }


def record_of_day(reminders: Iterable[Reminder], day: date, hidden_ids: Iterable[str] = ()) -> list[RecordedItem]:
    """What is written down when a day has ended: every reminder that had an item on it
    (todays_items.is_due_on), as one line each, earliest first.

    hidden_ids: the reminders whose item was hidden from that day's list.

    (A reminder that was removed during the day is not among the reminders any more. If its
    time had passed, its line was written at the moment it was removed: day_closing.py.)
    """
    hidden = set(hidden_ids)
    items = [recorded_item(reminder, reminder["id"] in hidden) for reminder in reminders if is_due_on(reminder, day)]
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
