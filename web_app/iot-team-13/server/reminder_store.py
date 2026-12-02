"""Keeps the reminders, in the database.

Two tables (database.py): "reminders", one row for each, and "hidden_items", the reminders
whose item was taken out of one day's list (a passed item that was cleared away, or "only
today" on one that repeats). The next day that means nothing, and is dropped.

A revision number, one higher after every change, lets a page tell whether it has the newest
list.

The store does not decide what a good reminder is (reminder_validation.py) or what is due
today (todays_items.py). It keeps what it is given.
"""
from __future__ import annotations

import secrets
import sqlite3
from datetime import date
from typing import Any, Callable, Optional

from .database import Database, read_fact, write_fact
from .todays_items import is_over

Reminder = dict[str, Any]
# Given a reminder without its id, answers whether it follows the rules.
IsGood = Callable[[Reminder], bool]

REVISION = "reminders_revision"


def _reminder_of(row: sqlite3.Row) -> Reminder:
    """A row of the table as the rest of the server knows a reminder."""
    repeat: dict[str, Any] = {"kind": row["repeat_kind"]}
    if row["repeat_kind"] == "once":
        repeat["date"] = row["repeat_date"]
    if row["repeat_kind"] == "weekly":
        repeat["days"] = row["repeat_days"].split(",")
    return {"id": row["id"], "text": row["text"], "time": row["time"], "repeat": repeat, "icon": row["icon"]}


def _columns_of(reminder: Reminder) -> dict[str, Any]:
    """A reminder as the columns of its row."""
    repeat = reminder["repeat"]
    return {
        "text": reminder["text"],
        "time": reminder["time"],
        "icon": reminder["icon"],
        "repeat_kind": repeat["kind"],
        "repeat_date": repeat.get("date"),
        "repeat_days": ",".join(repeat["days"]) if "days" in repeat else None,
    }


class ReminderStore:
    def __init__(self, database: Database, is_good: IsGood):
        """is_good: a reminder in the database that no longer follows the rules (the catalog
        changed since it was added) is left out of everything the store hands out."""
        self._database = database
        self._is_good = is_good

    # ---- Reading -----------------------------------------------------------------------

    def revision(self) -> int:
        with self._database.reading() as connection:
            return int(read_fact(connection, REVISION) or 0)

    def all(self) -> list[Reminder]:
        """Every reminder, in the order they were added."""
        with self._database.reading() as connection:
            rows = connection.execute("SELECT * FROM reminders ORDER BY added_order").fetchall()
        return [reminder for reminder in map(_reminder_of, rows) if self._follows_the_rules(reminder)]

    def get(self, reminder_id: str) -> Optional[Reminder]:
        with self._database.reading() as connection:
            row = connection.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
        if row is None or not self._follows_the_rules(_reminder_of(row)):
            return None
        return _reminder_of(row)

    def hidden_ids(self, day: date) -> set[str]:
        """The reminders whose item is hidden from this day's list."""
        with self._database.reading() as connection:
            rows = connection.execute("SELECT reminder_id FROM hidden_items WHERE day = ?", (day.isoformat(),))
            return {row["reminder_id"] for row in rows}

    # ---- Changing. Each change gets the next revision number. -------------------------------

    def add(self, reminder: Reminder) -> Reminder:
        """Keep a reminder that has already been checked. Returns it with its new id."""
        columns = _columns_of(reminder)
        while True:
            new_id = secrets.token_urlsafe(6)
            try:
                with self._database.changing() as connection:
                    connection.execute(
                        "INSERT INTO reminders (id, text, time, icon, repeat_kind, repeat_date, repeat_days) "
                        "VALUES (:id, :text, :time, :icon, :repeat_kind, :repeat_date, :repeat_days)",
                        {"id": new_id, **columns},
                    )
                    self._next_revision(connection)
                    return _reminder_of(connection.execute("SELECT * FROM reminders WHERE id = ?", (new_id,)).fetchone())
            except sqlite3.IntegrityError:
                continue   # the id was taken, which nearly never happens: try another

    def change(self, reminder_id: str, reminder: Reminder) -> Optional[Reminder]:
        """Replace a reminder with one that has already been checked. It keeps its id and its
        place. None if there is no such reminder."""
        with self._database.changing() as connection:
            changed = connection.execute(
                "UPDATE reminders SET text = :text, time = :time, icon = :icon, repeat_kind = :repeat_kind, "
                "repeat_date = :repeat_date, repeat_days = :repeat_days WHERE id = :id",
                {"id": reminder_id, **_columns_of(reminder)},
            ).rowcount
            if changed == 0:
                return None
            self._next_revision(connection)
            return _reminder_of(connection.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone())

    def remove(self, reminder_id: str) -> bool:
        """Remove a reminder for good. Answers whether there was one."""
        with self._database.changing() as connection:
            # Its row in hidden_items goes with it: the table is tied to this one.
            removed = connection.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,)).rowcount
            if removed == 0:
                return False
            self._next_revision(connection)
            return True

    def hide_for_today(self, reminder_id: str, today: date) -> bool:
        """Take a reminder's item out of today's list. The reminder itself stays. Answers
        whether there is such a reminder."""
        with self._database.changing() as connection:
            if connection.execute("SELECT 1 FROM reminders WHERE id = ?", (reminder_id,)).fetchone() is None:
                return False
            connection.execute(
                "INSERT INTO hidden_items (reminder_id, day) VALUES (?, ?) "
                "ON CONFLICT (reminder_id) DO UPDATE SET day = excluded.day",
                (reminder_id, today.isoformat()),
            )
            self._next_revision(connection)
            return True

    def forget_what_is_over(self, today: date) -> None:
        """Drop what has nothing left to do: one-time reminders whose day has passed, and what
        was hidden on an earlier day. This is housekeeping, not a change that someone made, so
        the revision number stays as it is."""
        with self._database.changing() as connection:
            rows = connection.execute("SELECT * FROM reminders WHERE repeat_kind = 'once'").fetchall()
            over = [(row["id"],) for row in rows if is_over(_reminder_of(row), today)]
            connection.executemany("DELETE FROM reminders WHERE id = ?", over)
            connection.execute("DELETE FROM hidden_items WHERE day <> ?", (today.isoformat(),))

    # ---- Helpers -------------------------------------------------------------------------

    def _follows_the_rules(self, reminder: Reminder) -> bool:
        return self._is_good({key: value for key, value in reminder.items() if key != "id"})

    @staticmethod
    def _next_revision(connection: sqlite3.Connection) -> None:
        write_fact(connection, REVISION, str(int(read_fact(connection, REVISION) or 0) + 1))
