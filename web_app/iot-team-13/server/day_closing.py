"""Closing a day when it has ended: writing it down, and tidying the reminders.

The server has no clock of its own that rings at midnight. So a day is closed the first time
anyone asks about reminders after it ended: before the request is answered, every day that
has ended since the last time is written down (past_days.py), and only then are the reminders
tidied (a one-time reminder whose day has passed is dropped).

Because this happens before every request, a change that is made to the reminders on
Thursday can never alter what is written down about Wednesday. One thing does alter it, and
is meant to: a report from the device about Wednesday that arrives on Thursday, because the
device had no internet. It corrects the line it is about (take_in_reports).
"""
from __future__ import annotations

import threading
from datetime import date, datetime, timedelta

from .item_reports_store import ItemReportsStore
from .past_days import days_to_close, how_it_ended, record_of_day, recorded_item
from .past_days_store import PastDaysStore
from .reminder_store import ReminderStore
from .todays_items import WAITING, todays_items


class DayClosing:
    def __init__(self, reminders: ReminderStore, past_days: PastDaysStore, reports: ItemReportsStore):
        self._reminders = reminders
        self._past_days = past_days
        self._reports = reports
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
                    reports_of_the_day=self._reports.of_day(day),
                ))
            # Only now: a one-time reminder of yesterday had to be written down first.
            self._reminders.forget_what_is_over(today)

    def remove_reminder(self, reminder_id: str, now: datetime) -> bool:
        """Remove a reminder for good. Answers whether there was one.

        If it was due today and its time has already passed, or the device has reported
        something about it, today's item is kept for the day's record: the reminder goes,
        but the item still happened."""
        with self._lock:
            reminder = self._reminders.get(reminder_id)
            if reminder is None:
                return False
            reports_of_today = self._reports.of_day(now.date())
            something_happened_today = any(
                item["status"] != WAITING for item in todays_items([reminder], now, reports=reports_of_today)
            )
            was_hidden = reminder_id in self._reminders.hidden_ids(now.date())

            if not self._reminders.remove(reminder_id):
                return False   # another request removed it in the same moment
            if something_happened_today:
                self._past_days.keep_item_of_removed_reminder(
                    now.date(), recorded_item(reminder, was_hidden, reports_of_today),
                )
            return True

    def take_in_reports(self, new_reports: list[dict]) -> None:
        """The device reported about items. If a day's record already has a line for one of
        them (the day has ended, or the reminder was removed), the line now says what the
        device says: a report that arrives late corrects the record."""
        about = {(report["date"], report["reminder_id"]) for report in new_reports}
        with self._lock:
            for day_text, reminder_id in sorted(about):
                day = date.fromisoformat(day_text)
                of_this_item = [report for report in self._reports.of_day(day) if report["reminder_id"] == reminder_id]
                self._past_days.correct(day, reminder_id, how_it_ended(of_this_item[-1] if of_this_item else None))
