"""Which characters the device can show.

The device draws every text with a font that has English letters, digits and the signs of a
keyboard, and nothing else: a Hebrew letter, an emoji or "é" comes out there as an empty
square. Those are the characters from the space to "~".

So a text that goes to the device's screen may hold only those. The pages erase anything else
as it is typed (static/js/common/english_only.js, which has the same rule), and the server
checks every text that it is given: a reminder's text, a widget's text, and a sentence that
the assistant is to answer.
"""
from __future__ import annotations

import re

ENGLISH_ONLY = "English letters, numbers and signs only."

_CAN_BE_SHOWN = re.compile(r"[ -~]*")
_CANNOT_BE_SHOWN = re.compile(r"[^ -~]")

# Phones and writing programs put these in by themselves in the middle of an English text
# ("Mom’s birthday", with a curly apostrophe), and nobody means anything by them. Each becomes
# the sign of the keyboard that it stands for.
PLAIN_SIGNS = str.maketrans({
    "\u2018": "'", "\u2019": "'",      # curly single quotes, and the curly apostrophe
    "\u201c": '"', "\u201d": '"',      # curly double quotes
    "\u2013": "-", "\u2014": "-",      # the long dashes
    "\u2026": "...",                   # three dots as one character
    "\u00a0": " ",                     # a space that does not break
})


def with_plain_signs(text: str) -> str:
    """The text with the signs of a keyboard where a phone had put its own."""
    return text.translate(PLAIN_SIGNS)


def can_be_shown(text: str) -> bool:
    """Whether the device has a picture for every character of the text."""
    return _CAN_BE_SHOWN.fullmatch(text) is not None


def only_what_can_be_shown(text: str) -> str:
    """The text without the characters that the device has no picture for."""
    return _CANNOT_BE_SHOWN.sub("", with_plain_signs(text))
