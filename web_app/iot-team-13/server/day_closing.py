"""Closing a day when it has ended: writing it down, and tidying the reminders.

The server has no clock of its own that rings at midnight. So a day is closed the first time
anyone asks about reminders after it ended: before the request is answered, every day that
has ended since the last time is written down (past_days.py), and only then are the reminders
tidied (a one-time reminder whose day has passed is dropped).

Because this happens before every request, a change that is made on Thursday can never alter
what is written down about Wednesday.
"""
from __future__ import annotations

import threading
from datetime import date, datetime, timedelta

from .past_days import days_to_close, record_of_day, recorded_item
from .past_days_store import PastDaysStore
from .reminder_store import ReminderStore
from .todays_items import MISSED, todays_items


class DayClosing:
    def __init__(self, reminders: ReminderStore, past_days: PastDaysStore):
        self._reminders = reminders
        self._past_days = past_days
        # Two requests that arrive together just after midnight must not both close the day.
        self._lock = threading.Lock()

    def close_the_days_that_ended(self, today: date) -> None:
        """Write down every day before today that is not written down yet. Cheap when there is
        nothing to do, which is nearly always."""
        with self._lock:
            if self._past_days.recorded_until() is None:
                # The very first time: the record begins today. There is nothing to say about
                # the days before the server kept any record.
                self._past_days.start_after(today - timedelta(days=1))

            for day in days_to_close(self._past_days.recorded_until(), today):
                self._past_days.record(day, record_of_day(
                    self._reminders.all(), day, hidden_ids=self._reminders.hidden_ids(day),
                ))
            # Only now: a one-time reminder of yesterday had to be written down first.
            self._reminders.forget_what_is_over(today)

    def remove_reminder(self, reminder_id: str, now: datetime) -> bool:
        """Remove a reminder for good. Answers whether there was one.

        If it was due today and its time has already passed, today's item is kept for the
        day's record: the reminder goes, but the item still happened."""
        with self._lock:
            reminder = self._reminders.get(reminder_id)
            if reminder is None:
                return False
            its_time_passed_today = any(item["status"] == MISSED for item in todays_items([reminder], now))
            was_hidden = reminder_id in self._reminders.hidden_ids(now.date())

            if not self._reminders.remove(reminder_id):
                return False   # another request removed it in the same moment
            if its_time_passed_today:
                self._past_days.keep_item_of_removed_reminder(now.date(), recorded_item(reminder, was_hidden))
            return True
