"""What the tests of reminders share: a clock they set, and a few reminders to try things on.

The pretend day is Wednesday, 2 December 2026, the day the mock-ups show.
"""
from datetime import datetime

WEDNESDAY = "2026-12-02"
THURSDAY = "2026-12-03"


def moment(text):
    """Turn "2026-12-02 12:15" into a moment (seconds may follow: "2026-12-02 12:15:30")."""
    return datetime.fromisoformat(text)


class ClockTheTestSets:
    """A clock that says what the test tells it to. The server takes it in place of the real one."""

    def __init__(self, now="2026-12-02 12:15"):
        self.set(now)

    def set(self, now):
        self._now = moment(now)

    def __call__(self):
        return self._now


def morning_pills():
    return {"text": "Morning pills", "time": "08:00", "repeat": {"kind": "daily"}, "icon": "pill"}


def evening_pills():
    return {"text": "Evening pills", "time": "21:00", "repeat": {"kind": "daily"}, "icon": "pill"}


def water_the_plants():   # due on the pretend Wednesday
    return {"text": "Water the plants", "time": "17:00",
            "repeat": {"kind": "weekly", "days": ["sun", "wed", "thu", "sat"]}, "icon": "water"}


def take_out_the_bins():  # not due on the pretend Wednesday
    return {"text": "Take out the bins", "time": "19:00",
            "repeat": {"kind": "weekly", "days": ["mon", "thu"]}, "icon": "bell"}


def call_the_clinic():    # one time, on the pretend Wednesday
    return {"text": "Call the clinic", "time": "10:30", "repeat": {"kind": "once", "date": WEDNESDAY}, "icon": "phone"}


def dentist():            # one time, a week later
    return {"text": "Dentist", "time": "14:30", "repeat": {"kind": "once", "date": "2026-12-09"}, "icon": "calendar"}


def with_ids(*reminders):
    """The reminders as the store would hand them out: each with an id, "r1", "r2" and so on."""
    return [{"id": f"r{number}", **reminder} for number, reminder in enumerate(reminders, start=1)]


def lunch():
    return {"text": "Lunch", "time": "13:00", "repeat": {"kind": "daily"}, "icon": "meal"}


def call_grandma():       # every Friday; not due on the pretend Wednesday
    return {"text": "Call grandma", "time": "11:00", "repeat": {"kind": "weekly", "days": ["fri"]}, "icon": "heart"}


def add_the_reminders_of_the_mockups(server):
    """Give a running test server the reminders that the mock-ups show, and leave its display
    clock at 12:15 on the pretend Wednesday. They are added "in the morning", while the
    one-time call to the clinic at 10:30 is still ahead; added at 12:15 it would be refused."""
    server.set_display_time("2026-12-02 07:00")
    for reminder in (morning_pills(), call_the_clinic(), lunch(), water_the_plants(), take_out_the_bins(),
                     evening_pills(), dentist(), call_grandma()):
        server.add_reminder(reminder)
    server.set_display_time("2026-12-02 12:15")
