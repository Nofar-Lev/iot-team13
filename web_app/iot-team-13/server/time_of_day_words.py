"""The server's own check of one thing the AI reports: whether the user said morning or evening.

"Remind me at eight" does not say which eight o'clock is meant. The AI model reads the
sentence and reports, among other things, whether the user made that clear
(assistant_gemini.py: "am_or_pm_is_known"). What it reports decides the time:

    it was made clear      the time is taken as it was said: 08:00 is eight in the morning
    it was not             "eight" is the next eight o'clock, morning or evening, whichever
                           comes first (assistant_brain.next_moment)

A model answers such a question wrongly now and then: it says "clear" for a bare "at eight",
and the reminder lands on the wrong half of the day. So the server does not take the report
alone. It looks at the user's own sentence for something that says which half of the day is
meant, and the model's "clear" counts only if there is one. Two readings that agree, in
place of one.

This file is that second reading: the list of what says it, and the function that looks.

It does not read the time. The model does that. It only looks for a sign, wherever it stands
in the sentence, so it does not matter how the hour and the minutes were said.

WHICH WAY A MISTAKE GOES. A sentence that has a sign from the list is handled exactly as it
would be with no check at all: the model is believed. So a word too many in the list costs
nothing but a little of the protection. A sign that is missing from the list is the costly
side: the model rightly says "the morning", the server does not see why, and takes the next
eight o'clock. That is why the list is generous, and why adding to it is always safe. Either
way the user sees the day and the time in the question before anything is saved.
"""
from __future__ import annotations

import re

# ---- Words and short phrases ----------------------------------------------------------------------
#
# Each of these, anywhere in the sentence, says which half of the day a time belongs to.

SIGNS_IN_WORDS = {
    "the morning": [
        "morning", "mornings", "dawn", "sunrise", "daybreak", "breakfast",
        "wake", "wakes", "waking", "wake-up", "get up", "first thing",
    ],
    "the middle of the day": [
        "noon", "noontime", "midday", "mid-day", "lunch", "lunchtime",
    ],
    "the afternoon and the evening": [
        "afternoon", "afternoons", "evening", "evenings", "dusk", "sunset",
        "dinner", "dinnertime", "supper",
    ],
    "the night": [
        "night", "nights", "tonight", "tonite", "nighttime", "midnight", "bedtime", "after dark",
    ],
    # "In ten minutes" is a moment that is worked out from now: there is no half to choose.
    "a time that is counted from now": [
        "minute", "minutes", "min", "mins", "hour", "hours", "hr", "hrs", "second", "seconds", "now",
    ],
}

# ---- Ways of writing a time -----------------------------------------------------------------------
#
# (what it is, an example, the pattern)

SIGNS_IN_THE_WRITING = [
    ("am or pm right after a number", "8am, 8:30 pm, 8 p.m., 8 a m", r"\d\s*[ap]\.?\s?m\b"),
    ("a.m. or p.m. with its dots", "eight a.m., eight p. m.", r"\b[ap]\.\s?m\b"),
    ("a m or p m as two letters", "eight a m, eight p m", r"\b[ap]\sm\b"),
    ("pm as a word", "eight pm", r"\bpm\b"),
    # "am" is also a word of its own ("I am tired"), so that one use of it is not counted.
    ("am as a word, but not after I", "eight am", r"(?<!\bi\s)\bam\b"),
    ("an hour from 13 to 23 on the clock", "20:00, 17.30", r"\b(?:1[3-9]|2[0-3])[:.][0-5]\d\b"),
    ("an hour written with a zero in front", "08:00, 07.45", r"\b0\d[:.][0-5]\d\b"),
    ("four digits with no sign between them", "0800, 1430", r"\b(?:[01]\d|2[0-3])[0-5]\d\b"),
]


def _as_a_pattern(words: str) -> str:
    """ "get up" as a pattern: whole words, with any space between them."""
    return r"\b" + r"\s+".join(re.escape(word) for word in words.split()) + r"\b"


EVERY_SIGN = re.compile(
    "|".join(
        [_as_a_pattern(words) for group in SIGNS_IN_WORDS.values() for words in group]
        + [pattern for _, _, pattern in SIGNS_IN_THE_WRITING]),
    re.IGNORECASE)


def says_which_half_of_the_day(sentence: str) -> bool:
    """Whether the sentence itself has a sign of which half of the day is meant.

    A sentence with letters of another language is not judged: its words for the morning are
    not in the list, so the model's report is taken as it is."""
    return not sentence.isascii() or EVERY_SIGN.search(sentence) is not None
