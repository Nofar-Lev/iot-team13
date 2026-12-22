"""What the device cannot show is erased from a box as soon as it is in it. In a real browser.

The boxes are every place where a person types freely: the reminder's text, a widget's text
in the editor (the weather's city), and the assistant's box.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}
DESKTOP = {"width": 1366, "height": 768}
ENGLISH_ONLY = "English letters, numbers and signs only."
HEBREW = "שלום"


# ---- The boxes ---------------------------------------------------------------------------------------

def the_reminders_text(open_page):
    home = open_page("/", LAPTOP)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state=shown]")
    home.click("#add-reminder-button")
    return home, home.locator("#reminder-text"), home.locator("#reminder-problem-text")


def the_assistants_box(open_page):
    home = open_page("/", LAPTOP)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#assistant-conversation[data-stage]", state="attached")
    return home, home.locator("#assistant-input"), home.locator("#assistant-problem")


def the_weathers_city(open_page):
    editor = open_page("/editor", DESKTOP)
    editor.wait_for_selector("body[data-ready]")
    display = editor.locator(".editor__stage .display").bounding_box()
    editor.mouse.click(display["x"] + display["width"] * 1 / 6, display["y"] + display["height"] * 3.5 / 4)   # the weather
    city = editor.locator("#setting-city")
    city.fill("")
    return editor, city, editor.locator('[data-setting-key="city"] .field__problem')


EVERY_BOX = pytest.mark.parametrize("the_box", [the_reminders_text, the_assistants_box, the_weathers_city])


# ---- In every box -------------------------------------------------------------------------------------

@EVERY_BOX
def test_hebrew_is_erased_as_it_is_typed_and_the_box_says_why(open_page, the_box):
    page, box, problem = the_box(open_page)
    expect(problem).to_be_hidden()

    box.press_sequentially(HEBREW)
    expect(box).to_have_value("")
    expect(problem).to_have_text(ENGLISH_ONLY)
    expect(problem).to_be_visible()
    expect(box).to_be_focused()            # the keyboard stays where it was


@EVERY_BOX
def test_the_sentence_goes_away_with_the_next_good_letter(open_page, the_box):
    page, box, problem = the_box(open_page)
    box.press_sequentially(HEBREW)
    expect(problem).to_be_visible()

    box.press_sequentially("Call mom")
    expect(box).to_have_value("Call mom")
    expect(problem).to_be_hidden()


@EVERY_BOX
def test_english_between_hebrew_stays_and_the_cursor_stays_in_its_place(open_page, the_box):
    page, box, problem = the_box(open_page)
    box.press_sequentially("Call now")
    for _ in "now":
        box.press("ArrowLeft")             # the cursor is before "now"
    box.press_sequentially("אמא")
    expect(box).to_have_value("Call now")
    expect(problem).to_be_visible()
    box.press_sequentially("mom ")         # and what is typed next lands where the cursor was
    expect(box).to_have_value("Call mom now")
    expect(problem).to_be_hidden()


@EVERY_BOX
def test_what_is_pasted_is_cleaned_the_same_way(open_page, the_box):
    page, box, problem = the_box(open_page)
    box.focus()
    page.keyboard.insert_text("Take כדורים at 9 📞")     # arrives all at once, as a paste does
    expect(box).to_have_value("Take  at 9 ")
    expect(problem).to_have_text(ENGLISH_ONLY)


@EVERY_BOX
def test_a_phones_curly_apostrophe_becomes_the_plain_one_without_a_word(open_page, the_box):
    page, box, problem = the_box(open_page)
    box.focus()
    page.keyboard.insert_text("Mom\u2019s day")
    expect(box).to_have_value("Mom's day")
    expect(problem).to_be_hidden()


@EVERY_BOX
def test_english_is_left_alone(open_page, the_box):
    page, box, problem = the_box(open_page)
    box.press_sequentially("Pay 50% of #3 (now)!")
    expect(box).to_have_value("Pay 50% of #3 (now)!")
    expect(problem).to_be_hidden()


# A phone's keyboard holds the word that is being typed, and says so with each letter
# ("isComposing"). The box must not be changed in the middle of that.
A_WORD_IN_PROGRESS = """(box) => {
  box.value += "של";
  box.dispatchEvent(new InputEvent("input", { bubbles: true, isComposing: true }));
}"""
THE_WORD_IS_DONE = """(box) => {
  box.dispatchEvent(new CompositionEvent("compositionend", { bubbles: true, data: "של" }));
  // Some browsers send one more "input" after the end of the word.
  box.dispatchEvent(new InputEvent("input", { bubbles: true, isComposing: false }));
}"""


@EVERY_BOX
def test_a_word_that_a_phones_keyboard_is_still_holding_is_erased_when_it_is_done(open_page, the_box):
    page, box, problem = the_box(open_page)
    box.press_sequentially("Call ")

    box.evaluate(A_WORD_IN_PROGRESS)
    expect(box).to_have_value("Call של")   # not touched in the middle of the word
    expect(problem).to_be_hidden()

    box.evaluate(THE_WORD_IS_DONE)
    expect(box).to_have_value("Call ")
    expect(problem).to_have_text(ENGLISH_ONLY)
    expect(problem).to_be_visible()        # and the extra "input" did not take the sentence away


# ---- What each box does with it -------------------------------------------------------------------------

def test_a_reminder_typed_in_hebrew_cannot_be_saved_and_one_in_english_can(open_page, server):
    import json
    import urllib.request

    def reminders():
        with urllib.request.urlopen(f"{server.address}/api/reminders", timeout=2) as answer:
            return [reminder["text"] for reminder in json.load(answer)["reminders"]]

    home, box, problem = the_reminders_text(open_page)
    box.press_sequentially("לקחת כדורים")
    home.select_option("#reminder-hour", "21")
    home.click("#dialog [data-action=save]")
    expect(problem).to_have_text("Write what to remember.")     # the box is empty
    assert reminders() == []

    box.press_sequentially("Take my pills")
    home.click("#dialog [data-action=save]")
    expect(home.locator("#dialog")).to_be_hidden()
    assert reminders() == ["Take my pills"]


def test_the_widget_never_shows_what_was_erased_from_the_city(open_page):
    editor, city, problem = the_weathers_city(open_page)
    shown = editor.locator(".display__widgets .weather__city")

    city.press_sequentially("חיפה")
    expect(shown).to_have_text("Haifa")            # the last good city: the box is empty
    city.press_sequentially("Tel Aviv")
    expect(shown).to_have_text("Tel Aviv")

    # Also while a phone's keyboard holds a Hebrew word: the widget gets what can be shown.
    city.evaluate(A_WORD_IN_PROGRESS)
    expect(city).to_have_value("Tel Avivשל")
    expect(shown).to_have_text("Tel Aviv")

    city.blur()                                    # leaving the box takes the sentence away
    expect(city).to_have_value("Tel Aviv")
    expect(problem).to_be_hidden()


def test_a_sentence_typed_in_hebrew_is_not_sent_to_the_assistant(open_page):
    home, box, problem = the_assistants_box(open_page)
    box.press_sequentially("מה בירת צרפת")
    expect(box).to_have_value("  ")                # only the two spaces are left
    expect(problem).to_have_text(ENGLISH_ONLY)
    box.press("Enter")
    home.wait_for_timeout(300)
    expect(home.locator("#assistant-conversation")).to_be_hidden()
