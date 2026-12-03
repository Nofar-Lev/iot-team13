"""What the tests of reminders share: a clock they set, and a few reminders to try things on.

The pretend day is Wednesday, 2 December 2026, the day the mock-ups show.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# The time zone of the device in the tests: the one the app ships with.
DEVICE_TIME_ZONE = ZoneInfo("Asia/Jerusalem")

WEDNESDAY = "2026-12-02"
THURSDAY = "2026-12-03"


def moment(text):
    """Turn "2026-12-02 12:15" into a moment (seconds may follow: "2026-12-02 12:15:30")."""
    return datetime.fromisoformat(text)


class ClockTheTestSets:
    """A clock that says what the test tells it to. The server takes it in place of the real one.

    The test says the time as the device's clock would show it ("2026-12-02 12:15", in Israel),
    since that is what reminders are about. The server is handed the same moment in world
    time, which is what its clock gives it."""

    def __init__(self, now="2026-12-02 12:15"):
        self.set(now)

    def set(self, now):
        self._device_time = moment(now)

    def device_time(self):
        """The moment as the test said it: the date and time of day where the device is."""
        return self._device_time

    def __call__(self):
        return self._device_time.replace(tzinfo=DEVICE_TIME_ZONE).astimezone(timezone.utc)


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


def tea():                # every day at 16:00: still ahead at the pretend moment, 12:15
    return {"text": "Tea", "time": "16:00", "repeat": {"kind": "daily"}, "icon": "meal"}


def add_in_the_morning(server, *reminders):
    """Give a running test server reminders as if they had been set at seven on the pretend
    Wednesday, and leave its display clock at 12:15. A reminder has no item for a time of day
    that came before it was set, so a test that wants today's 08:00 item to be there (and
    missed) has to have set the reminder before 08:00."""
    server.set_display_time("2026-12-02 07:00")
    added = [server.add_reminder(reminder) for reminder in reminders]
    server.set_display_time("2026-12-02 12:15")
    return added


def lines_of(page, selector):
    """What each element that matches the selector says, as one text per element with single
    spaces, read in ONE step inside the page.

    The test tool's own way of reading a list (all_inner_texts) takes two steps: find the
    elements, then read them. A page redraws its lists whenever the reminders change, and
    after its own save it may draw twice a few milliseconds apart (once for the answer to the
    save, once for the news of it). A redraw between the two steps leaves the tool reading
    elements that were just replaced, and a browser gives the text of an element that is no
    longer in the page without the line breaks between its parts: "Call grandmaEvery day"."""
    texts = page.evaluate("selector => [...document.querySelectorAll(selector)].map((element) => element.innerText)", selector)
    return [" ".join(text.split()) for text in texts]
