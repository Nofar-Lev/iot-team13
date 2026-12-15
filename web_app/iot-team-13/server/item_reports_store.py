"""Keeps what the device reported about items, in the database.

A reminder rings on the device, and it is there that Done is pressed. So only the device
knows what became of an item, and it tells the server in reports (device_api.py): "rang",
"done", "snoozed", "missed". Every report is kept as it came, in the table "item_reports"
(database.py). What became of an item is the last thing that was reported about it
(todays_items.py).

A report can arrive long after what it is about: a device with no internet keeps its reports
and sends them when it is back. It can also arrive twice, when the device did not get the
answer the first time. The second one is recognised and changes nothing.

A new report changes what the pages show, so it moves the revision number of the reminders,
which is what makes the pages ask again. It does not touch the times the reminders were
modified at: for the device, nothing about the reminders changed.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from .database import Database, read_fact, write_fact
from .reminder_store import REVISION
from .server_time import stamp_of

Report = dict[str, Any]


class ItemReportsStore:
    def __init__(self, database: Database):
        self._database = database

    def add(self, reports: list[Report], now: datetime) -> list[Report]:
        """Keep reports that were checked already (report_validation.py). Returns the ones
        that were new; one that had arrived before is not among them.

        now: the moment they arrived, in world time."""
        new = []
        with self._database.changing() as connection:
            for report in reports:
                added = connection.execute(
                    "INSERT OR IGNORE INTO item_reports (report_id, reminder_id, day, what, at, until, received_at) "
                    "VALUES (:id, :reminder_id, :date, :what, :at, :until, :received_at)",
                    {**report, "until": report.get("until"), "received_at": stamp_of(now)},
                )
                if added.rowcount:
                    new.append(report)
            if new:
                write_fact(connection, REVISION, str(int(read_fact(connection, REVISION) or 0) + 1))
        return new

    def of_day(self, day: date) -> list[Report]:
        """What was reported about a day's items, in the order things happened on the
        device. Two things reported for the same second are in the order they arrived."""
        with self._database.reading() as connection:
            rows = connection.execute(
                "SELECT * FROM item_reports WHERE day = ? ORDER BY at, arrival_order", (day.isoformat(),),
            ).fetchall()
        return [
            {"id": row["report_id"], "reminder_id": row["reminder_id"], "date": row["day"],
             "what": row["what"], "at": row["at"], "until": row["until"]}
            for row in rows
        ]
