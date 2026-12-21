"""The rules a reminder must follow before it is kept.

A reminder is the rule that the admin writes: a text, a time of day, when it repeats, and an
icon. For example:

    {"text": "Morning pills", "time": "08:00", "repeat": {"kind": "daily"}, "icon": "pill"}

"repeat" is one of:

    {"kind": "once", "date": "2026-12-09"}       one time, on that date
    {"kind": "daily"}                            every day
    {"kind": "weekly", "days": ["sun", "wed"]}   on those days of every week

The form in the web app does not let the user break a rule, and the server checks anyway. The
problems come back by the name of the field they belong to, so that the form can say each one
next to its field:

    {"text": "Write what to remember.", "time": "This time has already passed."}

An empty answer means the reminder is good.
"""
from __future__ import annotations

import re
from datetime import date, datetime, time
from typing import Any, Optional

from .display_characters import ENGLISH_ONLY, can_be_shown, with_plain_signs
from .reminder_catalog import ReminderCatalog

FIELDS = ("text", "time", "repeat", "icon")
TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

ONCE, DAILY, WEEKLY = "once", "daily", "weekly"

def time_of(text: Any) -> Optional[time]:
    """Turn "08:05" into a time of day. None if the text is not one."""
    if not isinstance(text, str) or TIME_PATTERN.match(text) is None:
        return None
    hours, minutes = text.split(":")
    return time(int(hours), int(minutes))


def date_of(text: Any) -> Optional[date]:
    """Turn "2026-12-09" into a date. None if the text is not one."""
    if not isinstance(text, str) or re.match(r"^\d{4}-\d{2}-\d{2}$", text) is None:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def problems_of_reminder(reminder: Any, catalog: ReminderCatalog) -> dict[str, str]:
    """What is wrong with a reminder as it is written, whatever the day. Field name -> sentence."""
    if not isinstance(reminder, dict):
        return {"text": "A reminder must be an object with a text, a time, a repeat and an icon."}

    problems: dict[str, str] = {}
    unknown = sorted(set(reminder) - set(FIELDS))
    if unknown:
        problems["text"] = f"A reminder has no field called {', '.join(unknown)}."

    text = reminder.get("text")
    if not isinstance(text, str) or text.strip() == "":
        problems["text"] = "Write what to remember."
    elif not can_be_shown(with_plain_signs(text.strip())):
        problems["text"] = ENGLISH_ONLY    # the device could not show it (display_characters.py)
    elif len(with_plain_signs(text.strip())) > catalog.longest_text:
        problems["text"] = f"Keep it to {catalog.longest_text} characters, so that it fits on the display."

    if time_of(reminder.get("time")) is None:
        problems["time"] = "Choose a time."

    repeat_problem = _problem_of_repeat(reminder.get("repeat"), catalog)
    if repeat_problem:
        problems["repeat"] = repeat_problem

    if reminder.get("icon") not in catalog.icon_ids:
        problems["icon"] = "Choose one of the icons."

    return problems


def _problem_of_repeat(repeat: Any, catalog: ReminderCatalog) -> Optional[str]:
    if not isinstance(repeat, dict):
        return "Choose when it repeats."
    kind = repeat.get("kind")

    if kind == ONCE:
        if set(repeat) != {"kind", "date"} or date_of(repeat.get("date")) is None:
            return "Choose a date."
        return None
    if kind == DAILY:
        return None if set(repeat) == {"kind"} else "Choose when it repeats."
    if kind == WEEKLY:
        days = repeat.get("days")
        if set(repeat) != {"kind", "days"} or not isinstance(days, list) or len(days) == 0:
            return "Choose at least one day."
        if any(day not in catalog.day_ids for day in days) or len(set(days)) != len(days):
            return "Choose days of the week, each once."
        return None
    return "Choose when it repeats."


def has_already_passed(reminder: dict[str, Any], now: datetime) -> bool:
    """Whether a one-time reminder is set for a moment that is over. A reminder that repeats
    never is: it has a next time."""
    repeat = reminder["repeat"]
    if repeat["kind"] != ONCE:
        return False
    its_moment = datetime.combine(date_of(repeat["date"]), time_of(reminder["time"]))
    # The minute it is set for counts as still to come: "09:00" set at 09:00 is not too late.
    return its_moment < now.replace(second=0, microsecond=0)


def problems_of_new_reminder(reminder: Any, catalog: ReminderCatalog, now: datetime) -> dict[str, str]:
    """What is wrong with a reminder that is being added or changed now. Besides the rules
    above: a one-time reminder must not be set for a moment that has passed. That is most
    likely a mistake, and the person meant the next day, or every day."""
    problems = problems_of_reminder(reminder, catalog)
    if not problems and has_already_passed(reminder, now):
        problems["time"] = "This time has already passed."
    return problems


def problems_of_changed_reminder(reminder: Any, catalog: ReminderCatalog, now: datetime,
                                 as_it_was: dict[str, Any]) -> dict[str, str]:
    """What is wrong with a change to a reminder that exists. The same rules as for a new one,
    with one exception: a one-time reminder whose moment has passed may still be changed, as
    long as its date and time stay as they were. Refusing a passed moment is there to catch a
    slip in choosing it; correcting the text or the icon of today's missed item is no slip."""
    problems = problems_of_reminder(reminder, catalog)
    if problems:
        return problems
    moment_is_untouched = (
        as_it_was["repeat"]["kind"] == ONCE
        and reminder["repeat"] == as_it_was["repeat"]
        and reminder["time"] == as_it_was["time"]
    )
    if not moment_is_untouched and has_already_passed(reminder, now):
        problems["time"] = "This time has already passed."
    return problems


def tidied(reminder: dict[str, Any], catalog: ReminderCatalog) -> dict[str, Any]:
    """A good reminder in its one true form: the text without spaces around it and with the
    signs of a keyboard (with_plain_signs), and the days of a weekly repeat in the order of the
    week, so that the same reminder is always written the same way."""
    repeat = dict(reminder["repeat"])
    if repeat["kind"] == WEEKLY:
        repeat["days"] = [day for day in catalog.day_ids if day in repeat["days"]]
    text = with_plain_signs(reminder["text"].strip())
    return {"text": text, "time": reminder["time"], "repeat": repeat, "icon": reminder["icon"]}
