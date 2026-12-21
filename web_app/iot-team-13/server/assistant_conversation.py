"""The voice assistant's conversation: where it stands, and how it moves on.

There is only one conversation at a time. It goes through these stages:

    idle        nothing is happening; the device shows its normal screen
    listening   the microphone is on (for 25 seconds at most)
    thinking    a sentence was heard, and it is being understood
    asking      a detail is missing, and the user was asked for it ("At what time?", for 60 seconds)
    confirming  a command is ready, and waits for Yes or No (for 30 seconds)
    done        it is over, with a result to show
    cancelled   it is over, and nothing was saved
    failed      it is over, because something went wrong

Every change adds one to `revision`. The device compares that number with the one it has,
the same way it already does with the layout, and fetches the conversation only when it grew.

This file knows nothing about the web, the AI model or the device. It only keeps the rules,
so that the tests can check every rule on its own.
"""
from __future__ import annotations

from typing import Any, Optional

from .display_characters import can_be_shown, with_plain_signs
from .timers import RealTimers

SECONDS_TO_CONFIRM = 30
# How long a clarifying question waits. After that, "at nine" is a sentence of its own, and not
# the answer to something that was asked an hour ago.
SECONDS_TO_ANSWER = 60
# The page stops listening after 20 seconds. This is for a page that was closed meanwhile: it
# is a little longer, so that a sentence that is on its way still arrives in time.
SECONDS_TO_LISTEN = 25

IDLE, LISTENING, THINKING, ASKING, CONFIRMING, DONE, CANCELLED, FAILED = (
    "idle", "listening", "thinking", "asking", "confirming", "done", "cancelled", "failed")


class WrongStage(Exception):
    """A step that does not fit where the conversation stands, such as Yes when nothing was asked."""


class AssistantConversation:
    def __init__(self, timers: Any = None):
        self._timers = timers or RealTimers()
        self.revision = 0
        self._stage = IDLE
        self._heard: Optional[str] = None
        self._message: Optional[str] = None
        self._command: Any = None
        # What was understood before a clarifying question. The conversation only keeps it, and
        # does not look inside: it is the brain that understands it (assistant_brain.py).
        self._unfinished: Any = None
        self._show: Optional[str] = None
        self._changed: Optional[dict[str, Any]] = None
        self._deadline: Optional[float] = None

    # ---- what the device and the web app read -------------------------------------------

    def _heard_if_it_can_be_shown(self) -> Optional[str]:
        """What was said, for "You said: ...". A sentence in other letters than English was
        refused, in whole or in part, and the device would show it as empty squares: such a
        sentence is not shown at all, and only the answer to it is.

        A curly apostrophe is no other letter: it is shown as the plain one, which the device
        can draw. The AI writes such signs when it writes down a recording."""
        if self._heard is None:
            return None
        with_signs_of_a_keyboard = with_plain_signs(self._heard)
        return with_signs_of_a_keyboard if can_be_shown(with_signs_of_a_keyboard) else None

    def as_json(self) -> dict[str, Any]:
        """The conversation as it is now, ready to send."""
        self._cancel_if_too_late()
        return {
            "revision": self.revision,
            "stage": self._stage,
            "heard": self._heard_if_it_can_be_shown(),
            "message": self._message,
            "show": self._show,
            "changed": self._changed,
            "seconds_left": self._seconds_left(),
        }

    @property
    def stage(self) -> str:
        self._cancel_if_too_late()
        return self._stage

    # ---- the steps ------------------------------------------------------------------------

    def start_listening(self) -> None:
        """The microphone was pressed. Whatever was going on is replaced, except a question
        that waits: the microphone is how its answer is spoken."""
        unfinished = self._what_waits_for_an_answer()
        question = self._message if unfinished is not None else None
        self._start_over(LISTENING)
        self._message = question   # it stays in sight while its answer is spoken
        self._wait_for_an_answer(unfinished)
        self._deadline = self._timers.now() + SECONDS_TO_LISTEN

    def stop_listening(self) -> None:
        """The microphone is off, and nothing was heard. A question that was waiting waits again.
        Nothing happens if the conversation has moved on already."""
        if self.stage == LISTENING:
            self._nothing_was_heard()

    def heard(self, sentence: Optional[str]) -> Any:
        """A sentence arrived, spoken or typed. It replaces whatever was going on.
        None: a recording arrived, and its words are not known yet. said() brings them.

        Gives back what was unfinished, if a question was waiting: the sentence may be its
        answer. None if nothing was."""
        unfinished = self._what_waits_for_an_answer()
        self._start_over(THINKING)
        self._heard = sentence
        return unfinished

    def said(self, sentence: str) -> None:
        """These are the words of the recording that arrived."""
        self._must_be(THINKING)
        self._heard = sentence
        self.revision += 1

    def drop(self) -> None:
        """The recording said "cancel". Nothing is saved."""
        self._must_be(THINKING)
        self._set(CANCELLED, message="Cancelled")

    def ask(self, question: str, unfinished: Any = None) -> None:
        """A detail is missing. The next sentence will be the answer, and `unfinished` (what
        was understood so far) is given back with it."""
        self._must_be(THINKING)
        self._set(ASKING, message=question)
        self._deadline = self._timers.now() + SECONDS_TO_ANSWER
        self._wait_for_an_answer(unfinished)

    def propose(self, summary: str, command: Any) -> None:
        """A command is ready. It is not carried out until the user says Yes."""
        self._must_be(THINKING)
        self._set(CONFIRMING, message=summary)
        self._command = command
        self._deadline = self._timers.now() + SECONDS_TO_CONFIRM

    def answer(self, yes: bool) -> Any:
        """Yes or No to the command that was proposed.

        Yes gives back the command, for the caller to carry out; the conversation then waits
        for finish() or fail(). No cancels, and gives back None.
        """
        self._must_be(CONFIRMING)
        command = self._command
        if not yes:
            self._set(CANCELLED, message="Cancelled")
            return None
        self._set(THINKING, message=None)
        return command

    def cancel(self) -> None:
        """The user dropped whatever was waiting for them. Nothing is saved."""
        if not self.waits_for_the_user():
            raise WrongStage("There is nothing to cancel.")
        self._set(CANCELLED, message="Cancelled")

    def waits_for_the_user(self) -> bool:
        return self.stage in (LISTENING, ASKING, CONFIRMING)

    def finish(self, result: str, show: Optional[str] = None, changed: Optional[dict[str, Any]] = None) -> None:
        """It worked. After a command, `show` names the widget whose screen the device should
        switch to, and `changed` says what to look for there (assistant_commands.py). After a
        question there is neither: the result is the answer."""
        self._must_be(THINKING)
        self._set(DONE, message=result)
        self._show = show
        self._changed = changed

    def fail(self, reason: str) -> None:
        """Something went wrong. Nothing was saved."""
        self._set(FAILED, message=reason)

    # ---- inside ---------------------------------------------------------------------------

    def _start_over(self, stage: str) -> None:
        self._heard = None
        self._set(stage, message=None)

    def _set(self, stage: str, message: Optional[str]) -> None:
        self._stage = stage
        self._message = message
        self._command = None
        self._show = None
        self._changed = None
        self._deadline = None
        self._unfinished = None
        self.revision += 1

    def _wait_for_an_answer(self, unfinished: Any) -> None:
        self._unfinished = unfinished
        self._unfinished_until = self._timers.now() + SECONDS_TO_ANSWER

    def _what_waits_for_an_answer(self) -> Any:
        if self._unfinished is None or self._timers.now() >= self._unfinished_until:
            return None
        return self._unfinished

    def _must_be(self, stage: str) -> None:
        self._cancel_if_too_late()
        if self._stage != stage:
            raise WrongStage(f"The conversation is {self._stage}, not {stage}.")

    def _cancel_if_too_late(self) -> None:
        """Nobody answered in time: the command is dropped and nothing is saved."""
        if self._stage == LISTENING and self._timers.now() >= self._deadline:
            self._nothing_was_heard()
        if self._stage in (ASKING, CONFIRMING) and self._timers.now() >= self._deadline:
            self._set(CANCELLED, message="Cancelled")

    def _nothing_was_heard(self) -> None:
        question, unfinished = self._message, self._unfinished
        if unfinished is None:
            self._set(CANCELLED, message="Nothing was heard.")
            return
        self._set(ASKING, message=question)
        self._deadline = self._timers.now() + SECONDS_TO_ANSWER
        self._wait_for_an_answer(unfinished)

    def _seconds_left(self) -> Optional[int]:
        if self._stage not in (LISTENING, ASKING, CONFIRMING):
            return None
        return max(0, round(self._deadline - self._timers.now()))
