"""Knowing what the device has.

The device keeps its own copy of the reminders, so that it can ring with no internet. A copy
can be out of date, and the server cannot see inside the device. So the device says what it
has: with the list of reminders the server says up to when the list is complete, and when the
device has taken the list in, it says that time back. The server keeps it.

What the device does not have yet is then every reminder that was modified after that time. A
removed reminder is among them: it is not erased when it is removed, only marked as deleted,
so it still has a "last modified" to be found by (reminder_store.py). It is erased for good
here, once the device has caught up with it.

All these times are the server's (server_time.py). The device repeats the time it was given;
its own clock is not used.
"""
from __future__ import annotations

from typing import Optional

from .database import Database, read_fact, write_fact
from .server_time import newest_stamp

# Up to when the device has the reminders. Not set: the device has never said.
DEVICE_HAS_UP_TO = "device_has_reminders_up_to"
# The revision of the layout the device has. Not set: the device has never said.
DEVICE_HAS_LAYOUT_REVISION = "device_has_layout_revision"


class DeviceSync:
    def __init__(self, database: Database):
        self._database = database

    def complete_up_to(self) -> str:
        """Up to when the list of reminders, as it is now, is complete: the time of the newest
        change. This goes out with the list, and is what the device says back."""
        with self._database.reading() as connection:
            return newest_stamp(connection)

    def device_has_up_to(self) -> Optional[str]:
        """Up to when the device has the reminders. None if it has never said."""
        with self._database.reading() as connection:
            return read_fact(connection, DEVICE_HAS_UP_TO)

    def device_says_it_has(self, up_to: str) -> str:
        """The device has taken in the reminders up to this time. Returns the time that was
        kept: a device that claims a time that has not come yet is believed up to now, not
        beyond."""
        with self._database.changing() as connection:
            up_to = min(up_to, newest_stamp(connection))
            write_fact(connection, DEVICE_HAS_UP_TO, up_to)
            # A reminder that was marked as deleted, and that the device has now heard of,
            # has nothing left to do.
            connection.execute("DELETE FROM reminders WHERE deleted = 1 AND last_modified <= ?", (up_to,))
            return up_to

    def device_repeats_what_it_has(self, up_to: str) -> Optional[str]:
        """The device says up to when it has the reminders, as it does in every heartbeat.
        Most of the time that is what the server knew already: then nothing is written, and
        the answer is None. If it is news, it is kept, and the answer is the time kept."""
        with self._database.reading() as connection:
            already_known = read_fact(connection, DEVICE_HAS_UP_TO)
            would_be_kept = min(up_to, newest_stamp(connection))
        if would_be_kept == already_known:
            return None
        return self.device_says_it_has(up_to)

    def device_has_layout_revision(self) -> Optional[int]:
        """The revision of the layout the device has. None if it has never said."""
        with self._database.reading() as connection:
            revision = read_fact(connection, DEVICE_HAS_LAYOUT_REVISION)
        return None if revision is None else int(revision)

    def device_says_it_has_layout(self, revision: int) -> None:
        """The device has the layout of this revision. Written only when it is news."""
        if revision == self.device_has_layout_revision():
            return
        with self._database.changing() as connection:
            write_fact(connection, DEVICE_HAS_LAYOUT_REVISION, str(revision))

    def waiting(self) -> dict:
        """What the device does not have yet:

            reminder_ids   the reminders it lacks as they are now (added or changed since)
            how_many       how many reminders differ in all: those, and the removed ones
        """
        with self._database.reading() as connection:
            device_has = read_fact(connection, DEVICE_HAS_UP_TO)
            if device_has is None:
                # It has never said that it has anything: it lacks every reminder there is.
                changed = connection.execute("SELECT id FROM reminders WHERE deleted = 0 ORDER BY added_order")
                removed = 0
            else:
                changed = connection.execute(
                    "SELECT id FROM reminders WHERE deleted = 0 AND COALESCE(last_modified, '') > ? ORDER BY added_order",
                    (device_has,),
                )
                removed = None
            reminder_ids = [row["id"] for row in changed]
            if removed is None:
                removed = connection.execute(
                    "SELECT count(*) FROM reminders WHERE deleted = 1 AND last_modified > ?", (device_has,),
                ).fetchone()[0]
        return {"reminder_ids": reminder_ids, "how_many": len(reminder_ids) + removed}
