"""The rules a reminder must follow before it is kept."""
import pytest

from reminder_helpers import (
    WEDNESDAY, call_the_clinic, dentist, moment, morning_pills, take_out_the_bins, water_the_plants,
)
from server.config import ServerConfig
from server.reminder_catalog import ReminderCatalog
from server.reminder_validation import (
    date_of, has_already_passed, problems_of_changed_reminder, problems_of_new_reminder, problems_of_reminder,
    tidied, time_of,
)

CATALOG = ReminderCatalog.load(ServerConfig().reminder_catalog_path)


def problems(reminder):
    return problems_of_reminder(reminder, CATALOG)


def changed(reminder, **fields):
    return {**reminder, **fields}


# --- Good reminders -------------------------------------------------------------------------------

@pytest.mark.parametrize("reminder", [morning_pills(), water_the_plants(), take_out_the_bins(), call_the_clinic(), dentist()])
def test_a_good_reminder_has_no_problems(reminder):
    assert problems(reminder) == {}


def test_every_icon_of_the_catalog_is_accepted():
    for icon in CATALOG.icon_ids:
        assert problems(changed(morning_pills(), icon=icon)) == {}


@pytest.mark.parametrize("time", ["00:00", "08:05", "12:00", "23:59"])
def test_times_of_the_whole_day_are_accepted(time):
    assert problems(changed(morning_pills(), time=time)) == {}


# --- The text ------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["", "   ", None, 7, ["Morning pills"]])
def test_a_reminder_needs_a_text(text):
    assert problems(changed(morning_pills(), text=text)) == {"text": "Write what to remember."}


def test_a_text_of_twenty_five_characters_fits_and_one_more_does_not():
    assert problems(changed(morning_pills(), text="x" * 25)) == {}
    assert problems(changed(morning_pills(), text="x" * 26)) == {
        "text": "Keep it to 25 characters, so that it fits on the display."
    }


def test_spaces_around_the_text_do_not_count():
    assert problems(changed(morning_pills(), text="  " + "x" * 25 + "  ")) == {}


# The device's font has English letters, digits and the signs of a keyboard, and nothing else.
ONLY_ENGLISH = {"text": "English letters, numbers and signs only."}


@pytest.mark.parametrize("text", [
    "Take my pills", "CALL MOM", "Pay 50% of bill #3 (now)", "Mom's birthday!", "a/b\\c|d", "~`@$^&*_+-=[]{}<>;:,.?",
    'Say "hi"', "0123456789",
])
def test_english_letters_digits_and_the_signs_of_a_keyboard_are_accepted(text):
    assert problems(changed(morning_pills(), text=text)) == {}


@pytest.mark.parametrize("text", [
    "לקחת כדורים",            # Hebrew
    "Call אמא",               # one word of it is enough
    "خذ الدواء",              # Arabic
    "Принять таблетки",       # Russian
    "Café at ten",            # a letter with a mark on it
    "Call mom 📞",            # an emoji
    "Water\tthe plants",      # a tab
    "Line one\nline two",     # two lines
])
def test_other_letters_and_pictures_are_refused(text):
    assert problems(changed(morning_pills(), text=text)) == ONLY_ENGLISH


def test_a_text_in_other_letters_is_told_so_also_when_it_is_too_long():
    # Which letters to use is the first thing to know: the length is counted after that.
    assert problems(changed(morning_pills(), text="א" * 40)) == ONLY_ENGLISH


@pytest.mark.parametrize("as_typed, as_kept", [
    ("Mom\u2019s birthday", "Mom's birthday"),        # a phone's curly apostrophe
    ("\u2018Quiet\u2019 hour", "'Quiet' hour"),
    ("Say \u201chi\u201d", 'Say "hi"'),
    ("Nine \u2013 ten", "Nine - ten"),
    ("Nine \u2014 ten", "Nine - ten"),
    ("Wait\u2026", "Wait..."),
    ("Call\u00a0mom", "Call mom"),
])
def test_signs_that_a_phone_puts_in_by_itself_become_the_signs_of_a_keyboard(as_typed, as_kept):
    reminder = changed(morning_pills(), text=as_typed)
    assert problems(reminder) == {}
    assert tidied(reminder, CATALOG)["text"] == as_kept


def test_the_length_is_counted_as_the_text_will_be_kept():
    # Three dots as one character become three: 23 letters and them are 26.
    assert problems(changed(morning_pills(), text="x" * 22 + "\u2026")) == {}
    assert problems(changed(morning_pills(), text="x" * 23 + "\u2026")) == {
        "text": "Keep it to 25 characters, so that it fits on the display."
    }


# --- The time ------------------------------------------------------------------------------------

@pytest.mark.parametrize("time", ["", "8:00", "24:00", "08:60", "0800", "08:00:00", " 08:00", "noon", None, 800])
def test_a_time_must_be_hours_and_minutes(time):
    assert problems(changed(morning_pills(), time=time)) == {"time": "Choose a time."}


def test_time_of_reads_a_time_and_refuses_what_is_not_one():
    assert (time_of("08:05").hour, time_of("08:05").minute) == (8, 5)
    assert time_of("25:00") is None


# --- When it repeats ---------------------------------------------------------------------------

@pytest.mark.parametrize("repeat", [None, "daily", {}, {"kind": "monthly"}, {"kind": "daily", "days": ["sun"]}])
def test_a_repeat_must_be_one_of_the_three_kinds(repeat):
    assert problems(changed(morning_pills(), repeat=repeat)) == {"repeat": "Choose when it repeats."}


@pytest.mark.parametrize("repeat", [
    {"kind": "once"},
    {"kind": "once", "date": "9 December"},
    {"kind": "once", "date": "2026-02-30"},     # there is no such day
    {"kind": "once", "date": "2026-12-9"},
    {"kind": "once", "date": 20261209},
    {"kind": "once", "date": WEDNESDAY, "days": ["wed"]},
])
def test_a_one_time_reminder_needs_a_real_date(repeat):
    assert problems(changed(morning_pills(), repeat=repeat)) == {"repeat": "Choose a date."}


@pytest.mark.parametrize("repeat", [{"kind": "weekly"}, {"kind": "weekly", "days": []}, {"kind": "weekly", "days": "sun"}])
def test_a_weekly_reminder_needs_at_least_one_day(repeat):
    assert problems(changed(morning_pills(), repeat=repeat)) == {"repeat": "Choose at least one day."}


@pytest.mark.parametrize("days", [["sunday"], ["sun", "sun"], ["sun", 3], ["SUN"]])
def test_the_days_must_be_days_of_the_week_each_once(days):
    assert problems(changed(morning_pills(), repeat={"kind": "weekly", "days": days})) == {
        "repeat": "Choose days of the week, each once."
    }


def test_all_seven_days_are_fine():
    assert problems(changed(morning_pills(), repeat={"kind": "weekly", "days": list(CATALOG.day_ids)})) == {}


# --- The icon, and the reminder as a whole ---------------------------------------------------------

@pytest.mark.parametrize("icon", ["", "rocket", None, 3])
def test_the_icon_must_be_one_of_the_catalog(icon):
    assert problems(changed(morning_pills(), icon=icon)) == {"icon": "Choose one of the icons."}


@pytest.mark.parametrize("not_a_reminder", [None, "Morning pills", [], 5])
def test_something_that_is_not_a_reminder_is_refused(not_a_reminder):
    assert "text" in problems(not_a_reminder)


def test_a_field_that_a_reminder_does_not_have_is_refused():
    assert problems(changed(morning_pills(), id="mine", volume=11)) == {
        "text": "A reminder has no field called id, volume."
    }


def test_every_problem_is_told_by_its_field_at_once():
    assert problems({"text": "", "time": "soon", "repeat": {"kind": "weekly", "days": []}, "icon": "rocket"}) == {
        "text": "Write what to remember.",
        "time": "Choose a time.",
        "repeat": "Choose at least one day.",
        "icon": "Choose one of the icons.",
    }


def test_an_empty_reminder_has_a_problem_in_every_field():
    assert set(problems({})) == {"text", "time", "repeat", "icon"}


# --- A one-time reminder whose time has passed -----------------------------------------------------

NOW = moment("2026-12-02 11:00:40")


def one_time(date, time):
    return {"text": "Call the clinic", "time": time, "repeat": {"kind": "once", "date": date}, "icon": "phone"}


@pytest.mark.parametrize("date, time, passed", [
    (WEDNESDAY, "09:00", True),       # earlier today
    (WEDNESDAY, "10:59", True),
    (WEDNESDAY, "11:00", False),      # this very minute: not too late
    (WEDNESDAY, "11:01", False),
    ("2026-12-01", "23:59", True),    # yesterday
    ("2026-12-03", "00:00", False),   # tomorrow
    ("2025-12-03", "12:00", True),    # a year ago
])
def test_which_one_time_reminders_have_already_passed(date, time, passed):
    assert has_already_passed(one_time(date, time), NOW) is passed


def test_a_reminder_that_repeats_has_never_passed():
    assert has_already_passed(morning_pills(), NOW) is False          # 08:00, every day
    assert has_already_passed(take_out_the_bins(), NOW) is False


def test_a_new_one_time_reminder_in_the_past_is_refused_next_to_its_time():
    assert problems_of_new_reminder(one_time(WEDNESDAY, "09:00"), CATALOG, NOW) == {
        "time": "This time has already passed."
    }


def test_a_new_one_time_reminder_still_to_come_is_accepted():
    assert problems_of_new_reminder(one_time(WEDNESDAY, "17:00"), CATALOG, NOW) == {}


def test_a_new_repeating_reminder_is_accepted_whatever_the_hour():
    assert problems_of_new_reminder(morning_pills(), CATALOG, NOW) == {}


def test_a_new_reminder_with_other_problems_is_told_those():
    assert problems_of_new_reminder(changed(one_time(WEDNESDAY, "09:00"), text=""), CATALOG, NOW) == {
        "text": "Write what to remember."
    }


# --- Changing a reminder that exists ---------------------------------------------------------------

def changed_problems(reminder, as_it_was):
    return problems_of_changed_reminder(reminder, CATALOG, NOW, as_it_was)


def test_a_passed_one_time_reminder_may_be_changed_while_its_moment_stays_as_it_was():
    as_it_was = one_time(WEDNESDAY, "09:00")                 # NOW is 11:00 on that day
    assert changed_problems({**as_it_was, "text": "Call the dentist", "icon": "calendar"}, as_it_was) == {}


def test_moving_it_to_another_passed_moment_is_refused():
    as_it_was = one_time(WEDNESDAY, "09:00")
    assert changed_problems(one_time(WEDNESDAY, "10:00"), as_it_was) == {"time": "This time has already passed."}
    assert changed_problems(one_time("2026-12-01", "09:00"), as_it_was) == {"time": "This time has already passed."}


def test_a_repeating_reminder_cannot_be_changed_into_a_passed_one_time_reminder():
    assert changed_problems(one_time(WEDNESDAY, "08:00"), morning_pills()) == {"time": "This time has already passed."}


def test_a_change_is_checked_by_the_usual_rules_too():
    as_it_was = one_time(WEDNESDAY, "09:00")
    assert changed_problems({**as_it_was, "text": ""}, as_it_was) == {"text": "Write what to remember."}
    assert changed_problems(None, as_it_was) != {}


def test_a_change_to_a_moment_still_to_come_is_accepted():
    assert changed_problems(one_time(WEDNESDAY, "17:00"), one_time(WEDNESDAY, "09:00")) == {}
    assert changed_problems({**morning_pills(), "time": "07:00"}, morning_pills()) == {}


# --- The tidy form ---------------------------------------------------------------------------------

def test_tidying_takes_the_spaces_off_the_text():
    assert tidied(changed(morning_pills(), text="  Morning pills "), CATALOG)["text"] == "Morning pills"


def test_tidying_puts_the_days_in_the_order_of_the_week():
    reminder = changed(morning_pills(), repeat={"kind": "weekly", "days": ["thu", "sat", "sun", "wed"]})
    assert tidied(reminder, CATALOG)["repeat"] == {"kind": "weekly", "days": ["sun", "wed", "thu", "sat"]}


def test_tidying_leaves_a_tidy_reminder_as_it_is_and_does_not_touch_what_it_was_given():
    reminder = water_the_plants()
    assert tidied(reminder, CATALOG) == water_the_plants()
    assert tidied(reminder, CATALOG) is not reminder
    assert reminder == water_the_plants()


def test_date_of_reads_a_date_and_refuses_what_is_not_one():
    assert date_of("2026-12-09").day == 9
    assert date_of("2026-13-01") is None
