"""Keeping the last value that was fetched from outside, and fetching a newer one beside.

The weather and the exchange rates come from services on the internet, which are slow now and
then, and sometimes do not answer. The device must never wait for them: its
screen stands still during every request of its own. So:

    latest(key)   answers at once with the last value that was fetched for this key, or with
                  None if there is none, or if it is too old to be true.
                  If the value is old, or missing, a fetch is started beside, in a thread of
                  its own: a later call finds the new value.

A fetch that fails changes nothing: the last value stays until it is too old, and the next
try waits a while, so that a service that is down is not asked again every two seconds.

    could_not_fetch(key)   whether the last try for this key failed. With no value to hand
                           out, that is the difference between "it is being fetched" and
                           "the service does not answer".
    try_again_now(key)     a person asked for another try: the wait after a failure is over
                           for this key, and the next latest(key) fetches.
    first_asked_at(key)    when this key was first asked for (or tried again): how long the
                           first answer has been on its way.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Hashable, Optional

log = logging.getLogger(__name__)

# Do this beside, without making the caller wait. The tests hand in one that runs it when they say.
RunAside = Callable[[Callable[[], None]], None]

MOST_KEYS = 200    # cities, pairs of currencies. Beyond that, the ones not asked for longest are dropped.


def in_a_thread_of_its_own(work: Callable[[], None]) -> None:
    threading.Thread(target=work, daemon=True).start()


@dataclass(frozen=True)
class Kept:
    value: Any
    fetched_at: datetime


class ValueKeeper:
    def __init__(self, fetch: Callable[[Hashable], Any], clock: Callable[[], datetime], fresh_for: timedelta,
                 too_old_after: timedelta, try_again_after: timedelta = timedelta(minutes=1),
                 run_aside: RunAside = in_a_thread_of_its_own):
        """fetch(key): asks the service, and gives the value or raises. It can take seconds.
        fresh_for: a value this young is not fetched again.
        too_old_after: a value this old is no longer handed out.
        try_again_after: how long to leave a service alone after it failed."""
        self._fetch = fetch
        self._clock = clock
        self._fresh_for = fresh_for
        self._too_old_after = too_old_after
        self._try_again_after = try_again_after
        self._run_aside = run_aside
        self._lock = threading.Lock()
        self._kept: dict[Hashable, Kept] = {}
        self._last_try: dict[Hashable, datetime] = {}
        self._being_fetched: set[Hashable] = set()
        self._failed: set[Hashable] = set()      # the keys whose last try failed
        self._first_asked: dict[Hashable, datetime] = {}

    def latest(self, key: Hashable) -> Optional[Kept]:
        """The last value for this key and when it was fetched. None: not known, or too old."""
        now = self._clock()
        with self._lock:
            self._first_asked.setdefault(key, now)
            kept = self._kept.get(key)
            is_due = kept is None or now - kept.fetched_at >= self._fresh_for
            was_just_tried = key in self._last_try and now - self._last_try[key] < self._try_again_after
            to_fetch = is_due and not was_just_tried and key not in self._being_fetched
            if to_fetch:
                self._being_fetched.add(key)
                self._last_try[key] = now
        if to_fetch:
            # Outside the lock: the fetch takes it when it is done, and the tests run it at once.
            self._run_aside(lambda: self._fetch_and_keep(key))
        with self._lock:
            kept = self._kept.get(key)
        if kept is None or now - kept.fetched_at >= self._too_old_after:
            return None
        return kept

    def could_not_fetch(self, key: Hashable) -> bool:
        """Whether the last try for this key failed, and none has worked since."""
        with self._lock:
            return key in self._failed

    def try_again_now(self, key: Hashable) -> None:
        """Somebody pressed "Try again": do not wait out the time after a failure. Only for a
        key whose last try failed: one that works is fetched when it is due, and not sooner."""
        with self._lock:
            if key in self._failed:
                self._last_try.pop(key, None)
                self._failed.discard(key)      # it is on its way again, until it fails again
                self._first_asked[key] = self._clock()

    def first_asked_at(self, key: Hashable) -> Optional[datetime]:
        """When this key was first asked for, or tried again at a person's wish. None if never."""
        with self._lock:
            return self._first_asked.get(key)

    def _fetch_and_keep(self, key: Hashable) -> None:
        try:
            value = self._fetch(key)
        except Exception as problem:   # whatever went wrong outside must not reach a heartbeat
            log.warning("A value could not be fetched (%r): %s", key, problem)
            with self._lock:
                self._being_fetched.discard(key)
                self._failed.add(key)
            return
        with self._lock:
            self._kept.pop(key, None)                 # so that the newest is last
            self._kept[key] = Kept(value, self._clock())
            self._being_fetched.discard(key)
            self._failed.discard(key)
            while len(self._kept) > MOST_KEYS:
                oldest = next(iter(self._kept))
                del self._kept[oldest]
                self._last_try.pop(oldest, None)
                self._failed.discard(oldest)
                self._first_asked.pop(oldest, None)
