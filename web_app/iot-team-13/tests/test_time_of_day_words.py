"""The server's own check of whether a sentence says morning or evening."""
import pytest

from server.time_of_day_words import SIGNS_IN_THE_WRITING, SIGNS_IN_WORDS, says_which_half_of_the_day as says

EVERY_WORD = [words for group in SIGNS_IN_WORDS.values() for words in group]


@pytest.mark.parametrize("words", EVERY_WORD)
def test_every_word_of_the_list_is_seen_wherever_it_stands(words):
    assert says(f"remind me to stretch at eight {words}")
    assert says(f"{words} at eight remind me to stretch".capitalize())
    assert says(f"at eight, {words.upper()}, remind me to stretch")


@pytest.mark.parametrize("sentence", [
    "remind me at eight", "remind me at 8", "remind me at 8:00", "remind me at 8:30", "at eight thirty",
    "at half past eight", "at a quarter to nine", "at eight o'clock", "at eight sharp", "eight",
    "tomorrow at eight", "on Friday at eight", "every day at eight", "at 8 every week",
    "I am tired, remind me at eight",                  # "am" here is not "a.m."
    "remind me to email Pam at 3",                     # nor is the end of a name
    "remind me to buy ham at 3", "call the dam office at 3",
    "remind me to take vitamin A at 8",                # a letter that is no "a.m."
])
def test_a_time_with_nothing_around_it_says_nothing(sentence):
    assert not says(sentence)


@pytest.mark.parametrize("sentence", [
    # am and pm, however they are written or heard
    "at 8am", "at 8 am", "at 8AM", "at 8:30pm", "at 8:30 PM", "at 8 a.m.", "at 8 p.m.", "at 8 a m", "at 8 p m",
    "at eight am", "at eight pm", "at eight a.m.", "at eight p.m.", "at eight a. m.", "at eight a m", "at eight p m",
    "at eight forty am", "at eight and a bit pm", "I am late, remind me at eight am",
    # the morning
    "at eight in the morning", "tomorrow morning at eight", "wake me at seven", "wake me up at seven",
    "when I wake up at seven", "at seven when I get up", "at six at dawn", "at seven at breakfast",
    "first thing at eight",
    # the middle of the day
    "at twelve noon", "at midday", "at twelve at lunch", "at one at lunchtime",
    # the afternoon, the evening, the night
    "at three in the afternoon", "at eight in the evening", "at eight tonight", "tonight at eight", "at eleven at night",
    "at midnight", "at ten at bedtime", "at seven at dinner", "at six at sunset", "at nine after dark",
    # counted from now
    "in ten minutes", "in 10 min", "in an hour", "in two hours", "in 2 hrs", "in half an hour", "in thirty seconds", "right now",
    # the clock itself
    "at 20:00", "at 17.30", "at 08:00", "at 07.45", "at 0800", "at 1430 hours",
])
def test_these_say_which_half_of_the_day_it_is(sentence):
    assert says(sentence)


def test_every_way_of_writing_a_time_has_an_example_that_it_sees():
    """The list in the documents is made of these examples: each has to be true."""
    for what_it_is, examples, _ in SIGNS_IN_THE_WRITING:
        for example in examples.split(", "):
            assert says(f"remind me to stretch at {example}"), f"{what_it_is}: {example}"


def test_a_sentence_in_another_language_is_not_judged():
    assert says("תזכיר לי בשמונה")


def test_the_groups_of_the_list():
    """The names under which the list is shown in the documents."""
    assert list(SIGNS_IN_WORDS) == ["the morning", "the middle of the day", "the afternoon and the evening",
                                    "the night", "a time that is counted from now"]


# ---- The list in the document for the course staff is this list ------------------------------------------

DOCUMENT = __import__("pathlib").Path(__file__).resolve().parents[3] / "Documentation" / "web_app_design_decisions" / "assistant.md"


@pytest.mark.skipif(not DOCUMENT.exists(), reason="the document is not in this copy of the project")
def test_the_document_shows_every_sign_of_the_list_and_no_other():
    rows = [line.strip() for line in DOCUMENT.read_text(encoding="utf-8").splitlines() if line.strip().startswith("| ")]
    by_name = {cells[0]: cells[1] for cells in ([cell.strip() for cell in row.strip("|").split("|")] for row in rows) if len(cells) == 2}

    for group, words in SIGNS_IN_WORDS.items():
        assert by_name[group[0].upper() + group[1:]] == ", ".join(words), group
    for what_it_is, examples, _ in SIGNS_IN_THE_WRITING:
        assert by_name[what_it_is[0].upper() + what_it_is[1:]] == examples, what_it_is

