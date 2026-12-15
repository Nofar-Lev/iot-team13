"""The reminders card of the home page, in a real browser, as a laptop and as a phone.

The server's device clock is set by the test: Wednesday, 2 December 2026, at 12:15, the
moment the mock-ups show.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import COMMON_PHONE, SMALL_PHONE, upright  # noqa: E402
from reminder_helpers import (  # noqa: E402
    add_in_the_morning, add_the_reminders_of_the_mockups, dentist, evening_pills, lines_of, morning_pills,
    take_out_the_bins, water_the_plants,
)

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}
SMALLEST_FINGER_TARGET = 44

TODAY = "#reminders-today .reminder"
OTHER_DAYS = "#reminders-other-days .reminder"
FOLD = "#other-days-fold"


def open_home(open_page, viewport=LAPTOP, as_phone=False, prepare=None):
    home = open_page("/", viewport, as_phone=as_phone, prepare=prepare)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state]")
    return home


def lines(page, selector):
    """What each line of a list says, as one text per line with single spaces."""
    return lines_of(page, selector)


# --- Today ---------------------------------------------------------------------------------------

def test_the_card_shows_todays_items_earliest_first(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)

    expect(home.locator("#reminders-card .card__title")).to_have_text("Reminders")
    expect(home.locator("#reminders-summary")).to_have_text("Today: 3 still to come")
    assert lines(home, TODAY) == [
        "08:00 Morning pills",          # their time has passed, and no device ever had them:
        "10:30 Call the clinic",        # no label, and the dark red mark (tested further down)
        "13:00 Lunch",
        "17:00 Water the plants",
        "21:00 Evening pills",
    ]


def test_with_no_device_an_item_whose_time_passed_is_marked_as_too_late_and_keeps_its_picture(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)

    pictures = home.locator(TODAY).evaluate_all("rows => rows.map(row => row.dataset.picture)")
    # No device ever had these, so the two whose time has passed keep their own pictures.
    assert pictures == ["reminder_icon_pill", "reminder_icon_phone", "reminder_icon_meal", "reminder_icon_water", "reminder_icon_pill"]
    too_late = home.locator(TODAY).evaluate_all("rows => rows.map(row => row.dataset.tooLateForDevice === 'true')")
    assert too_late == [True, True, False, False, False]
    statuses = home.locator(TODAY).evaluate_all("rows => rows.map(row => row.dataset.status)")
    assert statuses == ["unknown", "unknown", "waiting", "waiting", "waiting"]
    # Every line really has a drawing at its start, of a size that can be seen. (The small
    # mark inside the "Unknown" label is another thing, and is not counted here.)
    for picture in home.locator(f"{TODAY} .reminder__open > .icon svg").all():
        assert picture.bounding_box()["width"] >= 16


def test_the_card_is_no_longer_a_sample(open_page, server):
    home = open_home(open_page)
    card = home.locator("#reminders-card")
    expect(card.locator(".sample-label")).to_have_count(0)
    expect(card).not_to_have_class("card card--sample")
    # The box for typing or saying a reminder still is one.
    expect(home.locator("#assistant-card .sample-label")).to_have_count(1)


# --- With little or nothing to show -----------------------------------------------------------------

def test_with_no_reminders_the_card_says_so_and_shows_no_lists(open_page, server):
    home = open_home(open_page)
    expect(home.locator("#reminders-summary")).to_have_text("No reminders yet.")
    expect(home.locator("#reminders-today")).to_be_hidden()
    expect(home.locator(FOLD)).to_be_hidden()
    expect(home.locator("#reminders-other-days")).to_be_hidden()


def test_with_reminders_but_none_today_the_card_says_nothing_for_today(open_page, server):
    server.add_reminder(take_out_the_bins())         # Monday and Thursday
    server.add_reminder(dentist())
    home = open_home(open_page)
    expect(home.locator("#reminders-summary")).to_have_text("Nothing for today.")
    expect(home.locator("#reminders-today")).to_be_hidden()
    expect(home.locator(FOLD)).to_have_text("On other days(2)")


def test_when_everything_of_today_has_passed(open_page, server):
    add_in_the_morning(server, morning_pills())
    home = open_home(open_page)
    expect(home.locator("#reminders-summary")).to_have_text("Today: nothing more to come")


# --- The other days ----------------------------------------------------------------------------------

def test_the_other_days_are_folded_shut_with_their_count(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)

    fold = home.locator(FOLD)
    expect(fold).to_be_visible()
    expect(fold).to_have_text("On other days(7)")
    expect(fold).to_have_attribute("aria-expanded", "false")
    expect(home.locator("#reminders-other-days")).to_be_hidden()


def test_unfolded_they_say_when_each_comes_up_the_soonest_first(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(FOLD)

    expect(home.locator(FOLD)).to_have_attribute("aria-expanded", "true")
    assert lines(home, OTHER_DAYS) == [
        "Morning pills Every day at 08:00",
        "Lunch Every day at 13:00",
        "Water the plants Every Sun, Wed, Thu and Sat at 17:00",
        "Take out the bins Every Monday and Thursday at 19:00",
        "Evening pills Every day at 21:00",
        "Call grandma Every Friday at 11:00",
        "Dentist On 9 December at 14:30",
    ]


def test_a_one_time_reminder_of_today_is_in_today_only(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(FOLD)
    assert "Call the clinic" in " ".join(lines(home, TODAY))
    assert "Call the clinic" not in " ".join(lines(home, OTHER_DAYS))


def test_a_second_press_folds_them_shut_again(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(FOLD)
    expect(home.locator("#reminders-other-days")).to_be_visible()
    home.click(FOLD)
    expect(home.locator("#reminders-other-days")).to_be_hidden()
    expect(home.locator(FOLD)).to_have_attribute("aria-expanded", "false")


def test_the_fold_works_from_the_keyboard(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.locator(FOLD).focus()
    home.keyboard.press("Enter")
    expect(home.locator("#reminders-other-days")).to_be_visible()


# --- What a reminder's text may do to the page -------------------------------------------------------

def test_a_text_is_shown_as_it_was_typed_and_never_as_part_of_the_page(open_page, server):
    typed = "<b>Pills</b> & <i>x</i>"
    server.add_reminder({**evening_pills(), "text": typed})
    home = open_home(open_page)
    expect(home.locator(f"{TODAY} .reminder__text")).to_have_text(typed)
    expect(home.locator("#reminders-card b, #reminders-card img")).to_have_count(0)


@pytest.mark.parametrize("text", ["W" * 25, "Take the blue pill at ten"], ids=["one long word", "twenty-five characters"])
@pytest.mark.parametrize("viewport, as_phone", [(LAPTOP, False), (upright(SMALL_PHONE), True)], ids=["laptop", "small phone"])
def test_the_longest_text_stays_inside_the_card(open_page, server, text, viewport, as_phone):
    assert len(text) == 25
    server.add_reminder({**morning_pills(), "text": text})                                   # its time has passed
    server.add_reminder({**water_the_plants(), "text": text, "repeat": {"kind": "weekly", "days": ["sun", "mon", "tue", "wed", "thu", "fri"]}})
    home = open_home(open_page, viewport, as_phone=as_phone)
    home.click(FOLD)

    card = home.locator("#reminders-card").bounding_box()
    for part in home.locator("#reminders-card .reminder__open > *").all():
        box = part.bounding_box()
        assert box["x"] >= card["x"] and box["x"] + box["width"] <= card["x"] + card["width"] + 0.5, part.inner_text()
    # And the page did not grow sideways.
    assert home.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    # Nothing was cut off: the whole text is there to read.
    assert home.locator(f"{TODAY} .reminder__text").first.inner_text() == text


# --- On a phone --------------------------------------------------------------------------------------

def test_on_a_phone_a_line_of_the_other_days_takes_two_lines(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    home.locator(FOLD).tap()

    row = home.locator(OTHER_DAYS).nth(2)        # Water the plants, with the longest "when"
    text, when = row.locator(".reminder__text").bounding_box(), row.locator(".reminder__when").bounding_box()
    assert when["y"] >= text["y"] + text["height"] - 1          # under the text
    assert when["x"] == pytest.approx(text["x"], abs=1)         # and starting where the text starts


def test_on_a_laptop_a_line_of_the_other_days_is_one_line(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    home.click(FOLD)

    row = home.locator(OTHER_DAYS).nth(2)
    text, when = row.locator(".reminder__text").bounding_box(), row.locator(".reminder__when").bounding_box()
    assert when["x"] > text["x"]
    assert abs((when["y"] + when["height"] / 2) - (text["y"] + text["height"] / 2)) <= 2


def test_on_a_phone_the_fold_is_large_enough_for_a_finger(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page, upright(COMMON_PHONE), as_phone=True)
    assert home.locator(FOLD).bounding_box()["height"] >= SMALLEST_FINGER_TARGET


# --- The card keeps itself up to date ----------------------------------------------------------------

def with_a_clock_the_test_moves(page):
    """Let the test move the page's own clock forward, to when the page next asks the server."""
    page.clock.install()


def test_an_item_turns_to_unknown_by_itself_when_its_time_has_passed(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page, prepare=with_a_clock_the_test_moves)
    lunch = home.locator(TODAY).nth(2)
    expect(lunch).to_have_attribute("data-status", "waiting")

    server.set_device_time("2026-12-02 13:01:00")           # lunch was at 13:00
    home.clock.fast_forward("46:00")                         # 12:15 to 13:01
    expect(lunch).to_have_attribute("data-status", "unknown")
    expect(lunch).to_have_attribute("data-too-late-for-device", "true")   # no device ever had it
    expect(home.locator("#reminders-summary")).to_have_text("Today: 2 still to come")


def test_at_midnight_the_list_starts_fresh_by_itself(open_page, server):
    add_the_reminders_of_the_mockups(server)
    server.set_device_time("2026-12-02 22:00")
    home = open_home(open_page, prepare=with_a_clock_the_test_moves)
    expect(home.locator("#reminders-summary")).to_have_text("Today: nothing more to come")

    server.set_device_time("2026-12-03 00:00:05")
    home.clock.fast_forward("02:00:10")
    expect(home.locator("#reminders-card")).to_have_attribute("data-date", "2026-12-03")
    assert lines(home, TODAY) == [
        "08:00 Morning pills",
        "13:00 Lunch",
        "17:00 Water the plants",
        "19:00 Take out the bins",        # Thursday is one of its days
        "21:00 Evening pills",
    ]
    expect(home.locator("#reminders-summary")).to_have_text("Today: 5 still to come")


def test_the_other_days_stay_unfolded_when_the_card_refreshes_itself(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page, prepare=with_a_clock_the_test_moves)
    home.click(FOLD)

    server.set_device_time("2026-12-02 13:01:00")
    home.clock.fast_forward("46:00")
    expect(home.locator(TODAY).nth(2)).to_have_attribute("data-status", "unknown")
    expect(home.locator("#reminders-other-days")).to_be_visible()


def test_a_page_that_comes_back_to_the_front_asks_at_once(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page)
    server.set_device_time("2026-12-02 13:01:00")
    # What a phone's browser tells a page when it is looked at again.
    home.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(home.locator(TODAY).nth(2)).to_have_attribute("data-status", "unknown")


# --- When the server cannot be reached ----------------------------------------------------------------

def test_a_card_that_cannot_load_says_so_and_the_rest_of_the_page_works(open_page, server):
    add_the_reminders_of_the_mockups(server)

    def lose_the_reminders(page):
        page.clock.install()
        page.route("**/api/reminders", lambda route: route.abort())

    home = open_page("/", LAPTOP, prepare=lose_the_reminders)
    home.wait_for_selector("body[data-ready]")
    expect(home.locator("#reminders-card")).to_have_attribute("data-state", "not-loaded")
    expect(home.locator("#reminders-summary")).to_have_text("The reminders could not be loaded. Trying again.")
    expect(home.locator("#display-preview .display-frame")).to_be_visible()

    # It tries again by itself, and shows the lists when the server answers.
    home.unroute("**/api/reminders")
    home.clock.fast_forward("00:20")
    expect(home.locator("#reminders-summary")).to_have_text("Today: 3 still to come")
    expect(home.locator(TODAY)).to_have_count(5)


def test_a_card_that_loses_the_server_later_keeps_what_it_shows(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_home(open_page, prepare=with_a_clock_the_test_moves)

    home.route("**/api/reminders", lambda route: route.abort())
    home.clock.fast_forward("46:00")
    home.wait_for_timeout(300)
    expect(home.locator("#reminders-summary")).to_have_text("Today: 3 still to come")
    expect(home.locator(TODAY)).to_have_count(5)
