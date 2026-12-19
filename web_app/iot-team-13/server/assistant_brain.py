"""The voice assistant's brain: what does a sentence ask for?

This one is a stand-in ("fake") until the AI model takes its place. It knows a few English
sentence patterns, so everything around it can be built and tested with answers that are
always the same. The AI model will be given the same things and will give back the same things:

    understand(sentence, now, unfinished)  ->  one of

    Command      everything needed is known:  add_reminder, "Take my pills", 21:00, once
    Unfinished   a detail is missing, and this is the question to ask: "At what time?"
    Question     not a command: something to be answered

A clarifying question needs a memory: "at nine" means nothing without the sentence before it.
The brain itself remembers nothing. It hands out an Unfinished, with all that was understood
so far; whoever asked hands it back together with the user's next sentence.

The brain only reads. It does not save, does not check the rules of a reminder, and does not
know whether the sentence was typed, or spoken to the browser or to the device.

A new command (a timer, a calendar event) is one more class here, and one line in COMMANDS.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any, Optional, Union

ADD_REMINDER, REMOVE_REMINDER = "add_reminder", "remove_reminder"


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
class Question:
    text: str


Understood = Union[Command, Unfinished, Question]


class FakeBrain:
    def understand(self, sentence: str, now: datetime, unfinished: Optional[Unfinished] = None) -> Understood:
        """now: the date and time where the device is, for "tomorrow" and "the next nine o'clock".
        unfinished: what the user was just asked about, if the sentence may be the answer."""
        as_it_was_said, sentence = sentence, _cleaned(sentence)
        if unfinished is not None and unfinished.missing == "only_today":
            # Two answers are possible, so they are looked for first: "remove the reminder
            # completely" is the answer, and not a reminder called "Completely".
            choice = _only_today_or_completely(sentence)
            if choice:
                return COMMANDS[unfinished.name].completed({**unfinished.known, **choice}, now)
        # A whole new command wins over a question that waits: the user changed their mind.
        for name, command in COMMANDS.items():
            known = command.read(sentence)
            if known is not None:
                return command.completed(known, now)
        if unfinished is not None:
            command = COMMANDS[unfinished.name]
            answer = command.read_answer(unfinished.missing, sentence)
            return command.completed({**unfinished.known, **answer}, now)
        return Question(as_it_was_said)


# ---- The commands ---------------------------------------------------------------------------
#
# Each has three parts: read (is this sentence my command, and what does it say?), read_answer
# (what does the answer to my question say?) and completed (is anything still missing?).

class _AddReminder:
    OPENING = re.compile(
        r"^(?:remind me|(?:add|set|create|make)(?: me)? (?:a |an )?(?:new )?reminder)\b(?: (?:to|about|for|that)\b)?",
        re.IGNORECASE)

    def read(self, sentence: str) -> Optional[dict[str, Any]]:
        # The time is taken out first, because it can stand anywhere:
        # "every day at nine remind me to...", "remind me at nine to...".
        known, rest = _take_out_the_time(sentence)
        opening = self.OPENING.match(rest)
        if opening is None:
            return None
        return {**known, **_text_in(rest[opening.end():])}

    def read_answer(self, missing: str, sentence: str) -> dict[str, Any]:
        if missing == "text":
            return _text_in(sentence)
        known, _ = _take_out_the_time(sentence, is_an_answer=True)
        return known

    def completed(self, known: dict[str, Any], now: datetime) -> Understood:
        if "text" not in known:
            return Unfinished(ADD_REMINDER, known, "text", "What should I remind you about?")
        if "hour" not in known:
            if "time" in known:
                # Settled before, with the repeat: only the text had to be said again.
                return Command(ADD_REMINDER, {name: known[name] for name in ("text", "time", "repeat")})
            return Unfinished(ADD_REMINDER, known, "time", "At what time?")
        moment = _next_moment(known, now)
        repeat = known.get("repeat") or {"kind": "once", "date": moment.date().isoformat()}
        return Command(ADD_REMINDER, {"text": known["text"], "time": moment.strftime("%H:%M"), "repeat": repeat})


class _RemoveReminder:
    VERB = r"^(?:delete|remove|cancel)\b"
    # "delete the reminder to take my pills", and "delete my pills reminder"
    TEXT_AFTER = re.compile(VERB + r" (?:the |my |a )?reminder\b(?: (?:to|about|for|called)\b)?(?P<text>.*)$", re.IGNORECASE)
    TEXT_BEFORE = re.compile(VERB + r" (?:the |my )?(?P<text>.+) reminder$", re.IGNORECASE)

    def read(self, sentence: str) -> Optional[dict[str, Any]]:
        match = self.TEXT_AFTER.match(sentence) or self.TEXT_BEFORE.match(sentence)
        return None if match is None else _text_in(match["text"])

    def read_answer(self, missing: str, sentence: str) -> dict[str, Any]:
        # "Only today, or completely?" is asked by assistant_commands.py, which knows the
        # reminders. An answer that is neither says nothing, and it asks again.
        return _only_today_or_completely(sentence) if missing == "only_today" else _text_in(sentence)

    def completed(self, known: dict[str, Any], now: datetime) -> Understood:
        if "text" not in known:
            return Unfinished(REMOVE_REMINDER, known, "text", "Which reminder?")
        return Command(REMOVE_REMINDER, known)


COMMANDS = {ADD_REMINDER: _AddReminder(), REMOVE_REMINDER: _RemoveReminder()}


# ---- Reading words --------------------------------------------------------------------------

def _cleaned(sentence: str) -> str:
    """One space between words, "p.m." as "pm", and no "please" or full stop around it."""
    sentence = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", " ".join(sentence.split()), flags=re.IGNORECASE)
    sentence = re.sub(r"^(?:(?:please|can you|could you)\s+)+", "", sentence, flags=re.IGNORECASE)
    return re.sub(r"(?:,?\s*please)?[\s.!?]*$", "", sentence, flags=re.IGNORECASE)


def _text_in(words: str) -> dict[str, str]:
    """The text of a reminder, starting with a capital letter. Nothing at all if there is none."""
    text = " ".join(words.split()).strip(" ,.!?")
    return {"text": text[0].upper() + text[1:]} if text else {}


_REMOVE_IT = r"(?:(?:remove|delete|cancel|skip) (?:(?:it|(?:the|this) reminder) )?)?"
ONLY_TODAY = re.compile(_REMOVE_IT + r"(?:(?:only|just) )?(?:for )?today(?: only)?", re.IGNORECASE)
COMPLETELY = re.compile(_REMOVE_IT + r"(?:completely|for good|forever|permanently|entirely)", re.IGNORECASE)


def _only_today_or_completely(sentence: str) -> dict[str, bool]:
    """The whole sentence must be the answer. "Not today" must not be taken for "today"."""
    if ONLY_TODAY.fullmatch(sentence):
        return {"only_today": True}
    if COMPLETELY.fullmatch(sentence):
        return {"only_today": False}
    return {}


# ---- Reading times --------------------------------------------------------------------------

NUMBERS = {word: number for number, word in enumerate(
    "one two three four five six seven eight nine ten eleven twelve".split(), start=1)}
WEEKDAY = r"(?:sun|mon|tues|wednes|thurs|fri|satur)day"

_HOUR = rf"(?P<hour>2[0-3]|1\d|0?\d|{'|'.join(NUMBERS)})"
_MINUTE = r"(?::(?P<minute>[0-5]\d)| (?P<thirty>thirty))"
_CLOCK = (rf"(?P<half_past>half past )?{_HOUR}{_MINUTE}?\b(?: ?o'clock)?(?: ?(?P<half>am|pm)\b)?"
          r"(?! ?(?:minutes?|hours?|days?)\b)")

TIME_AFTER_AT = re.compile(rf"\bat {_CLOCK}", re.IGNORECASE)
TIME_ALONE = re.compile(rf"\b{_CLOCK}", re.IGNORECASE)
NOON_OR_MIDNIGHT = re.compile(r"\b(?:at )?(?P<word>noon|midnight)\b", re.IGNORECASE)
EVERY_WEEKDAY = re.compile(rf"\bevery (?P<days>{WEEKDAY}s?(?:(?:,? and |, | ){WEEKDAY}s?)*)\b", re.IGNORECASE)
EVERY_DAY = re.compile(r"\b(?:every ?day|each day|daily|every (?P<part>morning|afternoon|evening|night))\b", re.IGNORECASE)
PART_OF_DAY = re.compile(
    r"\b(?:(?:in the|this) (?P<part>morning|afternoon|evening)|at (?P<night>night)|(?P<tonight>tonight))\b", re.IGNORECASE)
TODAY_OR_TOMORROW = re.compile(
    r"\b(?P<day>today|tomorrow)\b(?!')(?: (?P<part>morning|afternoon|evening|night)\b)?", re.IGNORECASE)


def _take_out_the_time(sentence: str, is_an_answer: bool = False) -> tuple[dict[str, Any], str]:
    """What the sentence says about when, and the sentence without it.

    is_an_answer: the user was just asked for a time, so a number alone ("nine") is one. In
    any other sentence it is not: "remind me to buy two lemons"."""
    known: dict[str, Any] = {}
    rest = sentence

    def take(pattern: re.Pattern) -> Optional[re.Match]:
        nonlocal rest
        match = pattern.search(rest)
        if match:
            rest = " ".join((rest[:match.start()] + " " + rest[match.end():]).split()).strip(" ,")
        return match

    def note_the_half(part: Optional[str]) -> None:
        if part:
            known["half"] = "am" if part.lower() == "morning" else "pm"

    if match := take(EVERY_DAY):
        known["repeat"] = {"kind": "daily"}
        note_the_half(match["part"])
    elif match := take(EVERY_WEEKDAY):
        days = [day.lower()[:3] for day in re.findall(WEEKDAY, match["days"], re.IGNORECASE)]
        known["repeat"] = {"kind": "weekly", "days": list(dict.fromkeys(days))}

    if match := take(TODAY_OR_TOMORROW):
        known["day"] = match["day"].lower()
        note_the_half(match["part"])
    if match := take(PART_OF_DAY):
        if match["tonight"]:
            known["day"] = "today"
        note_the_half(match["part"] or match["night"] or match["tonight"])

    if match := take(NOON_OR_MIDNIGHT):
        known.update(hour=12, minute=0, half="pm" if match["word"].lower() == "noon" else "am")
    else:
        match = take(TIME_AFTER_AT)
        if match is None:
            alone = TIME_ALONE.search(rest)
            if alone and (is_an_answer or alone["half"] or alone["minute"]):
                match = take(TIME_ALONE)
        if match:
            hour = match["hour"].lower()
            known["hour"] = NUMBERS.get(hour) or int(hour)
            known["minute"] = 30 if match["half_past"] or match["thirty"] else int(match["minute"] or 0)
            if match["half"]:
                known["half"] = match["half"].lower()
    return known, rest


def _next_moment(known: dict[str, Any], now: datetime) -> datetime:
    """The first moment from now on that fits what was said. "Nine" alone is nine in the
    morning or in the evening, whichever comes first.

    If the user named today and the time has passed, that passed moment is the answer: the
    reminders' own rules refuse it and say why, which is better than quietly moving the day."""
    hour, minute, half = known["hour"], known["minute"], known.get("half")
    if hour > 12 or hour == 0:
        hours = [hour]
    else:
        hours = {"am": [hour % 12], "pm": [hour % 12 + 12]}.get(half, [hour % 12, hour % 12 + 12])

    today = now.date()
    if known.get("day") == "today":
        days = [today]
    elif known.get("day") == "tomorrow":
        days = [today + timedelta(days=1)]
    else:
        days = [today + timedelta(days=ahead) for ahead in range(8)]
    repeat = known.get("repeat") or {}
    if repeat.get("kind") == "weekly":
        days = [day for day in days if day.strftime("%a").lower() in repeat["days"]] or days

    moments = [datetime.combine(day, time(hour, minute)) for day in days for hour in hours]
    return next((moment for moment in moments if moment > now.replace(tzinfo=None)), moments[-1])
