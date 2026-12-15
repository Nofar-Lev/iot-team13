"""The pictures of docs/reminders-plan.md: the reminders card, the form, and the questions of
the small X, each on a laptop and on a phone.

They began as mock-ups, drawn before any of it was built, and kept their names. Now they are
taken from the app itself, so they show what is really there.

The studio's day is a Tuesday, at 10:30. A device has the reminders and has reported what
became of the two whose time has passed: one was done, one was missed. The device is a
program that talks to the server the way the real one does (tests/pretend_device.py), and it
goes on sending heartbeats while the pictures are taken, so the home page says "Device
online".
"""
from __future__ import annotations

from . import studio as _the_studio   # noqa: F401  (loading it puts tests/ on the path, for the line below)
from pretend_device import PretendDevice   # noqa: E402  (tests/pretend_device.py)

from .reminders import (   # noqa: E402
    ADD, EARLY_THAT_MORNING, FOLD, OTHER_DAYS_LINES, THE_REMINDERS, THE_STUDIOS_MOMENT, TODAY, TODAYS_LINES,
    bring_the_card_to_the_top, close_the_dialog, fill_in_watering_the_garden, open_home, x_of,
)

PICTURES_FOLDER = "docs/reminders-mockups"


def the_day_so_far(studio) -> PretendDevice:
    """The reminders are added early in the morning, the device takes them, and it reports
    what became of the two whose time has passed by the studio's moment."""
    studio.server.set_device_time(EARLY_THAT_MORNING)
    ids = {reminder["text"]: studio.server.add_reminder(reminder)["id"] for reminder in THE_REMINDERS}
    device = PretendDevice(studio.server.address)
    device.beat()   # it fetches everything
    device.beat()   # and says that it has it
    device.note(ids["Morning pills"], "done", f"{TODAY}T08:00:40")
    device.note(ids["Call the clinic"], "missed", f"{TODAY}T09:35:00")
    device.send_its_reports()
    studio.server.set_device_time(THE_STUDIOS_MOMENT)
    return device


def the_scenes(studio, page, on: str) -> None:
    """The six pictures of one page. on: "desktop" or "phone", as the pictures are named."""
    is_a_phone = on == "phone"

    def shot(name: str) -> None:
        if is_a_phone:
            bring_the_card_to_the_top(page)
        studio.shot(page, f"{on}-{name}", whole_page=not is_a_phone)

    page.wait_for_selector("#device-status[data-state=online]", timeout=15_000)
    page.wait_for_selector(f"{TODAYS_LINES}:has-text('Morning pills') .reminder__state:has-text('Done')")
    shot("1-the-card")

    page.click(FOLD)
    page.wait_for_selector(OTHER_DAYS_LINES)
    shot("2-other-days-unfolded")

    page.click(ADD)
    fill_in_watering_the_garden(page)
    studio.shot(page, f"{on}-3-add-a-reminder")
    close_the_dialog(page)

    page.locator(OTHER_DAYS_LINES, has_text="Dentist").locator(".reminder__open").click()
    page.wait_for_selector("#dialog [data-action=save]")
    studio.shot(page, f"{on}-4-edit-a-one-time-reminder")
    close_the_dialog(page)

    x_of(page, TODAYS_LINES, "Evening pills").click()
    page.wait_for_selector("#dialog [data-action=only_today]")
    studio.shot(page, f"{on}-5-x-on-a-recurring-reminder-today")
    close_the_dialog(page)

    x_of(page, OTHER_DAYS_LINES, "Call grandma").click()
    page.wait_for_selector("#dialog [data-action=delete]")
    studio.shot(page, f"{on}-6-x-on-a-recurring-reminder-of-another-day")
    close_the_dialog(page)


def take(studio) -> None:
    device = the_day_so_far(studio)
    with device.switched_on():   # heartbeats keep coming while the pictures are taken
        the_scenes(studio, open_home(studio, "laptop"), "desktop")
        the_scenes(studio, open_home(studio, "phone"), "phone")
