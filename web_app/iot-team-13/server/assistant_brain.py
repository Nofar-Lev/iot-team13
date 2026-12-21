"""What the voice assistant's brain gives back, and the rules that do not need a brain.

A brain is given a sentence and says what it asks for:

    understand(sentence, now, unfinished)  ->  one of

    Command      everything needed is known:  add_reminder, "Take my pills", 21:00, once
    Unfinished   a detail is missing, and this is the question to ask: "At what time?"
    Answer       it was not a command; this is the answer to show

or raises BrainFailed, with a sentence for the user. The brain of the app is Gemini
(assistant_gemini.py); the tests use a stand-in that always answers the same (tests/fake_brain.py).

A clarifying question needs a memory: "at nine" means nothing without the sentence before it.
The brain itself remembers nothing. It hands out an Unfinished, with all that was understood
so far; whoever asked hands it back together with the user's next sentence.

A brain only reads. It does not save, does not check the rules of a reminder, and does not
know whether the sentence was typed, or spoken to the browser or to the device.

What can be decided by a plain rule is decided here and not by the AI, so that it always comes
out the same: which detail is still missing, which nine o'clock "nine" is, and which ten o'clock
a reminder is moved to.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Union

ADD_REMINDER, CHANGE_REMINDER, REMOVE_REMINDER = "add_reminder", "change_reminder", "remove_reminder"


@dataclass(frozen=True)
class Command:
    name: str
    details: dict[str, Any]


@dataclass(frozen=True)
class Unfinished:
    name: str
    known: dict[str, Any]   # what was understood so far
    missing: str            # the detail that was asked for
    question: str


@dataclass(frozen=True)
class Answer:
    text: str


Understood = Union[Command, Unfinished, Answer]


class BrainFailed(Exception):
    """The brain could not be asked, or gave nothing usable. The message is for the user."""


# ---- Is anything still missing? --------------------------------------------------------------

def completed_add(known: dict[str, Any], now: datetime) -> Understood:
    """Adding a reminder, from what was understood so far:

        text            "Take my pills"
        hour, minute    as they were said: nine is 9, also when it may be nine in the evening
        half            "am" or "pm", if that was said
        day             "today", "tomorrow" or a date, if one was said
        repeat          {"kind": "daily"}, or {"kind": "weekly", "days": [...]}, if it repeats
        time            instead of an hour: "21:00", settled before, together with the repeat
        icon            "pill", if a picture was chosen for it
    """
    if "text" not in known:
        return Unfinished(ADD_REMINDER, known, "text", "What should I remind you about?")
    if "hour" not in known:
        if "time" in known:
            # Settled before, with the repeat: only the text had to be said again.
            return Command(ADD_REMINDER, {name: known[name] for name in ("text", "time", "repeat", "icon")
                                          if name in known})
        return Unfinished(ADD_REMINDER, known, "time", "At what time?")
    moment = next_moment(known, now)
    repeat = known.get("repeat") or {"kind": "once", "date": moment.date().isoformat()}
    if repeat["kind"] == "weekly" and not repeat["days"]:
        repeat = {"kind": "weekly", "days": [_day_id(moment.date())]}   # "every week at nine"
    picture = {"icon": known["icon"]} if "icon" in known else {}
    return Command(ADD_REMINDER, {"text": known["text"], "time": moment.strftime("%H:%M"), "repeat": repeat, **picture})


def completed_remove(known: dict[str, Any]) -> Understood:
    return _once_it_is_named(REMOVE_REMINDER, known)


def completed_change(known: dict[str, Any]) -> Understood:
    """Changing a reminder. known["changes"] is what should be different: a new "text", and the
    hour, minute, half, day and repeat as completed_add has them. Also "only_today": True, if
    that was said; such a change is not possible, and is refused with a reason."""
    return _once_it_is_named(CHANGE_REMINDER, {**known, "changes": known.get("changes", {})})


def _once_it_is_named(name: str, known: dict[str, Any]) -> Understood:
    """A command about a reminder that exists. It is named by its text ("pills"), by its place
    in today's list ("position": 2, or -1 for the last), or by both. What else is needed depends
    on the reminders there are, and is asked by assistant_commands.py."""
    # "among": the user was asked "Which one?", and the same question can be asked again.
    if not {"text", "position", "among"} & set(known):
        return Unfinished(name, known, "which", "Which reminder?")
    return Command(name, known)


# ---- Which moment is meant? -------------------------------------------------------------------

def _day_id(day: date) -> str:
    return ("mon", "tue", "wed", "thu", "fri", "sat", "sun")[day.weekday()]


def _date_meant(day: str, today: date) -> date:
    """The date of "today", of "tomorrow", or of a date as text."""
    ahead = {"today": 0, "tomorrow": 1}.get(day)
    return date.fromisoformat(day) if ahead is None else today + timedelta(days=ahead)


def changed_time_and_repeat(changes: dict[str, Any], reminder: dict[str, Any], today: date) -> dict[str, Any]:
    """When a reminder comes up after a change. What was not mentioned stays as it was.

    "Ten" stays in the same half of the day: a reminder at 21:00 goes to 22:00, and one at 08:00
    to 10:00. People who move a reminder a little do not say which half, because it is obvious."""
    at = reminder["time"]
    if "hour" in changes:
        hour, half = changes["hour"], changes.get("half") or ("am" if at < "12:00" else "pm")
        if 1 <= hour <= 12:
            hour = hour % 12 + (12 if half == "pm" else 0)
        at = f"{hour:02}:{changes['minute']:02}"

    was, repeat = reminder["repeat"], changes.get("repeat")
    if repeat is None:
        repeat = was
        if "day" in changes and was["kind"] == "once":
            repeat = {"kind": "once", "date": _date_meant(changes["day"], today).isoformat()}
    elif repeat["kind"] == "weekly" and not repeat["days"]:   # "make it weekly", with no day
        first = date.fromisoformat(was["date"]) if was["kind"] == "once" else today
        repeat = was if was["kind"] == "weekly" else {"kind": "weekly", "days": [_day_id(first)]}
    return {"time": at, "repeat": repeat}


def next_moment(known: dict[str, Any], now: datetime) -> datetime:
    """The first moment from now on that fits what was said. "Nine" alone is nine in the
    morning or in the evening, whichever comes first.

    If the user named a day and the time has passed on it, that passed moment is the answer: the
    reminders' own rules refuse it and say why, which is better than quietly moving the day."""
    hour, minute, half = known["hour"], known["minute"], known.get("half")
    if hour > 12 or hour == 0:
        hours = [hour]
    else:
        hours = {"am": [hour % 12], "pm": [hour % 12 + 12]}.get(half, [hour % 12, hour % 12 + 12])

    today = now.date()
    if known.get("day") is not None:
        days = [_date_meant(known["day"], today)]
    else:
        days = [today + timedelta(days=ahead) for ahead in range(8)]
    repeat = known.get("repeat") or {}
    if repeat.get("kind") == "weekly":
        days = [day for day in days if _day_id(day) in repeat["days"]] or days

    moments = [datetime.combine(day, time(hour, minute)) for day in days for hour in hours]
    return next((moment for moment in moments if moment > now.replace(tzinfo=None)), moments[-1])
