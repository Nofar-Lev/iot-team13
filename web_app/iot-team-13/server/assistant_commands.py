"""Carrying out what the assistant understood: adding, changing and removing a reminder.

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

from .assistant_brain import (
    ADD_REMINDER, CHANGE_REMINDER, REMOVE_REMINDER, Command, Unfinished, changed_time_and_repeat,
)
from .day_closing import DayClosing
from .item_reports_store import ItemReportsStore
from .live_updates import LiveUpdates
from .reminder_catalog import ReminderCatalog
from .reminder_store import Reminder, ReminderStore, as_the_admin_wrote_it
from .reminder_validation import DAILY, ONCE, date_of, problems_of_changed_reminder, problems_of_new_reminder, tidied
from .todays_items import STILL_AHEAD, is_due_on, reminders_of_other_days, todays_items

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
            CHANGE_REMINDER: _ChangeReminder(store, catalog, live_updates),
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
        # The picture is only graphics: it is not asked about and not confirmed. One that the
        # brain chose and the catalog does not have becomes the usual one.
        reminder = {**details, "icon": _icon_or_the_usual(details.get("icon"), self._catalog)}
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
        message = _done_in_words("Added ✓", reminder, self._catalog, now.date(), is_today)
        return Done(message, REMINDERS_WIDGET, {"reminder_id": added["id"], "removed": False, "is_today": is_today})

    @staticmethod
    def _ask_again(reminder: dict[str, Any], problems: dict[str, str]) -> Union[Unfinished, Refused]:
        """Say which rule was broken, and ask for that one detail again. The rest is kept."""
        if set(problems) == {"text"}:
            known = {"time": reminder["time"], "repeat": reminder["repeat"]}
            return Unfinished(ADD_REMINDER, known, "text", f"{problems['text']} What should it say?")
        if set(problems) == {"time"}:
            # The picture stays with the words. (New words get a new picture: see above.)
            known = {"text": reminder["text"], "icon": reminder["icon"]}
            return Unfinished(ADD_REMINDER, known, "time", f"{problems['time']} At what time?")
        return Refused(" ".join(problems.values()))


# ---- Which reminder is meant? -----------------------------------------------------------------

class _Finder:
    """Finds the reminder that a command is about. The details it looks at:

        text         what the user called the reminder
        position     its place: 1 is the first, -1 the last
        among        the ids to choose from, after "Which one?"
        reminder_id  the one that was found

    Alone, a position counts the lines of today's list on the website, from the top. After "Which
    one?" it counts the ones in that question. With a text, it counts the ones the text fits.
    """

    def __init__(self, store: ReminderStore, catalog: ReminderCatalog):
        self._store = store
        self._catalog = catalog

    def find(self, command: str, details: dict[str, Any], now: datetime) -> Union[Reminder, Unfinished, Refused]:
        """The one reminder that is meant, or the question or refusal if it is not clear."""
        if "reminder_id" in details:
            return self._store.get(details["reminder_id"]) or Refused(_already_gone(details["text"]))

        said, position = details.get("text"), details.get("position")
        if "among" in details:
            return self._among_those_asked_about(command, details, now.date())

        today, others = self._as_on_the_website(now)
        if said is None:
            return _at(position, today) or Refused(_no_such_place(len(today)))
        matching = _matching(said, today + others, lambda reminder: reminder["text"])
        if not matching:
            return Refused(f'There is no reminder called "{said}".')
        if len(matching) == 1:
            return matching[0]
        chosen = position is not None and _at(position, matching)
        return chosen or self._which_one(command, details, matching, now.date())

    def _among_those_asked_about(self, command: str, details: dict[str, Any], today: date) -> Union[Reminder, Unfinished, Refused]:
        # Counted as they were in the question, also if one of them was removed since.
        by_id = {reminder["id"]: reminder for reminder in self._store.all()}
        if "position" in details:
            chosen_id = _at(details["position"], details["among"])
            if chosen_id is not None:
                return by_id.get(chosen_id) or Refused("That reminder was already removed.")
        choices = [by_id[reminder_id] for reminder_id in details["among"] if reminder_id in by_id]
        if not choices:
            return Refused("Those reminders were already removed.")
        # The user was shown these with their times, so the answer may name a time too.
        matching = _matching(details.get("text", ""), choices,
                             lambda reminder: f"{reminder['text']} {_when_in_words(reminder, self._catalog, today)}")
        if len(matching) == 1:
            return matching[0]
        return self._which_one(command, details, matching or choices, today)   # not understood: ask again

    def _which_one(self, command: str, details: dict[str, Any], reminders: list[Reminder], today: date) -> Unfinished:
        names = [f'{number}. "{reminder["text"]}" ({_when_in_words(reminder, self._catalog, today)})'
                 for number, reminder in enumerate(reminders, start=1)]
        # What else was said, such as the new time, is kept for after the answer.
        others = {name: value for name, value in details.items() if name not in ("text", "position", "among")}
        return Unfinished(command, {**others, "among": [reminder["id"] for reminder in reminders]}, "which",
                          f"Which one: {_in_a_list(names, 'or')}?")

    def _as_on_the_website(self, now: datetime) -> tuple[list[Reminder], list[Reminder]]:
        """Today's reminders, and all the others, each in the order that the website shows them."""
        today, reminders = now.date(), self._store.all()
        by_id = {reminder["id"]: reminder for reminder in reminders}
        of_today = [by_id[item["reminder_id"]] for item in todays_items(reminders, now, self._store.hidden_ids(today))]
        in_order = of_today + reminders_of_other_days(reminders, today) + reminders
        ids = list(dict.fromkeys(reminder["id"] for reminder in in_order))   # each one once
        return of_today, [by_id[reminder_id] for reminder_id in ids[len(of_today):]]


def _at(position: int, things: list[Any]) -> Any:
    """The first is 1, and the last is -1. None if there is no such place."""
    index = position - 1 if position > 0 else len(things) + position
    return things[index] if 0 <= index < len(things) else None


def _no_such_place(how_many: int) -> str:
    if how_many == 0:
        return "Today's list is empty. Say the reminder's name instead."
    return f"Today's list has only {how_many} reminder{'' if how_many == 1 else 's'}. Say its name instead."


# ---- Changing -------------------------------------------------------------------------------

class _ChangeReminder:
    """The details: which reminder (see _Finder), and "changes" (assistant_brain.completed_change).
    After the question to confirm also:

        as_shown     the reminder as it was then
        reminder     the reminder as it will be
    """

    def __init__(self, store: ReminderStore, catalog: ReminderCatalog, live_updates: LiveUpdates):
        self._store = store
        self._catalog = catalog
        self._live_updates = live_updates
        self._finder = _Finder(store, catalog)

    def prepare(self, details: dict[str, Any], now: datetime) -> Union[Ready, Unfinished, Refused]:
        found = self._finder.find(CHANGE_REMINDER, details, now)
        if not isinstance(found, dict):
            return found
        as_it_was, changes = as_the_admin_wrote_it(found), details["changes"]
        text, when = as_it_was["text"], _when_in_words(as_it_was, self._catalog, now.date())
        known = {"text": text, "reminder_id": found["id"], "changes": changes}

        repeats = as_it_was["repeat"]["kind"] != ONCE
        if repeats and "repeat" not in changes and (changes.get("only_today") or "day" in changes):
            # Doing it for every day would be more than was asked for, and the list would not show it.
            return Refused(f'"{text}" comes up {when}. It can only be changed for all its days, not for one. '
                           "Nothing was changed.")
        if not set(changes) - {"only_today"}:
            return Unfinished(CHANGE_REMINDER, known, "change",
                              f'"{text}" comes up {when}. What should change: the time, the day or the words?')

        reminder = {**as_it_was, **changed_time_and_repeat(changes, as_it_was, now.date())}
        reminder["text"] = changes.get("text", text)
        if "text" in changes and changes.get("icon") in self._catalog.icon_ids:
            # New words, and a picture that was chosen for them. With the same words, the
            # picture is not touched: the user may have chosen it by hand.
            reminder["icon"] = changes["icon"]
        problems = problems_of_changed_reminder(reminder, self._catalog, now, as_it_was)
        if problems:
            return self._ask_again(known, problems)
        reminder = tidied(reminder, self._catalog)
        if reminder == as_it_was:
            return Refused(f'"{text}" is like that already: {when}. Nothing was changed.')
        ready = {**known, "as_shown": as_it_was, "reminder": reminder}
        return Ready(Command(CHANGE_REMINDER, ready), self._summary(as_it_was, reminder, now.date()))

    def carry_out(self, details: dict[str, Any], now: datetime) -> Union[Done, Unfinished, Refused]:
        text, reminder_id, reminder = details["text"], details["reminder_id"], details["reminder"]
        as_it_is = self._store.get(reminder_id)
        if as_it_is is None:
            return Refused(_already_gone(text))
        if as_the_admin_wrote_it(as_it_is) != details["as_shown"]:
            return Refused(f'"{text}" was changed in the meantime. Nothing was changed now.')
        problems = problems_of_changed_reminder(reminder, self._catalog, now, details["as_shown"])
        if problems:
            return self._ask_again({name: details[name] for name in ("text", "reminder_id", "changes")}, problems)

        # As on the form (reminders_api.py): a new time or repeat starts from now, new words do not.
        is_set_anew = any(reminder[part] != details["as_shown"][part] for part in ("time", "repeat"))
        changed = self._store.change(reminder_id, reminder, is_set_anew)
        if changed is None:
            return Refused(_already_gone(text))   # it was removed elsewhere in this very moment
        _announce_the_change(self._store, self._live_updates)
        today = now.date()
        is_today = is_due_on(changed, today) and reminder_id not in self._store.hidden_ids(today)
        message = _done_in_words("Changed ✓", reminder, self._catalog, today, is_today)
        return Done(message, REMINDERS_WIDGET, {"reminder_id": reminder_id, "removed": False, "is_today": is_today})

    def _summary(self, before: dict[str, Any], after: dict[str, Any], today: date) -> str:
        """What it was and what it will be, so that a misunderstanding is seen before the Yes."""
        was, will_be = (_when_in_words(reminder, self._catalog, today) for reminder in (before, after))
        if was == will_be:
            return f'Change "{before["text"]}" to "{after["text"]}"? It still comes up {was}.'
        if before["repeat"]["kind"] == after["repeat"]["kind"] == ONCE:
            was, will_be = (when.removeprefix("once, ").removeprefix("on ") for when in (was, will_be))
        new_text = "" if before["text"] == after["text"] else f', and call it "{after["text"]}"'
        return f'Change "{before["text"]}" from {was} to {will_be}{new_text}?'

    @staticmethod
    def _ask_again(known: dict[str, Any], problems: dict[str, str]) -> Union[Unfinished, Refused]:
        """Say which rule was broken, and ask for that one detail again. The rest is kept."""
        broken = {"text": (("text",), "What should it say?"), "time": (("hour", "minute", "half", "day"), "When should it be?")}
        if len(problems) != 1 or not set(problems) <= set(broken):
            return Refused(" ".join(problems.values()))
        [(part, problem)] = problems.items()
        details, question = broken[part]
        changes = {name: value for name, value in known["changes"].items() if name not in details}
        return Unfinished(CHANGE_REMINDER, {**known, "changes": changes}, "change", f"{problem} {question}")


# ---- Removing -------------------------------------------------------------------------------

class _RemoveReminder:
    """The details: which reminder (see _Finder), and as they fill up from one question to the next:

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
        self._finder = _Finder(store, catalog)

    def prepare(self, details: dict[str, Any], now: datetime) -> Union[Ready, Unfinished, Refused]:
        found = self._finder.find(REMOVE_REMINDER, details, now)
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


def _icon_or_the_usual(icon: Any, catalog: ReminderCatalog) -> str:
    """The picture that was chosen for a reminder, if the catalog has it. Otherwise the usual one."""
    return icon if icon in catalog.icon_ids else catalog.raw["usual_icon"]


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


def _done_in_words(done: str, reminder: dict[str, Any], catalog: ReminderCatalog, today: date, is_today: bool) -> str:
    """The list will show one that is for today. Of any other, the words must say when it comes."""
    when = _when_in_words(reminder, catalog, today)
    return done if is_today else f"{done} {when[0].upper()}{when[1:]}"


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
