"""The screenshots of Documentation/web_app_design_decisions/reminders.md: the reminders card
of the home page, the form, the small X and its questions, the reminders widget of the
display, and what the card says when the device does not have every reminder yet.

The studio's day is a Tuesday, at 10:30 (studio.py). The reminders below make that day look
like an ordinary one: two items have passed, three are still to come, and a few reminders are
for other days.
"""
from __future__ import annotations

PICTURES_FOLDER = "Documentation/web_app_design_decisions/screenshots/reminders"

TODAY = "2026-03-10"            # the studio's day, a Tuesday
NEXT_WEEK = "2026-03-17"

# A moment early in the studio's day, when the one-time call to the clinic is still ahead.
# Added later than its time, it would be refused.
EARLY_THAT_MORNING = "2026-03-10 07:00"
THE_STUDIOS_MOMENT = "2026-03-10 10:30"

EVERY_DAY = {"kind": "daily"}

THE_REMINDERS = [
    {"text": "Morning pills", "time": "08:00", "repeat": EVERY_DAY, "icon": "pill"},
    {"text": "Call the clinic", "time": "09:30", "repeat": {"kind": "once", "date": TODAY}, "icon": "phone"},
    {"text": "Lunch", "time": "13:00", "repeat": EVERY_DAY, "icon": "meal"},
    {"text": "Water the plants", "time": "17:00", "repeat": {"kind": "weekly", "days": ["sun", "tue", "thu", "sat"]}, "icon": "water"},
    {"text": "Take out the bins", "time": "19:00", "repeat": {"kind": "weekly", "days": ["mon", "thu"]}, "icon": "bell"},
    {"text": "Evening pills", "time": "21:00", "repeat": EVERY_DAY, "icon": "pill"},
    {"text": "Dentist", "time": "14:30", "repeat": {"kind": "once", "date": NEXT_WEEK}, "icon": "calendar"},
    {"text": "Call grandma", "time": "11:00", "repeat": {"kind": "weekly", "days": ["fri"]}, "icon": "heart"},
]

# More items for one day than the display's widget has rows.
A_FEW_MORE_FOR_TODAY = [
    {"text": "Tea", "time": "15:00", "repeat": EVERY_DAY, "icon": "meal"},
    {"text": "Evening walk", "time": "18:30", "repeat": EVERY_DAY, "icon": "heart"},
    {"text": "Take the blue pill at ten", "time": "19:30", "repeat": EVERY_DAY, "icon": "pill"},
]

FOLD = "#other-days-fold"
ADD = "#add-reminder-button"
TODAYS_LINES = "#reminders-today .reminder"
OTHER_DAYS_LINES = "#reminders-other-days .reminder"


# ---- What the scenes do with a page ----------------------------------------------------------

def open_home(studio, on: str):
    page = studio.laptop("/") if on == "laptop" else studio.phone("/")
    page.wait_for_selector("#reminders-card[data-state=shown]")
    return page


def bring_the_card_to_the_top(phone) -> None:
    """On a phone the card is under the picture of the display: scroll to it."""
    phone.evaluate("document.getElementById('reminders-card').scrollIntoView({block: 'start'}); window.scrollBy(0, -12)")


def close_the_dialog(page) -> None:
    page.keyboard.press("Escape")
    page.wait_for_selector("#dialog", state="hidden")


def choose_time(page, time: str) -> None:
    hour, minute = time.split(":")
    page.select_option("#reminder-hour", hour)
    page.select_option("#reminder-minute", minute)


def fill_in_watering_the_garden(page) -> None:
    """A reminder for some days of the week, as someone would type it."""
    page.fill("#reminder-text", "Water the garden")
    choose_time(page, "18:00")
    page.click(".reminder-form__choice:has-text('Some days')")
    for day in ("Mon", "Wed", "Fri"):
        page.click(f".reminder-form__day:has-text('{day}')")
    page.click(".reminder-form__icon:has(input[value=water])")


def x_of(page, lines: str, text: str):
    return page.locator(lines, has_text=text).locator(".reminder__x")


# ---- The scenes ------------------------------------------------------------------------------

def the_display_on_an_empty_day(studio):
    """Before any reminder exists: the display's widget says that the day is empty."""
    device = studio.laptop("/device")
    device.wait_for_selector(".display .widget")
    device.keyboard.press("ArrowRight")              # the second screen, where the widget is
    device.wait_for_selector(".widget--reminders .reminders[data-state=shown]")
    studio.shot(device, "display_nothing_for_today")
    return device


def the_reminders_are_added(studio) -> None:
    studio.server.set_device_time(EARLY_THAT_MORNING)
    for reminder in THE_REMINDERS:
        studio.server.add_reminder(reminder)
    studio.server.set_device_time(THE_STUDIOS_MOMENT)


def the_display_shows_today(studio, device) -> None:
    device.wait_for_selector(".widget--reminders .reminders__row >> nth=4")
    studio.shot(device, "display_today")


def the_card(studio, page, on: str) -> None:
    """The card as it opens, and with the other days unfolded, which brings the second Add button."""
    if on == "phone":
        bring_the_card_to_the_top(page)
    studio.shot(page, f"{on}_the_card")
    page.click(FOLD)
    studio.shot(page, f"{on}_other_days_unfolded", whole_page=(on == "laptop"))


def adding(studio, laptop, phone) -> None:
    # On the phone: the form as it opens for a new reminder, with the bell, Once and today.
    phone.click(ADD)
    studio.shot(phone, "phone_a_new_reminder")
    close_the_dialog(phone)

    # On the laptop: filled in, for some days of the week.
    laptop.click(ADD)
    fill_in_watering_the_garden(laptop)
    studio.shot(laptop, "laptop_add_a_reminder")
    close_the_dialog(laptop)


def what_the_form_refuses(studio, laptop, phone) -> None:
    # An empty form, on the phone: each problem is next to its field.
    phone.click(ADD)
    phone.click("#dialog [data-action=save]")
    phone.wait_for_selector("#reminder-problem-text:not([hidden])")
    studio.shot(phone, "phone_what_the_form_refuses")
    close_the_dialog(phone)

    # A one-time reminder for earlier today, on the laptop.
    laptop.click(ADD)
    laptop.fill("#reminder-text", "Call the bank")
    choose_time(laptop, "09:00")
    laptop.click("#dialog [data-action=save]")
    laptop.wait_for_selector("#reminder-problem-time:not([hidden])")
    studio.shot(laptop, "laptop_a_time_that_has_passed")
    close_the_dialog(laptop)


def changing(studio, laptop) -> None:
    laptop.locator(OTHER_DAYS_LINES, has_text="Dentist").locator(".reminder__open").click()
    studio.shot(laptop, "laptop_edit_a_reminder")
    close_the_dialog(laptop)


def the_questions_of_the_x(studio, laptop, phone) -> None:
    # Today's item still to come, of a reminder that repeats.
    x_of(phone, TODAYS_LINES, "Evening pills").click()
    phone.wait_for_selector('#dialog[data-message="remove_from_today"]')
    studio.shot(phone, "phone_x_on_a_repeating_reminder_today")
    close_the_dialog(phone)

    # A reminder that repeats, in the list of the other days.
    x_of(laptop, OTHER_DAYS_LINES, "Call grandma").click()
    laptop.wait_for_selector('#dialog[data-message="delete_reminder"]')
    studio.shot(laptop, "laptop_x_on_a_repeating_reminder_of_another_day")
    close_the_dialog(laptop)


def the_display_on_a_full_day(studio, device) -> None:
    """More items than the widget has rows, one of them with a text of the full twenty-five
    characters: the items still to come get the rows, and the longest text fits its line."""
    for reminder in A_FEW_MORE_FOR_TODAY:
        studio.server.add_reminder(reminder)
    device.wait_for_selector(".widget--reminders .reminders__text:has-text('Take the blue pill')")
    studio.shot(device, "display_a_full_day")


def the_device_goes_away(studio, device, laptop) -> None:
    """Close the page that plays the device, and wait until the home page knows."""
    device.close()
    laptop.wait_for_selector("#device-status[data-state=offline]", timeout=10_000)


def changes_wait_for_the_device(studio, laptop, phone) -> None:
    """With the device away, a reminder is added and then one is removed. The card says what
    that means for the device, counts what is waiting for it, and marks the new reminder."""
    laptop.click(FOLD)                               # the other days folded shut again: today is what matters here
    phone.click(FOLD)

    # Added while the device is away: the words at the moment of saving, the line, the mark.
    laptop.click(ADD)
    laptop.fill("#reminder-text", "Afternoon tea")
    choose_time(laptop, "16:00")
    laptop.click(".reminder-form__choice:has-text('Every day')")
    laptop.click(".reminder-form__icon:has(input[value=meal])")
    laptop.click("#dialog [data-action=save]")
    laptop.wait_for_selector("#reminders-device-line:not([hidden])")
    laptop.wait_for_selector(".toast--showing")
    studio.shot(laptop, "laptop_a_reminder_saved_while_the_device_is_away")

    # The phone was only looking on: it shows the same line and the same mark.
    phone.wait_for_selector("#reminders-device-line:not([hidden])")
    bring_the_card_to_the_top(phone)
    studio.shot(phone, "phone_changes_waiting_for_the_device")

    # Removed while the device is away: the device still has it, and the card says so.
    laptop.wait_for_selector(".toast--showing", state="detached", timeout=8_000)
    x_of(laptop, TODAYS_LINES, "Lunch").click()
    laptop.click("#dialog [data-action=remove_completely]")
    laptop.wait_for_selector("#reminders-device-line:has-text('2 changes')")
    laptop.wait_for_selector(".toast--showing")
    studio.shot(laptop, "laptop_a_reminder_removed_while_the_device_is_away")


def take(studio) -> None:
    """Play every scene, in order."""
    device = the_display_on_an_empty_day(studio)
    the_reminders_are_added(studio)
    the_display_shows_today(studio, device)

    laptop, phone = open_home(studio, "laptop"), open_home(studio, "phone")
    the_card(studio, laptop, "laptop")
    the_card(studio, phone, "phone")
    adding(studio, laptop, phone)
    what_the_form_refuses(studio, laptop, phone)
    changing(studio, laptop)
    the_questions_of_the_x(studio, laptop, phone)
    the_display_on_a_full_day(studio, device)
    the_device_goes_away(studio, device, laptop)
    changes_wait_for_the_device(studio, laptop, phone)
