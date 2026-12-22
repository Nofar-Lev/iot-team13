"""The voice assistant's brain: Google's AI model, Gemini.

Gemini is given the sentence and a list of functions it may ask for ("function calling"). It
does not run anything. It answers either "call add_reminder with these details", which this
file turns into a Command or an Unfinished, or with a text, which is the answer to a question:

    "add a weekly reminder at Monday to go shopping at 5 a.m."
        ->  add_reminder(text="Go shopping", time="05:00", am_or_pm_is_known=true,
                         repeat="weekly", days=["mon"])

Nothing it says is trusted as it is. Every detail is read with care below, a detail that makes
no sense counts as not said, and the reminder's own rules and the user's Yes come after that.

What is sent: the sentence, the date and the time, and what was understood before a clarifying
question. The reminders are not sent, except the text of one the user is being asked about.
"store": false asks Google not to keep the request for later retrieval.

A sentence spoken to the device arrives as a recording. Gemini first writes down its words
(write_down), and they are then understood like a typed sentence. So the same words always go the
same way, and the user sees what was heard.

A new command is one more entry in FUNCTIONS, and one more line in _understood.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import re
import time
import urllib.error
import urllib.request
import wave
from datetime import date, datetime
from typing import Any, Optional, Sequence

try:
    import lameenc
except ImportError:      # then recordings are sent as they are: slower, but they work
    lameenc = None

from .assistant_brain import (
    ADD_REMINDER, CHANGE_REMINDER, REMOVE_REMINDER, Answer, BrainFailed, Understood, Unfinished, completed_add,
    completed_change, completed_remove,
)

ADDRESS = "https://generativelanguage.googleapis.com/v1beta/interactions"
# The version of Google's address that this file was written for.
API_REVISION = "2026-05-20"

LONGEST_WAIT_SECONDS = 10
# A recording is larger, and has to get to Google first.
LONGEST_WAIT_FOR_SOUND_SECONDS = 15
# Kilobits a second of the MP3 that is sent. The recording itself has 256, and speech is clear with 24.
MP3_KILOBITS = 24
# Google asks to try once more, after a moment, when its server is busy.
BUSY = (500, 502, 503, 504)
TRY_AGAIN_AFTER_SECONDS = 1

NOT_SET_UP = "The assistant is not set up yet: the server has no Gemini key."
NO_ANSWER = "The AI service did not answer. Nothing was saved. Please try again."
LIMIT_REACHED = "The AI service's limit is used up for now. Nothing was saved. Try again in a while."
REFUSED = "The AI service refused the request. Nothing was saved. The server's log says why."
NOT_UNDERSTOOD = "I did not understand that. Please say it in another way."
ONE_AT_A_TIME = "One thing at a time, please. Nothing was saved."

DAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]

# What in a sentence says which half of the day a time is in.
#
# Gemini is asked whether the user made clear which half of the day was meant
# ("am_or_pm_is_known"), and is told that a bare "at eight" does not (INSTRUCTIONS). That is
# all it has to judge: which eight o'clock it is then is ours to decide. Now and then it still
# says yes for a bare "at eight". Believed as it is, that made "eight" eight in the morning: at half
# past five in the afternoon the user was told that the time had passed, when eight in the
# evening was meant.
#
# This is the net under that instruction: Gemini's yes counts only if the sentence itself has
# one of these. Without one, "eight" is the next eight o'clock, morning or evening, whichever
# comes first (assistant_brain.next_moment). Each time the net was needed, the server's log
# says so: if it never does, the instruction is enough, and this can go.
#
# This does not read the time: Gemini does that. It only looks for a word that says morning or
# evening, wherever it stands, so it does not matter how the hour and the minutes were said.
SAYS_WHICH_HALF = re.compile(r"""
      \d\s*[ap]\.?\s?m\b                                                # 8am, 8:30 pm, 8 p.m.
    | \b[ap]\.\s?m\b | \bpm\b                                           # a.m., p.m., pm
    | (?<!\bi\s)\bam\b                                                  # am, but not the one of "I am"
    | \b(?:morning|afternoon|evening|night|tonight|noon|midday|midnight)\b
    | \b(?:minutes?|hours?)\b                                             # in ten minutes, in an hour
    | \b(?:1[3-9]|2[0-3])[:.][0-5]\d\b | \b0\d[:.][0-5]\d\b               # 20:00, 08:00: a 24-hour clock
""", re.IGNORECASE | re.VERBOSE)


def _says_which_half(sentence: str) -> bool:
    """Does the sentence itself say morning or evening? A sentence in another language than
    English is not judged here: its words for it are not in the list, so Gemini is believed."""
    return not sentence.isascii() or SAYS_WHICH_HALF.search(sentence) is not None

log = logging.getLogger(__name__)

# ---- What Gemini may ask for -------------------------------------------------------------------

WHEN = {
    "time": {
        "type": "string",
        "description": "The time of day as HH:MM. 'nine in the evening' is 21:00, 'half past five' is 05:30. "
                       "For 'in ten minutes', work it out from the time it is now. Leave it out if no time was said.",
    },
    "am_or_pm_is_known": {
        "type": "boolean",
        "description": "True if the user made clear which half of the day it is: am, pm, morning, afternoon, evening, "
                       "tonight, noon, a time after twelve such as 17:00, or 'in ten minutes'. False for a bare "
                       "'at nine', also when it is written 'at 9:00': a time up to twelve with nothing to show "
                       "morning or evening does not say which it is.",
    },
    "date": {
        "type": "string",
        "description": "YYYY-MM-DD, only if the user named a day for a reminder that comes once: today, tonight, "
                       "tomorrow, on Friday, 9 December. Leave it out otherwise.",
    },
    "repeat": {
        "type": "string", "enum": ["once", "daily", "weekly"],
        "description": "Only 'daily' or 'weekly' if the user clearly said that it repeats. 'On Monday' is once; "
                       "'every Monday' and 'weekly on Monday' are weekly.",
    },
    "days": {
        "type": "array", "items": {"type": "string", "enum": DAYS},
        "description": "For 'weekly': the days it comes on.",
    },
}
ONLY_TODAY = {
    "type": "boolean",
    "description": "True: only today's. False: completely, for good. Leave it out if the user did not say.",
}
# How a reminder that exists is named: by its words, by its place in the list, or by both.
CALLED = {
    "type": "string",
    "description": "The words the user called the reminder by: 'pills'. Not its place in the list, and not "
                   "the word 'reminder'. Leave it out if they did not say any.",
}
POSITION = {
    "type": "integer",
    "description": "Its place in the list, if the user named it so: 1 for 'the first' or 'number one', 2 for "
                   "'the second' or 'the 2nd reminder', -1 for 'the last'. Leave it out otherwise.",
}
CHANGE_ONLY_TODAY = {
    "type": "boolean",
    "description": "True only if the user said that the change is for today alone: 'just today', 'only for today'.",
}


def _function(name: str, description: str, details: dict[str, Any]) -> dict[str, Any]:
    # No detail is "required": a detail that was not said must be left out, and not invented.
    return {"type": "function", "name": name, "description": description,
            "parameters": {"type": "object", "properties": details}}


def _icon_to_choose(icons: Sequence[str], usual_icon: Optional[str]) -> Optional[dict[str, Any]]:
    """The detail in which Gemini names a reminder's picture: one of the catalog's icons, and
    nothing else. None if there are no icons to choose from.

    The picture is only graphics, so it is not asked about and not confirmed: it comes with
    the reminder. Whatever is not one of the catalog's icons becomes the usual one
    (assistant_commands.py)."""
    if not icons:
        return None
    return {
        "type": "string", "enum": list(icons),
        "description": "The picture that fits what the reminder is about."
                       + (f" '{usual_icon}' if no other fits." if usual_icon else ""),
    }


def _functions(longest_text: int, icon: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
    """icon: the detail for a reminder's picture (_icon_to_choose), if there is one."""
    picture = {"icon": icon} if icon else {}
    text = {
        "type": "string",
        "description": f"What to remember, without the time, at most {longest_text} characters: 'Take my pills'. "
                       "Shorten it if it is longer, and keep the words that matter. Leave it out if it was not said.",
    }
    new_text = {
        "type": "string",
        "description": f"The new words of the reminder, at most {longest_text} characters, if they should change.",
    }
    return [
        _function(ADD_REMINDER, "Add a new reminder.", {"text": text, **picture, **WHEN}),
        _function(REMOVE_REMINDER, "Remove (delete, cancel, skip) a reminder that exists.", {
            "text": CALLED, "position": POSITION, "only_today": ONLY_TODAY,
        }),
        _function(CHANGE_REMINDER, "Change a reminder that exists: move it to another time or day, change how it "
                                   "repeats, or change its words. Give only what should be different.", {
            "text": CALLED, "position": POSITION, "new_text": new_text, **picture, **WHEN,
            "only_today": CHANGE_ONLY_TODAY,
        }),
    ]


# While a question waits, this function is added, with only the details that can answer it.
# So an answer cannot be mistaken for a new command, or the other way round.
ANSWER_THE_QUESTION = "answer_the_question"
WHAT_ANSWERS = {
    "text": {"text": {"type": "string", "description": "The text that answers the question."}},
    "time": WHEN,
    "which": {"text": CALLED, "position": POSITION},
    "change": {"new_text": {"type": "string", "description": "The new words of the reminder, if they should change."},
               **WHEN, "only_today": CHANGE_ONLY_TODAY},
    "only_today": {"only_today": ONLY_TODAY},
}

INSTRUCTIONS = """\
You are the assistant of a small table-side screen that shows reminders. The sentence you get
was often spoken, and turned into text by a machine: if a word makes no sense, take the word
that sounds like it and does.

It is now {now:%A}, {now:%Y-%m-%d}, {now:%H:%M}. The user is in Israel: the working week is
Sunday to Thursday.

A time up to twelve that is said with nothing to show whether morning or evening is meant,
such as "at eight", "at 8:30" or "half past eight", does not say which of the two it is: for
such a time, am_or_pm_is_known is false. A time such as "17:00" can only be the afternoon.

If the user wants a reminder added, changed or removed, call the function. Call it also when a detail
is missing: leave that detail out, and the program asks for it. Never invent a detail. Never
say that something was added, changed or removed: the program does that, after the user confirms.

"Move", "change", "reschedule" and "rename" are about a reminder that exists: never add a new one
for them. If a reminder is to be moved by an amount, such as "an hour later", leave the time
out: you do not know its old time.

You cannot see the reminders. If the user asks which there are, say that the Reminders list on
the website shows them. A reminder can come once, every day, or every week on chosen days. If
another repeat is asked for, say that it is not possible.

Anything else is a question. Answer it in English, using only English letters, numbers and
the signs of a keyboard, in at most three short sentences of plain text, with no Markdown. You do not know today's news, weather or prices: say
so if you are asked."""


NO_WORDS = "NO_WORDS"
WRITE_DOWN = f"""\
You write down what is said in a recording from the microphone of a small screen that keeps
reminders. Give only the words that were said, in the language they were said in, with times in
digits ("at 9 pm"). Do not answer, explain or carry out what is said, and add nothing that was not
said. If there are no words in it, only silence or noise, answer exactly {NO_WORDS}."""


class GeminiBrain:
    def __init__(self, api_key: Optional[str], model: str, longest_text: int, address: str = ADDRESS,
                 icons: Sequence[str] = (), usual_icon: Optional[str] = None):
        """api_key: None if the server was started without one. Then the assistant says so, and
        the rest of the app works. address: the tests have a stand-in for Google's.
        icons, usual_icon: the pictures a reminder can have, from the reminders' catalog. Gemini
        chooses one for a reminder that it adds or renames. With none, it is not asked to."""
        self._api_key = api_key
        self._model = model
        self._longest_text = longest_text
        self._address = address
        self._icon = _icon_to_choose(icons, usual_icon)

    def understand(self, sentence: str, now: datetime, unfinished: Optional[Unfinished] = None) -> Understood:
        if not self._api_key:
            raise BrainFailed(NOT_SET_UP)
        functions = _functions(self._longest_text, self._icon)
        instructions = INSTRUCTIONS.format(now=now)
        if unfinished is not None:
            what_answers = dict(WHAT_ANSWERS[unfinished.missing])
            if self._icon and unfinished.missing in ("text", "change"):
                what_answers["icon"] = self._icon      # new words: a picture for them
            functions.append(_function(
                ANSWER_THE_QUESTION, "The sentence answers the question that the user was just asked.",
                what_answers))
            instructions += (
                f"\n\nThe user was just asked: {json.dumps(unfinished.question, ensure_ascii=False)} "
                f"If the sentence answers that, call {ANSWER_THE_QUESTION}. If it is a new request, or a "
                "question of its own, forget what was asked.")
        answer = self._ask({
            "model": self._model,
            "system_instruction": instructions,
            "input": sentence,
            "tools": functions,
            "store": False,
        })
        return self._understood(answer, now, unfinished, sentence)

    def write_down(self, sound: bytes, question: Optional[str] = None) -> str:
        """The words in a recording (a WAV file), or "" if there are none.
        question: what the user was just asked, which makes a short answer easier to hear."""
        if not self._api_key:
            raise BrainFailed(NOT_SET_UP)
        instructions = WRITE_DOWN
        if question is not None:
            instructions += f"\n\nThe speaker was just asked: {json.dumps(question, ensure_ascii=False)}"
        smaller, kind = _made_smaller(sound)
        started_at = time.monotonic()
        answer = self._ask({
            "model": self._model,
            "system_instruction": instructions,
            "input": [{"type": "audio", "data": base64.b64encode(smaller).decode("ascii"), "mime_type": kind}],
            "store": False,
        }, LONGEST_WAIT_FOR_SOUND_SECONDS)
        log.info("A recording of %d KB was sent as %d KB of %s, and written down in %.1f seconds",
                 len(sound) // 1024, len(smaller) // 1024, kind, time.monotonic() - started_at)
        words = " ".join(_text_of(_steps_of(answer)).split())
        return "" if words.strip(' ."') == NO_WORDS else words

    # ---- Reading the answer ---------------------------------------------------------------------

    def _understood(self, answer: Any, now: datetime, unfinished: Optional[Unfinished], sentence: str) -> Understood:
        """sentence: what the user said, to check Gemini's word about morning or evening against."""
        half_was_said = _says_which_half(sentence)
        steps = _steps_of(answer)
        calls = [step for step in steps if step.get("type") == "function_call"]
        if len(calls) > 1:
            return Answer(ONE_AT_A_TIME)   # better than doing the first, and saying nothing of the second
        if not calls:
            text = _text_of(steps)
            if not text:
                raise BrainFailed(NOT_UNDERSTOOD)
            return Answer(text)

        name = calls[0].get("name")
        said = calls[0].get("arguments")
        said = said if isinstance(said, dict) else {}
        known: dict[str, Any] = {}
        if name == ANSWER_THE_QUESTION and unfinished is not None:
            name, known = unfinished.name, unfinished.known
        if name == ADD_REMINDER:
            return completed_add(
                {**known, **_text_said(said), **_icon_said(said), **_when_said(said, half_was_said)}, now)
        if name == REMOVE_REMINDER:
            return completed_remove({**known, **_which_said(said), **_only_today_said(said)})
        if name == CHANGE_REMINDER:
            changes = {**known.get("changes", {}), **_changes_said(said, half_was_said)}
            return completed_change({**known, **_which_said(said), "changes": changes})
        raise BrainFailed(NOT_UNDERSTOOD)   # a function that does not exist

    # ---- Asking ---------------------------------------------------------------------------------

    def _ask(self, question: dict[str, Any], longest_wait: float = LONGEST_WAIT_SECONDS) -> Any:
        request = urllib.request.Request(
            self._address, data=json.dumps(question).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": self._api_key,
                     "Api-Revision": API_REVISION})
        give_up_at = time.monotonic() + longest_wait
        was_busy = False
        while True:
            try:
                with urllib.request.urlopen(request, timeout=max(1.0, give_up_at - time.monotonic())) as answer:
                    return json.load(answer)
            except urllib.error.HTTPError as refusal:
                # What Google says goes to the log. The key is in neither of the two.
                log.warning("Gemini answered %s: %s", refusal.code, refusal.read(500).decode("utf-8", "replace"))
                if refusal.code == 429:
                    raise BrainFailed(LIMIT_REACHED) from None
                if refusal.code not in BUSY:
                    raise BrainFailed(REFUSED) from None
                if was_busy or time.monotonic() + TRY_AGAIN_AFTER_SECONDS >= give_up_at:
                    raise BrainFailed(NO_ANSWER) from None
                was_busy = True
                time.sleep(TRY_AGAIN_AFTER_SECONDS)
            except (OSError, ValueError) as problem:   # no connection, too slow, or not JSON
                log.warning("Gemini could not be asked: %s", problem)
                raise BrainFailed(NO_ANSWER) from None


# ---- Reading the details. What makes no sense counts as not said. ----------------------------------

def _made_smaller(sound: bytes) -> tuple[bytes, str]:
    """The recording as an MP3, and its kind. A home or phone connection sends much slower than it
    receives: 5 seconds of plain sound took more than 10 seconds to send, and an MP3 is a tenth of it.
    If no MP3 can be made, the recording itself."""
    if lameenc is None:
        return sound, "audio/wav"
    try:
        with wave.open(io.BytesIO(sound)) as file:
            encoder = lameenc.Encoder()
            encoder.silence()                       # it would write its progress in the terminal
            encoder.set_bit_rate(MP3_KILOBITS)
            encoder.set_in_sample_rate(file.getframerate())
            encoder.set_channels(file.getnchannels())
            encoder.set_quality(2)                  # 2 is the best that is still quick
            mp3 = encoder.encode(file.readframes(file.getnframes())) + encoder.flush()
            return bytes(mp3), "audio/mp3"
    except Exception:
        log.warning("The recording could not be made into an MP3, and is sent as it is", exc_info=True)
        return sound, "audio/wav"


def _steps_of(answer: Any) -> list[dict[str, Any]]:
    steps = answer.get("steps") if isinstance(answer, dict) else None
    return [step for step in steps if isinstance(step, dict)] if isinstance(steps, list) else []


def _text_of(steps: list[dict[str, Any]]) -> str:
    parts = [part for step in steps if step.get("type") == "model_output" and isinstance(step.get("content"), list)
             for part in step["content"] if isinstance(part, dict) and part.get("type") == "text"]
    return "".join(str(part.get("text", "")) for part in parts).strip()


def _text_said(said: dict[str, Any]) -> dict[str, str]:
    text = said.get("text")
    text = " ".join(text.split()).strip(" ,.!?") if isinstance(text, str) else ""
    return {"text": text[0].upper() + text[1:]} if text else {}


def _which_said(said: dict[str, Any]) -> dict[str, Any]:
    position = said.get("position")
    is_a_place = type(position) is int and position != 0
    return {**_text_said(said), **({"position": position} if is_a_place else {})}


def _icon_said(said: dict[str, Any]) -> dict[str, str]:
    icon = said.get("icon")
    return {"icon": icon} if isinstance(icon, str) and icon else {}


def _changes_said(said: dict[str, Any], half_was_said: bool) -> dict[str, Any]:
    new_text = _text_said({"text": said.get("new_text")})
    changes = {**new_text, **_when_said(said, half_was_said)}
    if new_text:
        # A picture goes with the words: it changes only when they do. Moving a reminder to
        # another hour leaves the picture that the user may have chosen by hand.
        changes.update(_icon_said(said))
    return {**changes, "only_today": True} if said.get("only_today") is True else changes


def _only_today_said(said: dict[str, Any]) -> dict[str, bool]:
    return {"only_today": said["only_today"]} if isinstance(said.get("only_today"), bool) else {}


def _when_said(said: dict[str, Any], half_was_said: bool) -> dict[str, Any]:
    """As completed_add and completed_change want it (assistant_brain.py).
    half_was_said: whether the sentence itself says morning or evening (SAYS_WHICH_HALF)."""
    when: dict[str, Any] = {}
    clock = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(said.get("time", "")).strip())
    if clock:
        when["hour"], when["minute"] = int(clock[1]), int(clock[2])
        if said.get("am_or_pm_is_known") is True and half_was_said:
            when["half"] = "am" if when["hour"] < 12 else "pm"
        elif said.get("am_or_pm_is_known") is True:
            # Not the sentence itself: what people say stays out of the log.
            log.warning("Gemini said that morning or evening was clear, and the sentence has no word for it. "
                        "Taken as the next %02d:%02d.", when["hour"], when["minute"])
    if said.get("repeat") == "daily":
        when["repeat"] = {"kind": "daily"}
    elif said.get("repeat") == "weekly":
        days = said.get("days")
        when["repeat"] = {"kind": "weekly", "days": [day for day in DAYS if isinstance(days, list) and day in days]}
    else:
        try:
            when["day"] = date.fromisoformat(said.get("date")).isoformat()
        except (TypeError, ValueError):
            pass
    return when
