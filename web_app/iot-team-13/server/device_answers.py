"""What the server's answers to the device hold: the time, the layout, a reminder.

The device is a small computer, and its programmers read these answers field by field. So
each answer says everything the device needs in one place, with nothing to look up in a
second answer, and nothing that only a web page would use.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Optional
from zoneinfo import ZoneInfo

from .layout_store import SavedLayout
from .local_time import in_device_time
from .server_time import stamp_of
from .todays_items import DAY_IDS_FROM_MONDAY
from .widget_catalog import WidgetCatalog
from .widget_values import A_RATE_IS_TOO_OLD_AFTER, WEATHER_IS_UNCERTAIN_AFTER, WEATHER_IS_UNKNOWN_AFTER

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


def backgrounds_for_the_device(catalog: WidgetCatalog) -> dict[str, Any]:
    """Every background picture there is, with where it is: not only the ones the layout uses.

    The device keeps them all in its storage, so that a background is there at once when it is
    chosen, and with no internet. A picture never changes in place (a changed one is a new
    file with a new name), so the device only has to compare names: one it has is good for
    ever, and one it does not have is one to fetch. The version changes when the list does."""
    pictures = [{"id": background["id"], "address": BACKGROUNDS_ADDRESS + background["file"]}
                for background in catalog.raw["backgrounds"]]
    return {"version": version_of(pictures), "backgrounds": pictures}


# What a widget on the device draws from: the picture's name, the words and the numbers. Not when
# the value was fetched, and not what only the web app's editors use.
WHAT_THE_DEVICE_SHOWS_OF_THE_WEATHER = (
    "city", "condition", "condition_label", "temperature_celsius", "high_celsius", "low_celsius")
WHAT_THE_DEVICE_SHOWS_OF_A_RATE = ("from", "to", "rate")


def widget_values_for_the_device(values: dict[str, Any]) -> dict[str, Any]:
    """The widgets' values as the device gets them: what it shows, and the version of that.

    values: as WidgetValues gives them. The device asks for these only when its own version
    is another one than the heartbeat's, so the version must change when something on the
    screen would change, and only then."""
    shown = {
        "weather": [{name: entry[name] for name in WHAT_THE_DEVICE_SHOWS_OF_THE_WEATHER}
                    for entry in values["weather"]],
        "exchange_rates": [{name: entry[name] for name in WHAT_THE_DEVICE_SHOWS_OF_A_RATE}
                           for entry in values["exchange_rates"]],
        "when_out_of_step": when_the_device_is_out_of_step(),
    }
    return {"version": version_of(shown), **shown}


def when_the_device_is_out_of_step() -> dict[str, int]:
    """For how long a device may go on showing a value after it was last in step with the
    server, in seconds. The device counts by itself, from the last heartbeat at which its
    version was the server's: that is when it has no connection, or was only just switched on
    and shows what it kept.

    These are the server's own rule for a value that grew old (widget_values.py), handed over
    so that the rule is written in one place. They are part of what the version is made from:
    when the rule changes, every device fetches again and follows it."""
    return {
        "weather_uncertain_after_seconds": int(WEATHER_IS_UNCERTAIN_AFTER.total_seconds()),
        "weather_unknown_after_seconds": int(WEATHER_IS_UNKNOWN_AFTER.total_seconds()),
        "rate_unknown_after_seconds": int(A_RATE_IS_TOO_OLD_AFTER.total_seconds()),
    }


def version_of(shown: Any) -> str:
    """A short mark of the data itself: the same data gives the same mark, whenever it was
    fetched, and any other data gives another one."""
    as_text = json.dumps(shown, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(as_text.encode("ascii")).hexdigest()[:12]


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
