"""The assistant's addresses, through the whole server, with a clock the test sets.

The pretend moment is Wednesday, 2 December 2026, at 12:15.
"""
import threading
from dataclasses import replace

import pytest
from flask import Flask

from clock_the_test_moves import ClockTheTestMoves
from fake_brain import FakeBrain, recording_of
from reminder_helpers import ClockTheTestSets, evening_pills
from server.app import create_app
from server.assistant_api import create_assistant_api
from server.assistant_brain import Answer, BrainFailed, Command
from server.assistant_commands import Done, Ready
from server.assistant_conversation import AssistantConversation
from server.live_updates import LiveUpdates


@pytest.fixture
def app(config):
    return create_app(config, clock=ClockTheTestSets("2026-12-02 12:15"), brain=FakeBrain())


@pytest.fixture
def client(app):
    return app.test_client()


def say(client, text):
    return client.post("/api/assistant", json={"text": text}).get_json()


def answer(client, yes, conversation):
    return client.post("/api/assistant/answer", json={"yes": yes, "revision": conversation["revision"]})


def texts(client):
    return [reminder["text"] for reminder in client.get("/api/reminders").get_json()["reminders"]]


def speak(client, words):
    return client.post("/api/assistant/sound", data=recording_of(words), content_type="audio/wav")


# ---- A conversation ---------------------------------------------------------------------------

def test_nothing_is_happening_at_first(client):
    assert client.get("/api/assistant").get_json()["stage"] == "idle"


def test_a_sentence_and_a_yes_add_a_real_reminder(client):
    proposed = say(client, "remind me to take my pills at nine")
    assert (proposed["stage"], proposed["message"], proposed["seconds_left"]) == (
        "confirming", "Add reminder: Take my pills, once, today at 21:00?", 30)
    assert texts(client) == []

    done = answer(client, True, proposed)
    assert done.status_code == 200
    assert (done.get_json()["stage"], done.get_json()["show"]) == ("done", "reminders")
    assert texts(client) == ["Take my pills"]


def test_no_saves_nothing(client):
    proposed = say(client, "remind me to take my pills at nine")
    assert answer(client, False, proposed).get_json()["stage"] == "cancelled"
    assert texts(client) == []


def test_the_answer_to_a_question_completes_the_sentence_before_it(client):
    asked = say(client, "remind me to take my pills")
    assert (asked["stage"], asked["message"]) == ("asking", "At what time?")
    assert say(client, "at nine")["message"] == "Add reminder: Take my pills, once, today at 21:00?"


def test_a_broken_rule_is_explained_and_asked_again(client):
    asked = say(client, "remind me to water all of the plants in the garden at nine")
    assert asked["stage"] == "asking" and "25 characters" in asked["message"]
    assert say(client, "water the plants")["stage"] == "confirming"


def test_removing_a_repeating_reminder(client):
    client.post("/api/reminders", json=evening_pills())
    assert say(client, "delete my pills reminder")["stage"] == "asking"
    assert answer(client, True, say(client, "completely")).get_json()["message"] == "Removed ✓"
    assert texts(client) == []


def test_a_reminder_that_does_not_exist(client):
    assert say(client, "delete my gym reminder")["stage"] == "failed"


def test_the_answer_to_a_question_is_shown(client):
    asked = say(client, "What is the capital of France?")
    assert (asked["stage"], asked["message"]) == ("done", "I can't answer questions yet.")


@pytest.mark.parametrize("sentence", ["מה בירת צרפת?", "היי איך הולך?", "Quelle est la capitale de la Corée ?", "hi 🙂"])
def test_a_question_that_is_not_in_english_is_not_answered(client, sentence):
    asked = say(client, sentence)
    assert (asked["stage"], asked["message"]) == ("done", "English only.")
    assert asked["heard"] is None          # and it is not shown: the device has no letters for it


def test_what_was_said_in_english_is_shown_and_a_curly_apostrophe_as_the_plain_one(client):
    assert say(client, "What is the capital of France?")["heard"] == "What is the capital of France?"
    assert say(client, "What\u2019s the capital of France?")["heard"] == "What's the capital of France?"


def test_a_reminder_that_the_ai_wrote_with_a_curly_apostrophe_is_kept_with_the_plain_one(client):
    say(client, "remind me to call Mom\u2019s doctor at nine")
    assert say(client, "yes")["stage"] == "done"
    assert texts(client) == ["Call Mom's doctor"]


def test_a_curly_apostrophe_does_not_make_a_question_foreign(client):
    assert say(client, "What\u2019s the capital of France?")["message"] == "I can't answer questions yet."


def test_a_reminder_asked_for_in_hebrew_keeps_its_time_and_its_text_is_asked_for_again(client):
    asked = say(client, "remind me to לקחת כדורים every day at nine")
    assert (asked["stage"], asked["message"]) == ("asking", "English letters, numbers and signs only. What should it say?")
    assert asked["heard"] is None
    assert say(client, "take my pills")["message"] == "Add reminder: Take my pills, every day at 21:00?"


@pytest.mark.parametrize("word, stage, saved", [
    ("yes", "done", ["Take my pills"]), ("Yes.", "done", ["Take my pills"]), ("no", "cancelled", []),
    ("cancel", "cancelled", []),
])
def test_yes_no_and_cancel_may_be_said_as_a_sentence(client, word, stage, saved):
    say(client, "remind me to take my pills at nine")
    assert say(client, word)["stage"] == stage
    assert texts(client) == saved


@pytest.mark.parametrize("word", ["yes", "Yes.", "no", "No!", "cancel"])
def test_with_no_question_waiting_such_a_word_is_a_sentence_like_any_other(client, word):
    """Nothing is asked, so there is nothing to say yes to: the word goes to the brain, which
    answers it. It is not refused as an answer that came too late, and it changes nothing."""
    sent = client.post("/api/assistant", json={"text": word})
    assert sent.status_code == 200
    answered = sent.get_json()
    assert (answered["stage"], answered["message"]) == ("done", "I can't answer questions yet.")
    assert answered["heard"] == word
    assert texts(client) == []


def test_after_a_question_was_answered_a_second_yes_is_a_sentence_again(client):
    say(client, "remind me to take my pills at nine")
    assert say(client, "yes")["stage"] == "done"
    again = say(client, "yes")                           # the question is over: this "yes" is about nothing
    assert again["message"] == "I can't answer questions yet."
    assert texts(client) == ["Take my pills"]            # and not added twice


def test_cancel_drops_a_question(client):
    say(client, "remind me to take my pills")
    assert say(client, "cancel")["stage"] == "cancelled"


def test_more_than_yes_is_a_sentence_and_not_a_yes(client):
    say(client, "remind me to take my pills at nine")
    say(client, "yes but at ten")
    assert texts(client) == []


def test_the_microphone_is_said_to_be_on_and_off(client):
    assert client.post("/api/assistant/listening", json={"on": True}).get_json()["stage"] == "listening"
    assert client.post("/api/assistant/listening", json={"on": False}).get_json()["stage"] == "cancelled"


@pytest.mark.parametrize("body", [None, {}, {"on": "yes"}])
def test_the_microphone_is_on_or_off_and_nothing_else(client, body):
    assert client.post("/api/assistant/listening", json=body).status_code == 400


# ---- Answers that come too late ------------------------------------------------------------------

def test_a_yes_to_a_question_that_was_replaced_is_refused(client):
    old = say(client, "remind me to take my pills at nine")
    new = say(client, "remind me to stretch at ten")
    refused = answer(client, True, old)
    assert refused.status_code == 409
    assert refused.get_json()["conversation"] == new
    assert texts(client) == []


def test_a_typed_yes_to_a_question_that_was_replaced_is_refused(client):
    old = say(client, "remind me to take my pills at nine")
    say(client, "remind me to stretch at ten")
    refused = client.post("/api/assistant", json={"text": "yes", "revision": old["revision"]})
    assert refused.status_code == 409
    assert texts(client) == []


def test_a_second_yes_is_refused_and_adds_nothing(client):
    proposed = say(client, "remind me to take my pills at nine")
    assert [answer(client, True, proposed).status_code for _ in range(2)] == [200, 409]
    assert texts(client) == ["Take my pills"]


def test_yes_pressed_in_several_places_at_the_same_moment_adds_one_reminder(app, client):
    proposed = say(client, "remind me to take my pills at nine")
    together, statuses = threading.Barrier(8), []

    def press_yes():
        together.wait()
        statuses.append(answer(app.test_client(), True, proposed).status_code)

    presses = [threading.Thread(target=press_yes) for _ in range(8)]
    for press in presses:
        press.start()
    for press in presses:
        press.join()
    assert sorted(statuses) == [200] + [409] * 7
    assert texts(client) == ["Take my pills"]


# ---- Requests that make no sense ---------------------------------------------------------------

@pytest.mark.parametrize("body", [None, {}, [], {"text": ""}, {"text": "  "}, {"text": 7}, {"text": "a" * 501},
                                  {"text": "yes", "revision": "2"}])
def test_a_sentence_must_be_a_text(client, body):
    assert client.post("/api/assistant", json=body).status_code == 400
    assert client.get("/api/assistant").get_json()["stage"] == "idle"


@pytest.mark.parametrize("body", [None, {}, {"yes": True}, {"revision": 2}, {"yes": "no", "revision": 2}])
def test_an_answer_must_be_yes_or_no_with_its_revision(client, body):
    say(client, "remind me to take my pills at nine")
    assert client.post("/api/assistant/answer", json=body).status_code == 400
    assert client.get("/api/assistant").get_json()["stage"] == "confirming"


# ---- With a brain, commands and a clock that the test controls -------------------------------------

class PretendBrain:
    """Understands whatever the test says it does."""

    def __init__(self, understand):
        self.understand = understand


class PretendCommands:
    def prepare(self, command):
        return Ready(command, "Do it?")

    def carry_out(self, command):
        return Done("Done", show="reminders")


def small_app(understand, brain=None):
    """A server with nothing but the assistant in it."""
    app, timers, live_updates = Flask(__name__), ClockTheTestMoves(), LiveUpdates()
    app.config["APP_PATH"] = ""
    app.register_blueprint(create_assistant_api(
        PretendCommands(), live_updates, clock=lambda: None, brain=brain or PretendBrain(understand),
        conversation=AssistantConversation(timers)))
    return app.test_client(), timers, live_updates


def test_a_yes_after_30_seconds_is_too_late():
    client, timers, _ = small_app(lambda *_: Command("anything", {}))
    proposed = say(client, "do it")
    timers.advance(30)
    refused = answer(client, True, proposed)
    assert refused.status_code == 409
    assert refused.get_json()["conversation"]["stage"] == "cancelled"


@pytest.mark.parametrize("as_the_ai_wrote_it, as_it_is_shown", [
    ("You write the letter Alef as \u05d0. It is silent.", "You write the letter Alef as . It is silent."),
    ("It\u2019s Paris \u2013 the \u201cCity of Light\u201d.", 'It\'s Paris - the "City of Light".'),
    ("Paris.", "Paris."),
    ("\u05e4\u05e8\u05d9\u05d6", "English only."),          # nothing of it can be shown
])
def test_what_the_ai_answers_is_shown_only_as_far_as_the_device_can_show_it(as_the_ai_wrote_it, as_it_is_shown):
    client, _, _ = small_app(lambda *_: Answer(as_the_ai_wrote_it))
    answered = say(client, "How do I write the letter Alef?")
    assert (answered["stage"], answered["message"]) == ("done", as_it_is_shown)


def test_the_picture_the_ai_chose_is_on_the_reminder_after_the_yes(config):
    # The whole server, with a brain that chooses a picture as the real one does.
    chosen = Command("add_reminder", {"text": "Drink water", "time": "21:00", "icon": "water",
                                      "repeat": {"kind": "once", "date": "2026-12-02"}})
    app = create_app(config, clock=ClockTheTestSets("2026-12-02 12:15"), brain=PretendBrain(lambda *_: chosen))
    client = app.test_client()
    asked = say(client, "remind me to drink water at nine")
    assert asked["message"] == "Add reminder: Drink water, once, today at 21:00?"
    assert say(client, "yes")["stage"] == "done"
    saved = client.get("/api/reminders").get_json()["reminders"]
    assert [(reminder["text"], reminder["icon"]) for reminder in saved] == [("Drink water", "water")]


def test_a_brain_that_fails_does_not_leave_the_card_thinking():
    def fail(*_):
        raise RuntimeError("no internet")
    client, _, _ = small_app(fail)
    assert say(client, "do it")["stage"] == "failed"


def test_a_brain_that_cannot_answer_says_why():
    def fail(*_):
        raise BrainFailed("The limit is used up.")
    client, _, _ = small_app(fail)
    failed = say(client, "do it")
    assert (failed["stage"], failed["message"]) == ("failed", "The limit is used up.")


def test_without_a_key_the_assistant_says_so_and_the_rest_works(config):
    client = create_app(replace(config, gemini_api_key=None)).test_client()
    failed = say(client, "remind me to take my pills at nine")
    assert failed["stage"] == "failed" and "not set up" in failed["message"]
    assert client.get("/api/reminders").status_code == 200


def test_the_key_is_not_shown_where_the_configuration_is_printed(config):
    assert "secret-key" not in repr(replace(config, gemini_api_key="secret-key"))


def test_a_sentence_that_comes_while_the_brain_thinks_replaces_the_first():
    def understand(text, *_):
        if text == "slow":
            assert say(client, "quick")["message"] == "Do it?"   # it does not wait for the slow one
            return Answer("slow")
        return Command("anything", {})
    client, _, _ = small_app(understand)
    assert say(client, "slow")["heard"] == "quick"
    assert client.get("/api/assistant").get_json()["stage"] == "confirming"


def test_every_stage_is_announced_to_the_open_pages():
    client, _, live_updates = small_app(lambda *_: Command("anything", {}))
    page = live_updates.add_listener("home")
    answer(client, True, say(client, "do it"))
    news = [page.next_news(wait_seconds=0.01) for _ in range(3)]
    assert [(name, details["stage"]) for name, details in news] == [
        ("assistant", "thinking"), ("assistant", "confirming"), ("assistant", "done")]


# ---- A sentence spoken to the device ------------------------------------------------------------

def test_a_recording_is_treated_like_the_same_words_typed(client):
    proposed = speak(client, "remind me to take my pills at nine").get_json()
    assert (proposed["stage"], proposed["heard"], proposed["message"]) == (
        "confirming", "remind me to take my pills at nine", "Add reminder: Take my pills, once, today at 21:00?")
    assert texts(client) == []
    answer(client, True, proposed)
    assert texts(client) == ["Take my pills"]


def test_a_question_can_be_answered_with_a_recording(client):
    say(client, "remind me to take my pills")
    client.post("/api/assistant/listening", json={"on": True})
    assert speak(client, "nine").get_json()["message"] == "Add reminder: Take my pills, once, today at 21:00?"


def test_a_recording_drops_a_command_that_waited_for_a_yes(client):
    say(client, "remind me to take my pills at nine")
    assert speak(client, "remind me to walk at ten").get_json()["message"].startswith("Add reminder: Walk")
    assert texts(client) == []


def test_a_recording_that_says_yes_saves_nothing(client):
    say(client, "remind me to take my pills at nine")
    speak(client, "yes")
    assert texts(client) == []


def test_a_recording_that_says_cancel(client):
    say(client, "remind me to take my pills")
    assert speak(client, "Cancel.").get_json()["stage"] == "cancelled"


def test_a_recording_without_words_says_so(client):
    nothing = speak(client, "  ").get_json()
    assert (nothing["stage"], nothing["message"]) == (
        "failed", "I did not hear any words. Nothing was saved. Please try again.")


def test_after_a_recording_without_words_the_question_waits_again(client):
    say(client, "remind me to take my pills")
    assert speak(client, "  ").get_json()["message"] == "At what time?"
    assert say(client, "nine")["stage"] == "confirming"


def test_a_recording_of_15_seconds_is_not_too_large(client):
    fifteen_seconds = "remind me to walk at ten".ljust(15 * 16000 * 2)
    assert speak(client, fifteen_seconds).get_json()["stage"] == "confirming"


def test_a_recording_that_is_too_long_is_refused(client):
    assert speak(client, "a" * (21 * 16000 * 2)).status_code == 413
    assert client.get("/api/assistant").get_json()["stage"] == "idle"


@pytest.mark.parametrize("body", [
    b"", b"not a recording", recording_of(""), recording_of("nine", rate=8000), recording_of("nine", channels=2),
    recording_of("nine")[:20]])
def test_anything_but_a_recording_is_refused(client, body):
    assert client.post("/api/assistant/sound", data=body).status_code == 400
    assert client.get("/api/assistant").get_json()["stage"] == "idle"


def test_the_other_addresses_still_refuse_what_is_very_large(client):
    assert client.post("/api/assistant", json={"text": "a" * 100_000}).status_code == 413


def test_the_page_says_thinking_before_the_words_are_known():
    seen = []

    class Brain(PretendBrain):
        def write_down(self, sound, question):
            seen.append(client.get("/api/assistant").get_json())
            return "what is this"

    def understand(*_):
        seen.append(client.get("/api/assistant").get_json())
        return Answer("A test.")

    client, _, _ = small_app(None, Brain(understand))
    assert speak(client, "x").get_json()["message"] == "A test."
    assert [(now["stage"], now["heard"]) for now in seen] == [("thinking", None), ("thinking", "what is this")]
    assert seen[0]["revision"] < seen[1]["revision"]


def test_a_sentence_that_comes_while_a_recording_is_written_down_replaces_it():
    class Brain(PretendBrain):
        def write_down(self, sound, question):
            say(client, "the new one")
            return "the old one"

    client, _, _ = small_app(None, Brain(lambda text, *_: Answer(text)))
    assert speak(client, "x").get_json()["message"] == "the new one"


@pytest.mark.parametrize("error, message", [
    (BrainFailed("No answer."), "No answer."), (ValueError(), "Something went wrong. Nothing was saved.")])
def test_a_recording_that_cannot_be_written_down_says_why(error, message):
    class Brain(PretendBrain):
        def write_down(self, sound, question):
            raise error

    client, _, _ = small_app(None, Brain(None))
    failed = speak(client, "x").get_json()
    assert (failed["stage"], failed["message"]) == ("failed", message)
