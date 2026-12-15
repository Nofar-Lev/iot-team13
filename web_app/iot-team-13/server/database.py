"""The database: where the reminders and the record of past days are kept.

It is SQLite: a whole SQL database in one file, next to the saved layout. SQLite comes with
Python, so there is nothing to install and no second program to keep running. (Why a
database, why SQL, and why the layout is not in it: docs/reminders-plan.md, section 9.1.)

This file knows the tables and how to open the database. What is put into the tables and
read from them is the stores' business (reminder_store.py, past_days_store.py).

Nothing is remembered between two uses: every read and every change opens the file, does its
work and closes it. So the file is the one truth, also if the server is ever run as several
copies side by side.
"""
from __future__ import annotations

import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

# The tables. Dates are kept as text, "2026-12-02", and times as "08:00": they sort and
# compare correctly as they are, and read the same in the database as on the page.
TABLES = """
-- A reminder is the rule the admin writes: "Morning pills, every day at 08:00".
CREATE TABLE IF NOT EXISTS reminders (
    added_order  INTEGER PRIMARY KEY AUTOINCREMENT,   -- reminders are listed in the order they were added
    id           TEXT NOT NULL UNIQUE,                -- what the pages call the reminder by
    text         TEXT NOT NULL,
    time         TEXT NOT NULL,                       -- "08:00"
    icon         TEXT NOT NULL,
    repeat_kind  TEXT NOT NULL CHECK (repeat_kind IN ('once', 'daily', 'weekly')),
    repeat_date  TEXT,                                -- for 'once':   "2026-12-09"
    repeat_days  TEXT,                                -- for 'weekly': "sun,wed,thu"
    -- The server's own. The three times are technical times (server_time.py), in the server's time.
    set_at        TEXT,                               -- since when its time and repeat are as they are now
    created_at    TEXT,                               -- when it was added
    last_modified TEXT,                               -- when it was last added to, changed, hidden or removed
    deleted       INTEGER NOT NULL DEFAULT 0          -- 1: it was removed. The row stays until the device has
                                                      -- heard of it (device_sync.py), so that it has a
                                                      -- "last modified" to be found by
);

-- The reminders whose item was taken out of one day's list with the X. The reminder stays.
CREATE TABLE IF NOT EXISTS hidden_items (
    reminder_id  TEXT PRIMARY KEY REFERENCES reminders (id) ON DELETE CASCADE,
    day          TEXT NOT NULL                        -- the day it is hidden on
);

-- The record of past days: one row for every item that was due, with what became of it.
-- A row copies the reminder's text, time and icon as they were that day, and does not point
-- at the reminder: the record stays true after the reminder is changed or removed.
CREATE TABLE IF NOT EXISTS past_items (
    item_order   INTEGER PRIMARY KEY AUTOINCREMENT,
    day          TEXT NOT NULL,
    reminder_id  TEXT NOT NULL,
    time         TEXT NOT NULL,
    text         TEXT NOT NULL,
    icon         TEXT NOT NULL,
    status       TEXT NOT NULL,                       -- 'done', 'missed' or 'unknown' (past_days.py)
    hidden       INTEGER NOT NULL                     -- 1 if it was taken out of that day's list with the X
);
CREATE INDEX IF NOT EXISTS past_items_by_day ON past_items (day);

-- What the device reported about items: it rang, Done was pressed, it was snoozed, nobody
-- answered. Every report is kept as it came; what became of an item is the last one about
-- it. A row does not point at the reminder, like past_items: a report stays true after the
-- reminder is changed or removed.
CREATE TABLE IF NOT EXISTS item_reports (
    arrival_order INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id     TEXT NOT NULL,                      -- the id the device made up for it
    reminder_id   TEXT NOT NULL,
    day           TEXT NOT NULL,                      -- which day's item it is about, in the device's date
    what          TEXT NOT NULL CHECK (what IN ('rang', 'done', 'snoozed', 'missed')),
    at            TEXT NOT NULL,                      -- when it happened, on the device's clock: "2026-12-04T08:02:10"
    until         TEXT,                               -- for 'snoozed': the time it rings again, "08:10"
    received_at   TEXT NOT NULL,                      -- when it arrived, in the server's time
    -- The same report sent twice is one report. A device that starts counting its ids from
    -- the beginning again does not lose reports by it: only a report that is the same in
    -- everything counts as the same.
    UNIQUE (report_id, reminder_id, day, what, at)
);
CREATE INDEX IF NOT EXISTS item_reports_by_day ON item_reports (day);

-- Single values the server keeps: the revision number of the reminders, the last day that
-- was written down in past_items, the newest technical time given out, and up to when the
-- device has the reminders.
CREATE TABLE IF NOT EXISTS facts (
    name   TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
"""

# Columns that were added to a table after the first databases were made. A database from
# before gets them when it is opened, with nothing in them, and keeps everything it has.
COLUMNS_ADDED_LATER = [
    ("reminders", "set_at", "TEXT"),
    ("reminders", "created_at", "TEXT"),
    ("reminders", "last_modified", "TEXT"),
    ("reminders", "deleted", "INTEGER NOT NULL DEFAULT 0"),
]

# How long a change waits for another one that is being saved at the same moment.
WAIT_FOR_ANOTHER_CHANGE_SECONDS = 10


class Database:
    def __init__(self, database_path: Path):
        self._path = database_path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._make_the_tables()
        except sqlite3.DatabaseError:
            # The file is there and is not a database that can be read. It is kept under
            # another name, for whoever wants to look into it, and a new one is begun, so that
            # the server starts. (The layout is in a file of its own and is not touched.)
            set_aside = self._set_the_damaged_file_aside()
            print(f"The database could not be read. It was kept as {set_aside.name}, and a new one was begun.",
                  file=sys.stderr)
            self._make_the_tables()

    @contextmanager
    def reading(self) -> Iterator[sqlite3.Connection]:
        """Open the database to read from it."""
        connection = self._open()
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def changing(self) -> Iterator[sqlite3.Connection]:
        """Open the database to change it. Everything done inside is saved together when the
        block ends, or not at all if something fails in the middle. Two changes never mix:
        the second waits until the first is saved."""
        connection = self._open()
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
            except BaseException:
                connection.execute("ROLLBACK")
                raise
            connection.execute("COMMIT")
        finally:
            connection.close()

    # ---- Helpers ---------------------------------------------------------------------------

    def _open(self) -> sqlite3.Connection:
        # isolation_level=None: nothing is begun behind our back; changing() says when a
        # change begins and ends.
        connection = sqlite3.connect(self._path, timeout=WAIT_FOR_ANOTHER_CHANGE_SECONDS, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _make_the_tables(self) -> None:
        connection = self._open()
        try:
            connection.executescript(TABLES)
            for table, column, kind in COLUMNS_ADDED_LATER:
                columns_there = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
                if column not in columns_there:
                    connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
        finally:
            connection.close()

    def _set_the_damaged_file_aside(self) -> Path:
        moment = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
        set_aside = self._path.with_name(f"{self._path.stem}.damaged-{moment}{self._path.suffix}")
        self._path.replace(set_aside)
        return set_aside


def read_fact(connection: sqlite3.Connection, name: str) -> Optional[str]:
    """One of the single values the server keeps. None if it was never set."""
    row = connection.execute("SELECT value FROM facts WHERE name = ?", (name,)).fetchone()
    return row["value"] if row else None


def write_fact(connection: sqlite3.Connection, name: str, value: str) -> None:
    connection.execute(
        "INSERT INTO facts (name, value) VALUES (?, ?) ON CONFLICT (name) DO UPDATE SET value = excluded.value",
        (name, value),
    )
