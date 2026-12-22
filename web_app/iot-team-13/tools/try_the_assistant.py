"""Asks the REAL Gemini what it understands from some sentences. Nothing is saved.

The tests use a stand-in, so they cannot say how well Gemini understands people. This can. It
uses the quota of your key: one request for each sentence. Run it from web_app/iot-team-13:

    python tools/try_the_assistant.py                          the sentences below
    python tools/try_the_assistant.py "wake me up at six"      your own

For the list it pretends that it is Wednesday, 2 December 2026, 12:15, so that the right answers
are always the same; one is marked OK if what was understood is what we meant. Your own
sentences are asked with the real date and time.
"""
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.assistant_brain import Answer, BrainFailed, Command, Unfinished  # noqa: E402
from server.assistant_gemini import GeminiBrain  # noqa: E402
from server.config import ServerConfig  # noqa: E402
from server.local_time import device_clock, real_clock  # noqa: E402
from server.reminder_catalog import ReminderCatalog  # noqa: E402

NOW = datetime(2026, 12, 2, 12, 15)
# The free tier allows only so many requests a minute.
SECONDS_BETWEEN = 4.5


def once(date):
    return {"kind": "once", "date": date}


def weekly(*days):
    return {"kind": "weekly", "days": list(days)}


TODAY, TOMORROW, FRIDAY, DAILY = once("2026-12-02"), once("2026-12-03"), once("2026-12-04"), {"kind": "daily"}

# (the sentence, what we meant). For a new reminder: a word of its text, its time, its repeat.
# For one to be changed: which one (a word of it, or its place in the list), and the changes.
SENTENCES = [
    ("remind me to take my pills at nine", ("pills", "21:00", TODAY)),
    ("add a weekly reminder at Monday to go shopping at 5:00 a.m.", ("shopping", "05:00", weekly("mon"))),
    ("remind me to do sport everyday at 5am", ("sport", "05:00", DAILY)),
    ("don't let me forget to call Dana on Friday at noon", ("dana", "12:00", FRIDAY)),
    ("remind me in five minutes to check the oven", ("oven", "12:20", TODAY)),
    ("tomorrow morning at half past seven I need to water the plants", ("plants", "07:30", TOMORROW)),
    ("take my pails at nine in the evening every day", ("pills", "21:00", DAILY)),
    ("remind me every Sunday and Wednesday at 6 pm that I have to take out the trash bins before the neighbours complain",
     ("", "18:00", weekly("sun", "wed"))),
    ("remind me to stretch", "At what time?"),
    ("add a reminder", "What should I remind you about?"),
    ("delete my pills reminder", "remove pills"),
    ("please get rid of the one about shopping", "remove shopping"),
    ("what is the capital of France", "an answer"),
    ("what is the weather now", "an answer"),
    ("move my pills to ten", {"which": "pills", "changes": {"hour": 10, "minute": 0}}),
    ("change the second reminder to 7:30 in the morning",
     {"which": 2, "changes": {"hour": 7, "minute": 30, "half": "am"}}),
    ("rename the shopping reminder to buy milk", {"which": "shopping", "changes": {"text": "Buy milk"}}),
    ("make the gym one every Tuesday", {"which": "gym", "changes": {"repeat": weekly("tue")}}),
    ("remove the last reminder", "remove -1"),
]


def is_called(understood, which):
    """which: a word of the reminder's text, or its place in the list."""
    if isinstance(which, int):
        return understood.details.get("position") == which
    return which in understood.details.get("text", "").lower()


def is_what_we_meant(understood, meant, longest_text):
    if isinstance(meant, tuple):
        word, at, repeat = meant
        details = understood.details if isinstance(understood, Command) else {}
        return (word in details.get("text", "").lower() and 0 < len(details.get("text", "")) <= longest_text
                and details.get("time") == at and details.get("repeat") == repeat)
    if isinstance(meant, dict):
        return isinstance(understood, Command) and understood.name == "change_reminder" \
            and is_called(understood, meant["which"]) and understood.details["changes"] == meant["changes"]
    if meant == "an answer":
        return isinstance(understood, Answer)
    if meant.startswith("remove "):
        return isinstance(understood, Command) and understood.name == "remove_reminder" \
            and is_called(understood, -1 if meant == "remove -1" else meant.split()[1])
    return isinstance(understood, Unfinished) and understood.question == meant


def main():
    config = ServerConfig()
    if not config.gemini_api_key:
        sys.exit("There is no key. Set GEMINI_API_KEY first (README.md says how), in a new terminal.")
    catalog = ReminderCatalog.load(config.reminder_catalog_path)
    brain = GeminiBrain(config.gemini_api_key, config.gemini_model, catalog.longest_text,
                        icons=catalog.icon_ids, usual_icon=catalog.raw["usual_icon"])
    sentences = [(sentence, None) for sentence in sys.argv[1:]] or SENTENCES

    now = device_clock(real_clock, config.device_time_zone)() if sys.argv[1:] else NOW
    which_day = "the real time" if sys.argv[1:] else "a pretend time, always the same"
    print(f"Asking {config.gemini_model}, {len(sentences)} sentence(s)")
    print(f"as if it is now {now:%A, %d %B %Y, %H:%M} ({which_day})\n")
    right = 0
    for number, (sentence, meant) in enumerate(sentences):
        if number:
            time.sleep(SECONDS_BETWEEN)
        started = time.monotonic()
        try:
            understood = brain.understand(sentence, now)
        except BrainFailed as failure:
            sys.exit(f"   {sentence}\n     {failure}")
        seconds = time.monotonic() - started
        is_right = meant is not None and is_what_we_meant(understood, meant, catalog.longest_text)
        right += is_right
        mark = "  " if meant is None else "OK" if is_right else "??"
        print(f"{mark} {sentence}\n     {understood}   ({seconds:.1f} s)")
    if not sys.argv[1:]:
        print(f"\n{right} of {len(sentences)} understood as we meant them.")


if __name__ == "__main__":
    main()
