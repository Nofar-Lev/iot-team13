"""Keeps the reminders, in the database.

Two tables (database.py): "reminders", one row for each, and "hidden_items", the reminders
whose item was taken out of one day's list (a passed item that was cleared away, or "only
today" on one that repeats). The next day that means nothing, and is dropped.

A revision number, one higher after every change, lets a page tell whether it has the newest
list.

Besides what the admin wrote (text, time, repeat, icon), a reminder carries what is the
server's own:

    id              what the pages call it by
    set_at          since when its time and repeat are as they are now. The rule that uses it
                    is todays_items.is_due_on, which compares it with the reminder's own time,
                    so the store hands it out in the device's time
    created_at      when it was added
    last_modified   when it was last added to, changed, hidden or removed. This is how the
                    server knows what the device does not have yet (device_sync.py)

The three times are technical times, in the server's time (server_time.py), and the store
writes them itself, from the clock it was given.

A reminder that is removed is marked as deleted, not erased: it has to keep its "last
modified", so that the device can be told that it is gone. Nothing the store hands out
includes a deleted reminder. It is erased when the device has heard of it; one that the
device never had is erased at once.

The store does not decide what a good reminder is (reminder_validation.py) or what is due
today (todays_items.py). It keeps what it is given.
"""
from __future__ import annotations

import secrets
import sqlite3
from datetime import date
from typing import Any, Callable, Optional

from .database import Database, read_fact, write_fact
from .device_sync import DEVICE_HAS_UP_TO
from .local_time import Clock, real_clock, stamp_in_device_time
from .server_time import next_stamp
from .todays_items import is_over

Reminder = dict[str, Any]
# Given a reminder as the admin wrote it, answers whether it follows the rules.
IsGood = Callable[[Reminder], bool]

REVISION = "reminders_revision"

# What a reminder carries besides what the admin wrote.
THE_SERVERS_OWN_FIELDS = ("id", "set_at", "created_at", "last_modified")


def as_the_admin_wrote_it(reminder: Reminder) -> Reminder:
    """A reminder without what is the server's own: its text, time, repeat and icon."""
    return {key: value for key, value in reminder.items() if key not in THE_SERVERS_OWN_FIELDS}


def _columns_of(reminder: Reminder) -> dict[str, Any]:
    """What the admin wrote, as the columns of a row."""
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
    def __init__(self, database: Database, is_good: IsGood, clock: Clock = real_clock, device_time_zone: str = "UTC"):
        """is_good: a reminder in the database that no longer follows the rules (the catalog
        changed since it was added) is left out of everything the store hands out.
        clock:   the moment it is now, for the technical times.
        device_time_zone: for handing out "set_at" in the device's time."""
        self._database = database
        self._is_good = is_good
        self._clock = clock
        self._device_time_zone = device_time_zone

    # ---- Reading -----------------------------------------------------------------------

    def revision(self) -> int:
        with self._database.reading() as connection:
            return int(read_fact(connection, REVISION) or 0)

    def all(self) -> list[Reminder]:
        """Every reminder, in the order they were added."""
        with self._database.reading() as connection:
            rows = connection.execute("SELECT * FROM reminders WHERE deleted = 0 ORDER BY added_order").fetchall()
        return [reminder for reminder in map(self._reminder_of, rows) if self._follows_the_rules(reminder)]

    def get(self, reminder_id: str) -> Optional[Reminder]:
        with self._database.reading() as connection:
            row = connection.execute("SELECT * FROM reminders WHERE id = ? AND deleted = 0", (reminder_id,)).fetchone()
        if row is None or not self._follows_the_rules(self._reminder_of(row)):
            return None
        return self._reminder_of(row)

    def hidden_ids(self, day: date) -> set[str]:
        """The reminders whose item is hidden from this day's list."""
        with self._database.reading() as connection:
            rows = connection.execute("SELECT reminder_id FROM hidden_items WHERE day = ?", (day.isoformat(),))
            return {row["reminder_id"] for row in rows}

    # ---- Changing. Each change gets the next revision number, and a time of its own. ---------

    def add(self, reminder: Reminder) -> Reminder:
        """Keep a reminder that has already been checked. Returns it with its new id."""
        columns = _columns_of(reminder)
        while True:
            new_id = secrets.token_urlsafe(6)
            try:
                with self._database.changing() as connection:
                    now = next_stamp(connection, self._clock())
                    connection.execute(
                        "INSERT INTO reminders (id, text, time, icon, repeat_kind, repeat_date, repeat_days, "
                        "                       set_at, created_at, last_modified) "
                        "VALUES (:id, :text, :time, :icon, :repeat_kind, :repeat_date, :repeat_days, :now, :now, :now)",
                        {"id": new_id, "now": now, **columns},
                    )
                    self._next_revision(connection)
                    return self._reminder_of(connection.execute("SELECT * FROM reminders WHERE id = ?", (new_id,)).fetchone())
            except sqlite3.IntegrityError:
                continue   # the id was taken, which nearly never happens: try another

    def change(self, reminder_id: str, reminder: Reminder, is_set_anew: bool) -> Optional[Reminder]:
        """Replace a reminder with one that has already been checked. It keeps its id and its
        place. None if there is no such reminder.

        is_set_anew: its time or its repeat is no longer what it was, so it is in force from
        this moment, like a new reminder. A change of the text or the icon alone is not."""
        with self._database.changing() as connection:
            now = next_stamp(connection, self._clock())
            changed = connection.execute(
                "UPDATE reminders SET text = :text, time = :time, icon = :icon, repeat_kind = :repeat_kind, "
                "repeat_date = :repeat_date, repeat_days = :repeat_days, last_modified = :now, "
                "set_at = CASE WHEN :is_set_anew THEN :now ELSE set_at END "
                "WHERE id = :id AND deleted = 0",
                {"id": reminder_id, "now": now, "is_set_anew": int(is_set_anew), **_columns_of(reminder)},
            ).rowcount
            if changed == 0:
                return None
            self._next_revision(connection)
            return self._reminder_of(connection.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone())

    def remove(self, reminder_id: str) -> bool:
        """Remove a reminder. Answers whether there was one.

        It is marked as deleted and keeps its row until the device has heard that it is gone.
        If the device never had it (it was added after the device last said what it has, or
        the device has never said), there is nothing to tell, and it is erased at once."""
        with self._database.changing() as connection:
            row = connection.execute("SELECT created_at FROM reminders WHERE id = ? AND deleted = 0", (reminder_id,)).fetchone()
            if row is None:
                return False
            device_has_up_to = read_fact(connection, DEVICE_HAS_UP_TO)
            the_device_never_had_it = device_has_up_to is None or (row["created_at"] or "") > device_has_up_to

            now = next_stamp(connection, self._clock())
            connection.execute("DELETE FROM hidden_items WHERE reminder_id = ?", (reminder_id,))
            if the_device_never_had_it:
                connection.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
            else:
                connection.execute("UPDATE reminders SET deleted = 1, last_modified = ? WHERE id = ?", (now, reminder_id))
            self._next_revision(connection)
            return True

    def hide_for_today(self, reminder_id: str, today: date) -> bool:
        """Take a reminder's item out of today's list. The reminder itself stays. Answers
        whether there is such a reminder."""
        with self._database.changing() as connection:
            now = next_stamp(connection, self._clock())
            # The device shows today's list too, so this is a change it has to hear of.
            found = connection.execute(
                "UPDATE reminders SET last_modified = ? WHERE id = ? AND deleted = 0", (now, reminder_id),
            ).rowcount
            if found == 0:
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
        the revision number stays as it is, and no time is written: the device drops these by
        the same rule, by itself."""
        with self._database.changing() as connection:
            rows = connection.execute("SELECT * FROM reminders WHERE repeat_kind = 'once'").fetchall()
            over = [(row["id"],) for row in rows if is_over(self._reminder_of(row), today)]
            connection.executemany("DELETE FROM reminders WHERE id = ?", over)
            connection.execute("DELETE FROM hidden_items WHERE day <> ?", (today.isoformat(),))

    # ---- Helpers -------------------------------------------------------------------------

    def _reminder_of(self, row: sqlite3.Row) -> Reminder:
        """A row of the table as the rest of the server knows a reminder."""
        repeat: dict[str, Any] = {"kind": row["repeat_kind"]}
        if row["repeat_kind"] == "once":
            repeat["date"] = row["repeat_date"]
        if row["repeat_kind"] == "weekly":
            repeat["days"] = row["repeat_days"].split(",")
        return {
            "id": row["id"], "text": row["text"], "time": row["time"], "repeat": repeat, "icon": row["icon"],
            "set_at": stamp_in_device_time(row["set_at"], self._device_time_zone),
            "created_at": row["created_at"],
            "last_modified": row["last_modified"],
        }

    def _follows_the_rules(self, reminder: Reminder) -> bool:
        # The rules are about what the admin wrote.
        return self._is_good(as_the_admin_wrote_it(reminder))

    @staticmethod
    def _next_revision(connection: sqlite3.Connection) -> None:
        write_fact(connection, REVISION, str(int(read_fact(connection, REVISION) or 0) + 1))
