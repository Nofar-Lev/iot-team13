"""Technical times: when something was last modified, and what the device has.

They are always the server's time, in world time, written as text that sorts in the order of
time: "2026-12-03T14:32:05.123456Z". The device and the server both speak it; neither the
device's own clock nor a browser's is ever used for them. (A reminder's own time, "08:00", is
another kind of time: the device's. See local_time.py.)

The server never gives the same time twice, and never an earlier one after a later one. So
"everything up to 14:32:05.123456" is an exact line: whatever was modified later is after it.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

from .database import read_fact, write_fact

# The newest time that was given out.
NEWEST_STAMP = "newest_stamp"

# What "up to" is before anything was ever modified: earlier than every time.
THE_BEGINNING = ""


def stamp_of(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def moment_of(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)


def is_a_stamp(text: object) -> bool:
    """Whether a text is one of these times, or the beginning."""
    if text == THE_BEGINNING:
        return True
    try:
        return isinstance(text, str) and stamp_of(moment_of(text)) == text
    except ValueError:
        return False


def next_stamp(connection: sqlite3.Connection, now: datetime) -> str:
    """The time of a change that is being saved, inside the change's own transaction. It is
    the moment it is now, unless the clock has not moved on (two changes in one instant) or
    has stepped back (a machine's clock is corrected now and then): then it is the smallest
    step after the newest time given before."""
    stamp = stamp_of(now)
    newest = read_fact(connection, NEWEST_STAMP)
    if newest is not None and stamp <= newest:
        stamp = stamp_of(moment_of(newest) + timedelta(microseconds=1))
    write_fact(connection, NEWEST_STAMP, stamp)
    return stamp


def newest_stamp(connection: sqlite3.Connection) -> str:
    """The newest time that was given out: the list of reminders is complete up to it."""
    return read_fact(connection, NEWEST_STAMP) or THE_BEGINNING
