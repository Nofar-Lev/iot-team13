"""The addresses of the voice assistant.

    GET  /api/assistant          the conversation as it is now
    POST /api/assistant          a sentence, spoken or typed:  {"text": "remind me to..."}
    POST /api/assistant/listening   the microphone was switched on, or off again with nothing
                                    heard:  {"on": true}
    POST /api/assistant/answer   Yes or No to what was proposed:  {"yes": true, "revision": 7}

Each answers with the conversation (assistant_conversation.py): its stage, its message, how many
seconds are left to answer, and its revision.

A sentence that is exactly "yes" or "no" is the answer to what was proposed, and exactly "cancel"
drops whatever is waiting. They are recognised here, so that they work the same typed and
spoken. A page that shows a question sends its revision with the sentence as well.

The revision in an answer says which question it is about: it is the one that came with the
question. An answer to a question that is no longer waiting is refused with status 409, and
the conversation as it is now is sent along.

Every change is announced on the live channel ("assistant", with the whole conversation), so
that every open page shows the same stage at once. Only running out of time is not announced:
a page knows the seconds that are left, and asks again when they are over.

This file joins the parts: the brain understands, the commands check and save, and the
conversation remembers where things stand.
"""
from __future__ import annotations

import threading
from datetime import datetime
from typing import Any, Callable, Optional

from flask import Blueprint, current_app, jsonify, request

from .assistant_brain import Answer, BrainFailed, Unfinished
from .assistant_commands import AssistantCommands, Ready, Refused
from .assistant_conversation import CONFIRMING, AssistantConversation
from .live_updates import LiveUpdates

# A sentence is a line or two. Anything much longer is not something a person said.
LONGEST_SENTENCE = 500

# Only these, and only alone: "no, at ten" is not a No.
YES_OR_NO = {"yes": True, "no": False}
CANCEL = "cancel"

SOMETHING_WENT_WRONG = "Something went wrong. Nothing was saved."


def create_assistant_api(commands: AssistantCommands, live_updates: LiveUpdates, clock: Callable[[], datetime],
                         brain: Any, conversation: Optional[AssistantConversation] = None) -> Blueprint:
    """clock: the date and the time of day it is now where the device is.
    brain: what understands the sentences (assistant_brain.py).
    conversation: the tests hand in their own."""
    assistant_api = Blueprint("assistant_api", __name__)
    conversation = conversation or AssistantConversation()

    # The server handles several requests at the same time, and they share one conversation.
    # Only one of them at a time may look at it and change it. Without this, a Yes that is
    # pressed on the laptop and on the phone in the same moment could add a reminder twice.
    one_at_a_time = threading.Lock()

    def announce() -> None:
        live_updates.announce("assistant", conversation.as_json())

    def move_on(outcome: Any) -> None:
        """Put what came out of the brain or the commands into the conversation."""
        if isinstance(outcome, Ready):
            conversation.propose(outcome.summary, outcome.command)
        elif isinstance(outcome, Unfinished):
            conversation.ask(outcome.question, outcome)
        elif isinstance(outcome, Refused):
            conversation.fail(outcome.reason)
        elif isinstance(outcome, Answer):
            conversation.finish(outcome.text)
        else:
            conversation.finish(outcome.message, outcome.show, outcome.changed)

    def something_went_wrong() -> None:
        # Without this, the card would say "Thinking…" for ever. The details go to the server's log.
        current_app.logger.exception("The assistant failed")
        conversation.fail(SOMETHING_WENT_WRONG)

    def answer_now(yes: bool, revision: int):
        """Yes or No to the question with this revision. The caller holds the lock."""
        now = conversation.as_json()
        if revision != now["revision"] or now["stage"] != CONFIRMING:
            problem = "This question is no longer waiting for an answer."
            return jsonify({"errors": [problem], "conversation": now}), 409
        command = conversation.answer(yes)
        if command is not None:
            try:
                move_on(commands.carry_out(command))
            except Exception:
                something_went_wrong()
        announce()
        return jsonify(conversation.as_json())

    @assistant_api.get("/api/assistant")
    def read_conversation():
        with one_at_a_time:
            return jsonify(conversation.as_json())

    @assistant_api.post("/api/assistant")
    def hear_a_sentence():
        body = request.get_json(silent=True)
        text = body.get("text") if isinstance(body, dict) else None
        if not isinstance(text, str) or text.strip() == "":
            return jsonify({"errors": ['Send the sentence as JSON: {"text": "..."}.']}), 400
        if len(text) > LONGEST_SENTENCE:
            return jsonify({"errors": [f"Keep it to {LONGEST_SENTENCE} characters."]}), 400
        about = body.get("revision")   # the question that was on the page, if there was one
        if about is not None and type(about) is not int:
            return jsonify({"errors": ['"revision" must be the number that came with the question.']}), 400

        word = text.strip(" .!").lower()
        with one_at_a_time:
            if word in YES_OR_NO and (about is not None or conversation.stage == CONFIRMING):
                return answer_now(YES_OR_NO[word], about if about is not None else conversation.revision)
            if word == CANCEL and conversation.waits_for_the_user():
                conversation.cancel()
                announce()
                return jsonify(conversation.as_json())
            unfinished = conversation.heard(text.strip())
            this_sentence = conversation.revision
            announce()

        # Not inside the lock: an AI model can take seconds, and a new sentence must not wait for it.
        understood, problem = None, None
        try:
            understood = brain.understand(text, clock(), unfinished)
        except Exception as error:
            problem = error

        with one_at_a_time:
            if conversation.revision != this_sentence:
                # Another sentence came while this one was being understood, and replaced it.
                return jsonify(conversation.as_json())
            try:
                if problem:
                    raise problem
                is_a_command = not isinstance(understood, (Unfinished, Answer))
                move_on(commands.prepare(understood) if is_a_command else understood)
            except BrainFailed as failure:
                conversation.fail(str(failure))
            except Exception:
                something_went_wrong()
            announce()
            return jsonify(conversation.as_json())

    @assistant_api.post("/api/assistant/listening")
    def microphone_on_or_off():
        body = request.get_json(silent=True)
        is_on = body.get("on") if isinstance(body, dict) else None
        if not isinstance(is_on, bool):
            return jsonify({"errors": ['Say whether the microphone is on: {"on": true}.']}), 400
        with one_at_a_time:
            if is_on:
                conversation.start_listening()
            else:
                conversation.stop_listening()
            announce()
            return jsonify(conversation.as_json())

    @assistant_api.post("/api/assistant/answer")
    def answer_yes_or_no():
        body = request.get_json(silent=True)
        yes = body.get("yes") if isinstance(body, dict) else None
        revision = body.get("revision") if isinstance(body, dict) else None
        if not isinstance(yes, bool) or type(revision) is not int:
            return jsonify({"errors": ['Send the answer as JSON: {"yes": true, "revision": 7}.']}), 400

        with one_at_a_time:
            return answer_now(yes, revision)

    return assistant_api
