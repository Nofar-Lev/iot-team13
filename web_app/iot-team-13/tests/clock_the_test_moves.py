"""A stand-in for the server's timers (server/timers.py), for the tests of rules that wait."""


class ClockTheTestMoves:
    """Stands in for the real timers: time passes only when a test calls advance()."""

    def __init__(self):
        self._now = 0.0
        self._waiting = []   # [when it is due, what to call]

    def now(self):
        return self._now

    def call_after(self, seconds, callback):
        timer = [self._now + seconds, callback]
        self._waiting.append(timer)
        return lambda: self._waiting.remove(timer) if timer in self._waiting else None

    def timers_waiting(self):
        return len(self._waiting)

    def advance(self, seconds):
        self._now += seconds
        for timer in [timer for timer in self._waiting if timer[0] <= self._now]:
            self._waiting.remove(timer)
            timer[1]()
