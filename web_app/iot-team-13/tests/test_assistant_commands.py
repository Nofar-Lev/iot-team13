"""Carrying out the assistant's commands: each rule, with a real store in a temporary database.

The pretend moment is Wednesday, 2 December 2026, 12:15. The reminders were set that morning.
"""
import queue
from datetime import date

import pytest

from fake_brain import FakeBrain
from reminder_helpers import (
    DEVICE_TIME_ZONE, WEDNESDAY, ClockTheTestSets, call_grandma, dentist, evening_pills, morning_pills)
from server.assistant_brain import Command, Unfinished
from server.assistant_commands import AssistantCommands, Done, Ready, Refused
from server.database import Database
from server.day_closing import DayClosing
from server.item_reports_store import ItemReportsStore
from server.live_updates import LiveUpdates
from server.past_days_store import PastDaysStore
from server.reminder_catalog import ReminderCatalog
from server.reminder_store import ReminderStore, as_the_admin_wrote_it

TODAY = date(2026, 12, 2)


class Everything:
    """The commands, and what they work on."""

    def __init__(self, config, *reminders):
        self.clock = ClockTheTestSets("2026-12-02 07:00")
        database = Database(config.database_path)
        self.store = ReminderStore(database, is_good=lambda reminder: True, clock=self.clock,
                                   device_time_zone=DEVICE_TIME_ZONE.key)
        self.past_days = PastDaysStore(database)
        self.reports = ItemReportsStore(database)
        live_updates = LiveUpdates()
        self.commands = AssistantCommands(
            self.store, ReminderCatalog.load(config.reminder_catalog_path),
            DayClosing(self.store, self.past_days, self.reports), self.reports, live_updates, self.clock.device_time)
        for reminder in reminders:
            self.store.add(reminder)
        self.page = live_updates.add_listener("home")
        self.clock.set("2026-12-02 12:15")

    def say(self, sentence, unfinished=None):
        """What the user is shown after a sentence, the brain included."""
        return self.commands.prepare(FakeBrain().understand(sentence, self.clock.device_time(), unfinished))

    def texts(self):
        return [reminder["text"] for reminder in self.store.all()]

    def a_page_was_told(self):
        try:
            return self.page.next_news(wait_seconds=0.01) == ("reminders", {"revision": self.store.revision()})
        except queue.Empty:
            return False


@pytest.fixture
def with_reminders(config):
    return lambda *reminders: Everything(config, *reminders)


# ---- Adding ---------------------------------------------------------------------------------

def test_adding_saves_only_after_the_yes(with_reminders):
    app = with_reminders()
    ready = app.say("remind me to take my pills at nine")
    assert ready.summary == "Add reminder: Take my pills, once, today at 21:00?"
    assert app.texts() == [] and not app.a_page_was_told()

    done = app.commands.carry_out(ready.command)
    assert done == Done("Added ✓", show="reminders", changed={
        "reminder_id": app.store.all()[0]["id"], "removed": False, "is_today": True})
    assert [as_the_admin_wrote_it(reminder) for reminder in app.store.all()] == [
        {"text": "Take my pills", "time": "21:00", "repeat": {"kind": "once", "date": WEDNESDAY}, "icon": "bell"}]
    assert app.a_page_was_told()


@pytest.mark.parametrize("words, when", [
    ("every day at 9 pm", "every day at 21:00"),
    ("every Wednesday and Sunday at 9 pm", "every Sunday and Wednesday at 21:00"),
    ("tomorrow at 9 am", "once, tomorrow at 09:00"),
])
def test_the_summary_says_exactly_when(with_reminders, words, when):
    assert with_reminders().say(f"remind me to stretch {words}").summary == f"Add reminder: Stretch, {when}?"


@pytest.mark.parametrize("words, message", [
    ("tomorrow at 9 am", "Added ✓ Once, tomorrow at 09:00"),
    ("every day at 9 am", "Added ✓ Every day at 09:00"),    # today's nine o'clock has passed
])
def test_one_that_is_not_in_todays_list_says_when_it_comes(with_reminders, words, message):
    app = with_reminders()
    done = app.commands.carry_out(app.say(f"remind me to stretch {words}").command)
    assert (done.message, done.changed["is_today"]) == (message, False)


def test_a_date_further_away_is_said_in_full(with_reminders):
    assert "once, on Wednesday, 9 December at 14:30" in with_reminders(dentist()).say("delete the reminder dentist").summary


@pytest.mark.parametrize("sentence, reason, answer, summary", [
    ("remind me to water all of the plants in the garden every day at nine", "25 characters",
     "water the plants", "Add reminder: Water the plants, every day at 21:00?"),
    ("remind me to stretch today at 8 am", "already passed",
     "at nine", "Add reminder: Stretch, once, today at 21:00?"),
    ("remind me to לקחת כדורים every day at nine", "English letters",
     "take my pills", "Add reminder: Take my pills, every day at 21:00?"),
])
def test_what_the_form_refuses_is_asked_for_again_and_the_rest_is_kept(with_reminders, sentence, reason, answer, summary):
    app = with_reminders()
    question = app.say(sentence)
    assert isinstance(question, Unfinished) and reason in question.question
    assert app.say(answer, question).summary == summary


# ---- A reminder's picture ---------------------------------------------------------------------------

def icons(app):
    return {reminder["text"]: reminder["icon"] for reminder in app.store.all()}


def add_command(**details):
    return Command("add_reminder", {"text": "Take my pills", "time": "21:00",
                                    "repeat": {"kind": "once", "date": "2026-12-02"}, **details})


@pytest.mark.parametrize("chosen, kept", [
    ({"icon": "pill"}, "pill"),          # the one that was chosen
    ({}, "bell"),                        # none was chosen: the usual one
    ({"icon": "rocket"}, "bell"),        # one that the catalog does not have
    ({"icon": ""}, "bell"),
    ({"icon": 7}, "bell"),
])
def test_a_new_reminder_gets_the_picture_that_was_chosen_or_the_usual_one(with_reminders, chosen, kept):
    app = with_reminders()
    ready = app.commands.prepare(add_command(**chosen))
    assert ready.summary == "Add reminder: Take my pills, once, today at 21:00?"    # the picture is not asked about
    app.commands.carry_out(ready.command)
    assert icons(app) == {"Take my pills": kept}


def test_the_picture_is_kept_when_the_time_has_to_be_said_again(with_reminders):
    app = with_reminders()
    question = app.commands.prepare(add_command(time="08:00", icon="pill"))    # it is 12:15: passed
    assert "already passed" in question.question
    assert question.known == {"text": "Take my pills", "icon": "pill"}


def test_new_words_bring_their_picture_and_no_one_is_asked(with_reminders):
    app = with_reminders(evening_pills())
    was = icons(app)["Evening pills"]
    ready = app.commands.prepare(Command("change_reminder", {"text": "pills", "changes": {"text": "Call mom", "icon": "phone"}}))
    assert "phone" not in ready.summary.lower() or "Call mom" in ready.summary
    app.commands.carry_out(ready.command)
    assert icons(app) == {"Call mom": "phone"} and was != "phone"


@pytest.mark.parametrize("changes", [
    {"hour": 10, "minute": 0, "icon": "phone"},        # the same words: the picture is not touched
    {"text": "Night pills", "icon": "rocket"},         # new words, and a picture the catalog does not have
    {"text": "Night pills"},                           # new words, and no picture chosen
])
def test_otherwise_a_change_leaves_the_picture_as_it_was(with_reminders, changes):
    app = with_reminders(evening_pills())
    was = icons(app)["Evening pills"]
    ready = app.commands.prepare(Command("change_reminder", {"text": "pills", "changes": changes}))
    app.commands.carry_out(ready.command)
    assert list(icons(app).values()) == [was]


def test_a_time_that_passes_before_the_yes_is_not_saved(with_reminders):
    app = with_reminders()
    ready = app.say("remind me to stretch today at 12:15 pm")
    assert isinstance(ready, Ready)
    app.clock.set("2026-12-02 12:16")
    assert "already passed" in app.commands.carry_out(ready.command).question
    assert app.texts() == []


# ---- Finding the reminder that is meant --------------------------------------------------------

def test_some_of_its_words_are_enough(with_reminders):
    app = with_reminders(call_grandma(), dentist())
    assert app.say("delete my grandma reminder").command.details["text"] == "Call grandma"


def test_no_such_reminder_is_said(with_reminders):
    assert with_reminders(dentist()).say("delete my gym reminder") == Refused('There is no reminder called "Gym".')


def test_two_that_match_are_asked_about(with_reminders):
    app = with_reminders(morning_pills(), evening_pills(), dentist())
    question = app.say("delete my pills reminder")
    assert question.question == ('Which one: 1. "Morning pills" (every day at 08:00) or '
                                 '2. "Evening pills" (every day at 21:00)?')
    assert app.say("the morning one", question).command.details["text"] == "Morning pills"
    assert app.say("the 08:00 one", question).command.details["text"] == "Morning pills"
    assert app.say("I am not sure", question) == question


def test_an_exact_name_wins_over_a_longer_one(with_reminders):
    app = with_reminders(morning_pills(), {**dentist(), "text": "Pills"})
    assert app.say("delete my pills reminder").command.details["text"] == "Pills"


def found_by(app, sentence):
    return app.say(sentence).command.details["text"]


def test_a_place_counts_todays_list_as_the_website_shows_it(with_reminders):
    """Earliest first, whatever the order they were added in. The dentist is next week: not in it."""
    app = with_reminders(dentist(), evening_pills(), morning_pills())
    assert found_by(app, "change the first reminder to nine") == "Morning pills"
    assert found_by(app, "change the second reminder to ten") == "Evening pills"
    assert found_by(app, "change the last reminder to ten") == "Evening pills"


@pytest.mark.parametrize("reminders, words", [((), "is empty"), ((evening_pills(),), "only 1 reminder.")])
def test_a_place_that_is_not_there_is_said(with_reminders, reminders, words):
    assert words in with_reminders(*reminders).say("delete the second reminder").reason


def test_a_place_with_a_text_counts_the_ones_that_the_text_fits(with_reminders):
    app = with_reminders(morning_pills(), {**call_grandma(), "time": "10:00", "repeat": {"kind": "daily"}}, evening_pills())
    command = Command("change_reminder", {"text": "pills", "position": 2, "changes": {"hour": 10, "minute": 0}})
    assert app.commands.prepare(command).command.details["text"] == "Evening pills"


def test_a_place_after_the_question_counts_the_ones_in_the_question(with_reminders):
    app = with_reminders(dentist(), morning_pills(), evening_pills())
    question = app.say("move my pills to ten")
    assert app.say("the second one", question).summary == \
        'Change "Evening pills" from every day at 21:00 to every day at 22:00?'
    app.store.remove(question.known["among"][0])   # the second stays the second
    assert app.say("the second one", question).command.details["text"] == "Evening pills"
    assert "already removed" in app.say("the first one", question).reason


# ---- Changing -------------------------------------------------------------------------------

def test_a_change_is_saved_only_after_the_yes(with_reminders):
    app = with_reminders(evening_pills())
    before = app.store.all()[0]
    ready = app.say("move my pills to ten")
    assert ready.summary == 'Change "Evening pills" from every day at 21:00 to every day at 22:00?'
    assert app.store.all() == [before] and not app.a_page_was_told()

    done = app.commands.carry_out(ready.command)
    assert done == Done("Changed ✓", show="reminders", changed={
        "reminder_id": before["id"], "removed": False, "is_today": True})
    [after] = app.store.all()
    assert as_the_admin_wrote_it(after) == {**as_the_admin_wrote_it(before), "time": "22:00"}
    assert app.a_page_was_told()


@pytest.mark.parametrize("sentence, summary", [
    ("move my dentist reminder to tomorrow",
     'Change "Dentist" from Wednesday, 9 December at 14:30 to tomorrow at 14:30?'),
    ("move my dentist reminder to four", 'Change "Dentist" from Wednesday, 9 December at 14:30 to '
                                         'Wednesday, 9 December at 16:00?'),
    ("move my dentist reminder to every day", 'Change "Dentist" from once, on Wednesday, 9 December at 14:30 to '
                                              'every day at 14:30?'),
    ("rename my dentist reminder to doctor Levi",
     'Change "Dentist" to "Doctor Levi"? It still comes up once, on Wednesday, 9 December at 14:30.'),
])
def test_what_was_not_mentioned_stays(with_reminders, sentence, summary):
    assert with_reminders(dentist()).say(sentence).summary == summary


def test_new_words_and_a_new_time_together(with_reminders):
    command = Command("change_reminder", {"text": "pills", "changes": {"text": "Vitamins", "hour": 10, "minute": 0}})
    assert with_reminders(evening_pills()).commands.prepare(command).summary == \
        'Change "Evening pills" from every day at 21:00 to every day at 22:00, and call it "Vitamins"?'


@pytest.mark.parametrize("changes", [{"hour": 10, "minute": 0, "only_today": True}, {"hour": 10, "minute": 0, "day": "today"}])
def test_a_repeating_one_is_not_changed_for_one_day(with_reminders, changes):
    command = Command("change_reminder", {"text": "pills", "changes": changes})
    refused = with_reminders(evening_pills()).commands.prepare(command)
    assert isinstance(refused, Refused) and "for all its days" in refused.reason


def test_what_should_change_is_asked(with_reminders):
    app = with_reminders(evening_pills())
    question = app.say("change my pills reminder")
    assert "What should change" in question.question
    assert "every day at 22:00?" in app.say("to ten", question).summary


def test_a_change_to_what_it_is_already_is_said(with_reminders):
    assert "like that already" in with_reminders(evening_pills()).say("move my pills to nine").reason


@pytest.mark.parametrize("sentence, reason, answer, after", [
    ("move my dentist reminder to today at 8 am", "already passed", "tomorrow at 8 am", "tomorrow at 08:00"),
    ("rename my dentist reminder to a visit to the dentist in the city", "25 characters", "teeth", '"Teeth"'),
])
def test_a_change_that_the_form_refuses_is_asked_for_again(with_reminders, sentence, reason, answer, after):
    app = with_reminders(dentist())
    question = app.say(sentence)
    assert isinstance(question, Unfinished) and reason in question.question
    assert after in app.say(answer, question).summary


def test_a_moved_time_that_passes_before_the_yes_is_not_saved(with_reminders):
    app = with_reminders(dentist())
    ready = app.say("move my dentist reminder to today at 12:15 pm")
    app.clock.set("2026-12-02 12:16")
    assert "already passed" in app.commands.carry_out(ready.command).question
    assert app.store.all()[0]["time"] == "14:30"


def test_one_changed_or_removed_elsewhere_is_not_changed(with_reminders):
    app = with_reminders(evening_pills())
    ready, reminder = app.say("move my pills to ten"), app.store.all()[0]
    app.store.change(reminder["id"], {**as_the_admin_wrote_it(reminder), "time": "20:00"}, is_set_anew=True)
    assert "changed in the meantime" in app.commands.carry_out(ready.command).reason
    assert app.store.all()[0]["time"] == "20:00"
    app.store.remove(reminder["id"])
    assert "already removed" in app.commands.carry_out(ready.command).reason


def test_one_moved_away_from_today_says_when_it_comes(with_reminders):
    app = with_reminders(evening_pills())
    done = app.commands.carry_out(app.say("move my pills to 9 am").command)   # nine has passed today
    assert (done.message, done.changed["is_today"]) == ("Changed ✓ Every day at 09:00", False)


# ---- Removing -------------------------------------------------------------------------------

def test_a_one_time_reminder_is_removed_after_the_yes(with_reminders):
    app = with_reminders(dentist(), call_grandma())
    ready = app.say("delete my dentist reminder")
    assert app.texts() == ["Dentist", "Call grandma"] and not app.a_page_was_told()
    done = app.commands.carry_out(ready.command)
    assert (done.message, done.show, done.changed["removed"]) == ("Removed ✓", "reminders", True)
    assert done.changed["is_today"] is False   # the dentist is next week
    assert app.texts() == ["Call grandma"] and app.a_page_was_told()


def test_a_repeating_one_that_is_still_ahead_today_asks_how_much(with_reminders):
    app = with_reminders(evening_pills())
    question = app.say("delete my pills reminder")
    assert isinstance(question, Unfinished) and "only today, or completely?" in question.question
    assert app.say("maybe", question) == question


def test_only_today_hides_it_and_keeps_the_reminder(with_reminders):
    app = with_reminders(evening_pills())
    ready = app.say("only today", app.say("delete my pills reminder"))
    assert ready.summary == 'Remove "Evening pills" from today only? It stays for the other days.'
    done = app.commands.carry_out(ready.command)
    assert (done.message, done.changed["is_today"]) == ("Removed from today ✓", True)
    assert app.texts() == ["Evening pills"]
    assert app.store.hidden_ids(TODAY) == {app.store.all()[0]["id"]}
    assert app.a_page_was_told()


def test_completely_removes_it(with_reminders):
    app = with_reminders(evening_pills())
    ready = app.say("completely", app.say("delete my pills reminder"))
    assert ready.summary == 'Remove "Evening pills", every day at 21:00? It will not come up again.'
    app.commands.carry_out(ready.command)
    assert app.texts() == []


@pytest.mark.parametrize("what, until", [("rang", None), ("snoozed", "12:30")])
def test_one_that_is_ringing_or_snoozed_is_still_ahead(with_reminders, what, until):
    """Its time has passed, but it is not over: the X button asks about it too."""
    app = with_reminders(morning_pills())
    app.reports.add([{"id": "1", "reminder_id": app.store.all()[0]["id"], "date": WEDNESDAY,
                      "what": what, "at": "2026-12-02T08:00:05", "until": until}], app.clock())
    assert isinstance(app.say("delete my pills reminder"), Unfinished)


@pytest.mark.parametrize("reminder", [morning_pills(), call_grandma()])   # over today; not due today
def test_with_nothing_ahead_today_only_completely_is_offered(with_reminders, reminder):
    ready = with_reminders(reminder).say(f"delete the reminder {reminder['text']}")
    assert isinstance(ready, Ready) and "will not come up again" in ready.summary


def test_only_today_is_refused_if_it_is_over_before_the_yes(with_reminders):
    app = with_reminders(evening_pills())
    ready = app.say("only today", app.say("delete my pills reminder"))
    app.clock.set("2026-12-02 21:01")
    assert isinstance(app.commands.carry_out(ready.command), Refused)
    assert app.store.hidden_ids(TODAY) == set()


def test_one_removed_elsewhere_before_the_yes(with_reminders):
    app = with_reminders(dentist())
    ready = app.say("delete my dentist reminder")
    app.store.remove(app.store.all()[0]["id"])
    assert app.commands.carry_out(ready.command) == Refused('"Dentist" was already removed.')


def test_one_changed_elsewhere_before_the_yes_is_not_removed(with_reminders):
    """The Yes was about the reminder as it was shown."""
    app = with_reminders(dentist())
    ready = app.say("delete my dentist reminder")
    app.store.change(app.store.all()[0]["id"], {**dentist(), "time": "16:00"}, is_set_anew=True)
    assert "changed in the meantime" in app.commands.carry_out(ready.command).reason
    assert app.texts() == ["Dentist"]


def test_what_already_came_up_today_stays_in_the_days_record(with_reminders):
    app = with_reminders(morning_pills())
    app.commands.carry_out(app.say("delete my pills reminder").command)
    app.clock.set("2026-12-03 09:00")
    app.say("remind me to stretch at nine")   # the first thing asked the next day closes the day
    [wednesday] = app.past_days.days()
    assert (wednesday["date"], [item["text"] for item in wednesday["items"]]) == (WEDNESDAY, ["Morning pills"])
