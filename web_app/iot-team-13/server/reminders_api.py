"""The addresses for reminders: what the pages show, and adding, changing and removing.

    GET    /api/reminder-catalog            what a reminder may hold: icons, days, text length
    GET    /api/reminders                   everything a page shows (see below)
    POST   /api/reminders                   add a reminder
    PUT    /api/reminders/<id>              change a reminder
    DELETE /api/reminders/<id>              remove a reminder for good
    POST   /api/reminders/<id>/hide-today   take its item out of today's list; the reminder stays

What a page shows, from GET /api/reminders:

    revision              one higher after every change
    date, time            the day and the minute it is now, on the display's clock
    today                 today's items, earliest first, each "waiting" or "missed"
    other_days            the reminders that are due on other days, the soonest first
    reminders             every reminder, as it was written (for the form that changes one)
    ask_again_in_seconds  how long until this answer changes by itself: an item's time passes,
                          or the day ends

A reminder that breaks a rule is refused with status 400 and the problems by field, so that
the form can say each next to its field:  {"problems": {"time": "This time has already passed."}}

Every change is announced on the live channel ("reminders", with the new revision), so that
every open page shows it at once.

Before any of these is answered, the days that have ended are closed (day_closing.py): each is
written down, with what became of its items. That record has no address yet; nothing shows it.
"""
from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify, request

from .day_closing import DayClosing
from .live_updates import LiveUpdates
from .local_time import Clock
from .reminder_catalog import ReminderCatalog
from .reminder_store import ReminderStore
from .reminder_validation import problems_of_changed_reminder, problems_of_new_reminder, tidied
from .todays_items import comes_up_on, reminders_of_other_days, seconds_until_something_changes, todays_items


def create_reminders_api(store: ReminderStore, catalog: ReminderCatalog, day_closing: DayClosing,
                         live_updates: LiveUpdates, clock: Clock) -> Blueprint:
    reminders_api = Blueprint("reminders_api", __name__)

    @reminders_api.before_request
    def close_the_days_that_ended():
        # First of all, whatever was asked: yesterday is written down before today is touched.
        day_closing.close_the_days_that_ended(clock().date())

    def announce_the_change() -> None:
        live_updates.announce("reminders", {"revision": store.revision()})

    def not_found():
        return jsonify({"errors": ["There is no such reminder. It may have been removed elsewhere."]}), 404

    def checked_reminder_from_request(as_it_was=None):
        """The reminder in the request in its tidy form, or the answer that refuses it.
        as_it_was: the reminder that is being changed, or None for a new one."""
        reminder = request.get_json(silent=True)
        if as_it_was is None:
            problems = problems_of_new_reminder(reminder, catalog, clock())
        else:
            problems = problems_of_changed_reminder(reminder, catalog, clock(), as_it_was)
        if problems:
            return None, (jsonify({"problems": problems}), 400)
        return tidied(reminder, catalog), None

    @reminders_api.get("/api/reminder-catalog")
    def read_reminder_catalog():
        return jsonify(catalog.raw)

    @reminders_api.get("/api/reminders")
    def read_reminders():
        now = clock()
        reminders = store.all()
        items = todays_items(reminders, now, store.hidden_ids(now.date()))
        return jsonify({
            "revision": store.revision(),
            "date": now.date().isoformat(),
            "time": now.strftime("%H:%M"),
            "today": items,
            "other_days": reminders_of_other_days(reminders, now.date()),
            "reminders": reminders,
            "ask_again_in_seconds": seconds_until_something_changes(items, now),
        })

    @reminders_api.post("/api/reminders")
    def add_reminder():
        reminder, refusal = checked_reminder_from_request()
        if refusal:
            return refusal
        added = store.add(reminder)
        announce_the_change()
        return jsonify({"reminder": added, "revision": store.revision()}), 201

    @reminders_api.put("/api/reminders/<reminder_id>")
    def change_reminder(reminder_id: str):
        as_it_was = store.get(reminder_id)
        if as_it_was is None:
            return not_found()
        reminder, refusal = checked_reminder_from_request(as_it_was)
        if refusal:
            return refusal
        changed = store.change(reminder_id, reminder)
        if changed is None:
            return not_found()   # it was removed while this request was on its way
        announce_the_change()
        return jsonify({"reminder": changed, "revision": store.revision()})

    @reminders_api.delete("/api/reminders/<reminder_id>")
    def remove_reminder(reminder_id: str):
        if not day_closing.remove_reminder(reminder_id, clock()):
            return not_found()
        announce_the_change()
        return jsonify({"revision": store.revision()})

    @reminders_api.post("/api/reminders/<reminder_id>/hide-today")
    def hide_today(reminder_id: str):
        reminder = store.get(reminder_id)
        if reminder is None:
            return not_found()
        today = clock().date()
        if not comes_up_on(reminder, today):
            return jsonify({"errors": ["This reminder is not in today's list, so there is nothing to hide."]}), 400
        store.hide_for_today(reminder_id, today)
        announce_the_change()
        return jsonify({"revision": store.revision()})

    return reminders_api
