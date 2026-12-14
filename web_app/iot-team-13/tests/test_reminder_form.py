"""Adding a reminder and changing one, in a real browser, as a laptop and as a phone.

The server's device clock is set by the test: Wednesday, 2 December 2026, at 12:15.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import COMMON_PHONE, SMALL_PHONE, sideways, upright  # noqa: E402
from reminder_helpers import (  # noqa: E402
    add_the_reminders_of_the_mockups, call_the_clinic, evening_pills, lines_of, morning_pills,
)

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}
SMALLEST_FINGER_TARGET = 44

TODAY = "#reminders-today .reminder"
OTHER_DAYS = "#reminders-other-days .reminder"
FOLD = "#other-days-fold"
ADD = "#add-reminder-button"
ADD_BELOW = "#add-reminder-button-below"
FORM = "#dialog .reminder-form"
SAVE = "#dialog [data-action=save]"
CANCEL = "#dialog [data-action=cancel]"


def open_home(open_page, viewport=LAPTOP, as_phone=False, prepare=None):
    home = open_page("/", viewport, as_phone=as_phone, prepare=prepare)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state=shown]")
    return home


def lines(page, selector):
    return lines_of(page, selector)


def choose_time(page, time):
    hour, minute = time.split(":")
    page.select_option("#reminder-hour", hour)
    page.select_option("#reminder-minute", minute)


def choose_repeat(page, label):
    page.click(f".reminder-form__choice:has-text('{label}')")


def choose_days(page, *short_names):
    for name in short_names:
        page.click(f".reminder-form__day:has-text('{name}')")


def choose_icon(page, icon_id):
    page.click(f".reminder-form__icon:has(input[value={icon_id}])")


def and_wait_for_the_card(page, press):
    """Do something that changes the reminders, and wait until the card shows the new list."""
    card = page.locator("#reminders-card")
    before = card.get_attribute("data-revision")
    press()
    expect(card).not_to_have_attribute("data-revision", before)


def save(page):
    """Press the form's Save (or Add), for a reminder that the server accepts."""
    and_wait_for_the_card(page, lambda: page.click(SAVE))


def problem_of(page, field):
    return page.locator(f"#reminder-problem-{field}")


def what_the_server_has(server):
    import json
    import urllib.request
    with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2) as answer:
        return json.load(answer)


# --- The Add button, and what a new reminder starts as -------------------------------------------------

def test_the_add_button_is_in_the_cards_header_and_blue(open_page, server):
    home = open_home(open_page)
    button = home.locator(ADD)
    expect(button).to_have_text("Add")
    expect(button).to_have_class("button button--primary reminders-add")
    header = home.locator("#reminders-card .card__header").bounding_box()
    box = button.bounding_box()
    assert header["y"] <= box["y"] and box["y"] + box["height"] <= header["y"] + header["height"] + 1


def test_add_opens_the_form_as_a_new_reminder_starts(open_page, server):
    home = open_home(open_page)
    home.click(ADD)

    expect(home.locator("#dialog")).to_have_attribute("data-message", "add_reminder")
    expect(home.locator("#dialog .dialog__title")).to_have_text("Add a reminder")
    expect(home.locator(SAVE)).to_have_text("Add")
    expect(home.locator("#reminder-text")).to_have_value("")
    expect(home.locator("#reminder-text")).to_be_focused()
    expect(home.locator("#reminder-hour")).to_have_value("")
    expect(home.locator("#reminder-minute")).to_have_value("")
    expect(home.locator("input[name=reminder-repeat][value=once]")).to_be_checked()
    expect(home.locator("#reminder-date")).to_have_value("2026-12-02")           # today, on the device's clock
    expect(home.locator(".reminder-form__date-words")).to_have_text("Wednesday, 2 December 2026")
    expect(home.locator("input[name=reminder-icon][value=bell]")).to_be_checked()
    expect(home.locator(".reminder-form__days")).to_be_hidden()


def test_the_form_offers_the_eight_icons_and_the_seven_days_sunday_first(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    icons = home.locator("input[name=reminder-icon]").evaluate_all("inputs => inputs.map(input => input.value)")
    assert icons == ["bell", "pill", "phone", "meal", "water", "bed", "calendar", "heart"]
    choose_repeat(home, "Some days")
    assert lines(home, ".reminder-form__day") == ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def test_the_time_is_always_written_in_24_hours(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    hours = home.locator("#reminder-hour option").all_inner_texts()
    minutes = home.locator("#reminder-minute option").all_inner_texts()
    assert hours == ["--"] + [f"{hour:02d}" for hour in range(24)]
    assert minutes == ["--"] + [f"{minute:02d}" for minute in range(60)]


def test_choosing_an_hour_fills_in_the_minutes_with_zero_and_they_can_be_changed(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.select_option("#reminder-hour", "17")
    expect(home.locator("#reminder-minute")).to_have_value("00")
    home.select_option("#reminder-minute", "45")
    home.select_option("#reminder-hour", "18")
    expect(home.locator("#reminder-minute")).to_have_value("45")


def test_under_each_repeat_is_what_goes_with_it(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    date, date_words, days = (home.locator(selector) for selector in ("#reminder-date", ".reminder-form__date-words", ".reminder-form__days"))

    choose_repeat(home, "Every day")
    expect(date).to_be_hidden()
    expect(date_words).to_be_hidden()
    expect(days).to_be_hidden()
    choose_repeat(home, "Some days")
    expect(date).to_be_hidden()
    expect(days).to_be_visible()
    choose_repeat(home, "Once")
    expect(date).to_be_visible()
    expect(days).to_be_hidden()


def test_the_date_is_said_in_words_as_it_is_chosen(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-date", "2026-12-09")
    expect(home.locator(".reminder-form__date-words")).to_have_text("Wednesday, 9 December 2026")


# --- Adding ---------------------------------------------------------------------------------------

def test_adding_a_daily_reminder_puts_it_in_both_lists(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Evening pills")
    choose_time(home, "21:00")
    choose_repeat(home, "Every day")
    choose_icon(home, "pill")
    save(home)

    expect(home.locator("#dialog")).to_be_hidden()
    expect(home.locator(".toast")).to_have_text("Saved. The device will get it when it reconnects.")     # no device is connected here
    assert lines(home, TODAY) == ["21:00 Evening pills"]
    expect(home.locator(TODAY)).to_have_attribute("data-picture", "reminder_icon_pill")
    home.click(FOLD)
    assert lines(home, OTHER_DAYS) == ["Evening pills Every day at 21:00"]
    assert what_the_server_has(server)["reminders"][0]["repeat"] == {"kind": "daily"}


def test_adding_a_one_time_reminder_for_a_later_date(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Dentist")
    choose_time(home, "14:30")
    home.fill("#reminder-date", "2026-12-09")
    choose_icon(home, "calendar")
    save(home)

    expect(home.locator(FOLD)).to_have_text("On other days(1)")
    expect(home.locator("#reminders-summary")).to_have_text("Nothing for today.")
    expect(home.locator("#reminders-other-days")).to_be_visible()       # unfolded by itself
    assert lines(home, OTHER_DAYS) == ["Dentist On 9 December at 14:30"]


def test_adding_a_one_time_reminder_for_later_today(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Call the clinic")
    choose_time(home, "16:00")
    save(home)                                 # "Once" with today's date is how the form starts

    assert lines(home, TODAY) == ["16:00 Call the clinic"]
    expect(home.locator(FOLD)).to_be_hidden()        # it has no other day


def test_adding_a_reminder_for_some_days_of_the_week(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Water the plants")
    choose_time(home, "17:00")
    choose_repeat(home, "Some days")
    choose_days(home, "Sat", "Wed", "Sun", "Thu")    # in no particular order
    choose_icon(home, "water")
    save(home)

    assert lines(home, TODAY) == ["17:00 Water the plants"]          # Wednesday is one of its days
    home.click(FOLD)
    assert lines(home, OTHER_DAYS) == ["Water the plants Every Sun, Wed, Thu and Sat at 17:00"]
    assert what_the_server_has(server)["reminders"][0]["repeat"]["days"] == ["sun", "wed", "thu", "sat"]


def test_a_day_can_be_switched_off_again(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Take out the bins")
    choose_time(home, "19:00")
    choose_repeat(home, "Some days")
    choose_days(home, "Mon", "Tue", "Thu")
    choose_days(home, "Tue")                         # a second press takes it off
    save(home)
    expect(home.locator("#reminders-other-days")).to_be_visible()       # unfolded by itself
    assert lines(home, OTHER_DAYS) == ["Take out the bins Every Monday and Thursday at 19:00"]


def test_enter_in_the_text_box_saves(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    choose_time(home, "21:00")
    choose_repeat(home, "Every day")
    home.fill("#reminder-text", "Evening pills")
    and_wait_for_the_card(home, lambda: home.press("#reminder-text", "Enter"))
    expect(home.locator("#dialog")).to_be_hidden()
    assert lines(home, TODAY) == ["21:00 Evening pills"]


def test_the_form_opens_empty_again_after_a_reminder_was_added(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Water the plants")
    choose_time(home, "17:00")
    choose_repeat(home, "Some days")
    choose_days(home, "Wed")
    choose_icon(home, "water")
    save(home)
    expect(home.locator("#dialog")).to_be_hidden()

    home.click(ADD)
    expect(home.locator("#reminder-text")).to_have_value("")
    expect(home.locator("#reminder-hour")).to_have_value("")
    expect(home.locator("input[name=reminder-repeat][value=once]")).to_be_checked()
    expect(home.locator("input[name=reminder-icon][value=bell]")).to_be_checked()
    choose_repeat(home, "Some days")
    expect(home.locator("input[name=reminder-day]:checked")).to_have_count(0)


def test_the_text_box_takes_no_more_than_twenty_five_characters(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.locator("#reminder-text").press_sequentially("x" * 30)
    expect(home.locator("#reminder-text")).to_have_value("x" * 25)


# --- After saving, the reminder can be seen ----------------------------------------------------------

def test_a_reminder_that_is_not_in_today_unfolds_the_other_days_so_that_it_can_be_seen(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    expect(home.locator("#reminders-other-days")).to_be_hidden()

    home.click(ADD)
    home.fill("#reminder-text", "Call the bank")
    choose_time(home, "10:00")
    choose_repeat(home, "Some days")
    choose_days(home, "Mon")                         # today is a Wednesday
    save(home)

    expect(home.locator("#reminders-other-days")).to_be_visible()
    expect(home.locator(FOLD)).to_have_attribute("aria-expanded", "true")
    line = home.locator(OTHER_DAYS, has_text="Call the bank")
    expect(line).to_be_visible()
    expect(line).to_have_class("reminder reminder--just-saved")      # lit up for a moment


def test_a_reminder_that_is_in_today_leaves_the_other_days_folded(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Tea")
    choose_time(home, "16:00")
    choose_repeat(home, "Every day")
    save(home)

    expect(home.locator("#reminders-other-days")).to_be_hidden()     # it is in sight already, in Today
    line = home.locator(TODAY, has_text="Tea")
    expect(line).to_have_class("reminder reminder--waiting reminder--just-saved")


def test_a_reminder_that_starts_tomorrow_unfolds_the_other_days(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Morning pills")
    choose_time(home, "07:00")                       # it is 12:15: its first item is tomorrow's
    choose_repeat(home, "Every day")
    save(home)

    expect(home.locator(TODAY)).to_have_count(0)
    expect(home.locator(OTHER_DAYS, has_text="Morning pills")).to_be_visible()


def test_the_other_days_stay_unfolded_if_they_already_were(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(FOLD)
    home.click(ADD)
    home.fill("#reminder-text", "Tea")
    choose_time(home, "16:00")
    choose_repeat(home, "Every day")
    save(home)
    expect(home.locator("#reminders-other-days")).to_be_visible()


def test_cancelling_the_form_unfolds_nothing(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Never mind")
    home.click(CANCEL)
    expect(home.locator("#reminders-other-days")).to_be_hidden()


def test_on_a_phone_the_saved_reminder_is_brought_into_view(open_page, server):
    add_the_reminders_of_the_mockups(server)
    viewport = upright(COMMON_PHONE)
    home = open_home(open_page, viewport, as_phone=True)
    home.locator(ADD).tap()
    home.fill("#reminder-text", "Call the bank")
    choose_time(home, "10:00")
    home.fill("#reminder-date", "2026-12-20")        # a one-time reminder for another day: the last line of the list
    and_wait_for_the_card(home, lambda: home.locator(SAVE).tap())

    line = home.locator(OTHER_DAYS, has_text="Call the bank")
    expect(line).to_be_in_viewport()


# --- What the form refuses ------------------------------------------------------------------------

def test_an_empty_form_is_refused_with_each_problem_next_to_its_field(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.click(SAVE)

    expect(problem_of(home, "text")).to_have_text("Write what to remember.")
    expect(problem_of(home, "time")).to_have_text("Choose a time.")
    expect(problem_of(home, "repeat")).to_be_hidden()
    expect(problem_of(home, "icon")).to_be_hidden()
    expect(home.locator(FORM)).to_be_visible()                       # the form stays open
    expect(home.locator("#reminder-text")).to_be_focused()           # at the first problem
    expect(home.locator(SAVE)).to_be_enabled()                       # and can be tried again
    assert what_the_server_has(server)["reminders"] == []

    # Each problem is under its own field.
    for field in ("text", "time"):
        holder = home.locator(f".reminder-form__field[data-field={field}]").bounding_box()
        problem = problem_of(home, field).bounding_box()
        assert holder["y"] < problem["y"] < holder["y"] + holder["height"]


def test_changing_a_field_takes_its_problem_away_and_leaves_the_others(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.click(SAVE)
    expect(problem_of(home, "text")).to_be_visible()

    home.fill("#reminder-text", "Pills")
    expect(problem_of(home, "text")).to_be_hidden()
    expect(problem_of(home, "time")).to_be_visible()
    home.select_option("#reminder-hour", "21")
    expect(problem_of(home, "time")).to_be_hidden()


def test_some_days_with_no_day_chosen_is_refused(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Water the plants")
    choose_time(home, "17:00")
    choose_repeat(home, "Some days")
    home.click(SAVE)

    expect(problem_of(home, "repeat")).to_have_text("Choose at least one day.")
    choose_days(home, "Wed")
    expect(problem_of(home, "repeat")).to_be_hidden()
    save(home)
    expect(home.locator("#dialog")).to_be_hidden()
    assert lines(home, TODAY) == ["17:00 Water the plants"]


def test_a_one_time_reminder_whose_time_has_passed_is_refused_next_to_the_time(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Call the clinic")
    choose_time(home, "09:00")                       # it is 12:15
    home.click(SAVE)

    expect(problem_of(home, "time")).to_have_text("This time has already passed.")
    expect(home.locator("#reminder-text")).to_have_value("Call the clinic")      # nothing typed was lost
    assert what_the_server_has(server)["reminders"] == []

    # What the person most likely meant: every day. That is accepted, and it starts tomorrow:
    # nothing was missed this morning, when the reminder did not exist yet.
    choose_repeat(home, "Every day")
    save(home)
    expect(home.locator("#dialog")).to_be_hidden()
    expect(home.locator("#reminders-summary")).to_have_text("Nothing for today.")
    expect(home.locator(TODAY)).to_have_count(0)
    expect(home.locator("#reminders-other-days")).to_be_visible()       # unfolded by itself
    assert lines(home, OTHER_DAYS) == ["Call the clinic Every day at 09:00"]


def test_only_an_hour_with_no_minutes_is_not_a_time(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Pills")
    home.select_option("#reminder-hour", "21")
    home.select_option("#reminder-minute", "")
    home.click(SAVE)
    expect(problem_of(home, "time")).to_have_text("Choose a time.")


def test_a_date_that_was_emptied_is_refused(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Dentist")
    choose_time(home, "14:30")
    home.fill("#reminder-date", "")
    home.click(SAVE)
    expect(problem_of(home, "repeat")).to_have_text("Choose a date.")
    expect(home.locator(".reminder-form__date-words")).to_have_text("")


def test_problems_from_last_time_are_gone_when_the_form_opens_again(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.click(SAVE)
    expect(problem_of(home, "text")).to_be_visible()
    home.click(CANCEL)
    home.click(ADD)
    expect(problem_of(home, "text")).to_be_hidden()
    expect(problem_of(home, "time")).to_be_hidden()


# --- Leaving the form ------------------------------------------------------------------------------

def test_a_click_beside_the_form_does_nothing(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Something that I typed")
    home.mouse.click(8, 8)                           # the dimmed page, far from the form
    expect(home.locator(FORM)).to_be_visible()
    expect(home.locator("#reminder-text")).to_have_value("Something that I typed")


def test_cancel_closes_the_form_and_adds_nothing(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Never mind")
    choose_time(home, "21:00")
    home.click(CANCEL)
    expect(home.locator("#dialog")).to_be_hidden()
    assert what_the_server_has(server)["reminders"] == []


def test_escape_closes_the_form_and_adds_nothing(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Never mind")
    home.keyboard.press("Escape")
    expect(home.locator("#dialog")).to_be_hidden()
    assert what_the_server_has(server)["reminders"] == []


def test_after_a_refused_save_the_form_can_still_be_left_in_every_way(open_page, server):
    home = open_home(open_page)
    for leave in (lambda: home.keyboard.press("Escape"), lambda: home.click(CANCEL)):
        home.click(ADD)
        home.click(SAVE)                             # refused: nothing was filled in
        expect(problem_of(home, "text")).to_be_visible()
        home.mouse.click(8, 8)                       # beside the form: still nothing
        expect(home.locator(FORM)).to_be_visible()
        leave()
        expect(home.locator("#dialog")).to_be_hidden()
    assert what_the_server_has(server)["reminders"] == []


def test_while_the_form_is_up_the_page_behind_it_cannot_be_used(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    assert home.evaluate("document.querySelector('.home').inert && document.querySelector('.home-header').inert")
    home.click(CANCEL)
    assert home.evaluate("!document.querySelector('.home').inert && !document.querySelector('.home-header').inert")
    home.click("#edit-button")                       # the page works again
    home.wait_for_url("**/editor")


# --- Changing ---------------------------------------------------------------------------------------

def test_a_press_on_one_of_todays_lines_opens_its_reminder_filled_in(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.locator(TODAY, has_text="Water the plants").locator(".reminder__open").click()

    expect(home.locator("#dialog")).to_have_attribute("data-message", "edit_reminder")
    expect(home.locator("#dialog .dialog__title")).to_have_text("Edit reminder")
    expect(home.locator(SAVE)).to_have_text("Save")
    expect(home.locator("#reminder-text")).to_have_value("Water the plants")
    expect(home.locator("#reminder-hour")).to_have_value("17")
    expect(home.locator("#reminder-minute")).to_have_value("00")
    expect(home.locator("input[name=reminder-repeat][value=weekly]")).to_be_checked()
    chosen_days = home.locator("input[name=reminder-day]:checked").evaluate_all("inputs => inputs.map(input => input.value)")
    assert chosen_days == ["sun", "wed", "thu", "sat"]
    expect(home.locator("input[name=reminder-icon][value=water]")).to_be_checked()


def test_a_press_on_a_line_of_the_other_days_opens_its_reminder_filled_in(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(FOLD)
    home.locator(OTHER_DAYS, has_text="Dentist").locator(".reminder__open").click()

    expect(home.locator("#reminder-text")).to_have_value("Dentist")
    expect(home.locator("#reminder-hour")).to_have_value("14")
    expect(home.locator("#reminder-minute")).to_have_value("30")
    expect(home.locator("input[name=reminder-repeat][value=once]")).to_be_checked()
    expect(home.locator("#reminder-date")).to_have_value("2026-12-09")
    expect(home.locator(".reminder-form__date-words")).to_have_text("Wednesday, 9 December 2026")
    expect(home.locator("input[name=reminder-icon][value=calendar]")).to_be_checked()


def test_changing_the_time_moves_todays_item_at_once(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.locator(TODAY, has_text="Lunch").locator(".reminder__open").click()
    choose_time(home, "18:30")                       # from 13:00 to after the plants
    save(home)

    expect(home.locator(".toast")).to_have_text("Saved. The device will get it when it reconnects.")
    assert lines(home, TODAY) == [
        "08:00 Morning pills Unknown",
        "10:30 Call the clinic Unknown",
        "17:00 Water the plants",
        "18:30 Lunch",
        "21:00 Evening pills",
    ]
    assert len(what_the_server_has(server)["reminders"]) == 8        # changed, not added


def test_a_time_changed_to_one_that_has_passed_today_leaves_today_and_starts_tomorrow(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.locator(TODAY, has_text="Lunch").locator(".reminder__open").click()
    choose_time(home, "12:00")                       # it is 12:15: today's 12:00 has gone by
    save(home)

    # No "12:00 Lunch, Unknown": at 12:00 the reminder was not for 12:00.
    expect(home.locator(TODAY, has_text="Lunch")).to_have_count(0)
    expect(home.locator("#reminders-other-days")).to_be_visible()       # unfolded by itself
    assert "Lunch Every day at 12:00" in lines(home, OTHER_DAYS)

    server.set_device_time("2026-12-03 12:30")
    home.evaluate("document.dispatchEvent(new Event('visibilitychange'))")       # the page is looked at again
    expect(home.locator(TODAY, has_text="Lunch")).to_contain_text("Unknown")


def test_a_reminder_added_for_an_hour_that_has_passed_today_starts_tomorrow(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Morning pills")
    choose_time(home, "07:00")                       # it is 12:15
    choose_repeat(home, "Every day")
    save(home)

    expect(home.locator("#reminders-summary")).to_have_text("Nothing for today.")
    expect(home.locator(TODAY)).to_have_count(0)     # and no "Unknown" for this morning
    expect(home.locator(FOLD)).to_have_text("On other days(1)")

    server.set_device_time("2026-12-03 06:00")
    home.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(home.locator("#reminders-card")).to_have_attribute("data-date", "2026-12-03")
    assert lines(home, TODAY) == ["07:00 Morning pills"]


def test_changing_the_text_and_the_icon(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    row = home.locator(TODAY, has_text="Evening pills")
    row.locator(".reminder__open").click()
    home.fill("#reminder-text", "Night pills")
    choose_icon(home, "bed")
    save(home)

    row = home.locator(TODAY, has_text="Night pills")
    expect(row).to_have_attribute("data-picture", "reminder_icon_bed")
    expect(home.locator(TODAY, has_text="Evening pills")).to_have_count(0)


def test_a_reminder_that_is_no_longer_for_today_leaves_todays_list(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.locator(TODAY, has_text="Water the plants").locator(".reminder__open").click()
    choose_days(home, "Wed")                         # Wednesday off: Sunday, Thursday and Saturday stay
    save(home)

    expect(home.locator(TODAY, has_text="Water the plants")).to_have_count(0)
    expect(home.locator("#reminders-other-days")).to_be_visible()       # unfolded by itself
    assert "Water the plants Every Sun, Thu and Sat at 17:00" in lines(home, OTHER_DAYS)


def test_changing_the_kind_of_repeat(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(FOLD)
    home.locator(OTHER_DAYS, has_text="Call grandma").locator(".reminder__open").click()     # every Friday
    choose_repeat(home, "Every day")
    save(home)

    assert "Call grandma Every day at 11:00" in lines(home, OTHER_DAYS)
    # It is 12:15, so today's 11:00 is not counted against her: it starts tomorrow.
    expect(home.locator(TODAY, has_text="Call grandma")).to_have_count(0)


def test_the_text_of_a_one_time_reminder_whose_time_passed_can_be_corrected(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.locator(TODAY, has_text="Call the clinic").locator(".reminder__open").click()       # 10:30, its time has passed
    home.fill("#reminder-text", "Call the dentist")
    save(home)

    expect(home.locator("#dialog")).to_be_hidden()
    assert "10:30 Call the dentist Unknown" in lines(home, TODAY)


def test_a_one_time_reminder_whose_time_passed_cannot_be_moved_to_another_passed_time(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.locator(TODAY, has_text="Call the clinic").locator(".reminder__open").click()
    choose_time(home, "11:00")
    home.click(SAVE)
    expect(problem_of(home, "time")).to_have_text("This time has already passed.")

    choose_time(home, "16:00")
    save(home)
    expect(home.locator("#dialog")).to_be_hidden()
    assert "16:00 Call the clinic" in lines(home, TODAY)


def test_cancelling_a_change_leaves_the_reminder_as_it_was(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.locator(TODAY, has_text="Lunch").locator(".reminder__open").click()
    home.fill("#reminder-text", "Brunch")
    home.click(CANCEL)
    assert "13:00 Lunch" in lines(home, TODAY)

    # And the next reminder that is opened shows its own values, not what was typed before.
    home.locator(TODAY, has_text="Lunch").locator(".reminder__open").click()
    expect(home.locator("#reminder-text")).to_have_value("Lunch")


def test_a_line_can_be_opened_from_the_keyboard(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page)
    home.locator(f"{TODAY} .reminder__open").focus()
    home.keyboard.press("Enter")
    expect(home.locator("#reminder-text")).to_have_value("Evening pills")


# --- The second Add button, under a long list --------------------------------------------------------

def test_a_short_list_has_only_the_add_button_of_the_header(open_page, server):
    add_the_reminders_of_the_mockups(server)         # five items today, the other days folded shut
    home = open_home(open_page)
    expect(home.locator(TODAY)).to_have_count(5)
    expect(home.locator(ADD)).to_be_visible()
    expect(home.locator(ADD_BELOW)).to_be_hidden()


def test_a_long_list_gets_a_second_add_button_under_it(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(FOLD)                                 # twelve lines are showing now

    below = home.locator(ADD_BELOW)
    expect(below).to_be_visible()
    expect(below).to_have_text("Add reminder")
    last_line = home.locator(OTHER_DAYS).last.bounding_box()
    assert below.bounding_box()["y"] >= last_line["y"] + last_line["height"]

    below.click()
    expect(home.locator("#dialog")).to_have_attribute("data-message", "add_reminder")
    home.click(CANCEL)

    home.click(FOLD)                                 # folded shut again: five lines
    expect(below).to_be_hidden()


def test_the_second_button_comes_when_the_sixth_line_is_added(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    expect(home.locator(ADD_BELOW)).to_be_hidden()
    home.click(ADD)
    home.fill("#reminder-text", "Tea")
    choose_time(home, "16:00")
    choose_repeat(home, "Every day")
    save(home)
    expect(home.locator(TODAY)).to_have_count(6)
    expect(home.locator(ADD_BELOW)).to_be_visible()


# --- When saving goes wrong ----------------------------------------------------------------------------

def test_when_the_server_cannot_be_reached_the_form_says_so_and_keeps_what_was_typed(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Evening pills")
    choose_time(home, "21:00")
    choose_repeat(home, "Every day")

    home.route("**/api/reminders", lambda route: route.abort() if route.request.method == "POST" else route.continue_())
    home.click(SAVE)
    problem = home.locator(".reminder-form__general-problem")
    expect(problem).to_have_text("It could not be saved. Check the connection and try again.")
    expect(home.locator("#reminder-text")).to_have_value("Evening pills")
    expect(home.locator(SAVE)).to_be_enabled()

    # The connection is back: the same form saves, and the message goes away.
    home.unroute("**/api/reminders")
    save(home)
    expect(home.locator("#dialog")).to_be_hidden()
    assert lines(home, TODAY) == ["21:00 Evening pills"]


def test_a_second_press_while_saving_does_not_add_the_reminder_twice(open_page, server):
    home = open_home(open_page)
    home.click(ADD)
    home.fill("#reminder-text", "Evening pills")
    choose_time(home, "21:00")
    choose_repeat(home, "Every day")

    def slowly(route):
        if route.request.method == "POST":
            home.wait_for_timeout(400)
        route.continue_()

    home.route("**/api/reminders", slowly)
    home.click(SAVE)
    expect(home.locator(SAVE)).to_be_disabled()      # while the answer is on its way
    home.press("#reminder-text", "Enter")            # and Enter does not send it again either
    expect(home.locator("#dialog")).to_be_hidden()
    assert len(what_the_server_has(server)["reminders"]) == 1


def test_changing_a_reminder_that_was_removed_elsewhere_says_so_and_shows_the_real_list(open_page, server):
    import urllib.request
    morning = server.add_reminder(evening_pills())
    home = open_home(open_page)
    home.locator(f"{TODAY} .reminder__open").click()

    # Meanwhile, somewhere else, the reminder is removed. The card behind the form follows at
    # once; the form stays open, with what was typed.
    urllib.request.urlopen(urllib.request.Request(f"{server.address}/api/reminders/{morning['id']}", method="DELETE"), timeout=2)
    expect(home.locator("#reminders-summary")).to_have_text("No reminders yet.")
    expect(home.locator(FORM)).to_be_visible()

    home.fill("#reminder-text", "Vitamins")
    home.click(SAVE)
    expect(home.locator("#dialog")).to_be_hidden()
    expect(home.locator(".toast")).to_have_text("This reminder was removed in the meantime.")
    expect(home.locator("#reminders-summary")).to_have_text("No reminders yet.")
    assert what_the_server_has(server)["reminders"] == []            # and it was not brought back


# --- On a phone ------------------------------------------------------------------------------------

def test_on_a_phone_the_form_fits_the_screen_and_a_finger(open_page, server):
    home = open_home(open_page, upright(SMALL_PHONE), as_phone=True)
    home.locator(ADD).tap()
    home.locator(".reminder-form__choice", has_text="Some days").tap()

    width = upright(SMALL_PHONE)["width"]
    dialog = home.locator("#dialog .dialog").bounding_box()
    assert dialog["x"] >= 0 and dialog["x"] + dialog["width"] <= width
    assert home.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

    targets = (".reminder-form__choice", ".reminder-form__day", ".reminder-form__icon", "#dialog .dialog__button")
    for selector in targets:
        for target in home.locator(selector).all():
            box = target.bounding_box()
            assert box["height"] >= SMALLEST_FINGER_TARGET - 2, selector       # the three choices are 42 high
            assert box["x"] >= dialog["x"] and box["x"] + box["width"] <= dialog["x"] + dialog["width"], selector
    for selector in ("#reminder-text", "#reminder-hour", "#reminder-minute"):
        assert home.locator(selector).bounding_box()["height"] >= SMALLEST_FINGER_TARGET - 2

    # The seven days are in one row, and the eight icons in two rows of four.
    assert len({round(day.bounding_box()["y"]) for day in home.locator(".reminder-form__day").all()}) == 1
    assert len({round(icon.bounding_box()["y"]) for icon in home.locator(".reminder-form__icon").all()}) == 2


def test_on_a_phone_a_reminder_is_added_with_taps(open_page, server):
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    home.locator(ADD).tap()
    home.fill("#reminder-text", "Evening pills")
    choose_time(home, "21:00")
    home.locator(".reminder-form__choice", has_text="Every day").tap()
    home.locator(".reminder-form__icon:has(input[value=pill])").tap()
    and_wait_for_the_card(home, lambda: home.locator(SAVE).tap())
    expect(home.locator("#dialog")).to_be_hidden()
    assert lines(home, TODAY) == ["21:00 Evening pills"]


def test_on_a_phone_held_sideways_the_whole_form_can_be_reached_by_scrolling(open_page, server):
    viewport = sideways(COMMON_PHONE)                # 832 wide, 384 high: the form is taller than that
    home = open_home(open_page, viewport, as_phone=True)
    home.locator(ADD).tap()

    title = home.locator("#dialog .dialog__title")
    save = home.locator(SAVE)
    assert home.locator("#dialog .dialog").bounding_box()["height"] > viewport["height"]

    home.evaluate("document.getElementById('dialog').scrollTo(0, 0)")
    assert title.bounding_box()["y"] >= 0                                        # the top is not cut off
    save.scroll_into_view_if_needed()
    box = save.bounding_box()
    assert 0 <= box["y"] and box["y"] + box["height"] <= viewport["height"]      # and the bottom can be reached
    save.tap()
    expect(problem_of(home, "text")).to_have_text("Write what to remember.")


def test_on_a_phone_a_line_is_large_enough_for_a_finger_and_opens_its_reminder(open_page, server):
    server.add_reminder(evening_pills())
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    line = home.locator(f"{TODAY} .reminder__open")
    assert line.bounding_box()["height"] >= SMALLEST_FINGER_TARGET
    line.tap()
    expect(home.locator("#reminder-text")).to_have_value("Evening pills")


def test_on_a_phone_both_add_buttons_are_large_enough_for_a_finger(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    home.locator(FOLD).tap()                         # a long list: the second button shows
    for button in (home.locator(ADD), home.locator(ADD_BELOW)):
        expect(button).to_be_visible()
        assert button.bounding_box()["height"] >= SMALLEST_FINGER_TARGET
