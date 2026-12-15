"""The pictures of docs/device-sync-plan.md: what the reminders card says about the device.

They began as mock-ups, drawn before any of it was built. Now they are taken from the app
itself, so they show what is really there: the line that counts what is waiting for the
device, the mark on a reminder the device does not have yet (grey), the mark on one that
never reached the device before its time passed (dark red), and what became of each item
once the device reports it.

The device here is a program that talks to the server the way the real one does
(tests/pretend_device.py), so that each scene can say exactly what the device has and what
it reported.

The story, on the studio's day, a Tuesday:

    07:00   the reminders are added, and the device takes them
    08:00   "Morning pills" rings, and Done is pressed. The device reports it
            ... then the device loses its connection
    09:50   "Vitamins", for 10:00, is added in the web app. The device never gets it in time
    10:30   the studio's moment. "Afternoon tea", for 16:00, is added in the web app
            ... then the device is back, takes everything, and reports what happened
"""
from __future__ import annotations

from . import studio as _the_studio   # noqa: F401  (loading it puts tests/ on the path, for the line below)
from pretend_device import PretendDevice   # noqa: E402  (tests/pretend_device.py)

from .reminders import ADD, TODAYS_LINES, bring_the_card_to_the_top, choose_time, open_home   # noqa: E402

PICTURES_FOLDER = "docs/device-sync-mockups"

# The name each picture is saved under. A set that plays the same story for another document
# (reminders_and_the_device.py) hands in names of its own, and leaves out the pictures it
# does not need.
PICTURE_NAMES = {
    "laptop, just saved": "laptop-2-saved-while-the-device-is-offline",
    "phone, just saved": "phone-2-saved-while-the-device-is-offline",
    "laptop, changes waiting": "laptop-1-changes-waiting",
    "phone, changes waiting": "phone-1-changes-waiting",
    "laptop, the device is back": "laptop-3-the-device-has-everything",
    "phone, the device is back": "phone-3-the-device-has-everything",
}

TODAY = "2026-03-10"
EARLY_THAT_MORNING = "2026-03-10 07:00"
WHILE_THE_DEVICE_IS_AWAY = "2026-03-10 09:50"
THE_STUDIOS_MOMENT = "2026-03-10 10:30"

EVERY_DAY = {"kind": "daily"}

THE_REMINDERS = [
    {"text": "Morning pills", "time": "08:00", "repeat": EVERY_DAY, "icon": "pill"},
    {"text": "Call the clinic", "time": "09:30", "repeat": {"kind": "once", "date": TODAY}, "icon": "phone"},
    {"text": "Stretch", "time": "10:15", "repeat": EVERY_DAY, "icon": "heart"},
    {"text": "A short walk", "time": "10:30", "repeat": EVERY_DAY, "icon": "bell"},
    {"text": "Lunch", "time": "13:00", "repeat": EVERY_DAY, "icon": "meal"},
    {"text": "Evening pills", "time": "21:00", "repeat": EVERY_DAY, "icon": "pill"},
    {"text": "Take out the bins", "time": "19:00", "repeat": {"kind": "weekly", "days": ["mon", "thu"]}, "icon": "bell"},
    {"text": "Call grandma", "time": "11:00", "repeat": {"kind": "weekly", "days": ["fri"]}, "icon": "heart"},
]
ADDED_WHILE_THE_DEVICE_WAS_AWAY = {"text": "Vitamins", "time": "10:00", "repeat": EVERY_DAY, "icon": "pill"}

DEVICE_OFFLINE = "#device-status[data-state=offline]"
DEVICE_ONLINE = "#device-status[data-state=online]"
DEVICE_LINE = "#reminders-device-line"
TOAST = ".toast--showing"


def shot(studio, names: dict, page, which: str, **how) -> None:
    """Take the picture called `which`, unless this set does not want it."""
    if which in names:
        studio.shot(page, names[which], **how)


def the_morning(studio) -> tuple[PretendDevice, dict[str, str]]:
    """The reminders are added, the device takes them, and one of them is done. Then the
    device loses its connection. Returns the device, and each reminder's id by its text."""
    studio.server.set_device_time(EARLY_THAT_MORNING)
    ids = {reminder["text"]: studio.server.add_reminder(reminder)["id"] for reminder in THE_REMINDERS}
    device = PretendDevice(studio.server.address)
    device.beat()   # it fetches everything
    device.beat()   # and says that it has it
    device.note(ids["Morning pills"], "done", f"{TODAY}T08:00:40")
    device.send_its_reports()

    # No more heartbeats from here on: the device is away. A reminder is added meanwhile, for
    # a time that will have passed before the device is back.
    studio.server.set_device_time(WHILE_THE_DEVICE_IS_AWAY)
    ids["Vitamins"] = studio.server.add_reminder(ADDED_WHILE_THE_DEVICE_WAS_AWAY)["id"]
    studio.server.set_device_time(THE_STUDIOS_MOMENT)
    return device, ids


def saved_while_the_device_is_away(studio, names, laptop, phone) -> None:
    """A reminder is added on the laptop: the words at the moment of saving say what that
    means for the device. Then it is opened and saved on the phone, which says the same."""
    laptop.wait_for_selector(DEVICE_OFFLINE, timeout=15_000)
    laptop.click(ADD)
    laptop.fill("#reminder-text", "Afternoon tea")
    choose_time(laptop, "16:00")
    laptop.click(".reminder-form__choice:has-text('Every day')")
    laptop.click(".reminder-form__icon:has(input[value=meal])")
    laptop.click("#dialog [data-action=save]")
    laptop.wait_for_selector(f"{DEVICE_LINE}:has-text('2 changes')")
    laptop.wait_for_selector(TOAST)
    shot(studio, names, laptop, "laptop, just saved", whole_page=True)

    phone.wait_for_selector(f"{TODAYS_LINES}:has-text('Afternoon tea')")
    bring_the_card_to_the_top(phone)
    phone.locator(TODAYS_LINES, has_text="Afternoon tea").locator(".reminder__open").click()
    phone.click("#dialog [data-action=save]")
    phone.wait_for_selector(TOAST)
    shot(studio, names, phone, "phone, just saved")


def changes_are_waiting(studio, names, laptop, phone) -> None:
    """The card while the device is away: the line counts what is waiting, the reminder that
    can still reach the device in time has a grey mark, and the one whose time passed before
    the device got it has a dark red one. Nobody knows what became of what was due meanwhile."""
    for page in (laptop, phone):
        page.wait_for_selector(TOAST, state="detached", timeout=10_000)
        page.wait_for_selector(f"{DEVICE_LINE}:has-text('2 changes')")
    shot(studio, names, laptop, "laptop, changes waiting", whole_page=True)
    bring_the_card_to_the_top(phone)
    shot(studio, names, phone, "phone, changes waiting")


def the_device_is_back(studio, names, device, ids, laptop, phone) -> None:
    """The device has a connection again. It takes everything, and reports what happened
    while it was away: the marks and the line go, and every item says what became of it."""
    device.note(ids["Call the clinic"], "missed", f"{TODAY}T09:35:00")
    device.note(ids["Stretch"], "rang", f"{TODAY}T10:15:00")
    device.note(ids["Stretch"], "snoozed", f"{TODAY}T10:15:20", until="10:45")
    device.note(ids["A short walk"], "rang", f"{TODAY}T10:30:00")
    with device.switched_on():   # heartbeats keep coming while the pictures are taken
        for page in (laptop, phone):
            page.wait_for_selector(DEVICE_ONLINE, timeout=15_000)
            page.wait_for_selector(DEVICE_LINE, state="hidden", timeout=15_000)
        # It has "Vitamins" now, too late to ring it: it is the device that says so.
        device.note(ids["Vitamins"], "missed", f"{TODAY}T10:30:05")
        device.send_its_reports()
        for page in (laptop, phone):
            page.wait_for_selector(f"{TODAYS_LINES}:has-text('Vitamins') .reminder__state:has-text('Missed')")
            page.wait_for_selector(f"{TODAYS_LINES}:has-text('A short walk') .reminder__state:has-text('Ringing')")
        shot(studio, names, laptop, "laptop, the device is back", whole_page=True)
        bring_the_card_to_the_top(phone)
        shot(studio, names, phone, "phone, the device is back")


def play(studio, names: dict) -> None:
    """Play every scene, in order, saving the pictures that `names` asks for."""
    device, ids = the_morning(studio)
    laptop, phone = open_home(studio, "laptop"), open_home(studio, "phone")
    saved_while_the_device_is_away(studio, names, laptop, phone)
    changes_are_waiting(studio, names, laptop, phone)
    the_device_is_back(studio, names, device, ids, laptop, phone)


def take(studio) -> None:
    play(studio, PICTURE_NAMES)
