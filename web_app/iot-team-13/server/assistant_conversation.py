"""The voice assistant's conversation: where it stands, and how it moves on.

There is only one conversation at a time. It goes through these stages:

    idle        nothing is happening; the device shows its normal screen
    listening   the microphone is on
    thinking    a sentence was heard, and it is being understood
    asking      a detail is missing, and the user was asked for it ("At what time?")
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

from .timers import RealTimers

SECONDS_TO_CONFIRM = 30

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
        self._command: Optional[dict[str, Any]] = None
        self._show: Optional[str] = None
        self._deadline: Optional[float] = None

    # ---- what the device and the web app read -------------------------------------------

    def as_json(self) -> dict[str, Any]:
        """The conversation as it is now, ready to send."""
        self._cancel_if_too_late()
        return {
            "revision": self.revision,
            "stage": self._stage,
            "heard": self._heard,
            "message": self._message,
            "show": self._show,
            "seconds_left": self._seconds_left(),
        }

    @property
    def stage(self) -> str:
        self._cancel_if_too_late()
        return self._stage

    # ---- the steps ------------------------------------------------------------------------

    def start_listening(self) -> None:
        """The microphone was pressed. Whatever was going on is replaced."""
        self._start_over(LISTENING)

    def heard(self, sentence: str) -> None:
        """A sentence arrived, spoken or typed. It replaces whatever was going on."""
        self._start_over(THINKING)
        self._heard = sentence

    def ask(self, question: str) -> None:
        """A detail is missing. The next sentence will be the answer."""
        self._must_be(THINKING)
        self._set(ASKING, message=question)

    def propose(self, summary: str, command: dict[str, Any]) -> None:
        """A command is ready. It is not carried out until the user says Yes."""
        self._must_be(THINKING)
        self._set(CONFIRMING, message=summary)
        self._command = command
        self._deadline = self._timers.now() + SECONDS_TO_CONFIRM

    def answer(self, yes: bool) -> Optional[dict[str, Any]]:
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

    def finish(self, result: str, show: Optional[str] = None) -> None:
        """It worked. `show` names the widget whose screen the device should switch to."""
        self._must_be(THINKING)
        self._set(DONE, message=result)
        self._show = show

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
        self._deadline = None
        self.revision += 1

    def _must_be(self, stage: str) -> None:
        self._cancel_if_too_late()
        if self._stage != stage:
            raise WrongStage(f"The conversation is {self._stage}, not {stage}.")

    def _cancel_if_too_late(self) -> None:
        """Nobody answered in time: the command is dropped and nothing is saved."""
        if self._stage == CONFIRMING and self._timers.now() >= self._deadline:
            self._set(CANCELLED, message="Cancelled")

    def _seconds_left(self) -> Optional[int]:
        if self._stage != CONFIRMING:
            return None
        return max(0, round(self._deadline - self._timers.now()))
