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
from server.time_of_day_words import says_which_half_of_the_day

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


ICONS = ["bell", "pill", "phone", "meal", "water", "bed", "calendar", "heart"]


def understand_with_icons(google, sentence="a sentence", unfinished=None):
    brain = GeminiBrain("the-key", "a-model", 25, google.address, icons=ICONS, usual_icon="bell")
    return brain.understand(sentence, NOW, unfinished)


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
    assert "Answer it in English" in body["system_instruction"]     # the device has English letters only
    # "At eight" does not say morning or evening.
    assert "am_or_pm_is_known is false" in body["system_instruction"]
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


# ---- A reminder's picture -------------------------------------------------------------------------

def test_gemini_is_offered_the_catalogs_icons_and_no_other(google):
    google.says(text("Paris."))
    understand_with_icons(google)
    for function in ("add_reminder", "change_reminder"):
        icon = functions_sent(google)[function]["parameters"]["properties"]["icon"]
        assert icon["enum"] == ICONS
        assert "'bell' if no other fits" in icon["description"]
    assert "icon" not in functions_sent(google)["remove_reminder"]["parameters"]["properties"]


def test_without_a_catalog_of_icons_gemini_is_not_asked_for_one(google):
    google.says(text("Paris."))
    understand(google)
    assert "icon" not in functions_sent(google)["add_reminder"]["parameters"]["properties"]


def test_the_picture_gemini_chose_comes_with_the_reminder(google):
    google.says(call("add_reminder", text="Take my pills", time="21:00", icon="pill"))
    assert understand_with_icons(google).details["icon"] == "pill"


def test_a_reminder_without_a_picture_has_none_and_gets_the_usual_one_later(google):
    google.says(call("add_reminder", text="Take my pills", time="21:00"))
    assert "icon" not in understand_with_icons(google).details


def test_the_picture_waits_with_the_text_while_the_time_is_asked_for(google):
    google.says(call("add_reminder", text="Take my pills", icon="pill"))
    question = understand_with_icons(google)
    assert question.question == "At what time?"
    google.says(call("answer_the_question", time="21:00"))
    assert understand_with_icons(google, "at nine in the evening", question).details["icon"] == "pill"


def test_new_words_come_with_a_picture_and_a_new_time_alone_does_not(google):
    google.says(call("change_reminder", text="pills", new_text="Call mom", icon="phone"))
    assert understand_with_icons(google).details["changes"] == {"text": "Call mom", "icon": "phone"}
    # Moving it only: whatever Gemini says about a picture is not taken.
    google.says(call("change_reminder", text="pills", time="22:00", icon="phone"))
    assert "icon" not in understand_with_icons(google, "move the pills to 22:00").details["changes"]


def test_an_answer_that_gives_the_words_may_give_their_picture(google):
    google.says(text("ok"))
    understand_with_icons(google, "take my pills", Unfinished("add_reminder", {"time": "21:00"}, "text", "What should I remind you about?"))
    assert functions_sent(google)["answer_the_question"]["parameters"]["properties"]["icon"]["enum"] == ICONS
    understand_with_icons(google, "at nine", PILLS_WITHOUT_A_TIME)
    assert "icon" not in functions_sent(google)["answer_the_question"]["parameters"]["properties"]


IN_THE_MORNING = "stretch at nine in the morning"


@pytest.mark.parametrize("sentence, said, time, repeat", [
    ("stretch at nine", {"time": "09:00", "am_or_pm_is_known": False}, "21:00", {"kind": "once", "date": "2026-12-02"}),
    (IN_THE_MORNING, {"time": "09:00", "am_or_pm_is_known": True}, "09:00", {"kind": "once", "date": "2026-12-03"}),
    ("stretch at 21:00", {"time": "21:00"}, "21:00", {"kind": "once", "date": "2026-12-02"}),
    ("stretch on Friday at nine", {"time": "09:00", "date": "2026-12-04"}, "09:00", {"kind": "once", "date": "2026-12-04"}),
    ("stretch today at 12:20 pm", {"time": "12:20", "am_or_pm_is_known": True, "date": "2026-12-02"}, "12:20", {"kind": "once", "date": "2026-12-02"}),
    (IN_THE_MORNING + " every day", {"time": "09:00", "am_or_pm_is_known": True, "repeat": "daily"}, "09:00", {"kind": "daily"}),
    (IN_THE_MORNING + " every week", {"time": "09:00", "am_or_pm_is_known": True, "repeat": "weekly"}, "09:00", {"kind": "weekly", "days": ["thu"]}),
])
def test_which_moment_is_meant_is_decided_by_our_own_rule(google, sentence, said, time, repeat):
    google.says(call("add_reminder", text="Stretch", **said))
    details = understand(google, sentence).details
    assert (details["time"], details["repeat"]) == (time, repeat)


# It is 12:15. Gemini says, wrongly, that the user made clear which half of the day was meant.
# Believed, "nine" would be nine in the morning: hours ago, or tomorrow. The sentence has no
# word for morning or evening, so it is the next nine o'clock: this evening.
@pytest.mark.parametrize("sentence", [
    "remind me to stretch at nine",
    "remind me to stretch at 9",
    "remind me to stretch at 9:00",          # as a spoken sentence is often written down
    "remind me to stretch at nine o'clock",
    "I am tired, remind me to stretch at nine",   # "am" here is not "a.m."
])
def test_a_bare_nine_is_the_next_nine_whatever_gemini_says_about_it(google, sentence):
    google.says(call("add_reminder", text="Stretch", time="09:00", am_or_pm_is_known=True))
    details = understand(google, sentence).details
    assert (details["time"], details["repeat"]) == ("21:00", {"kind": "once", "date": "2026-12-02"})


# The same with minutes. It is 12:15, so the next "nine thirty" is this evening's.
@pytest.mark.parametrize("sentence, time, date", [
    ("stretch at nine thirty", "21:30", "2026-12-02"),
    ("stretch at 9:30", "21:30", "2026-12-02"),
    ("stretch at half past nine", "21:30", "2026-12-02"),
    ("I am late, stretch at nine thirty", "21:30", "2026-12-02"),
    ("stretch at nine thirty am", "09:30", "2026-12-03"),
    ("stretch at nine thirty a.m.", "09:30", "2026-12-03"),
    ("stretch at 9:30 AM", "09:30", "2026-12-03"),
    ("stretch at nine thirty in the morning", "09:30", "2026-12-03"),
])
def test_a_time_with_minutes_follows_the_same_rule(google, sentence, time, date):
    google.says(call("add_reminder", text="Stretch", time="09:30", am_or_pm_is_known=True))
    details = understand(google, sentence).details
    assert (details["time"], details["repeat"]) == (time, {"kind": "once", "date": date})


# However the minutes are said: the words between the hour and "am" are not read at all.
@pytest.mark.parametrize("minutes", ["ten", "fifteen", "twenty", "forty", "forty five", "fifty", "oh five",
                                     "and two thirds", "something"])
def test_am_after_any_minutes_in_words_is_the_morning(google, minutes):
    google.says(call("add_reminder", text="Stretch", time="09:20", am_or_pm_is_known=True))
    details = understand(google, f"stretch at nine {minutes} am").details
    assert details["repeat"] == {"kind": "once", "date": "2026-12-03"}   # tomorrow morning: today's has passed


@pytest.mark.parametrize("words", ["in the morning", "in the afternoon", "this afternoon", "in the evening", "at night",
                                   "tonight", "am", "pm", "a.m.", "p.m.", "AM", "PM"])
def test_every_word_for_a_half_of_the_day_is_known(words):
    assert says_which_half_of_the_day(f"remind me to stretch at three {words}")
    assert says_which_half_of_the_day(f"{words} at three remind me to stretch".capitalize())


def test_three_in_the_afternoon_is_three_in_the_afternoon(google):
    # It is 12:15. Gemini writes the hour as it was said, and says that the half is known.
    google.says(call("add_reminder", text="Stretch", time="15:00", am_or_pm_is_known=True))
    details = understand(google, "remind me to stretch at three in the afternoon").details
    assert (details["time"], details["repeat"]) == ("15:00", {"kind": "once", "date": "2026-12-02"})


def test_the_log_says_when_gemini_was_not_believed_and_not_what_was_said(google, caplog):
    google.says(call("add_reminder", text="Stretch", time="09:00", am_or_pm_is_known=True))
    understand(google, "remind me to stretch at nine")
    assert "morning or evening was clear" in caplog.text
    assert "stretch" not in caplog.text.lower()

    caplog.clear()
    understand(google, "remind me to stretch at nine in the morning")
    assert "morning or evening was clear" not in caplog.text


def test_a_bare_nine_today_is_not_called_passed(google):
    # What happened: "remind me at eight" in the afternoon. Gemini gave the time, said that
    # the half was known, and named today. That was eight in the morning of today, which had
    # passed, and the user was asked whether tomorrow was meant.
    google.says(call("add_reminder", text="Stretch", time="09:00", am_or_pm_is_known=True, date="2026-12-02"))
    details = understand(google, "remind me to stretch at nine").details
    assert (details["time"], details["repeat"]) == ("21:00", {"kind": "once", "date": "2026-12-02"})


@pytest.mark.parametrize("sentence", [
    "remind me to stretch at nine in the morning",
    "remind me to stretch at 9 am",
    "remind me to stretch at 9am",
    "remind me to stretch at nine a.m.",
    "remind me to stretch tomorrow morning at nine",
    "remind me to stretch at 09:00",
])
def test_when_the_sentence_says_morning_it_is_the_morning(google, sentence):
    google.says(call("add_reminder", text="Stretch", time="09:00", am_or_pm_is_known=True))
    details = understand(google, sentence).details
    assert (details["time"], details["repeat"]) == ("09:00", {"kind": "once", "date": "2026-12-03"})


def test_a_sentence_in_another_language_is_left_to_gemini(google):
    # Its words for morning and evening are not in our list, so Gemini's word is taken.
    google.says(call("add_reminder", text="Stretch", time="09:00", am_or_pm_is_known=True))
    details = understand(google, "תזכיר לי להתמתח בתשע בבוקר").details
    assert (details["time"], details["repeat"]) == ("09:00", {"kind": "once", "date": "2026-12-03"})


def test_moving_a_reminder_to_a_bare_hour_keeps_its_half_of_the_day(google):
    # "Move it to ten" says nothing of morning or evening, whatever Gemini adds: the reminder
    # stays in the half it was in (assistant_brain.changed_time_and_repeat).
    google.says(call("change_reminder", text="pills", time="10:00", am_or_pm_is_known=True))
    assert "half" not in understand(google, "move the pills to ten").details["changes"]
    google.says(call("change_reminder", text="pills", time="10:00", am_or_pm_is_known=True))
    assert understand(google, "move the pills to ten in the morning").details["changes"]["half"] == "am"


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
