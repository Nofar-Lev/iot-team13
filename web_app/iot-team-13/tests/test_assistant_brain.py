"""The assistant's stand-in brain: what it understands from a sentence. Each rule on its own."""
from datetime import datetime

import pytest

from server.assistant_brain import Command, FakeBrain, Question, Unfinished
from server.reminder_catalog import ReminderCatalog
from server.reminder_validation import problems_of_new_reminder

WEDNESDAY_NOON = datetime(2026, 12, 2, 12, 15)
TODAY, TOMORROW = "2026-12-02", "2026-12-03"


def understand(sentence, now=WEDNESDAY_NOON, unfinished=None):
    return FakeBrain().understand(sentence, now, unfinished)


def once(date):
    return {"kind": "once", "date": date}


def test_a_reminder_with_a_text_and_a_time_is_a_whole_command():
    assert understand("Remind me to take my pills at nine") == Command(
        "add_reminder", {"text": "Take my pills", "time": "21:00", "repeat": once(TODAY)})


@pytest.mark.parametrize("now, time, date", [
    (datetime(2026, 12, 2, 8, 0), "09:00", TODAY),
    (datetime(2026, 12, 2, 12, 15), "21:00", TODAY),
    (datetime(2026, 12, 2, 22, 0), "09:00", TOMORROW),
])
def test_nine_is_the_next_nine_o_clock(now, time, date):
    details = understand("remind me to call Dana at nine", now).details
    assert (details["time"], details["repeat"]) == (time, once(date))


@pytest.mark.parametrize("words, time, date", [
    ("at 9 pm", "21:00", TODAY),
    ("at 9:30 p.m.", "21:30", TODAY),
    ("at 9 am", "09:00", TOMORROW),
    ("at 21:45", "21:45", TODAY),
    ("at half past nine", "21:30", TODAY),
    ("at nine thirty", "21:30", TODAY),
    ("at noon", "12:00", TOMORROW),
    ("at midnight", "00:00", TOMORROW),
    ("tonight at nine", "21:00", TODAY),
    ("tomorrow at nine", "09:00", TOMORROW),
    ("tomorrow evening at nine", "21:00", TOMORROW),
    ("at nine in the morning", "09:00", TOMORROW),
])
def test_the_ways_to_say_a_time(words, time, date):
    details = understand(f"remind me to call Dana {words}").details
    assert details == {"text": "Call Dana", "time": time, "repeat": once(date)}


def test_a_time_that_passed_today_is_not_moved_to_another_day():
    """The reminders' rules refuse it, and say why."""
    details = understand("remind me to call Dana today at 8 am").details
    assert (details["time"], details["repeat"]) == ("08:00", once(TODAY))


@pytest.mark.parametrize("words, repeat", [
    ("", once(TODAY)),
    (" every day", {"kind": "daily"}),
    (" every evening", {"kind": "daily"}),
    (" every Sunday and Wednesday", {"kind": "weekly", "days": ["sun", "wed"]}),
])
def test_it_repeats_only_if_the_sentence_says_so(words, repeat):
    assert understand(f"remind me to call Dana at 9 pm{words}").details["repeat"] == repeat


def test_the_time_may_stand_anywhere_in_the_sentence():
    expected = understand("remind me to call Dana at nine every day")
    assert understand("every day at nine remind me to call Dana") == expected
    assert understand("Please remind me every day at nine to call Dana.") == expected


def test_a_number_in_the_text_is_not_a_time():
    understood = understand("remind me to buy two lemons")
    assert understood.known == {"text": "Buy two lemons"}
    assert understood.missing == "time"


@pytest.mark.parametrize("sentence", [
    "delete my take pills reminder",
    "Remove the reminder to take pills",
    "cancel the reminder about take pills, please",
])
def test_removing_a_reminder_by_its_text(sentence):
    assert understand(sentence) == Command("remove_reminder", {"text": "Take pills"})


def test_removing_without_saying_which_asks():
    unfinished = understand("delete a reminder")
    assert unfinished.question == "Which reminder?"
    assert understand("take pills", unfinished=unfinished) == Command("remove_reminder", {"text": "Take pills"})


def test_the_answer_to_a_question_completes_the_sentence_before_it():
    unfinished = understand("remind me tomorrow to take my pills")
    assert unfinished.question == "At what time?"
    # "tomorrow" and the text were said in the first sentence, and only the time in the second
    assert understand("nine", unfinished=unfinished) == Command(
        "add_reminder", {"text": "Take my pills", "time": "09:00", "repeat": once(TOMORROW)})


def test_both_details_can_be_asked_for_one_after_the_other():
    first = understand("add a reminder")
    assert first.question == "What should I remind you about?"
    second = understand("water the plants", unfinished=first)
    assert second.question == "At what time?"
    assert understand("at 8 pm", unfinished=second).details["text"] == "Water the plants"


@pytest.mark.parametrize("answer", ["I am not sure", "in five minutes"])
def test_an_answer_that_is_not_understood_is_asked_for_again(answer):
    unfinished = understand("remind me to take my pills")
    assert understand(answer, unfinished=unfinished) == unfinished


def test_a_new_command_replaces_a_question_that_waits():
    unfinished = understand("remind me to take my pills")
    assert understand("delete my gym reminder", unfinished=unfinished) == Command("remove_reminder", {"text": "Gym"})


def test_a_new_text_keeps_the_time_that_was_settled():
    settled = {"time": "21:00", "repeat": {"kind": "daily"}}
    unfinished = Unfinished("add_reminder", settled, "text", "What should it say?")
    assert understand("water plants", unfinished=unfinished) == Command(
        "add_reminder", {"text": "Water plants", **settled})


ONLY_TODAY_OR_COMPLETELY = Unfinished(
    "remove_reminder", {"text": "Morning pills", "reminder_id": "r1"}, "only_today", "Only today, or completely?")


@pytest.mark.parametrize("answer, only_today", [
    ("Only today.", True), ("just today", True), ("today", True), ("remove it only for today", True),
    ("completely", False), ("remove completely", False), ("delete the reminder completely", False),
])
def test_only_today_or_completely(answer, only_today):
    assert understand(answer, unfinished=ONLY_TODAY_OR_COMPLETELY) == Command(
        "remove_reminder", {"text": "Morning pills", "reminder_id": "r1", "only_today": only_today})


@pytest.mark.parametrize("answer", ["not today", "yes", "not completely"])
def test_an_unclear_answer_chooses_neither(answer):
    assert "only_today" not in understand(answer, unfinished=ONLY_TODAY_OR_COMPLETELY).details


def test_a_new_command_that_mentions_today_is_not_an_answer():
    understood = understand("remind me today at 9 pm to stretch", unfinished=ONLY_TODAY_OR_COMPLETELY)
    assert understood.name == "add_reminder"


def test_anything_else_is_a_question():
    assert understand("What is the capital of France?") == Question("What is the capital of France?")


def test_what_it_understands_follows_the_rules_of_reminders(config):
    """Only the icon is left for whoever carries the command out."""
    catalog = ReminderCatalog.load(config.reminder_catalog_path)
    for words in ("at nine", "every day at nine", "every Friday at nine"):
        details = understand(f"remind me to call Dana {words}").details
        assert problems_of_new_reminder({**details, "icon": "bell"}, catalog, WEDNESDAY_NOON) == {}
