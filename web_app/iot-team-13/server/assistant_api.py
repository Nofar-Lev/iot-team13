"""The addresses of the voice assistant.

    GET  /api/assistant          the conversation as it is now
    POST /api/assistant          a sentence, spoken or typed:  {"text": "remind me to..."}
    POST /api/assistant/listening   the microphone was switched on, or off again with nothing
                                    heard:  {"on": true}
    POST /api/assistant/sound    a sentence spoken to the device: a WAV file, and nothing else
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

import io
import threading
import wave
from datetime import datetime
from typing import Any, Callable, Optional

from flask import Blueprint, current_app, jsonify, request

from .assistant_brain import Answer, BrainFailed, Unfinished
from .assistant_commands import AssistantCommands, Ready, Refused
from .assistant_conversation import CONFIRMING, THINKING, AssistantConversation
from .display_characters import can_be_shown, only_what_can_be_shown, with_plain_signs
from .live_updates import LiveUpdates

# A sentence is a line or two. Anything much longer is not something a person said.
LONGEST_SENTENCE = 500

# Only these, and only alone: "no, at ten" is not a No.
YES_OR_NO = {"yes": True, "no": False}
CANCEL = "cancel"

# The device records 15 seconds at most: one channel, 16 bits, 16000 samples a second.
SOUND_RATE = 16000
LONGEST_SOUND_SECONDS = 20
LARGEST_SOUND_BYTES = SOUND_RATE * 2 * LONGEST_SOUND_SECONDS + 1024   # and the file's header
NO_WORDS_HEARD = "I did not hear any words. Nothing was saved. Please try again."

SOMETHING_WENT_WRONG = "Something went wrong. Nothing was saved."
# The answer to a sentence that is not a command and is not in English.
ENGLISH_ONLY_REPLY = "English only."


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
        return understand_and_move_on(text, unfinished, this_sentence)

    def understand_and_move_on(text: str, unfinished: Any, this_sentence: int):
        """The caller does not hold the lock: an AI model can take seconds, and a new sentence must
        not wait for it. this_sentence: the revision that tells whether another one came since."""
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
                if isinstance(understood, Answer) and not can_be_shown(with_plain_signs(text)):
                    # Not a command, and not in English: the device could show neither the
                    # question nor an answer in its language. A reminder that is asked for in
                    # other letters is a command, and the reminders' own rule refuses its text.
                    understood = Answer(ENGLISH_ONLY_REPLY)
                elif isinstance(understood, Answer):
                    # The AI is told to answer in English letters. Whatever else it still
                    # writes (it was talked into a Hebrew letter, or it likes a curly
                    # apostrophe) is taken out, or made plain: the device has no picture for it.
                    understood = Answer(only_what_can_be_shown(understood.text).strip() or ENGLISH_ONLY_REPLY)
                is_a_command = not isinstance(understood, (Unfinished, Answer))
                move_on(commands.prepare(understood) if is_a_command else understood)
            except BrainFailed as failure:
                conversation.fail(str(failure))
            except Exception:
                something_went_wrong()
            announce()
            return jsonify(conversation.as_json())

    @assistant_api.post("/api/assistant/sound")
    def hear_a_recording():
        # The rest of the app refuses anything above 64 KB, and 15 seconds of sound are 480 KB. So the
        # limit is checked here, and the bytes are taken from under Flask, which checks its own.
        length = request.content_length
        if not length:
            return jsonify({"errors": ["Send the recording as a WAV file."]}), 400
        if length > LARGEST_SOUND_BYTES:
            return jsonify({"errors": [f"Keep it to {LONGEST_SOUND_SECONDS} seconds."]}), 413
        sound = request.environ["wsgi.input"].read(length)
        if not _is_a_recording(sound, length):
            return jsonify({"errors": [f"Send a WAV file: one channel, 16 bits, {SOUND_RATE} samples a second."]}), 400

        with one_at_a_time:
            unfinished = conversation.heard(None)
            this_sentence = conversation.revision
            announce()

        text, problem = "", None
        try:
            text = brain.write_down(sound, unfinished.question if unfinished else None)[:LONGEST_SENTENCE].strip()
        except Exception as error:
            problem = error

        with one_at_a_time:
            if conversation.revision != this_sentence:
                return jsonify(conversation.as_json())   # another sentence replaced it
            try:
                if problem:
                    raise problem
                if text and text.strip(" .!").lower() != CANCEL:
                    conversation.said(text)
                    this_sentence = conversation.revision
                elif text:
                    conversation.drop()
                elif unfinished is not None:
                    conversation.ask(unfinished.question, unfinished)   # it waits again
                else:
                    conversation.fail(NO_WORDS_HEARD)
            except BrainFailed as failure:
                conversation.fail(str(failure))
            except Exception:
                something_went_wrong()
            announce()
            if conversation.stage != THINKING:
                return jsonify(conversation.as_json())
        return understand_and_move_on(text, unfinished, this_sentence)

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


def _is_a_recording(sound: bytes, length: int) -> bool:
    """A whole WAV file with some sound in it, in the one form that the device sends."""
    if len(sound) != length:
        return False   # the connection broke in the middle
    try:
        with wave.open(io.BytesIO(sound)) as file:
            form = (file.getnchannels(), file.getsampwidth(), file.getframerate())
            return form == (1, 2, SOUND_RATE) and len(file.readframes(file.getnframes())) > 0
    except (wave.Error, EOFError):
        return False
