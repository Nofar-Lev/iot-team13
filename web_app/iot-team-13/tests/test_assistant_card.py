"""The box "Tell it what to remember" of the home page, in a real browser.

The server's device clock is set by the test: Wednesday, 2 December 2026, at 12:15.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect  # noqa: E402

from browser_fixtures import SMALL_PHONE, upright  # noqa: E402

pytestmark = pytest.mark.device_time("2026-12-02 12:15")

LAPTOP = {"width": 1280, "height": 720}
SMALLEST_FINGER_TARGET = 44
CONVERSATION = "#assistant-conversation"
MESSAGE = ".assistant-conversation__message"
YES, NO, CANCEL = '[data-answer="yes"]', '[data-answer="no"]', '[data-answer="cancel"]'
ADD_PILLS = "Add reminder: Take my pills, once, today at 21:00?"


def open_home(open_page, viewport=LAPTOP, as_phone=False):
    home = open_page("/", viewport, as_phone=as_phone)
    home.wait_for_selector("body[data-ready]")
    home.wait_for_selector("#reminders-card[data-state]")
    # The box has asked the server what is going on, once the live channel connected.
    home.wait_for_selector(f"{CONVERSATION}[data-stage]", state="attached")
    return home


def say(page, text):
    page.fill("#assistant-input", text)
    page.press("#assistant-input", "Enter")


def test_a_sentence_and_yes_add_a_reminder_that_shows_at_once(open_page):
    home = open_home(open_page)
    expect(home.locator(CONVERSATION)).to_be_hidden()

    home.fill("#assistant-input", "remind me to take my pills at nine")
    home.click("#assistant-send-button")
    expect(home.locator(MESSAGE)).to_have_text(ADD_PILLS)
    expect(home.locator(".assistant-conversation__heard")).to_have_text("You said: remind me to take my pills at nine")
    expect(home.locator(".assistant-conversation__seconds")).to_contain_text("seconds left")
    expect(home.locator("#assistant-input")).to_have_value("")
    expect(home.locator("#reminders-today .reminder")).to_have_count(0)

    home.click(YES)
    expect(home.locator(MESSAGE)).to_have_text("Added ✓")
    expect(home.locator("#reminders-today .reminder")).to_contain_text("Take my pills")


def test_no_adds_nothing(open_page):
    home = open_home(open_page)
    say(home, "remind me to take my pills at nine")
    home.click(NO)
    expect(home.locator(MESSAGE)).to_have_text("Cancelled")
    expect(home.locator("#reminders-today .reminder")).to_have_count(0)


def test_a_missing_detail_is_asked_for_and_yes_may_be_typed(open_page):
    home = open_home(open_page)
    say(home, "remind me to take my pills")
    expect(home.locator(MESSAGE)).to_have_text("At what time?")
    say(home, "at nine")
    expect(home.locator(MESSAGE)).to_have_text(ADD_PILLS)
    say(home, "Yes")
    expect(home.locator(MESSAGE)).to_have_text("Added ✓")


def test_a_question_can_be_cancelled(open_page):
    home = open_home(open_page)
    say(home, "remind me to take my pills")
    home.click(CANCEL)
    expect(home.locator(MESSAGE)).to_have_text("Cancelled")


def test_an_answer_stays_until_done_is_pressed(open_page):
    home = open_home(open_page)
    say(home, "What is the capital of France?")
    home.click('[data-answer="done"]')
    expect(home.locator(CONVERSATION)).to_be_hidden()


def test_a_laptop_and_a_phone_show_the_same_question_and_either_answers(open_page):
    laptop = open_home(open_page)
    phone = open_home(open_page, upright(SMALL_PHONE), as_phone=True)
    say(laptop, "remind me to take my pills at nine")
    expect(phone.locator(MESSAGE)).to_have_text(ADD_PILLS)

    for button in (YES, NO):
        assert phone.locator(button).bounding_box()["height"] >= SMALLEST_FINGER_TARGET
    phone.tap(YES)
    expect(laptop.locator(MESSAGE)).to_have_text("Added ✓")
    expect(laptop.locator(YES)).to_have_count(0)


def test_a_page_opened_later_shows_what_waits_and_not_what_is_over(open_page):
    first = open_home(open_page)
    say(first, "remind me to take my pills at nine")
    expect(first.locator(MESSAGE)).to_have_text(ADD_PILLS)
    expect(open_home(open_page).locator(MESSAGE)).to_have_text(ADD_PILLS)

    first.click(NO)
    expect(first.locator(MESSAGE)).to_have_text("Cancelled")
    expect(open_home(open_page).locator(CONVERSATION)).to_be_hidden()


def test_what_was_typed_stays_when_the_server_cannot_be_reached(open_page, server):
    home = open_home(open_page)
    server.stop()
    say(home, "remind me to take my pills at nine")
    expect(home.locator(".toast")).to_contain_text("could not be reached")
    expect(home.locator("#assistant-input")).to_have_value("remind me to take my pills at nine")


def test_after_the_server_restarts_the_box_works_again(open_page, server):
    """The server's revisions begin again from 0, lower than the one the page had."""
    home = open_home(open_page)
    say(home, "remind me to take my pills at nine")
    home.click(NO)
    expect(home.locator(MESSAGE)).to_have_text("Cancelled")
    server.stop()
    home.wait_for_selector(f'{CONVERSATION}[data-stage="cancelled"]', state="attached")
    server.start()
    home.wait_for_selector(f'{CONVERSATION}[data-stage="idle"]', state="attached", timeout=15000)
    say(home, "remind me to take my pills")
    expect(home.locator(MESSAGE)).to_have_text("At what time?")


# ---- The microphone ----------------------------------------------------------------------------

# Stands in for the browser's speech recognition: it hears what the test says it hears.
A_PRETEND_MICROPHONE = """
  window.webkitSpeechRecognition = class {
    start() { window.microphone = this; setTimeout(() => this.onstart()); }
    stop() { setTimeout(() => this.onend()); }
    abort() { window.wasDropped = true; setTimeout(() => this.onend()); }
    hears(...parts) { this.onresult({ results: parts.map((text) => [{ transcript: text }]) }); }
    fails(error) { this.onerror({ error }); this.onend(); }
  };
  delete window.SpeechRecognition;
"""
MICROPHONE = "#microphone-button"


def open_home_with_a_microphone(open_page):
    home = open_page("/", LAPTOP, prepare=lambda page: page.add_init_script(A_PRETEND_MICROPHONE))
    home.wait_for_selector(f"{CONVERSATION}[data-stage]", state="attached")
    return home


def start_listening(home):
    home.click(MICROPHONE)
    expect(home.locator(MICROPHONE)).to_have_attribute("aria-label", "Stop listening")
    expect(home.locator(CONVERSATION)).to_have_attribute("data-stage", "listening")


def test_what_is_said_shows_as_it_is_said_and_is_sent_when_they_stop(open_page):
    home = open_home_with_a_microphone(open_page)
    other_page = open_home(open_page)
    start_listening(home)
    expect(other_page.locator(MESSAGE)).to_have_text("Listening…")
    home.evaluate("microphone.hears('remind me to take')")
    expect(home.locator("#assistant-input")).to_have_value("remind me to take")
    home.evaluate("microphone.hears('remind me to take my pills at 9 p.m.')")
    home.evaluate("microphone.onend()")
    expect(home.locator(MESSAGE)).to_have_text(ADD_PILLS)
    expect(home.locator(MICROPHONE)).to_have_attribute("aria-label", "Say it")
    expect(home.locator("#assistant-input")).to_have_value("")


def test_a_pause_does_not_cut_the_sentence_off_and_a_silence_ends_it(open_page):
    home = open_home_with_a_microphone(open_page)
    start_listening(home)
    home.evaluate("microphone.hears('remind me to do sport every day')")
    home.wait_for_timeout(1300)   # thinking about the time
    expect(home.locator(CONVERSATION)).to_have_attribute("data-stage", "listening")
    home.evaluate("microphone.hears('remind me to do sport every day', ' at 5:00 a.m.')")
    expect(home.locator("#assistant-input")).to_have_value("remind me to do sport every day at 5:00 a.m.")
    home.wait_for_timeout(1300)   # more than two seconds since the first words, and not since the last
    expect(home.locator(CONVERSATION)).to_have_attribute("data-stage", "listening")
    # And now nothing more is said, and nobody presses anything.
    expect(home.locator(MESSAGE)).to_have_text("Add reminder: Do sport, every day at 05:00?")


def test_a_question_stays_in_sight_and_is_answered_by_voice(open_page):
    home = open_home_with_a_microphone(open_page)
    say(home, "remind me to take my pills")
    expect(home.locator(MESSAGE)).to_have_text("At what time?")
    start_listening(home)
    expect(home.locator(MESSAGE)).to_have_text("At what time?")
    home.evaluate("microphone.hears('at nine')")
    home.click(MICROPHONE)   # a second press: finished speaking
    expect(home.locator(MESSAGE)).to_have_text(ADD_PILLS)


@pytest.mark.parametrize("error, words", [
    ("no-speech", "Nothing was heard"), ("not-allowed", "blocked"), ("audio-capture", "No microphone"),
    ("network", "could not be reached"), ("something-new", "did not work"),
])
def test_a_microphone_that_fails_says_why_and_sends_nothing(open_page, error, words):
    home = open_home_with_a_microphone(open_page)
    home.fill("#assistant-input", "half a sentence")
    start_listening(home)
    home.evaluate("error => microphone.fails(error)", error)
    expect(home.locator(".toast")).to_contain_text(words)
    expect(home.locator(MESSAGE)).to_have_text("Nothing was heard.")
    expect(home.locator("#assistant-input")).to_have_value("half a sentence")   # what was typed is still there


def test_a_sentence_that_is_typed_meanwhile_wins_over_the_microphone(open_page):
    home = open_home_with_a_microphone(open_page)
    start_listening(home)
    home.evaluate("microphone.hears('something else')")
    say(home, "remind me to take my pills at nine")
    expect(home.locator(MESSAGE)).to_have_text(ADD_PILLS)
    assert home.evaluate("window.wasDropped")
    expect(home.locator(MICROPHONE)).to_have_attribute("aria-label", "Say it")


def test_at_an_address_without_https_the_microphone_says_so(open_page):
    home = open_page("/", LAPTOP, prepare=lambda page: page.add_init_script(
        "Object.defineProperty(window, 'isSecureContext', { value: false })"))
    home.wait_for_selector("body[data-ready]")
    home.click(MICROPHONE)
    expect(home.locator(".toast")).to_contain_text("https")


def test_what_looks_like_code_for_a_page_is_shown_as_it_was_typed(open_page):
    home = open_home(open_page)
    say(home, "remind me to <b>stretch</b> at nine")
    expect(home.locator(MESSAGE)).to_contain_text("<b>stretch</b>")


# ---- The page stays with the conversation ----------------------------------------------------------

# A phone held upright, and short: the conversation opens below the edge of its screen.
SHORT_PHONE = {"width": 360, "height": 560}
IN_SIGHT = """() => {
  const box = document.querySelector("#assistant-conversation").getBoundingClientRect();
  return box.height > 0 && box.top >= 0 && box.bottom <= window.innerHeight + 1;
}"""


def put_the_box_at_the_bottom_edge(page):
    """Scrolls so that the box is the last thing in sight: what opens under it is out of sight."""
    page.evaluate("""() => {
      const box = document.querySelector(".assistant-box").getBoundingClientRect();
      window.scrollTo({ top: window.scrollY + box.bottom - window.innerHeight + 4, behavior: "instant" });
    }""")


def test_on_a_phone_the_page_follows_the_conversation_and_stays_with_it(open_page):
    phone = open_home(open_page, SHORT_PHONE, as_phone=True)
    phone.fill("#assistant-input", "remind me to take my pills")
    put_the_box_at_the_bottom_edge(phone)
    phone.keyboard.press("Enter")          # the keyboard does not scroll anything by itself

    expect(phone.locator(MESSAGE)).to_have_text("At what time?")
    phone.wait_for_function(IN_SIGHT)      # the question, and its Cancel button

    phone.fill("#assistant-input", "at nine")
    put_the_box_at_the_bottom_edge(phone)
    phone.keyboard.press("Enter")
    expect(phone.locator(MESSAGE)).to_have_text(ADD_PILLS)
    phone.wait_for_function(IN_SIGHT)      # a longer question, with Yes and No under it

    # After Yes the list of reminders above grows, and pushes the box down the page.
    phone.locator(YES).evaluate("button => button.click()")   # a click that does not scroll by itself
    expect(phone.locator(MESSAGE)).to_have_text("Added ✓")
    expect(phone.locator("#reminders-today .reminder")).to_contain_text("Take my pills")
    phone.wait_for_function(IN_SIGHT)


def test_a_page_that_only_looks_on_is_not_moved(open_page):
    onlooker = open_home(open_page, SHORT_PHONE, as_phone=True)
    laptop = open_home(open_page)
    say(laptop, "remind me to take my pills at nine")
    expect(onlooker.locator(MESSAGE)).to_have_text(ADD_PILLS)
    onlooker.wait_for_timeout(600)         # longer than a smooth scroll takes
    assert onlooker.evaluate("window.scrollY") == 0

