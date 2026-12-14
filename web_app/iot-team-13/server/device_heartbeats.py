"""Knowing that the device is there, by its heartbeats.

A heartbeat is something that is sent because of a clock, and not because something happened.
The device sends one to the server every few seconds (device_api.py). While they keep coming,
the device is online. When none has come for a while, it is gone: switched off, out of Wi-Fi,
or stuck. Nobody tells the server that; it is the silence that says so.

"A while" is longer than two of the device's intervals (config.py), so that a heartbeat lost
on the way does not make the device look gone.
"""
from __future__ import annotations

import threading
from typing import Optional

from .live_updates import LiveUpdates
from .timers import CancelTimer


class DeviceHeartbeats:
    def __init__(self, live_updates: LiveUpdates, timers, gone_after_seconds: float):
        """timers: what tells the time and calls back after a while (timers.py)."""
        self._live_updates = live_updates
        self._timers = timers
        self._gone_after_seconds = gone_after_seconds
        self._lock = threading.Lock()
        # Counts the heartbeats, so that a timer that goes off can tell whether another
        # heartbeat came after the one it was set for.
        self._heartbeats_so_far = 0
        self._stop_waiting: Optional[CancelTimer] = None

    def one_arrived(self) -> None:
        """A heartbeat came. The device is online, and the wait for the next one starts over."""
        with self._lock:
            if self._stop_waiting is not None:
                self._stop_waiting()
            self._heartbeats_so_far += 1
            this_heartbeat = self._heartbeats_so_far
            self._stop_waiting = self._timers.call_after(
                self._gone_after_seconds, lambda: self._none_came_after(this_heartbeat),
            )
            self._live_updates.set_device_heartbeats(keep_coming=True)

    def _none_came_after(self, heartbeat: int) -> None:
        with self._lock:
            if heartbeat != self._heartbeats_so_far:
                return   # another one came just as the time ran out
            self._stop_waiting = None
            self._live_updates.set_device_heartbeats(keep_coming=False)
