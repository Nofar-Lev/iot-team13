"""From reminders to what is shown: today's items, and the reminders of other days.

A reminder is a rule ("Morning pills, every day at 08:00"). Today's item is one time that the
rule comes due, with what became of it ("today 08:00, Morning pills: missed"). This file is
the rule that leads from the first to the second.

Nothing here reads the clock or a file: the day, the moment and the reminders are handed in,
so that every case can be tried in the tests, midnight included.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional

from .reminder_validation import DAILY, ONCE, WEEKLY, date_of, time_of

# What became of one of today's items. For now nothing rings, so nothing can be confirmed:
# an item is still to come, or its time has passed and it counts as missed.
WAITING, MISSED = "waiting", "missed"

# The days of the week as the reminders name them, in the order Python counts them (Monday is 0).
DAY_IDS_FROM_MONDAY = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

Reminder = dict[str, Any]


def comes_up_on(reminder: Reminder, day: date) -> bool:
    """Whether a reminder is due on this day."""
    repeat = reminder["repeat"]
    if repeat["kind"] == ONCE:
        return date_of(repeat["date"]) == day
    if repeat["kind"] == DAILY:
        return True
    if repeat["kind"] == WEEKLY:
        return DAY_IDS_FROM_MONDAY[day.weekday()] in repeat["days"]
    return False


def is_due_on(reminder: Reminder, day: date) -> bool:
    """Whether a reminder has an item on this day: the day is one of its days, and the
    reminder had been set by the time of day it is for.

    A reminder that is set at ten in the evening for seven every morning has nothing for this
    morning: at seven it did not exist, so nothing was missed. Its first item is tomorrow's.
    The same holds when the time or the repeat of a reminder is changed: what counts is since
    when it has been as it is now ("set_at", which the server writes; a reminder without it
    counts as having always been there).
    """
    if not comes_up_on(reminder, day):
        return False
    set_at = reminder.get("set_at")
    if set_at is None:
        return True
    its_moment = datetime.combine(day, time_of(reminder["time"]))
    # The minute it was set in counts: set at 21:00:40 for 21:00, it is still for today.
    return its_moment >= datetime.fromisoformat(set_at).replace(second=0, microsecond=0)


def todays_items(reminders: Iterable[Reminder], now: datetime, hidden_ids: Iterable[str] = ()) -> list[dict[str, Any]]:
    """Today's items, earliest first: every reminder that has an item today, except the ones
    that were hidden for today, each with what became of it."""
    hidden = set(hidden_ids)
    this_minute = now.time().replace(second=0, microsecond=0)
    items = []
    for reminder in reminders:
        if reminder["id"] in hidden or not is_due_on(reminder, now.date()):
            continue
        # The minute a reminder is set for is still "to come"; it is missed once that minute is over.
        status = MISSED if time_of(reminder["time"]) < this_minute else WAITING
        items.append({
            "reminder_id": reminder["id"],
            "time": reminder["time"],
            "text": reminder["text"],
            "icon": reminder["icon"],
            "status": status,
        })
    return sorted(items, key=lambda item: (item["time"], item["text"].lower()))


def next_day_it_comes_up(reminder: Reminder, after: date) -> Optional[date]:
    """The first day after the given one on which a reminder is due. None if there is none."""
    repeat = reminder["repeat"]
    if repeat["kind"] == ONCE:
        its_day = date_of(repeat["date"])
        return its_day if its_day > after else None
    for days_ahead in range(1, 8):   # a daily or weekly reminder comes up within a week
        day = after + timedelta(days=days_ahead)
        if comes_up_on(reminder, day):
            return day
    return None


def reminders_of_other_days(reminders: Iterable[Reminder], today: date) -> list[Reminder]:
    """The reminders that are due on a day other than today: every reminder that repeats, and
    every one-time reminder for a later date. The soonest comes first.

    A repeating reminder that is due today is here too: it is also due on other days. Only a
    one-time reminder for today is not, since it has no other day."""
    with_next_day = [(next_day_it_comes_up(reminder, today), reminder) for reminder in reminders]
    still_to_come = [(day, reminder) for day, reminder in with_next_day if day is not None]
    still_to_come.sort(key=lambda pair: (pair[0], pair[1]["time"], pair[1]["text"].lower()))
    return [reminder for _day, reminder in still_to_come]


def is_over(reminder: Reminder, today: date) -> bool:
    """Whether a reminder has nothing left to do: a one-time reminder whose day has passed."""
    repeat = reminder["repeat"]
    return repeat["kind"] == ONCE and date_of(repeat["date"]) < today


def seconds_until_something_changes(items: Iterable[dict[str, Any]], now: datetime) -> int:
    """How long until what is shown changes by itself, with nobody touching anything: the next
    item's time passes, or the day ends. A page asks the server again after that long."""
    moments = [datetime.combine(now.date() + timedelta(days=1), datetime.min.time())]   # midnight
    for item in items:
        if item["status"] == WAITING:
            # It turns to "missed" when the minute it is set for is over.
            moments.append(datetime.combine(now.date(), time_of(item["time"])) + timedelta(minutes=1))
    soonest = min(moment for moment in moments if moment > now)
    return max(1, int((soonest - now).total_seconds()) + 1)
