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

A new command is one more entry in FUNCTIONS, and one more line in _understood.
"""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.request
from datetime import date, datetime
from typing import Any, Optional

from .assistant_brain import (
    ADD_REMINDER, CHANGE_REMINDER, REMOVE_REMINDER, Answer, BrainFailed, Understood, Unfinished, completed_add,
    completed_change, completed_remove,
)

ADDRESS = "https://generativelanguage.googleapis.com/v1beta/interactions"
# The version of Google's address that this file was written for.
API_REVISION = "2026-05-20"

LONGEST_WAIT_SECONDS = 10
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
        "description": "True if the user made clear which half of the day it is: am, pm, morning, evening, tonight, "
                       "noon, a 24-hour time, or 'in ten minutes'. False for a bare 'at nine'.",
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


def _functions(longest_text: int) -> list[dict[str, Any]]:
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
        _function(ADD_REMINDER, "Add a new reminder.", {"text": text, **WHEN}),
        _function(REMOVE_REMINDER, "Remove (delete, cancel, skip) a reminder that exists.", {
            "text": CALLED, "position": POSITION, "only_today": ONLY_TODAY,
        }),
        _function(CHANGE_REMINDER, "Change a reminder that exists: move it to another time or day, change how it "
                                   "repeats, or change its words. Give only what should be different.", {
            "text": CALLED, "position": POSITION, "new_text": new_text, **WHEN, "only_today": CHANGE_ONLY_TODAY,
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

If the user wants a reminder added, changed or removed, call the function. Call it also when a detail
is missing: leave that detail out, and the program asks for it. Never invent a detail. Never
say that something was added, changed or removed: the program does that, after the user confirms.

"Move", "change", "reschedule" and "rename" are about a reminder that exists: never add a new one
for them. If a reminder is to be moved by an amount, such as "an hour later", leave the time
out: you do not know its old time.

You cannot see the reminders. If the user asks which there are, say that the Reminders list on
the website shows them. A reminder can come once, every day, or every week on chosen days. If
another repeat is asked for, say that it is not possible.

Anything else is a question. Answer it in the user's language, in at most three short
sentences of plain text, with no Markdown. You do not know today's news, weather or prices: say
so if you are asked."""


class GeminiBrain:
    def __init__(self, api_key: Optional[str], model: str, longest_text: int, address: str = ADDRESS):
        """api_key: None if the server was started without one. Then the assistant says so, and
        the rest of the app works. address: the tests have a stand-in for Google's."""
        self._api_key = api_key
        self._model = model
        self._longest_text = longest_text
        self._address = address

    def understand(self, sentence: str, now: datetime, unfinished: Optional[Unfinished] = None) -> Understood:
        if not self._api_key:
            raise BrainFailed(NOT_SET_UP)
        functions = _functions(self._longest_text)
        instructions = INSTRUCTIONS.format(now=now)
        if unfinished is not None:
            functions.append(_function(
                ANSWER_THE_QUESTION, "The sentence answers the question that the user was just asked.",
                WHAT_ANSWERS[unfinished.missing]))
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
        return self._understood(answer, now, unfinished)

    # ---- Reading the answer ---------------------------------------------------------------------

    def _understood(self, answer: Any, now: datetime, unfinished: Optional[Unfinished]) -> Understood:
        steps = answer.get("steps") if isinstance(answer, dict) else None
        steps = [step for step in steps if isinstance(step, dict)] if isinstance(steps, list) else []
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
            return completed_add({**known, **_text_said(said), **_when_said(said)}, now)
        if name == REMOVE_REMINDER:
            return completed_remove({**known, **_which_said(said), **_only_today_said(said)})
        if name == CHANGE_REMINDER:
            changes = {**known.get("changes", {}), **_changes_said(said)}
            return completed_change({**known, **_which_said(said), "changes": changes})
        raise BrainFailed(NOT_UNDERSTOOD)   # a function that does not exist

    # ---- Asking ---------------------------------------------------------------------------------

    def _ask(self, question: dict[str, Any]) -> Any:
        request = urllib.request.Request(
            self._address, data=json.dumps(question).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": self._api_key,
                     "Api-Revision": API_REVISION})
        give_up_at = time.monotonic() + LONGEST_WAIT_SECONDS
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


def _changes_said(said: dict[str, Any]) -> dict[str, Any]:
    changes = {**_text_said({"text": said.get("new_text")}), **_when_said(said)}
    return {**changes, "only_today": True} if said.get("only_today") is True else changes


def _only_today_said(said: dict[str, Any]) -> dict[str, bool]:
    return {"only_today": said["only_today"]} if isinstance(said.get("only_today"), bool) else {}


def _when_said(said: dict[str, Any]) -> dict[str, Any]:
    """As completed_add and completed_change want it (assistant_brain.py)."""
    when: dict[str, Any] = {}
    clock = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(said.get("time", "")).strip())
    if clock:
        when["hour"], when["minute"] = int(clock[1]), int(clock[2])
        if said.get("am_or_pm_is_known") is True:
            when["half"] = "am" if when["hour"] < 12 else "pm"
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
