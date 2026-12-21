"""The voice assistant's conversation: each rule, checked on its own, with a clock the test moves."""
import pytest

from server.assistant_conversation import (
    ASKING, CANCELLED, CONFIRMING, DONE, FAILED, IDLE, LISTENING, THINKING,
    AssistantConversation, WrongStage)


class ClockTheTestMoves:
    """Stands in for the real clock: time passes only when the test says so."""

    def __init__(self):
        self.seconds = 1000.0

    def now(self):
        return self.seconds

    def wait(self, seconds):
        self.seconds += seconds


A_COMMAND = {"name": "add_reminder", "details": {"text": "Take pills", "time": "21:00"}}


def make_conversation():
    clock = ClockTheTestMoves()
    return AssistantConversation(timers=clock), clock


def test_it_starts_with_nothing_happening():
    conversation, _ = make_conversation()
    assert conversation.as_json() == {"revision": 0, "stage": IDLE, "heard": None,
                                      "message": None, "show": None, "changed": None, "seconds_left": None}


def test_a_whole_command_from_the_microphone_to_done():
    conversation, _ = make_conversation()
    conversation.start_listening()
    assert conversation.stage == LISTENING

    conversation.heard("remind me to take my pills at nine")
    assert conversation.stage == THINKING
    assert conversation.as_json()["heard"] == "remind me to take my pills at nine"

    conversation.propose("Add reminder: Take pills, every day at 21:00?", A_COMMAND)
    assert conversation.stage == CONFIRMING

    assert conversation.answer(yes=True) == A_COMMAND
    conversation.finish("Added ✓", show="reminders", changed={"reminder_id": "r1"})
    assert conversation.as_json()["stage"] == DONE
    assert conversation.as_json()["changed"] == {"reminder_id": "r1"}
    assert conversation.as_json()["show"] == "reminders"


def test_every_change_adds_one_to_the_revision():
    conversation, _ = make_conversation()
    conversation.start_listening()
    conversation.heard("what is the capital of France")
    conversation.finish("Paris")
    assert conversation.revision == 3


def test_no_cancels_and_gives_no_command():
    conversation, _ = make_conversation()
    conversation.heard("remind me to take my pills at nine")
    conversation.propose("Add reminder: Take pills?", A_COMMAND)
    assert conversation.answer(yes=False) is None
    assert conversation.stage == CANCELLED


def test_no_answer_in_30_seconds_cancels():
    conversation, clock = make_conversation()
    conversation.heard("remind me to take my pills at nine")
    conversation.propose("Add reminder: Take pills?", A_COMMAND)

    clock.wait(29)
    assert conversation.as_json()["seconds_left"] == 1
    assert conversation.stage == CONFIRMING

    clock.wait(1)
    assert conversation.stage == CANCELLED
    with pytest.raises(WrongStage):
        conversation.answer(yes=True)   # too late: the command is gone


def test_a_new_sentence_replaces_one_that_waits():
    conversation, _ = make_conversation()
    conversation.heard("remind me to take my pills at nine")
    conversation.propose("Add reminder: Take pills?", A_COMMAND)

    conversation.heard("what time is it in Tokyo")
    assert conversation.stage == THINKING
    with pytest.raises(WrongStage):
        conversation.answer(yes=True)   # the old command can no longer be confirmed


def test_asking_for_a_missing_detail():
    conversation, _ = make_conversation()
    conversation.heard("remind me to take my pills")
    conversation.ask("At what time?")
    assert conversation.as_json()["stage"] == ASKING
    assert conversation.as_json()["message"] == "At what time?"


def make_one_that_asked():
    conversation, clock = make_conversation()
    conversation.heard("remind me to take my pills")
    conversation.ask("At what time?", "what was understood so far")
    return conversation, clock


def test_the_answer_comes_with_what_was_understood_before_the_question():
    conversation, _ = make_one_that_asked()
    assert conversation.heard("at nine") == "what was understood so far"
    # It is given back once. The next sentence is not an answer any more.
    assert conversation.heard("at ten") is None


def test_pressing_the_microphone_to_answer_keeps_the_question():
    conversation, _ = make_one_that_asked()
    conversation.start_listening()
    assert conversation.heard("at nine") == "what was understood so far"


def test_the_question_stays_in_sight_while_its_answer_is_spoken():
    conversation, _ = make_one_that_asked()
    conversation.start_listening()
    assert conversation.as_json()["message"] == "At what time?"


def test_with_nothing_heard_the_question_waits_again():
    conversation, _ = make_one_that_asked()
    conversation.start_listening()
    conversation.stop_listening()
    assert (conversation.stage, conversation.as_json()["message"]) == (ASKING, "At what time?")
    assert conversation.as_json()["seconds_left"] == 60
    assert conversation.heard("at nine") == "what was understood so far"


def test_with_nothing_heard_and_nothing_asked_it_is_over():
    conversation, _ = make_conversation()
    conversation.start_listening()
    conversation.stop_listening()
    assert (conversation.stage, conversation.as_json()["message"]) == (CANCELLED, "Nothing was heard.")


def test_listening_gives_up_after_25_seconds():
    conversation, clock = make_conversation()
    conversation.start_listening()
    clock.wait(24)
    assert conversation.stage == LISTENING
    clock.wait(1)
    assert conversation.stage == CANCELLED


def test_the_microphone_going_off_late_does_not_disturb_what_came_after():
    conversation, _ = make_conversation()
    conversation.start_listening()
    conversation.heard("remind me to take my pills at nine")
    conversation.propose("Add reminder: Take pills?", A_COMMAND)
    conversation.stop_listening()
    assert conversation.stage == CONFIRMING


def test_the_microphone_drops_a_command_that_waits_for_yes():
    """Yes and No are pressed, not spoken. The microphone says it again, differently."""
    conversation, _ = make_conversation()
    conversation.heard("remind me to take my pills at nine")
    conversation.propose("Add reminder: Take pills?", A_COMMAND)
    conversation.start_listening()
    with pytest.raises(WrongStage):
        conversation.answer(yes=True)


def test_a_question_waits_60_seconds():
    conversation, clock = make_one_that_asked()
    clock.wait(59)
    assert (conversation.stage, conversation.as_json()["seconds_left"]) == (ASKING, 1)
    clock.wait(1)
    assert conversation.heard("at nine") is None


def test_a_question_nobody_answered_is_cancelled():
    conversation, clock = make_one_that_asked()
    clock.wait(60)
    assert conversation.stage == CANCELLED


def test_cancel_drops_what_waits_and_is_refused_when_nothing_does():
    conversation, _ = make_one_that_asked()
    conversation.cancel()
    assert conversation.stage == CANCELLED
    with pytest.raises(WrongStage):
        conversation.cancel()
    assert conversation.heard("at nine") is None


def test_yes_when_nothing_was_asked_is_refused():
    conversation, _ = make_conversation()
    with pytest.raises(WrongStage):
        conversation.answer(yes=True)


def test_a_failure_says_why():
    conversation, _ = make_conversation()
    conversation.heard("remind me to take my pills at nine")
    conversation.fail("The AI service did not answer. Nothing was saved.")
    assert conversation.stage == FAILED
    assert "Nothing was saved" in conversation.as_json()["message"]
