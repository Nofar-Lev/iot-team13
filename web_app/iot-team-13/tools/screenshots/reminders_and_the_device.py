"""More screenshots for Documentation/web_app_design_decisions/reminders.md: the reminders card
when the device is away, and when it is back and has reported what became of each item.

The story is the one of what_the_device_has.py, played again for this document: a device
takes the morning's reminders, loses its connection, misses a reminder that was added
meanwhile, and comes back. Two pictures of it are kept here:

    laptop_the_device_is_away      the line that counts what is waiting; the grey mark on a
                                   reminder that can still reach the device in time; the dark
                                   red one on a reminder whose time passed before the device
                                   got it; "Unknown" on what came due meanwhile
    laptop_the_device_reported     every item says what became of it: Done, Missed, Snoozed
                                   until, Ringing

The other pictures of that document are taken by reminders.py, which uses the page that plays
the device. Here the device is a program (tests/pretend_device.py), so that a scene can say
exactly what the device has and what it reported.
"""
from __future__ import annotations

from . import what_the_device_has

PICTURES_FOLDER = "Documentation/web_app_design_decisions/screenshots/reminders_and_the_device"

PICTURE_NAMES = {
    "laptop, changes waiting": "laptop_the_device_is_away",
    "laptop, the device is back": "laptop_the_device_reported",
    "phone, the device is back": "phone_the_device_reported",
}


def take(studio) -> None:
    what_the_device_has.play(studio, PICTURE_NAMES)
