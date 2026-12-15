"""What the server's answers to the device hold: the time, the layout, a reminder.

The device is a small computer, and its programmers read these answers field by field. So
each answer says everything the device needs in one place, with nothing to look up in a
second answer, and nothing that only a web page would use.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from zoneinfo import ZoneInfo

from .layout_store import SavedLayout
from .local_time import in_device_time
from .server_time import stamp_of
from .todays_items import DAY_IDS_FROM_MONDAY
from .widget_catalog import WidgetCatalog

# The version of the device's addresses as a whole. It goes up only if an answer changes in a
# way that a device written for the old one could not read.
API_VERSION = 1

# Where the background pictures are, inside the app.
BACKGROUNDS_ADDRESS = "static/backgrounds/"


def the_time_now(moment: datetime, device_time_zone: str) -> dict[str, Any]:
    """The time, for the device to set its clock by.

    moment: the moment it is now, in world time. The device gets it as the date, the time of
    day and the weekday where it is, which is the time that reminders are written in. It also
    gets how far that is from world time right now, and the server's own time."""
    device_time = in_device_time(moment, device_time_zone)
    offset = moment.astimezone(ZoneInfo(device_time_zone)).utcoffset()
    return {
        "server_time": stamp_of(moment),
        "device_date": device_time.date().isoformat(),
        "device_time": device_time.strftime("%H:%M:%S"),
        "device_weekday": DAY_IDS_FROM_MONDAY[device_time.weekday()],
        "utc_offset_minutes": int(offset.total_seconds() // 60),
    }


def layout_for_the_device(saved: SavedLayout, catalog: WidgetCatalog) -> dict[str, Any]:
    """The saved layout as the device draws it. A page looks a background up in the catalog
    by its short name; here each screen says where its picture is."""
    file_of_background = {background["id"]: background["file"] for background in catalog.raw["backgrounds"]}

    def background_of(screen: dict[str, Any]) -> dict[str, Optional[str]]:
        background_id = screen["background"]
        file_name = file_of_background.get(background_id)
        return {"id": background_id, "address": BACKGROUNDS_ADDRESS + file_name if file_name else None}

    return {
        "revision": saved.revision,
        "grid": dict(catalog.raw["grid"]),
        "screens": [
            {"background": background_of(screen), "widgets": screen["widgets"]}
            for screen in saved.layout["screens"]
        ],
    }


def reminder_for_the_device(reminder: dict[str, Any]) -> dict[str, Any]:
    """A reminder as the device keeps it: what the admin wrote, its id, and since when it has
    its time and repeat. The device needs that last one for one rule: on the day a reminder
    was set, an hour that had already passed is not due (todays_items.is_due_on)."""
    return {
        "id": reminder["id"],
        "text": reminder["text"],
        "time": reminder["time"],
        "repeat": reminder["repeat"],
        "icon": reminder["icon"],
        "set_at": reminder["set_at"],
    }


def seconds_as_a_number(seconds: float) -> "int | float":
    """3.0 goes out as 3: a whole number wherever it is one."""
    return int(seconds) if float(seconds).is_integer() else seconds
