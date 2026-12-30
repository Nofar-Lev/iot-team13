"""The addresses the device calls. The device always starts: it asks, and the server answers.

    POST /api/device/heartbeat    "I am here, and this is what I have." The answer says the
                                  time, and what is newest, so that the device knows whether
                                  it has something to fetch
    GET  /api/device/layout       the layout of its display, with where each background is
    GET  /api/device/reminders    every reminder, as rules; the device works out what is due
    POST /api/device/reports      what became of items: it rang, Done was pressed, it was
                                  snoozed, nobody answered

The loop of the device: send a heartbeat every few seconds; compare what the answer says is
newest with what it has; fetch what is new. That is its only way to hear of a change.

A heartbeat carries what the device has, and all of it may be left out:

    {"has": {"layout_revision": 12, "reminders_up_to": "2026-12-04T15:40:02.000000Z"}}

"reminders_up_to" is the "complete_up_to" that came with the list of reminders, repeated as
it is. Left out, it says nothing, and the server goes on believing what it knew.

The heartbeat is also how the server knows that the device is there (device_heartbeats.py),
and how it knows what the device has (device_sync.py), which the web app shows.

Reports are sent when something happens, or when the connection is back:

    {"reports": [{"id": "a1", "reminder_id": "eejpryZh", "date": "2026-12-04",
                  "what": "done", "at": "2026-12-04T08:02:10"}]}

The answer names the reports by their ids: "received" (kept, or kept before: a report that
is sent twice counts once) and "refused" (not understood, each with a sentence that says
why). The device keeps a report until its id comes back in either list, and then drops it.
report_validation.py has the rules. What the reports change is what the web app shows of
today's items (todays_items.py), and the record of past days.

A request that is wrong as a whole is answered with status 400 and a sentence that says
what: {"errors": ["..."]}.
"""
from __future__ import annotations

from typing import Any, Optional

from flask import Blueprint, jsonify, request

from .day_closing import DayClosing
from .device_answers import (
    API_VERSION, backgrounds_for_the_device, layout_for_the_device, reminder_for_the_device, seconds_as_a_number,
    the_time_now, widget_values_for_the_device,
)
from .widget_values import WidgetValues
from .device_sync import DeviceSync
from .item_reports_store import ItemReportsStore
from .layout_store import LayoutStore
from .live_updates import LiveUpdates
from .local_time import Clock, in_device_time
from .reminder_store import ReminderStore
from .report_validation import problem_of_report, tidied_report
from .server_time import is_a_stamp
from .widget_catalog import WidgetCatalog


# The device may put this header on any request, with any value, to say "this is the device
# asking". Such a request is a sign of life like a heartbeat. Without it only the heartbeat
# is one: a person who tries an address in a browser must not make the device look online.
DEVICE_HEADER = "X-Smart-Screen-Device"


def is_a_sign_of_life(a_request) -> bool:
    """Whether this request shows that the device is there: a heartbeat, or any request that
    says it comes from the device."""
    is_a_heartbeat = a_request.method == "POST" and a_request.path.endswith("/api/device/heartbeat")
    return is_a_heartbeat or bool(a_request.headers.get(DEVICE_HEADER, "").strip())


# More reports than this in one request is not a queue that built up, it is a mistake.
MOST_REPORTS_AT_ONCE = 100
# A version is a short text that the server made. Longer than this is something else.
LONGEST_VERSION = 40


def json_of_the_request():
    """What the device sent, read as JSON, whatever the request says its content is. A
    small program easily forgets the "Content-Type: application/json" header; what it sent
    is JSON all the same, and is read as such. None if it is not JSON."""
    return request.get_json(silent=True, force=True)


class NotUnderstood(Exception):
    """The heartbeat does not say what it has in the way it must. The message goes back to the device."""


def what_the_device_has(raw_body: bytes, body: Any) -> dict[str, Any]:
    """The "has" part of a heartbeat, checked. An empty heartbeat has none, and that is fine."""
    if not raw_body.strip():
        return {}
    if not isinstance(body, dict):
        raise NotUnderstood('A heartbeat is empty, or JSON like {"has": {"layout_revision": 12, "reminders_up_to": "..."}}.')
    has = body.get("has")
    if has is None:
        return {}
    if not isinstance(has, dict):
        raise NotUnderstood('"has" must hold names and values: {"has": {"layout_revision": 12}}.')

    revision = has.get("layout_revision")
    is_a_revision = isinstance(revision, int) and not isinstance(revision, bool) and revision >= 0
    if revision is not None and not is_a_revision:
        raise NotUnderstood('"layout_revision" must be the "revision" that came with the layout: a whole number.')
    up_to = has.get("reminders_up_to")
    if up_to is not None and not is_a_stamp(up_to):
        raise NotUnderstood('"reminders_up_to" must be the "complete_up_to" that came with the reminders, as it is.')
    # A device that names "widget_values_version" at all, also with null for "I have none yet",
    # is one that fetches the values by their version. One that does not name it gets the
    # values with the heartbeat, as every device did before there were versions.
    a_version_or_none(has, "widget_values_version", "the widgets' values")
    # The same for the background pictures: a device that names "backgrounds_version" keeps the
    # pictures itself, and is told with every heartbeat which list is the newest.
    a_version_or_none(has, "backgrounds_version", "the list of backgrounds")
    return {"layout_revision": revision, "reminders_up_to": up_to,
            "follows_widget_values_by_version": "widget_values_version" in has,
            "keeps_the_backgrounds": "backgrounds_version" in has}


def a_version_or_none(has: dict[str, Any], name: str, came_with: str) -> None:
    """A version is a short text that the server made, sent back as it is; null says "none yet"."""
    version = has.get(name)
    if version is not None and not (isinstance(version, str) and 0 < len(version) <= LONGEST_VERSION):
        raise NotUnderstood(f'"{name}" must be the "version" that came with {came_with}, as it is, or null for none.')


def create_device_api(
    layouts: LayoutStore, catalog: WidgetCatalog, reminders: ReminderStore, day_closing: DayClosing,
    device_sync: DeviceSync, live_updates: LiveUpdates,
    item_reports: ItemReportsStore, clock: Clock, device_time_zone: str, heartbeat_seconds: float,
    widget_values: WidgetValues,
) -> Blueprint:
    """clock: the moment it is now, in world time.
    widget_values: the weather and the exchange rates, for the widgets of the layout."""
    device_api = Blueprint("device_api", __name__)

    def keep_what_the_device_has(layout_revision: Optional[int], reminders_up_to: Optional[str]) -> None:
        if layout_revision is not None:
            device_sync.device_says_it_has_layout(layout_revision)
        if reminders_up_to is not None:
            kept = device_sync.device_repeats_what_it_has(reminders_up_to)
            if kept is not None:
                # News: the pages ask for the reminders again, and what was waiting for the
                # device is no longer shown as waiting.
                live_updates.announce("device_reminders", {"has_up_to": kept})

    def widget_values_in_a_heartbeat(device_follows_by_version: bool) -> dict[str, Any]:
        """Only the version, for a device that fetches the values itself when its own version
        is another one: the answer to a heartbeat then stays short, whatever is on the display.
        The values in full, as before, for a device that does not say a version."""
        values = widget_values.for_layout(layouts.current().layout)
        if device_follows_by_version:
            return {"version": widget_values_for_the_device(values)["version"]}
        return values

    @device_api.post("/api/device/heartbeat")
    def heartbeat():
        # Whatever it says, it came: the device is there. (The app counts it, with every other
        # request of the device: app.py.)
        try:
            has = what_the_device_has(request.get_data(), json_of_the_request())
        except NotUnderstood as problem:
            return jsonify({"errors": [str(problem)]}), 400
        keep_what_the_device_has(has.get("layout_revision"), has.get("reminders_up_to"))

        answer = {
            "api_version": API_VERSION,
            "now": the_time_now(clock(), device_time_zone),
            "layout": {"revision": layouts.current().revision},
            "reminders": {"complete_up_to": device_sync.complete_up_to()},
            "widget_values": widget_values_in_a_heartbeat(has.get("follows_widget_values_by_version", False)),
            "ask_again_in_seconds": seconds_as_a_number(heartbeat_seconds),
        }
        if has.get("keeps_the_backgrounds", False):
            # Only for a device that keeps the pictures: which list of them is the newest.
            answer["backgrounds"] = {"version": backgrounds_for_the_device(catalog)["version"]}
        return jsonify(answer)

    @device_api.get("/api/device/heartbeat")
    def heartbeat_asked_the_wrong_way():
        # Someone tried the address in a browser, which can only ask this way.
        return jsonify({"errors": ["A heartbeat is sent with POST, not GET."]}), 405

    @device_api.get("/api/device/layout")
    def layout():
        return jsonify(layout_for_the_device(layouts.current(), catalog))

    @device_api.get("/api/device/widget-values")
    def the_widget_values():
        # What the widgets of the saved layout show, with the version the heartbeat names.
        return jsonify(widget_values_for_the_device(widget_values.for_layout(layouts.current().layout)))

    @device_api.get("/api/device/backgrounds")
    def the_backgrounds():
        # Every background picture there is, for a device that keeps them all.
        return jsonify(backgrounds_for_the_device(catalog))

    @device_api.get("/api/device/reminders")
    def all_reminders():
        today = in_device_time(clock(), device_time_zone).date()
        # Like every question about reminders: the days that ended are written down first.
        day_closing.close_the_days_that_ended(today)

        # The time first, the list after it. If a change lands in between, the list is newer
        # than the time says, and the device fetches it once more: never the other way round.
        complete_up_to = device_sync.complete_up_to()
        every_reminder = reminders.all()
        cleared = reminders.hidden_ids(today)
        return jsonify({
            "complete_up_to": complete_up_to,
            "reminders": [reminder_for_the_device(reminder) for reminder in every_reminder],
            "cleared_today": {
                "date": today.isoformat(),
                "reminder_ids": [reminder["id"] for reminder in every_reminder if reminder["id"] in cleared],
            },
        })

    @device_api.post("/api/device/reports")
    def reports():
        body = json_of_the_request()
        sent = body.get("reports") if isinstance(body, dict) else None
        if not isinstance(sent, list):
            return jsonify({"errors": ['Send the reports as a list: {"reports": [{...}, {...}]}.']}), 400
        if len(sent) > MOST_REPORTS_AT_ONCE:
            return jsonify({"errors": [f"Send at most {MOST_REPORTS_AT_ONCE} reports in one request."]}), 400

        good, refused = [], []
        for report in sent:
            problem = problem_of_report(report)
            if problem is None:
                good.append(tidied_report(report))
            else:
                its_id = report.get("id") if isinstance(report, dict) else None
                refused.append({"id": its_id if isinstance(its_id, str) else None, "problem": problem})

        now = clock()
        day_closing.close_the_days_that_ended(in_device_time(now, device_time_zone).date())
        new = item_reports.add(good, now)
        if new:
            day_closing.take_in_reports(new)
            # The pages ask for the reminders again, and show what became of the items.
            live_updates.announce("reminders", {"revision": reminders.revision()})
        return jsonify({"received": [report["id"] for report in good], "refused": refused})

    return device_api
