"""The assistant's real brain, with a stand-in for Google's server on this computer.

These tests say what is sent, and what becomes of each kind of answer. They cannot say how well
Gemini understands people: tools/try_the_assistant.py asks the real one.
"""
import base64
import json
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from fake_brain import recording_of
from server import assistant_gemini
from server.assistant_brain import Answer, BrainFailed, Command, Unfinished
from server.assistant_gemini import GeminiBrain

NOW = datetime(2026, 12, 2, 12, 15)   # a Wednesday
PILLS_WITHOUT_A_TIME = Unfinished("add_reminder", {"text": "Take my pills"}, "time", "At what time?")


def call(name, **arguments):
    return {"type": "function_call", "id": "call_1", "name": name, "arguments": arguments}


def text(words):
    return {"type": "model_output", "content": [{"type": "text", "text": words}]}


class PretendGoogle:
    """Answers with whatever the test says, and keeps what it was asked."""

    def __init__(self):
        self.answers = []    # (status, body), one for each request; the last one is repeated
        self.asked = []      # (headers, body)
        google = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                google.asked.append((self.headers, body))
                status, answer = google.answers.pop(0) if len(google.answers) > 1 else google.answers[0]
                data = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.address = f"http://127.0.0.1:{self.server.server_port}/"
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def says(self, *steps):
        self.answers = [(200, {"status": "completed", "steps": list(steps)})]


@pytest.fixture
def google(monkeypatch):
    monkeypatch.setattr(assistant_gemini, "TRY_AGAIN_AFTER_SECONDS", 0.01)
    pretend = PretendGoogle()
    yield pretend
    pretend.server.shutdown()
    pretend.server.server_close()


def understand(google, sentence="a sentence", unfinished=None):
    return GeminiBrain("the-key", "a-model", 25, google.address).understand(sentence, NOW, unfinished)


def functions_sent(google):
    return {function["name"]: function for function in google.asked[-1][1]["tools"]}


# ---- What is sent -------------------------------------------------------------------------------

def test_the_sentence_the_time_and_the_functions_are_sent_and_are_not_to_be_kept(google):
    google.says(text("Paris."))
    understand(google, "What is the capital of France?")
    headers, body = google.asked[0]
    assert headers["x-goog-api-key"] == "the-key"
    assert body["model"] == "a-model"
    assert body["input"] == "What is the capital of France?"
    assert body["store"] is False
    assert "Wednesday, 2026-12-02, 12:15" in body["system_instruction"]
    assert set(functions_sent(google)) == {"add_reminder", "change_reminder", "remove_reminder"}
    assert "at most 25 characters" in json.dumps(functions_sent(google)["add_reminder"])


def test_while_a_question_waits_it_is_sent_with_only_what_can_answer_it(google):
    google.says(text("Hm."))
    understand(google, "at nine", PILLS_WITHOUT_A_TIME)
    assert "At what time?" in google.asked[0][1]["system_instruction"]
    answer = functions_sent(google)["answer_the_question"]["parameters"]["properties"]
    assert "time" in answer and "text" not in answer


# ---- Commands -----------------------------------------------------------------------------------

def test_a_weekly_reminder(google):
    """"add a weekly reminder at Monday to go shopping at 5:00 a.m.\""""
    google.says(call("add_reminder", text="go shopping", time="05:00", am_or_pm_is_known=True,
                     repeat="weekly", days=["mon"]))
    assert understand(google) == Command("add_reminder", {
        "text": "Go shopping", "time": "05:00", "repeat": {"kind": "weekly", "days": ["mon"]}})


@pytest.mark.parametrize("said, time, repeat", [
    ({"time": "09:00", "am_or_pm_is_known": False}, "21:00", {"kind": "once", "date": "2026-12-02"}),
    ({"time": "09:00", "am_or_pm_is_known": True}, "09:00", {"kind": "once", "date": "2026-12-03"}),
    ({"time": "21:00"}, "21:00", {"kind": "once", "date": "2026-12-02"}),
    ({"time": "09:00", "date": "2026-12-04"}, "09:00", {"kind": "once", "date": "2026-12-04"}),
    ({"time": "12:20", "am_or_pm_is_known": True, "date": "2026-12-02"}, "12:20", {"kind": "once", "date": "2026-12-02"}),
    ({"time": "09:00", "am_or_pm_is_known": True, "repeat": "daily"}, "09:00", {"kind": "daily"}),
    ({"time": "09:00", "am_or_pm_is_known": True, "repeat": "weekly"}, "09:00", {"kind": "weekly", "days": ["thu"]}),
])
def test_which_moment_is_meant_is_decided_by_our_own_rule(google, said, time, repeat):
    google.says(call("add_reminder", text="Stretch", **said))
    details = understand(google).details
    assert (details["time"], details["repeat"]) == (time, repeat)


@pytest.mark.parametrize("said, question", [
    ({}, "What should I remind you about?"),
    ({"text": "Stretch"}, "At what time?"),
    ({"text": "  ", "time": "21:00"}, "What should I remind you about?"),
    ({"text": "Stretch", "time": "25:00"}, "At what time?"),
    ({"text": "Stretch", "time": None, "date": "soon", "repeat": "monthly", "days": 7}, "At what time?"),
])
def test_what_was_not_said_or_makes_no_sense_is_asked_for(google, said, question):
    google.says(call("add_reminder", **said))
    assert understand(google).question == question


def test_removing(google):
    google.says(call("remove_reminder", text="pills"))
    assert understand(google) == Command("remove_reminder", {"text": "Pills"})
    google.says(call("remove_reminder", text="pills", only_today=True))
    assert understand(google) == Command("remove_reminder", {"text": "Pills", "only_today": True})
    google.says(call("remove_reminder"))
    assert understand(google).question == "Which reminder?"


def test_changing_gives_only_what_was_said(google):
    google.says(call("change_reminder", text="pills", time="10:00", am_or_pm_is_known=False))
    assert understand(google) == Command("change_reminder", {"text": "Pills", "changes": {"hour": 10, "minute": 0}})
    google.says(call("change_reminder", position=2, new_text="take vitamins", only_today=True))
    assert understand(google) == Command(
        "change_reminder", {"position": 2, "changes": {"text": "Take vitamins", "only_today": True}})


@pytest.mark.parametrize("place", [0, True, "two", None])
def test_a_place_that_makes_no_sense_counts_as_not_said(google, place):
    google.says(call("remove_reminder", position=place))
    assert understand(google).question == "Which reminder?"


# ---- Answers to a clarifying question -------------------------------------------------------------

def test_an_answer_completes_what_was_understood_before(google):
    google.says(call("answer_the_question", time="09:00", am_or_pm_is_known=False))
    assert understand(google, "at nine", PILLS_WITHOUT_A_TIME) == Command("add_reminder", {
        "text": "Take my pills", "time": "21:00", "repeat": {"kind": "once", "date": "2026-12-02"}})


def test_only_today_is_added_to_the_reminder_that_was_found(google):
    asked = Unfinished("remove_reminder", {"text": "Pills", "reminder_id": "r1"}, "only_today", "Only today?")
    google.says(call("answer_the_question", only_today=False))
    assert understand(google, "for good", asked) == Command(
        "remove_reminder", {"text": "Pills", "reminder_id": "r1", "only_today": False})


def test_which_one_is_answered_with_a_place_and_the_change_is_kept(google):
    asked = Unfinished("change_reminder", {"among": ["r1", "r2"], "changes": {"hour": 10, "minute": 0}}, "which", "Which one?")
    google.says(call("answer_the_question", position=2))
    assert understand(google, "the second one", asked) == Command(
        "change_reminder", {"among": ["r1", "r2"], "changes": {"hour": 10, "minute": 0}, "position": 2})


def test_what_should_change_is_added_to_what_is_known(google):
    asked = Unfinished("change_reminder", {"text": "Pills", "reminder_id": "r1", "changes": {"text": "Vitamins"}},
                       "change", "When should it be?")
    google.says(call("answer_the_question", time="22:00"))
    assert understand(google, "at ten", asked).details == {
        "text": "Pills", "reminder_id": "r1", "changes": {"text": "Vitamins", "hour": 22, "minute": 0}}


def test_a_new_command_forgets_the_question(google):
    google.says(call("remove_reminder", text="gym"))
    assert understand(google, "delete the gym one", PILLS_WITHOUT_A_TIME) == Command("remove_reminder", {"text": "Gym"})


# ---- Questions, and answers that cannot be used ---------------------------------------------------

def test_a_text_is_the_answer(google):
    google.says({"type": "thought", "signature": "x"}, text("Paris."))
    assert understand(google) == Answer("Paris.")


def test_two_things_at_once_are_not_half_done(google):
    google.says(call("add_reminder", text="A", time="21:00"), call("add_reminder", text="B", time="22:00"))
    assert "One thing at a time" in understand(google).text


@pytest.mark.parametrize("steps", [[], [call("order_pizza")], [text("  ")], ["nonsense"]])
def test_an_answer_with_nothing_in_it_is_said(google, steps):
    google.says(*steps)
    with pytest.raises(BrainFailed, match="did not understand"):
        understand(google)


# ---- When Google does not help --------------------------------------------------------------------

@pytest.mark.parametrize("status, words, times_asked", [
    (429, "limit is used up", 1), (400, "refused", 1), (403, "refused", 1), (503, "did not answer", 2),
])
def test_a_refusal_says_what_it_means(google, status, words, times_asked):
    google.answers = [(status, {"error": {"message": "no"}})]
    with pytest.raises(BrainFailed, match=words):
        understand(google)
    assert len(google.asked) == times_asked


def test_a_busy_server_is_asked_once_more(google):
    google.answers = [(503, {}), (200, {"steps": [text("Paris.")]})]
    assert understand(google) == Answer("Paris.")


def test_an_answer_that_is_not_json(google):
    google.answers = [(200, b"<html>")]
    with pytest.raises(BrainFailed, match="did not answer"):
        understand(google)


def test_no_connection():
    with pytest.raises(BrainFailed, match="did not answer"):
        GeminiBrain("the-key", "a-model", 25, "http://127.0.0.1:1/").understand("hello", NOW)


def test_a_server_that_is_too_slow(monkeypatch):
    monkeypatch.setattr(assistant_gemini, "LONGEST_WAIT_SECONDS", 0)   # at least one second is always given
    import socket
    with socket.socket() as silent:
        silent.bind(("127.0.0.1", 0))
        silent.listen()   # it takes the request, and never answers
        with pytest.raises(BrainFailed, match="did not answer"):
            GeminiBrain("the-key", "a-model", 25, f"http://127.0.0.1:{silent.getsockname()[1]}/").understand("hi", NOW)


def test_the_key_is_not_in_the_log(google, caplog):
    google.answers = [(403, {"error": {"message": "bad key"}})]
    with pytest.raises(BrainFailed):
        understand(google)
    assert "bad key" in caplog.text and "the-key" not in caplog.text


# ---- A recording ----------------------------------------------------------------------------------

def write_down(google, question=None, sound=b"the sound"):
    return GeminiBrain("the-key", "a-model", 25, google.address).write_down(sound, question)


def test_a_recording_is_sent_to_be_written_down_and_not_to_be_kept(google):
    google.says(text(" remind me to walk\n at 9 pm "))
    assert write_down(google) == "remind me to walk at 9 pm"
    (_, sent), = google.asked
    assert sent["input"] == [{"type": "audio", "data": base64.b64encode(b"the sound").decode(), "mime_type": "audio/wav"}]
    assert sent["store"] is False and "tools" not in sent


def test_a_recording_is_made_much_smaller_before_it_is_sent(google):
    google.says(text("remind me to walk"))
    five_seconds = recording_of("a sound " * 20_000)
    write_down(google, sound=five_seconds)
    (_, sent), = google.asked
    (audio,) = sent["input"]
    assert audio["mime_type"] == "audio/mp3"
    mp3 = base64.b64decode(audio["data"])
    assert mp3[0] == 0xFF and mp3[1] & 0xE0 == 0xE0      # how every piece of an MP3 begins
    assert 1000 < len(mp3) < len(five_seconds) / 8


def test_without_the_mp3_library_the_recording_is_sent_as_it_is(google, monkeypatch):
    monkeypatch.setattr(assistant_gemini, "lameenc", None)
    google.says(text("remind me to walk"))
    sound = recording_of("a sound")
    assert write_down(google, sound=sound) == "remind me to walk"
    (audio,) = google.asked[0][1]["input"]
    assert (audio["mime_type"], base64.b64decode(audio["data"])) == ("audio/wav", sound)


def test_the_question_that_was_asked_helps_to_hear_the_answer(google):
    google.says(text("nine"))
    write_down(google, "At what time?")
    assert "At what time?" in google.asked[0][1]["system_instruction"]


@pytest.mark.parametrize("steps", [[text("NO_WORDS")], [text("NO_WORDS.")], [text("  ")], []])
def test_a_recording_without_words_gives_nothing(google, steps):
    google.says(*steps)
    assert write_down(google) == ""


def test_a_recording_that_is_refused_says_why(google):
    google.answers = [(429, {})]
    with pytest.raises(BrainFailed, match="limit"):
        write_down(google)


def test_without_a_key_a_recording_is_not_sent():
    with pytest.raises(BrainFailed, match="not set up"):
        GeminiBrain(None, "a-model", 25).write_down(b"the sound")
