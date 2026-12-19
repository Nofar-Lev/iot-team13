"""Carrying out what the assistant understood: adding a reminder, and removing one.

The brain (assistant_brain.py) says what a sentence asks for. This file does it, in two steps,
because the user's Yes comes between them:

    prepare(command)     checks everything and saves nothing. Gives back one of
                             Ready       what to ask the user to confirm, and the exact command
                             Unfinished  another question ("Only today, or completely?")
                             Refused     why it cannot be done
    carry_out(command)   after the Yes: checks again, and then saves. Gives back Done, or
                         Unfinished or Refused, and then nothing was saved

It checks twice because time passes before the Yes: the reminder's time may go by, or someone
may change or remove the reminder on another page.

The rules are the team's own, the same as for the form and the X button: what a good reminder
is (reminder_validation.py), what is still ahead today (todays_items.py), and how a reminder
is removed without losing today's item from the record (day_closing.py).

A command for another widget is one more class here, and one line in AssistantCommands.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Callable, Iterable, Optional, Union

from .assistant_brain import ADD_REMINDER, REMOVE_REMINDER, Command, Unfinished
from .day_closing import DayClosing
from .item_reports_store import ItemReportsStore
from .live_updates import LiveUpdates
from .reminder_catalog import ReminderCatalog
from .reminder_store import Reminder, ReminderStore, as_the_admin_wrote_it
from .reminder_validation import DAILY, ONCE, date_of, problems_of_new_reminder, tidied
from .todays_items import STILL_AHEAD, is_due_on, todays_items

# The widget that shows what these commands change, as the widget catalog names it.
REMINDERS_WIDGET = "reminders"


@dataclass(frozen=True)
class Ready:
    command: Command   # what to hand to carry_out after a Yes
    summary: str       # what the user is asked to confirm


@dataclass(frozen=True)
class Refused:
    reason: str


@dataclass(frozen=True)
class Done:
    message: str
    show: str          # the widget that shows what changed
    # What to look for there: {"reminder_id", "removed", "is_today"}. is_today: today's list
    # changed, and that list is what the widget shows. The device stays where it is otherwise.
    changed: Optional[dict[str, Any]] = None


class AssistantCommands:
    def __init__(self, store: ReminderStore, catalog: ReminderCatalog, day_closing: DayClosing,
                 reports: ItemReportsStore, live_updates: LiveUpdates, clock: Callable[[], datetime]):
        """clock: the date and the time of day it is now where the device is."""
        self._day_closing = day_closing
        self._clock = clock
        self._commands = {
            ADD_REMINDER: _AddReminder(store, catalog, live_updates),
            REMOVE_REMINDER: _RemoveReminder(store, catalog, day_closing, reports, live_updates),
        }

    def prepare(self, command: Command) -> Union[Ready, Unfinished, Refused]:
        return self._commands[command.name].prepare(command.details, self._now())

    def carry_out(self, command: Command) -> Union[Done, Unfinished, Refused]:
        return self._commands[command.name].carry_out(command.details, self._now())

    def _now(self) -> datetime:
        # As before every request about reminders: yesterday is written down before today is touched.
        now = self._clock()
        self._day_closing.close_the_days_that_ended(now.date())
        return now


# ---- Adding ---------------------------------------------------------------------------------

class _AddReminder:
    def __init__(self, store: ReminderStore, catalog: ReminderCatalog, live_updates: LiveUpdates):
        self._store = store
        self._catalog = catalog
        self._live_updates = live_updates

    def prepare(self, details: dict[str, Any], now: datetime) -> Union[Ready, Unfinished, Refused]:
        reminder = {"icon": self._catalog.raw["usual_icon"], **details}
        problems = problems_of_new_reminder(reminder, self._catalog, now)
        if problems:
            return self._ask_again(reminder, problems)
        reminder = tidied(reminder, self._catalog)
        when = _when_in_words(reminder, self._catalog, now.date())
        return Ready(Command(ADD_REMINDER, reminder), f"Add reminder: {reminder['text']}, {when}?")

    def carry_out(self, reminder: dict[str, Any], now: datetime) -> Union[Done, Unfinished, Refused]:
        problems = problems_of_new_reminder(reminder, self._catalog, now)
        if problems:
            return self._ask_again(reminder, problems)
        added = self._store.add(reminder)
        _announce_the_change(self._store, self._live_updates)
        is_today = is_due_on(added, now.date())
        when = _when_in_words(reminder, self._catalog, now.date())
        # The list will show one that is for today. Of any other, the words must say when it comes.
        message = "Added ✓" if is_today else f"Added ✓ {when[0].upper()}{when[1:]}"
        return Done(message, REMINDERS_WIDGET, {"reminder_id": added["id"], "removed": False, "is_today": is_today})

    @staticmethod
    def _ask_again(reminder: dict[str, Any], problems: dict[str, str]) -> Union[Unfinished, Refused]:
        """Say which rule was broken, and ask for that one detail again. The rest is kept."""
        if set(problems) == {"text"}:
            known = {"time": reminder["time"], "repeat": reminder["repeat"]}
            return Unfinished(ADD_REMINDER, known, "text", f"{problems['text']} What should it say?")
        if set(problems) == {"time"}:
            return Unfinished(ADD_REMINDER, {"text": reminder["text"]}, "time", f"{problems['time']} At what time?")
        return Refused(" ".join(problems.values()))


# ---- Removing -------------------------------------------------------------------------------

class _RemoveReminder:
    """The details, as they fill up from one question to the next:

        text         what the user called the reminder
        among        the ids to choose from, after "Which one?"
        reminder_id  the one that was found
        only_today   the answer to "Only today, or completely?"
        as_shown     the reminder as the user saw it when asked to confirm
    """

    def __init__(self, store: ReminderStore, catalog: ReminderCatalog, day_closing: DayClosing,
                 reports: ItemReportsStore, live_updates: LiveUpdates):
        self._store = store
        self._catalog = catalog
        self._day_closing = day_closing
        self._reports = reports
        self._live_updates = live_updates

    def prepare(self, details: dict[str, Any], now: datetime) -> Union[Ready, Unfinished, Refused]:
        found = self._find(details, now.date())
        if not isinstance(found, dict):
            return found
        reminder = found
        text, when = reminder["text"], _when_in_words(reminder, self._catalog, now.date())
        known = {"text": text, "reminder_id": reminder["id"]}

        repeats = reminder["repeat"]["kind"] != ONCE
        only_today = details.get("only_today", False)
        if repeats and self._is_still_ahead_today(reminder, now):
            if "only_today" not in details:
                return Unfinished(REMOVE_REMINDER, known, "only_today",
                                  f'"{text}" comes up {when}. Remove it only today, or completely?')
        elif only_today:
            return Refused(_nothing_left_today(text))

        if only_today:
            summary = f'Remove "{text}" from today only? It stays for the other days.'
        elif repeats:
            summary = f'Remove "{text}", {when}? It will not come up again.'
        else:
            summary = f'Remove "{text}", {when}?'
        ready = {**known, "only_today": only_today, "as_shown": as_the_admin_wrote_it(reminder)}
        return Ready(Command(REMOVE_REMINDER, ready), summary)

    def carry_out(self, details: dict[str, Any], now: datetime) -> Union[Done, Refused]:
        text, reminder_id = details["text"], details["reminder_id"]
        reminder = self._store.get(reminder_id)
        if reminder is None:
            return Refused(_already_gone(text))
        if as_the_admin_wrote_it(reminder) != details["as_shown"]:
            # The Yes was about the reminder as it was shown, not as it is now.
            return Refused(f'"{text}" was changed in the meantime. Nothing was removed.')

        today = now.date()
        is_today = is_due_on(reminder, today) and reminder_id not in self._store.hidden_ids(today)
        if details["only_today"]:
            if not self._is_still_ahead_today(reminder, now):
                return Refused(_nothing_left_today(text))
            worked, message = self._store.hide_for_today(reminder_id, today), "Removed from today ✓"
        else:
            worked, message = self._day_closing.remove_reminder(reminder_id, now), "Removed ✓"
        if not worked:
            return Refused(_already_gone(text))   # it was removed elsewhere in this very moment
        _announce_the_change(self._store, self._live_updates)
        return Done(message, REMINDERS_WIDGET, {"reminder_id": reminder_id, "removed": True, "is_today": is_today})

    def _find(self, details: dict[str, Any], today: date) -> Union[Reminder, Unfinished, Refused]:
        """The one reminder that is meant, or the question or refusal if it is not clear."""
        if "reminder_id" in details:
            return self._store.get(details["reminder_id"]) or Refused(_already_gone(details["text"]))

        reminders = self._store.all()
        if "among" in details:
            # The user was shown these with their times, so the answer may name a time too.
            choices = [reminder for reminder in reminders if reminder["id"] in details["among"]]
            matching = _matching(details["text"], choices,
                                 lambda reminder: f"{reminder['text']} {_when_in_words(reminder, self._catalog, today)}")
            matching = matching or choices   # not understood: ask about the same ones again
        else:
            matching = _matching(details["text"], reminders, lambda reminder: reminder["text"])

        if not matching:
            return Refused(f'There is no reminder called "{details["text"]}".')
        if len(matching) == 1:
            return matching[0]
        names = [f'"{reminder["text"]}" ({_when_in_words(reminder, self._catalog, today)})' for reminder in matching]
        return Unfinished(REMOVE_REMINDER, {"among": [reminder["id"] for reminder in matching]}, "text",
                          f"Which one: {_in_a_list(names, 'or')}?")

    def _is_still_ahead_today(self, reminder: Reminder, now: datetime) -> bool:
        """Still to come, ringing or snoozed, and not taken out of today's list already."""
        today = now.date()
        items = todays_items([reminder], now, self._store.hidden_ids(today), self._reports.of_day(today))
        return any(item["status"] in STILL_AHEAD for item in items)


# ---- Helpers --------------------------------------------------------------------------------

# Words that say nothing about which reminder is meant: "the reminder about my pills".
SMALL_WORDS = {"a", "an", "the", "my", "to", "at", "about", "for", "of", "and", "one", "reminder"}


def _words_of(text: str) -> set[str]:
    return set(re.findall(r"\d+:\d+|\w+", text.lower())) - SMALL_WORDS


def _matching(said: str, reminders: Iterable[Reminder], description: Callable[[Reminder], str]) -> list[Reminder]:
    """The reminders whose description has every word that was said. One that has exactly those
    words, and no others, is preferred: "pills" means "Pills" before it means "Morning pills"."""
    words = _words_of(said)
    if not words:
        return []
    matching = [reminder for reminder in reminders if words <= _words_of(description(reminder))]
    exact = [reminder for reminder in matching if words == _words_of(description(reminder))]
    return exact or matching


def _when_in_words(reminder: dict[str, Any], catalog: ReminderCatalog, today: date) -> str:
    """When a reminder comes up: "once, today at 21:00", "every Sunday and Wednesday at 08:00"."""
    repeat, at = reminder["repeat"], f"at {reminder['time']}"
    if repeat["kind"] == ONCE:
        day = date_of(repeat["date"])
        near = {today: "today", today + timedelta(days=1): "tomorrow"}
        in_full = f"{day:%A}, {day.day} {day:%B}" + ("" if day.year == today.year else f" {day.year}")
        return f"once, {near.get(day) or 'on ' + in_full} {at}"
    if repeat["kind"] == DAILY or len(repeat["days"]) == len(catalog.day_ids):
        return f"every day {at}"
    return f"every {_in_a_list([day['name'] for day in catalog.raw['days'] if day['id'] in repeat['days']], 'and')} {at}"


def _in_a_list(words: list[str], last_word: str) -> str:
    """"A", "A and B", "A, B and C"."""
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} {last_word} {words[-1]}"


def _already_gone(text: str) -> str:
    return f'"{text}" was already removed.'


def _nothing_left_today(text: str) -> str:
    return f'"{text}" has nothing left to come today. Nothing was removed.'


def _announce_the_change(store: ReminderStore, live_updates: LiveUpdates) -> None:
    """Every open page shows the change at once, as after a change made with the form."""
    live_updates.announce("reminders", {"revision": store.revision()})
