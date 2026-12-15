"""The reminders widget of the display shows today's real items: on the device page, in the
home page's picture of the display, and in both editors. In a real browser.

The widget is on the second screen of the layout the app starts with. The server's display
clock is set by the test: Wednesday, 2 December 2026, at 12:15.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import COMMON_PHONE, eventually, sideways  # noqa: E402
from reminder_helpers import add_the_reminders_of_the_mockups, evening_pills, lines_of, tea  # noqa: E402

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}
DEVICE_WINDOW = {"width": 800, "height": 360}

WIDGET = ".display__widgets .widget--reminders"
ROWS = f"{WIDGET} .reminders__row"

EXAMPLE_ITEMS = ["08:00 Morning pills", "10:30 Call the clinic", "13:00 Lunch", "17:00 Water the plants", "21:00 Evening pills"]
THE_MOCKUPS_TODAY = EXAMPLE_ITEMS       # the mock-ups' reminders give the same five lines; what differs is what became of them


def rows(page, widget=WIDGET):
    return lines_of(page, f"{widget} .reminders__row")


def statuses(page, widget=WIDGET):
    return page.locator(f"{widget} .reminders__row").evaluate_all(
        "rows => rows.map(row => [...row.classList].find(name => name.startsWith('reminders__row--')).split('--')[1])"
    )


def open_device(open_page):
    device = open_page("/device", DEVICE_WINDOW)
    device.wait_for_selector(".display .widget")
    device.keyboard.press("ArrowRight")              # the second screen, where the widget is
    expect(device.locator("body")).to_have_attribute("data-screen", "1")
    expect(device.locator(f"{WIDGET} .reminders")).to_have_attribute("data-state", "shown")
    return device


# --- On the device page ---------------------------------------------------------------------------

def test_the_device_shows_todays_real_items_with_what_became_of_them(open_page, server):
    add_the_reminders_of_the_mockups(server)
    device = open_device(open_page)

    assert rows(device) == THE_MOCKUPS_TODAY
    # The page plays a device that nobody touches: what has passed, it reports as missed.
    eventually(lambda: statuses(device) == ["missed", "missed", "waiting", "waiting", "waiting"])
    expect(device.locator(f"{WIDGET} .reminders__title")).to_have_text("Today")
    expect(device.locator(f"{WIDGET} .reminders__count")).to_have_text("3 to come")


def test_a_row_shows_the_mark_of_what_became_of_it_or_the_picture_of_its_reminder(open_page, server):
    add_the_reminders_of_the_mockups(server)
    device = open_device(open_page)
    eventually(lambda: statuses(device)[:2] == ["missed", "missed"])
    pictures = device.locator(ROWS).evaluate_all("rows => rows.map(row => row.dataset.picture)")
    assert pictures == ["reminder_missed", "reminder_missed", "reminder_icon_meal", "reminder_icon_water", "reminder_icon_pill"]
    for drawing in device.locator(f"{ROWS} .icon svg").all():
        assert drawing.bounding_box()["width"] > 5


def test_a_day_with_nothing_on_it_says_so(open_page, server):
    device = open_device(open_page)
    expect(device.locator(f"{WIDGET} .reminders__nothing")).to_have_text("Nothing for today")
    expect(device.locator(ROWS)).to_have_count(0)
    expect(device.locator(f"{WIDGET} .reminders__count")).to_have_text("")


def test_the_example_items_are_no_longer_what_the_display_shows(open_page, server):
    server.add_reminder(evening_pills())
    device = open_device(open_page)
    assert rows(device) == ["21:00 Evening pills"]
    expect(device.locator(f"{WIDGET} .reminders__row--done")).to_have_count(0)     # the example had two "done"


def test_the_device_follows_every_change_at_once(open_page, server):
    device = open_device(open_page)
    expect(device.locator(ROWS)).to_have_count(0)

    added = server.add_reminder(evening_pills())
    expect(device.locator(ROWS)).to_have_count(1, timeout=900)       # sooner than the clock's next tick could explain
    assert rows(device) == ["21:00 Evening pills"]
    expect(device.locator("body")).to_have_attribute("data-reminders-revision", "1")

    server.add_reminder(tea())
    expect(device.locator(ROWS)).to_have_count(2)
    assert rows(device) == ["16:00 Tea", "21:00 Evening pills"]
    expect(device.locator(f"{WIDGET} .reminders__count")).to_have_text("2 to come")
    assert added["text"] in rows(device)[1]


def test_the_widget_does_not_wait_for_the_clocks_next_tick(open_page, server):
    # The widget also looks at its list once a second, with the clock. Here the page's clock is
    # stopped, so that nothing ticks: the new row can only come from being told at once.
    import datetime

    device = open_page("/device", DEVICE_WINDOW, prepare=lambda page: page.clock.install())
    device.wait_for_selector(".display .widget")
    device.keyboard.press("ArrowRight")
    expect(device.locator(f"{WIDGET} .reminders")).to_have_attribute("data-state", "shown")
    device.clock.pause_at(datetime.datetime.now() + datetime.timedelta(seconds=2))

    server.add_reminder(evening_pills())
    expect(device.locator(ROWS)).to_have_count(1)
    assert rows(device) == ["21:00 Evening pills"]


def test_an_item_turns_to_missed_on_the_device_page_when_its_time_has_passed(open_page, server):
    add_the_reminders_of_the_mockups(server)
    device = open_device(open_page)
    assert statuses(device)[2] == "waiting"          # lunch, at 13:00

    server.set_device_time("2026-12-02 13:01")
    device.evaluate("document.dispatchEvent(new Event('visibilitychange'))")      # the page is looked at again
    expect(device.locator(f"{WIDGET} .reminders__count")).to_have_text("2 to come")
    eventually(lambda: statuses(device) == ["missed", "missed", "missed", "waiting", "waiting"])


def test_on_a_day_with_more_items_than_rows_the_ones_to_come_are_shown(open_page, server):
    add_the_reminders_of_the_mockups(server)         # five today, three of them to come
    for text, time in (("Tea", "15:00"), ("Walk", "18:00"), ("Read", "22:00")):
        server.add_reminder({**evening_pills(), "text": text, "time": time})
    device = open_device(open_page)

    expect(device.locator(ROWS)).to_have_count(5)
    assert rows(device) == ["13:00 Lunch", "15:00 Tea", "17:00 Water the plants", "18:00 Walk", "21:00 Evening pills"]
    expect(device.locator(f"{WIDGET} .reminders__count")).to_have_text("6 to come")       # all of them, also the one with no row


def test_an_ordinary_text_of_the_full_length_fits_a_line_of_the_widget(open_page, server):
    server.add_reminder({**evening_pills(), "text": "Take the blue pill at ten"})                 # 25 characters
    device = open_device(open_page)
    text = device.locator(f"{ROWS} .reminders__text")
    expect(text).to_have_text("Take the blue pill at ten")
    # Nothing of it is cut off: the text needs no more room than it has.
    assert text.evaluate("element => element.scrollWidth <= element.clientWidth")


def test_a_long_text_is_cut_at_the_widgets_edge_and_never_sticks_out(open_page, server):
    server.add_reminder({**evening_pills(), "text": "W" * 25})        # the widest text there can be
    server.add_reminder({**evening_pills(), "text": "<b>bold</b> & <i>no</i>", "time": "20:00"})
    device = open_device(open_page)

    widget = device.locator(WIDGET).bounding_box()
    for text in device.locator(f"{ROWS} .reminders__text").all():
        box = text.bounding_box()
        assert box["x"] + box["width"] <= widget["x"] + widget["width"]
    # Typed text is shown as text, never as part of the page.
    expect(device.locator(f"{ROWS} .reminders__text").first).to_have_text("<b>bold</b> & <i>no</i>")
    expect(device.locator(f"{WIDGET} b, {WIDGET} i")).to_have_count(0)


def test_the_device_keeps_what_it_shows_when_the_server_is_gone_and_catches_up_when_it_is_back(open_page, server):
    server.add_reminder(evening_pills())
    device = open_device(open_page)
    assert rows(device) == ["21:00 Evening pills"]

    server.stop()
    expect(device.locator(".connection-icon")).to_have_attribute("data-connected", "false", timeout=15000)
    assert rows(device) == ["21:00 Evening pills"]

    server.start()
    server.add_reminder({**evening_pills(), "text": "Tea", "time": "16:00"})
    expect(device.locator(ROWS)).to_have_count(2, timeout=15000)
    assert rows(device) == ["16:00 Tea", "21:00 Evening pills"]


# --- In the home page's picture of the display --------------------------------------------------------

def test_the_home_pages_picture_of_the_display_shows_the_real_items_and_follows_them(open_page, server):
    add_the_reminders_of_the_mockups(server)
    home = open_page("/", LAPTOP)
    home.wait_for_selector("body[data-ready]")
    home.click("#display-screens [aria-label='Next screen']")

    picture = "#display-preview .widget--reminders"
    expect(home.locator(f"{picture} .reminders__row")).to_have_count(5)
    assert rows(home, picture) == THE_MOCKUPS_TODAY
    assert statuses(home, picture) == ["unknown", "unknown", "waiting", "waiting", "waiting"]

    # The card next to it and the picture change together.
    home.locator("#reminders-today .reminder", has_text="Morning pills").locator(".reminder__x").click()
    expect(home.locator(f"{picture} .reminders__row")).to_have_count(4)
    expect(home.locator("#reminders-today .reminder")).to_have_count(4)
    assert "08:00 Morning pills" not in rows(home, picture)


def test_the_home_page_asks_the_server_once_for_the_card_and_the_picture_together(open_page, server):
    add_the_reminders_of_the_mockups(server)
    asked = []

    def count(page):
        page.on("request", lambda request: asked.append(request.url) if request.url.endswith("/api/reminders") else None)

    home = open_page("/", LAPTOP, prepare=count)
    home.wait_for_selector("#reminders-card[data-state=shown]")
    home.wait_for_timeout(700)                       # the live channel connects, and says hello
    # Once when the page opens, and once more when its live channel connects.
    assert len(asked) == 2


# --- In the editors -----------------------------------------------------------------------------------

def test_the_desktop_editor_shows_the_real_items_on_the_display_and_example_items_in_its_list(open_page, server):
    server.add_reminder(evening_pills())
    editor = open_page("/editor", LAPTOP)
    editor.wait_for_selector("body[data-ready]")
    editor.click("#screens-bar [aria-label='Next screen']")

    on_the_display = ".editor__stage .widget--reminders"
    expect(editor.locator(f"{on_the_display} .reminders__row")).to_have_count(1)
    assert rows(editor, on_the_display) == ["21:00 Evening pills"]

    # The small picture of the widget in the list of widgets is a sample: it shows the example.
    in_the_list = '.palette-entry[data-widget-type="reminders"] .widget--reminders'
    assert rows(editor, in_the_list) == EXAMPLE_ITEMS

    # A reminder added elsewhere while the editor is open appears on its display too.
    server.add_reminder(tea())
    expect(editor.locator(f"{on_the_display} .reminders__row")).to_have_count(2)
    assert rows(editor, on_the_display) == ["16:00 Tea", "21:00 Evening pills"]


def test_the_phone_editor_shows_the_real_items_in_its_preview(open_page, server):
    server.add_reminder(evening_pills())
    editor = open_page("/editor", sideways(COMMON_PHONE), as_phone=True)
    editor.wait_for_selector("body[data-ready]")
    editor.locator("#open-editor-button").tap()
    expect(editor.locator("#editing-screen")).to_be_visible()
    editor.locator("#next-screen-button").tap()
    expect(editor.locator("body")).to_have_attribute("data-screen", "1")

    in_the_preview = ".preview .widget--reminders"
    expect(editor.locator(f"{in_the_preview} .reminders__row")).to_have_count(1)
    assert rows(editor, in_the_preview) == ["21:00 Evening pills"]

    server.add_reminder(tea())
    expect(editor.locator(f"{in_the_preview} .reminders__row")).to_have_count(2)
