"""Keeps the reminders, on disk and in memory.

One file, next to the saved layout, holds:

    the reminders        each with an id that the server gives it
    what is hidden today the reminders whose item was taken out of today's list (a passed item
                         that was cleared away, or "only today" on one that repeats), and the
                         day that this is about. The next day it means nothing and is dropped.
    a revision number    one higher after every change, so that a page can tell whether it
                         has the newest list

The store does not decide what a good reminder is (reminder_validation.py) or what is due
today (todays_items.py). It keeps what it is given.
"""
from __future__ import annotations

import copy
import json
import os
import secrets
import threading
from datetime import date
from pathlib import Path
from typing import Any, Callable, Optional

from .todays_items import is_over

Reminder = dict[str, Any]
# Given a reminder without its id, answers whether it follows the rules.
IsGood = Callable[[Reminder], bool]


class ReminderStore:
    def __init__(self, reminders_path: Path, is_good: IsGood):
        self._path = reminders_path
        self._lock = threading.Lock()
        self._revision = 0
        self._reminders: list[Reminder] = []
        self._hidden_day: Optional[str] = None      # the day "hidden" is about, as "2026-12-02"
        self._hidden_ids: list[str] = []
        self._read_file(is_good)

    # ---- Reading -----------------------------------------------------------------------

    def revision(self) -> int:
        with self._lock:
            return self._revision

    def all(self) -> list[Reminder]:
        """Every reminder, in the order they were added. Copies: changing them changes nothing here."""
        with self._lock:
            return copy.deepcopy(self._reminders)

    def get(self, reminder_id: str) -> Optional[Reminder]:
        with self._lock:
            found = self._find(reminder_id)
            return copy.deepcopy(found) if found else None

    def hidden_ids(self, today: date) -> set[str]:
        """The reminders whose item is hidden from today's list."""
        with self._lock:
            return set(self._hidden_ids) if self._hidden_day == today.isoformat() else set()

    # ---- Changing. Each change gets the next revision number and is written to the file. ----

    def add(self, reminder: Reminder) -> Reminder:
        """Keep a reminder that has already been checked. Returns it with its new id."""
        with self._lock:
            kept = {"id": self._new_id(), **copy.deepcopy(reminder)}
            self._reminders.append(kept)
            self._changed()
            return copy.deepcopy(kept)

    def change(self, reminder_id: str, reminder: Reminder) -> Optional[Reminder]:
        """Replace a reminder with one that has already been checked. None if there is no such reminder."""
        with self._lock:
            found = self._find(reminder_id)
            if found is None:
                return None
            place = self._reminders.index(found)
            self._reminders[place] = {"id": reminder_id, **copy.deepcopy(reminder)}
            self._changed()
            return copy.deepcopy(self._reminders[place])

    def remove(self, reminder_id: str) -> bool:
        """Remove a reminder for good. Answers whether there was one."""
        with self._lock:
            found = self._find(reminder_id)
            if found is None:
                return False
            self._reminders.remove(found)
            if reminder_id in self._hidden_ids:
                self._hidden_ids.remove(reminder_id)
            self._changed()
            return True

    def hide_for_today(self, reminder_id: str, today: date) -> bool:
        """Take a reminder's item out of today's list. The reminder itself stays. Answers
        whether there is such a reminder."""
        with self._lock:
            if self._find(reminder_id) is None:
                return False
            if self._hidden_day != today.isoformat():
                self._hidden_day, self._hidden_ids = today.isoformat(), []
            if reminder_id not in self._hidden_ids:
                self._hidden_ids.append(reminder_id)
            self._changed()
            return True

    def forget_what_is_over(self, today: date) -> None:
        """Drop what has nothing left to do: one-time reminders whose day has passed, and what
        was hidden on an earlier day. This is housekeeping, not a change that someone made, so
        the revision number stays as it is."""
        with self._lock:
            still_alive = [reminder for reminder in self._reminders if not is_over(reminder, today)]
            hidden_is_stale = self._hidden_day is not None and self._hidden_day != today.isoformat()
            if len(still_alive) == len(self._reminders) and not hidden_is_stale:
                return
            self._reminders = still_alive
            if hidden_is_stale:
                self._hidden_day, self._hidden_ids = None, []
            self._write_file()

    # ---- Helpers. They expect the caller to hold the lock. ------------------------------

    def _find(self, reminder_id: str) -> Optional[Reminder]:
        return next((reminder for reminder in self._reminders if reminder["id"] == reminder_id), None)

    def _new_id(self) -> str:
        while True:
            new_id = secrets.token_urlsafe(6)
            if self._find(new_id) is None:
                return new_id

    def _changed(self) -> None:
        self._revision += 1
        self._write_file()

    def _read_file(self, is_good: IsGood) -> None:
        """Load what was kept. A missing or damaged file means no reminders. A reminder that
        no longer follows the rules (the catalog changed since) is left out."""
        try:
            with open(self._path, encoding="utf-8") as reminders_file:
                stored = json.load(reminders_file)
            revision, reminders, hidden = stored["revision"], stored["reminders"], stored["hidden"]
        except (OSError, ValueError, KeyError, TypeError):
            return
        if not isinstance(revision, int) or isinstance(revision, bool) or revision < 0 or not isinstance(reminders, list):
            return

        self._revision = revision
        for reminder in reminders:
            if not isinstance(reminder, dict) or not isinstance(reminder.get("id"), str):
                continue
            without_id = {key: value for key, value in reminder.items() if key != "id"}
            if is_good(without_id) and self._find(reminder["id"]) is None:
                self._reminders.append(reminder)

        if isinstance(hidden, dict) and isinstance(hidden.get("day"), str) and isinstance(hidden.get("reminder_ids"), list):
            self._hidden_day = hidden["day"]
            self._hidden_ids = [one for one in hidden["reminder_ids"] if self._find(one) is not None]

    def _write_file(self) -> None:
        # Write to a second file and then swap it in, so a crash in the middle never leaves a
        # half-written file behind.
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self._path.with_suffix(".tmp")
        with open(temporary_path, "w", encoding="utf-8") as temporary_file:
            json.dump({
                "revision": self._revision,
                "reminders": self._reminders,
                "hidden": {"day": self._hidden_day, "reminder_ids": self._hidden_ids},
            }, temporary_file, indent=2)
        os.replace(temporary_path, self._path)
