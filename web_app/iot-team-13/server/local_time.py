"""What time it is where the display lives.

"Today" and "has 08:00 passed?" need one clock that everyone agrees on. The machine the server
runs on keeps world time, which is hours away from the display's, so its own midnight would be
wrong. The server therefore asks this clock, which is set to the display's time zone
(config.py), and every page, and later the device, gets its "today" from the server.

The rest of the server takes the clock as a plain function that answers the moment it is now,
so that the tests can hand it a moment of their choosing.
"""
from __future__ import annotations

from datetime import datetime
from typing import Callable
from zoneinfo import ZoneInfo

# Answers the moment it is now, as a date and a time on the display's own clock.
Clock = Callable[[], datetime]


def clock_of(time_zone: str) -> Clock:
    """A clock that tells the time in this time zone, for example "Asia/Jerusalem"."""
    zone = ZoneInfo(time_zone)
    return lambda: datetime.now(zone).replace(tzinfo=None)
