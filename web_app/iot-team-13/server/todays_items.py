"""From reminders to what is shown: today's items, and the reminders of other days.

A reminder is a rule ("Morning pills, every day at 08:00"). Today's item is one time that the
rule comes due, with what became of it ("today 08:00, Morning pills: done"). This file is
the rule that leads from the first to the second.

What became of an item is something only the device knows: it is where a reminder rings and
where Done is pressed. The device reports it (item_reports_store.py). The server never
guesses: an item whose time has passed, and about which the device has said nothing, is
"unknown".

Nothing here reads the clock or a file: the day, the moment and the reminders are handed in,
so that every case can be tried in the tests, midnight included.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional

from .reminder_validation import DAILY, ONCE, WEEKLY, date_of, time_of

# What became of one of today's items. Two the server can tell by itself, from the clock:
#   waiting   its time has not come
#   unknown   its time has passed, and the device has not said what happened
WAITING, UNKNOWN = "waiting", "unknown"
# and four it is told by the device:
#   ringing   it rang, and nobody has answered yet
#   snoozed   someone asked to be reminded again; the item says until when ("until")
#   done      Done was pressed
#   missed    it rang and nobody answered
RINGING, SNOOZED, DONE, MISSED = "ringing", "snoozed", "done", "missed"

# What the device says in a report ("what"), and the status it gives the item.
STATUS_OF_REPORT = {"rang": RINGING, "snoozed": SNOOZED, "done": DONE, "missed": MISSED}

# An item with one of these still has something ahead of it today. With any other, it is over.
STILL_AHEAD = (WAITING, RINGING, SNOOZED)

# The days of the week as the reminders name them, in the order Python counts them (Monday is 0).
DAY_IDS_FROM_MONDAY = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

Reminder = dict[str, Any]
Report = dict[str, Any]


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


def last_report_about(reminder: Reminder, reports_of_the_day: Iterable[Report]) -> Optional[Report]:
    """The newest thing the device said about a reminder's item of one day. None if it said
    nothing.

    reports_of_the_day: the device's reports about that day, in the order things happened.

    A report from before the reminder was as it is now does not count. A reminder that rang
    at 08:00 and was then moved to 18:00 is a new item at 18:00: the "done" of the morning
    is not about it."""
    set_at = reminder.get("set_at")
    since = None if set_at is None else datetime.fromisoformat(set_at).replace(second=0, microsecond=0)
    last = None
    for report in reports_of_the_day:
        if report["reminder_id"] != reminder["id"]:
            continue
        if since is not None and datetime.fromisoformat(report["at"]) < since:
            continue
        last = report
    return last


def todays_items(reminders: Iterable[Reminder], now: datetime, hidden_ids: Iterable[str] = (),
                 reports: Iterable[Report] = ()) -> list[dict[str, Any]]:
    """Today's items, earliest first: every reminder that has an item today, except the ones
    that were hidden for today, each with what became of it.

    reports: what the device reported about today, in the order things happened."""
    hidden = set(hidden_ids)
    reports = list(reports)
    this_minute = now.time().replace(second=0, microsecond=0)
    items = []
    for reminder in reminders:
        if reminder["id"] in hidden or not is_due_on(reminder, now.date()):
            continue
        item = {
            "reminder_id": reminder["id"],
            "time": reminder["time"],
            "text": reminder["text"],
            "icon": reminder["icon"],
        }
        report = last_report_about(reminder, reports)
        if report is not None:
            item["status"] = STATUS_OF_REPORT[report["what"]]
            if item["status"] == SNOOZED:
                item["until"] = report["until"]
        else:
            # The minute a reminder is set for is still "to come". Once that minute is over
            # and the device has said nothing, nobody knows what became of it.
            item["status"] = UNKNOWN if time_of(reminder["time"]) < this_minute else WAITING
        items.append(item)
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
            # It turns to "unknown" when the minute it is set for is over.
            moments.append(datetime.combine(now.date(), time_of(item["time"])) + timedelta(minutes=1))
    soonest = min(moment for moment in moments if moment > now)
    return max(1, int((soonest - now).total_seconds()) + 1)
