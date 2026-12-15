"""Keeps the record of the days that have ended, in the database.

The table "past_items" (database.py) has one row for every item that was due on a day, with
what became of it. A day's rows are written when the day has ended. One kind of row is
written earlier: when a reminder is removed after its time has passed, today's item is kept
at once, because by midnight the reminder will no longer be there to ask.

"recorded_until" is the last day that was written down. A day after it is still going on, or
is waiting to be written, and its rows are not handed out yet.

What goes into a day's record is decided in past_days.py. The store keeps what it is given.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from itertools import groupby
from typing import Any, Optional

from .database import Database, read_fact, write_fact

RecordedItem = dict[str, Any]

RECORDED_UNTIL = "past_days_recorded_until"


def _item_of(row: sqlite3.Row) -> RecordedItem:
    return {
        "reminder_id": row["reminder_id"], "time": row["time"], "text": row["text"], "icon": row["icon"],
        "status": row["status"], "hidden": bool(row["hidden"]),
    }


def _insert(connection: sqlite3.Connection, day: date, item: RecordedItem) -> None:
    connection.execute(
        "INSERT INTO past_items (day, reminder_id, time, text, icon, status, hidden) "
        "VALUES (:day, :reminder_id, :time, :text, :icon, :status, :hidden)",
        {**item, "day": day.isoformat(), "hidden": int(item["hidden"])},
    )


class PastDaysStore:
    def __init__(self, database: Database):
        self._database = database

    # ---- Reading -----------------------------------------------------------------------

    def recorded_until(self) -> Optional[date]:
        """The last day that was written down. None if the record was never begun."""
        with self._database.reading() as connection:
            day = read_fact(connection, RECORDED_UNTIL)
        return date.fromisoformat(day) if day else None

    def days(self) -> list[dict[str, Any]]:
        """Every recorded day on which something was due, oldest first, as
        {"date": "2026-12-02", "items": [...]}, the items earliest first."""
        with self._database.reading() as connection:
            rows = connection.execute(
                "SELECT * FROM past_items WHERE day <= ? ORDER BY day, time, lower(text), item_order",
                (read_fact(connection, RECORDED_UNTIL) or "",),
            ).fetchall()
        return [
            {"date": day, "items": [_item_of(row) for row in rows_of_the_day]}
            for day, rows_of_the_day in groupby(rows, key=lambda row: row["day"])
        ]

    # ---- Writing -----------------------------------------------------------------------

    def start_after(self, day: date) -> None:
        """Begin the record: the days up to and including this one are taken as written down,
        with nothing in them. It happens once; after that this does nothing."""
        with self._database.changing() as connection:
            if read_fact(connection, RECORDED_UNTIL) is None:
                write_fact(connection, RECORDED_UNTIL, day.isoformat())

    def record(self, day: date, items: list[RecordedItem]) -> None:
        """Write down a day that has ended. A day that is already written down is left as it
        is, so that writing the same day twice does no harm."""
        with self._database.changing() as connection:
            recorded_until = read_fact(connection, RECORDED_UNTIL)
            if recorded_until is not None and day.isoformat() <= recorded_until:
                return
            for item in items:
                _insert(connection, day, item)
            write_fact(connection, RECORDED_UNTIL, day.isoformat())

    def correct(self, day: date, reminder_id: str, status: str) -> None:
        """Change what a day's record says became of an item, after the device reported it
        late. Nothing happens if that day has no line for the reminder."""
        with self._database.changing() as connection:
            connection.execute(
                "UPDATE past_items SET status = ? WHERE day = ? AND reminder_id = ?",
                (status, day.isoformat(), reminder_id),
            )

    def keep_item_of_removed_reminder(self, day: date, item: RecordedItem) -> None:
        """Keep an item of the day that is still going on, whose reminder is being removed.
        It becomes part of that day's record when the day is written down."""
        with self._database.changing() as connection:
            _insert(connection, day, item)
