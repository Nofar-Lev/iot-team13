"""The addresses for reminders: what the pages show, and adding, changing and removing.

    GET    /api/reminder-catalog            what a reminder may hold: icons, days, text length
    GET    /api/reminders                   everything a page shows (see below)
    POST   /api/reminders                   add a reminder
    PUT    /api/reminders/<id>              change a reminder
    DELETE /api/reminders/<id>              remove a reminder for good
    POST   /api/reminders/<id>/hide-today   take its item out of today's list; the reminder stays

What a page shows, from GET /api/reminders:

    revision              one higher after every change
    date, time            the day and the minute it is now, on the device's clock
    today                 today's items, earliest first, each with what became of it
                          ("status": todays_items.py lists them; "snoozed" also says "until")
    other_days            the reminders that are due on other days, the soonest first
    reminders             every reminder, as it was written (for the form that changes one)
    complete_up_to        up to when this list is complete, in the server's time. The device
                          says it back when it has taken the list in (device_sync_api.py)
    device                what the device has of the reminders: whether it is connected, up
                          to when it has them (null: it has never said), how many reminders
                          it does not have as they are now, and which of the ones listed here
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

from datetime import datetime
from typing import Callable

from flask import Blueprint, jsonify, request

from .day_closing import DayClosing
from .device_sync import DeviceSync
from .item_reports_store import ItemReportsStore
from .live_updates import LiveUpdates
from .reminder_catalog import ReminderCatalog
from .reminder_store import ReminderStore, as_the_admin_wrote_it
from .reminder_validation import problems_of_changed_reminder, problems_of_new_reminder, tidied
from .todays_items import is_due_on, reminders_of_other_days, seconds_until_something_changes, todays_items


def create_reminders_api(store: ReminderStore, catalog: ReminderCatalog, day_closing: DayClosing,
                         device_sync: DeviceSync, live_updates: LiveUpdates, reports: ItemReportsStore,
                         clock: Callable[[], datetime]) -> Blueprint:
    """clock: the date and the time of day it is now where the device is."""
    reminders_api = Blueprint("reminders_api", __name__)

    @reminders_api.before_request
    def close_the_days_that_ended():
        # First of all, whatever was asked: yesterday is written down before today is touched.
        day_closing.close_the_days_that_ended(clock().date())

    def announce_the_change() -> None:
        live_updates.announce("reminders", {"revision": store.revision()})

    def for_a_page(reminder):
        """A reminder as the pages know it: what the admin wrote, and its id. The times the
        server keeps with it are the server's own business."""
        return {"id": reminder["id"], **as_the_admin_wrote_it(reminder)}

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

    def what_the_device_has():
        waiting = device_sync.waiting()
        return {
            "connected": live_updates.device_is_online(),
            "has_up_to": device_sync.device_has_up_to(),
            "changes_waiting": waiting["how_many"],
            "waiting_reminder_ids": waiting["reminder_ids"],
        }

    @reminders_api.get("/api/reminder-catalog")
    def read_reminder_catalog():
        return jsonify(catalog.raw)

    @reminders_api.get("/api/reminders")
    def read_reminders():
        now = clock()
        reminders = store.all()
        items = todays_items(reminders, now, store.hidden_ids(now.date()), reports.of_day(now.date()))
        return jsonify({
            "revision": store.revision(),
            "date": now.date().isoformat(),
            "time": now.strftime("%H:%M"),
            "today": items,
            "other_days": [for_a_page(reminder) for reminder in reminders_of_other_days(reminders, now.date())],
            "reminders": [for_a_page(reminder) for reminder in reminders],
            "complete_up_to": device_sync.complete_up_to(),
            "device": what_the_device_has(),
            "ask_again_in_seconds": seconds_until_something_changes(items, now),
        })

    @reminders_api.post("/api/reminders")
    def add_reminder():
        reminder, refusal = checked_reminder_from_request()
        if refusal:
            return refusal
        # From this moment the reminder is as it is, which the store writes down. An item of
        # today whose time came before this moment is not counted: nothing was missed
        # (todays_items.is_due_on).
        added = store.add(reminder)
        announce_the_change()
        return jsonify({"reminder": for_a_page(added), "revision": store.revision()}), 201

    @reminders_api.put("/api/reminders/<reminder_id>")
    def change_reminder(reminder_id: str):
        as_it_was = store.get(reminder_id)
        if as_it_was is None:
            return not_found()
        reminder, refusal = checked_reminder_from_request(as_it_was)
        if refusal:
            return refusal
        # A new time or a new repeat starts from now, like a new reminder. A change of the text
        # or the icon alone leaves today's item as it is.
        is_set_anew = reminder["time"] != as_it_was["time"] or reminder["repeat"] != as_it_was["repeat"]
        changed = store.change(reminder_id, reminder, is_set_anew)
        if changed is None:
            return not_found()   # it was removed while this request was on its way
        announce_the_change()
        return jsonify({"reminder": for_a_page(changed), "revision": store.revision()})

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
        if not is_due_on(reminder, today):
            return jsonify({"errors": ["This reminder is not in today's list, so there is nothing to hide."]}), 400
        store.hide_for_today(reminder_id, today)
        announce_the_change()
        return jsonify({"revision": store.revision()})

    return reminders_api
