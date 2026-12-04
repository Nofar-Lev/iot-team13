"""The two kinds of time the server keeps, and how one becomes the other.

A reminder's time is the device's time: "08:00" means eight o'clock where the device is.
"Today", midnight, and "has 08:00 passed?" are told on that clock. The device's time zone is
one setting of the server (config.py); today that is simply Israel time.

Anything technical is the server's time: when a reminder was last modified, what the device
has, anything in a log (server_time.py). The machine the server runs on keeps world time, and
that is the clock those are told on.

There is one clock underneath both: it answers the moment it is now, in world time. The
device's time is that moment as a clock on the device's wall would show it. The rest of the
server takes the clock as a plain function, so that the tests can hand in a moment of their
choosing.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable, Optional
from zoneinfo import ZoneInfo

# Answers the moment it is now, in world time (UTC), as a moment that knows its time zone.
Clock = Callable[[], datetime]


def real_clock() -> datetime:
    """The moment it is now."""
    return datetime.now(timezone.utc)


def in_device_time(moment: datetime, device_time_zone: str) -> datetime:
    """A moment as the date and the time of day it is where the device is, for example in
    "Asia/Jerusalem". The answer carries no time zone: it is what a clock on the wall shows,
    to be compared with the dates and times of reminders, which have none either."""
    return moment.astimezone(ZoneInfo(device_time_zone)).replace(tzinfo=None)


def device_clock(clock: Clock, device_time_zone: str) -> Callable[[], datetime]:
    """A clock that tells the device's time, from one that tells the moment."""
    return lambda: in_device_time(clock(), device_time_zone)


def stamp_in_device_time(stamp: Optional[str], device_time_zone: str) -> Optional[str]:
    """A technical time (server_time.py writes them, ending in "Z") as the device's date and
    time of day, "2026-12-02T22:00:30". The rules about reminders compare it with a
    reminder's own time. A value that is in the device's time already is handed back as it
    is; the first databases kept this one time that way."""
    if stamp is None or not stamp.endswith("Z"):
        return stamp
    moment = datetime.fromisoformat(stamp[:-1]).replace(tzinfo=timezone.utc)
    return in_device_time(moment, device_time_zone).isoformat(timespec="seconds")
