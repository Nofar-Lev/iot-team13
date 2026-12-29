"""The addresses the device calls, through the whole server, with a clock the test sets.

The pretend moment is Wednesday, 2 December 2026, at 12:15, on the device's clock.
"""
import pytest

from live_channel import Channel, save_as_an_editor
from reminder_helpers import ClockTheTestSets, call_the_clinic, dentist, evening_pills, morning_pills, tea
from server.app import create_app

NOON = "2026-12-02T10:15:00.000000Z"   # 12:15 on the device's clock, as the server writes it


@pytest.fixture
def clock():
    return ClockTheTestSets("2026-12-02 12:15")


@pytest.fixture
def app(config, clock):
    return create_app(config, clock=clock)


@pytest.fixture
def client(app):
    return app.test_client()


def add(client, reminder):
    return client.post("/api/reminders", json=reminder).get_json()["reminder"]


def heartbeat(client, has=None):
    answer = client.post("/api/device/heartbeat", json=None if has is None else {"has": has})
    assert answer.status_code == 200, answer.get_json()
    return answer.get_json()


def what_the_pages_see_of_the_device(client):
    return client.get("/api/reminders").get_json()["device"]


# ---- The heartbeat: what comes back ----------------------------------------------------

def test_a_heartbeat_is_answered_with_the_time_and_what_is_newest(client):
    assert heartbeat(client) == {
        "api_version": 1,
        "now": {
            "server_time": NOON,
            "device_date": "2026-12-02",
            "device_time": "12:15:00",
            "device_weekday": "wed",
            "utc_offset_minutes": 120,
        },
        "layout": {"revision": 0},
        "reminders": {"complete_up_to": ""},   # nothing was ever changed
        # For the widgets of the layout the server starts with. Nothing is fetched in the
        # tests, so nothing is known (test_widget_values.py has the rest).
        "widget_values": {
            "weather": [{"city": "Haifa", "found": None, "state": "could_not_check", "as_of": None, "temperature_celsius": None,
                         "high_celsius": None, "low_celsius": None, "condition": "unknown", "condition_label": "Unknown"}],
            "exchange_rates": [{"from": "USD", "to": "ILS", "as_of": None, "rate": None}],
        },
        "ask_again_in_seconds": 2,
    }


def test_the_answer_follows_the_clock(client, clock):
    clock.set("2026-12-05 23:59:58")
    now = heartbeat(client)["now"]
    assert (now["device_date"], now["device_time"], now["device_weekday"]) == ("2026-12-05", "23:59:58", "sat")


def test_the_layouts_revision_in_the_answer_grows_with_every_save(app, client, one_clock_layout):
    save_as_an_editor(app, one_clock_layout)
    assert heartbeat(client)["layout"] == {"revision": 1}


def test_the_reminders_time_in_the_answer_moves_with_every_change(client, clock):
    add(client, evening_pills())
    first = heartbeat(client)["reminders"]["complete_up_to"]
    assert first == NOON
    clock.set("2026-12-02 12:20")
    add(client, tea())
    assert heartbeat(client)["reminders"]["complete_up_to"] > first


def test_the_answer_says_how_often_the_server_wants_a_heartbeat(config, clock):
    from dataclasses import replace
    slower = create_app(replace(config, device_heartbeat_seconds=7.5), clock=clock).test_client()
    assert heartbeat(slower)["ask_again_in_seconds"] == 7.5


def test_a_heartbeat_is_a_small_ordinary_answer(client):
    answer = client.post("/api/device/heartbeat")
    assert answer.content_type == "application/json"
    assert 0 < int(answer.headers["Content-Length"]) < 1000     # with the weather and the rate of the layout's widgets
    assert answer.headers["Cache-Control"] == "no-store"


# ---- The heartbeat: "I am here" ---------------------------------------------------------

def test_a_heartbeat_puts_the_device_online(app, client):
    home = Channel(app, "home")
    assert home.next_news()[1]["device_online"] is False
    assert what_the_pages_see_of_the_device(client)["connected"] is False

    heartbeat(client)
    assert what_the_pages_see_of_the_device(client)["connected"] is True
    assert home.next_news_that_is_not_a_heartbeat() == ("device", {"online": True})
    assert Channel(app, "home").next_news()[1]["device_online"] is True   # a page that opens now


def test_a_heartbeat_that_is_wrong_still_says_that_the_device_is_there(client):
    assert client.post("/api/device/heartbeat", data="not json", content_type="application/json").status_code == 400
    assert what_the_pages_see_of_the_device(client)["connected"] is True


# ---- The heartbeat: "this is what I have" -----------------------------------------------

def test_the_device_says_in_its_heartbeat_which_reminders_it_has(client):
    added = add(client, evening_pills())
    before = what_the_pages_see_of_the_device(client)
    assert (before["has_up_to"], before["changes_waiting"], before["waiting_reminder_ids"]) == (None, 1, [added["id"]])

    up_to = client.get("/api/device/reminders").get_json()["complete_up_to"]
    heartbeat(client, has={"reminders_up_to": up_to})
    after = what_the_pages_see_of_the_device(client)
    assert (after["has_up_to"], after["changes_waiting"], after["waiting_reminder_ids"]) == (up_to, 0, [])


def test_the_pages_hear_once_that_the_device_has_the_reminders(app, client):
    add(client, evening_pills())
    up_to = client.get("/api/device/reminders").get_json()["complete_up_to"]
    heartbeat(client)   # the device is online from here on, so that is not the news below
    home = Channel(app, "home")
    home.next_news()

    heartbeat(client, has={"reminders_up_to": up_to})
    assert home.next_news_that_is_not_a_heartbeat() == ("device_reminders", {"has_up_to": up_to})

    # The same thing said again, as it is in every heartbeat, is not news.
    for _ in range(3):
        heartbeat(client, has={"reminders_up_to": up_to})
    add(client, tea())
    assert home.next_news_that_is_not_a_heartbeat()[0] == "reminders"


def test_a_change_after_that_is_waiting_for_the_device_again(client, clock):
    add(client, evening_pills())
    up_to = client.get("/api/device/reminders").get_json()["complete_up_to"]
    heartbeat(client, has={"reminders_up_to": up_to})
    clock.set("2026-12-02 12:20")
    newer = add(client, tea())
    heartbeat(client, has={"reminders_up_to": up_to})   # the device still has the older list
    waiting = what_the_pages_see_of_the_device(client)
    assert (waiting["changes_waiting"], waiting["waiting_reminder_ids"]) == (1, [newer["id"]])


def test_a_heartbeat_that_says_nothing_leaves_what_the_server_knew(client):
    add(client, evening_pills())
    up_to = client.get("/api/device/reminders").get_json()["complete_up_to"]
    heartbeat(client, has={"reminders_up_to": up_to})
    for has in (None, {}, {"reminders_up_to": None}, {"layout_revision": 0}):
        heartbeat(client, has=has)
        assert what_the_pages_see_of_the_device(client)["has_up_to"] == up_to


def test_a_device_that_lost_its_list_can_say_that_it_has_none(client):
    add(client, evening_pills())
    up_to = client.get("/api/device/reminders").get_json()["complete_up_to"]
    heartbeat(client, has={"reminders_up_to": up_to})
    heartbeat(client, has={"reminders_up_to": ""})
    assert what_the_pages_see_of_the_device(client)["changes_waiting"] == 1


def test_a_device_is_not_believed_beyond_now(app, client):
    add(client, evening_pills())
    heartbeat(client)
    home = Channel(app, "home")
    home.next_news()
    for _ in range(3):
        heartbeat(client, has={"reminders_up_to": "2099-01-01T00:00:00.000000Z"})
    assert what_the_pages_see_of_the_device(client)["has_up_to"] == NOON
    add(client, tea())
    news = [home.next_news_that_is_not_a_heartbeat()[0] for _ in range(2)]
    assert news == ["device_reminders", "reminders"]   # said once, though the device repeated it


def test_an_empty_heartbeat_is_fine(client):
    for answer in (
        client.post("/api/device/heartbeat"),
        client.post("/api/device/heartbeat", data="", content_type="application/json"),
        client.post("/api/device/heartbeat", json={}),
        client.post("/api/device/heartbeat", json={"has": None}),
        client.post("/api/device/heartbeat", json={"has": {}}),
        client.post("/api/device/heartbeat", json={"has": {"something_new": 1}}),   # a later device
    ):
        assert answer.status_code == 200, answer.get_json()


@pytest.mark.parametrize("body, the_word_in_the_answer", [
    ("not json", "JSON"),
    ("[1, 2]", "JSON"),
    ('{"has": "everything"}', '"has"'),
    ('{"has": {"layout_revision": "12"}}', "layout_revision"),
    ('{"has": {"layout_revision": -1}}', "layout_revision"),
    ('{"has": {"layout_revision": true}}', "layout_revision"),
    ('{"has": {"layout_revision": 1.5}}', "layout_revision"),
    ('{"has": {"reminders_up_to": "yesterday"}}', "reminders_up_to"),
    ('{"has": {"reminders_up_to": "2026-12-02T10:15:00Z"}}', "reminders_up_to"),   # not as it came
    ('{"has": {"reminders_up_to": 12}}', "reminders_up_to"),
])
def test_a_heartbeat_that_is_wrong_is_refused_with_a_sentence(client, body, the_word_in_the_answer):
    answer = client.post("/api/device/heartbeat", data=body, content_type="application/json")
    assert answer.status_code == 400
    [sentence] = answer.get_json()["errors"]
    assert the_word_in_the_answer in sentence


def test_a_heartbeat_that_is_refused_changes_nothing_of_what_the_device_has(client):
    add(client, evening_pills())
    client.post("/api/device/heartbeat", json={"has": {"layout_revision": "x", "reminders_up_to": NOON}})
    assert what_the_pages_see_of_the_device(client)["has_up_to"] is None


def test_asking_for_the_heartbeat_the_way_a_browser_does_gets_an_explanation(client):
    answer = client.get("/api/device/heartbeat")
    assert answer.status_code == 405
    assert "POST" in answer.get_json()["errors"][0]
    assert what_the_pages_see_of_the_device(client)["connected"] is False   # that was not a heartbeat


# ---- The layout --------------------------------------------------------------------------

def test_the_device_gets_the_saved_layout_with_where_each_background_is(app, client, one_clock_layout):
    one_clock_layout["screens"][0]["background"] = "calm-sea"
    save_as_an_editor(app, one_clock_layout)
    assert client.get("/api/device/layout").get_json() == {
        "revision": 1,
        "grid": {"columns": 6, "rows": 4, "cell_pixels": 80},
        "screens": [{
            "background": {"id": "calm-sea", "address": "static/backgrounds/calm-sea.jpg"},
            "widgets": one_clock_layout["screens"][0]["widgets"],
        }],
    }


def test_the_revision_of_the_layout_is_the_one_the_heartbeat_says(app, client, one_clock_layout):
    for _ in range(2):
        save_as_an_editor(app, one_clock_layout)
        assert client.get("/api/device/layout").get_json()["revision"] == heartbeat(client)["layout"]["revision"]


def test_every_background_of_the_layout_can_be_fetched_from_its_address(client):
    screens = client.get("/api/device/layout").get_json()["screens"]
    assert screens
    for screen in screens:
        picture = client.get("/" + screen["background"]["address"])
        assert picture.status_code == 200
        assert picture.content_type == "image/jpeg"
        assert picture.data[:2] == b"\xff\xd8"   # how every JPEG file begins


def test_the_device_does_not_see_the_editors_unsaved_work(app, client, one_clock_layout):
    editor_page = Channel(app, "editor")
    editor = editor_page.next_news()[1]["editor"]
    client.post("/api/editing/enter", json={"editor": editor})
    client.put("/api/editing/draft", json={"editor": editor, "layout": one_clock_layout})
    assert client.get("/api/device/layout").get_json()["revision"] == 0
    assert len(client.get("/api/device/layout").get_json()["screens"][0]["widgets"]) > 1   # still the default


# ---- The reminders -------------------------------------------------------------------------

def test_the_device_gets_every_reminder_as_a_rule(client, clock):
    clock.set("2026-12-02 07:00")
    pills = add(client, morning_pills())
    clock.set("2026-12-02 12:15:30")
    visit = add(client, dentist())

    answer = client.get("/api/device/reminders").get_json()
    assert answer == {
        "complete_up_to": "2026-12-02T10:15:30.000000Z",
        "reminders": [
            {"id": pills["id"], "text": "Morning pills", "time": "08:00", "repeat": {"kind": "daily"},
             "icon": "pill", "set_at": "2026-12-02T07:00:00"},
            {"id": visit["id"], "text": "Dentist", "time": "14:30", "repeat": {"kind": "once", "date": "2026-12-09"},
             "icon": "calendar", "set_at": "2026-12-02T12:15:30"},
        ],
        "cleared_today": {"date": "2026-12-02", "reminder_ids": []},
    }


def test_the_answer_does_not_say_what_is_on_todays_list(client):
    add(client, evening_pills())
    assert set(client.get("/api/device/reminders").get_json()) == {"complete_up_to", "reminders", "cleared_today"}


def test_with_no_reminders_the_list_is_empty(client):
    assert client.get("/api/device/reminders").get_json() == {
        "complete_up_to": "", "reminders": [], "cleared_today": {"date": "2026-12-02", "reminder_ids": []},
    }


def test_the_time_that_comes_with_the_list_is_the_one_the_heartbeat_says(client, clock):
    add(client, evening_pills())
    clock.set("2026-12-02 12:30")
    add(client, tea())
    assert client.get("/api/device/reminders").get_json()["complete_up_to"] == heartbeat(client)["reminders"]["complete_up_to"]


def test_a_removed_reminder_is_no_longer_in_the_list_and_the_time_has_moved(client, clock):
    pills = add(client, evening_pills())
    add(client, tea())
    before = client.get("/api/device/reminders").get_json()
    clock.set("2026-12-02 12:30")
    client.delete(f"/api/reminders/{pills['id']}")
    after = client.get("/api/device/reminders").get_json()
    assert [reminder["text"] for reminder in after["reminders"]] == ["Tea"]
    assert after["complete_up_to"] > before["complete_up_to"]


def test_an_item_cleared_from_today_is_named_with_its_day(client, clock):
    pills = add(client, evening_pills())
    add(client, tea())
    before = client.get("/api/device/reminders").get_json()["complete_up_to"]
    clock.set("2026-12-02 12:30")
    client.post(f"/api/reminders/{pills['id']}/hide-today")

    answer = client.get("/api/device/reminders").get_json()
    assert answer["cleared_today"] == {"date": "2026-12-02", "reminder_ids": [pills["id"]]}
    assert len(answer["reminders"]) == 2          # the reminder itself stays
    assert answer["complete_up_to"] > before      # so the device hears of it


def test_the_next_day_nothing_is_cleared_any_more(client, clock):
    pills = add(client, evening_pills())
    client.post(f"/api/reminders/{pills['id']}/hide-today")
    clock.set("2026-12-03 00:00:05")
    assert client.get("/api/device/reminders").get_json()["cleared_today"] == {"date": "2026-12-03", "reminder_ids": []}


def test_a_one_time_reminder_whose_day_is_over_is_gone_from_the_list(client, clock):
    clock.set("2026-12-02 09:00")
    add(client, call_the_clinic())   # one time, on the 2nd
    add(client, evening_pills())
    clock.set("2026-12-03 00:00:05")
    # The device asks first after midnight: the day that ended is closed for it too.
    texts = [reminder["text"] for reminder in client.get("/api/device/reminders").get_json()["reminders"]]
    assert texts == ["Evening pills"]


def test_the_lists_are_ordinary_small_answers(client):
    for _ in range(10):
        add(client, {**evening_pills(), "text": "A text of 25 characters.."})
    for address in ("/api/device/layout", "/api/device/reminders"):
        answer = client.get(address)
        assert answer.content_type == "application/json"
        assert 0 < int(answer.headers["Content-Length"]) < 4096


# ---- What the device says about the layout ---------------------------------------------------

def test_the_server_keeps_the_revision_of_the_layout_the_device_has(config, clock):
    from server.database import Database
    from server.device_sync import DeviceSync
    client = create_app(config, clock=clock).test_client()
    sync = DeviceSync(Database(config.database_path))
    assert sync.device_has_layout_revision() is None
    heartbeat(client, has={"layout_revision": 4})
    assert sync.device_has_layout_revision() == 4
    heartbeat(client)   # says nothing: what was known stays
    assert sync.device_has_layout_revision() == 4


# ---- Reports: what became of items ------------------------------------------------------------------

def report(report_id, reminder, what, at, until=None, day="2026-12-02"):
    said = {"id": report_id, "reminder_id": reminder["id"], "date": day, "what": what, "at": f"{day}T{at}"}
    return {**said, "until": until} if until else said


def send_reports(client, *reports):
    answer = client.post("/api/device/reports", json={"reports": list(reports)})
    assert answer.status_code == 200, answer.get_json()
    return answer.get_json()


def today(client):
    return [(item["time"], item["text"], item["status"]) for item in client.get("/api/reminders").get_json()["today"]]


def recorded_days(config):
    from server.database import Database
    from server.past_days_store import PastDaysStore
    return {
        day["date"]: [(item["text"], item["status"]) for item in day["items"]]
        for day in PastDaysStore(Database(config.database_path)).days()
    }


@pytest.fixture
def pills(client, clock):
    """Morning pills, set before their time, with the clock back at 12:15."""
    clock.set("2026-12-02 07:00")
    added = add(client, morning_pills())
    clock.set("2026-12-02 12:15")
    return added


def test_until_the_device_reports_an_item_whose_time_passed_is_unknown(client, pills):
    assert today(client) == [("08:00", "Morning pills", "unknown")]


@pytest.mark.parametrize("what, status", [("rang", "ringing"), ("done", "done"), ("missed", "missed")])
def test_a_report_says_what_became_of_the_item(client, pills, what, status):
    assert send_reports(client, report("a1", pills, what, "08:00:05")) == {"received": ["a1"], "refused": []}
    assert today(client) == [("08:00", "Morning pills", status)]


def test_a_snoozed_item_says_until_when_it_was_snoozed(client, pills):
    send_reports(client, report("a1", pills, "snoozed", "08:00:20", until="08:10"))
    [item] = client.get("/api/reminders").get_json()["today"]
    assert (item["status"], item["until"]) == ("snoozed", "08:10")


def test_several_reports_can_come_at_once_and_the_last_thing_that_happened_counts(client, pills):
    answer = send_reports(
        client,
        report("a3", pills, "done", "08:10:30"),            # a queue is not always in order
        report("a1", pills, "rang", "08:00:01"),
        report("a2", pills, "snoozed", "08:00:20", until="08:10"),
    )
    assert answer["received"] == ["a3", "a1", "a2"]
    assert today(client) == [("08:00", "Morning pills", "done")]


def test_a_report_that_is_sent_twice_counts_once_and_is_named_as_received_both_times(app, client, pills):
    home = Channel(app, "home")
    home.next_news()
    assert send_reports(client, report("a1", pills, "done", "08:00:30"))["received"] == ["a1"]
    assert home.next_news_that_is_not_a_heartbeat()[0] == "reminders"

    revision = client.get("/api/reminders").get_json()["revision"]
    assert send_reports(client, report("a1", pills, "done", "08:00:30"))["received"] == ["a1"]
    assert client.get("/api/reminders").get_json()["revision"] == revision   # nothing new to show
    add(client, tea())
    assert home.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": revision + 1})   # and no news in between


def test_the_pages_hear_of_a_report_at_once(app, client, pills):
    home = Channel(app, "home")
    home.next_news()
    before = client.get("/api/reminders").get_json()["revision"]
    send_reports(client, report("a1", pills, "done", "08:00:30"))
    assert home.next_news_that_is_not_a_heartbeat() == ("reminders", {"revision": before + 1})


def test_a_report_gives_the_device_nothing_to_fetch(client, pills):
    before = heartbeat(client)
    send_reports(client, report("a1", pills, "done", "08:00:30"))
    after = heartbeat(client)
    assert after["reminders"] == before["reminders"] and after["layout"] == before["layout"]
    assert what_the_pages_see_of_the_device(client)["changes_waiting"] == 1   # as before: it never said it has them


def test_a_report_that_is_not_understood_is_refused_with_a_sentence_and_the_others_are_kept(client, pills):
    answer = send_reports(
        client,
        report("a1", pills, "done", "08:00:30"),
        {**report("a2", pills, "eaten", "08:00:31")},
        {"reminder_id": pills["id"], "date": "2026-12-02", "what": "done", "at": "2026-12-02T08:00:32"},   # no id
        "not a report",
        {**report("a5", pills, "snoozed", "08:00:33")},     # does not say until when
    )
    assert answer["received"] == ["a1"]
    assert [refused["id"] for refused in answer["refused"]] == ["a2", None, None, "a5"]
    assert '"what"' in answer["refused"][0]["problem"] and '"until"' in answer["refused"][3]["problem"]
    assert today(client) == [("08:00", "Morning pills", "done")]


@pytest.mark.parametrize("body", ["not json", "[]", "{}", '{"reports": "a1"}', '{"reports": {"id": "a1"}}'])
def test_a_request_that_is_not_a_list_of_reports_is_refused_as_a_whole(client, body):
    answer = client.post("/api/device/reports", data=body, content_type="application/json")
    assert answer.status_code == 400
    assert "reports" in answer.get_json()["errors"][0]


def test_an_empty_list_of_reports_is_fine(client):
    assert send_reports(client) == {"received": [], "refused": []}


def test_too_many_reports_at_once_are_refused(client, pills):
    many = [report(f"a{number}", pills, "rang", "08:00:01") for number in range(101)]
    assert client.post("/api/device/reports", json={"reports": many}).status_code == 400
    assert client.post("/api/device/reports", json={"reports": many[:100]}).status_code == 200


def test_a_report_about_a_reminder_the_server_does_not_have_is_kept_all_the_same(client, pills):
    gone = {"id": "long-gone"}
    assert send_reports(client, report("a1", gone, "done", "08:00:30"))["received"] == ["a1"]
    assert today(client) == [("08:00", "Morning pills", "unknown")]


def test_a_report_is_not_a_heartbeat(client, pills):
    send_reports(client, report("a1", pills, "done", "08:00:30"))
    assert what_the_pages_see_of_the_device(client)["connected"] is False


def test_tomorrow_the_item_starts_again(client, clock, pills):
    send_reports(client, report("a1", pills, "done", "08:00:30"))
    clock.set("2026-12-03 07:30")
    assert today(client) == [("08:00", "Morning pills", "waiting")]
    clock.set("2026-12-03 09:00")
    assert today(client) == [("08:00", "Morning pills", "unknown")]


def test_a_report_from_before_the_reminder_was_moved_is_not_about_its_new_time(client, clock, pills):
    send_reports(client, report("a1", pills, "done", "08:00:30"))
    client.put(f"/api/reminders/{pills['id']}", json={**morning_pills(), "time": "18:00"})
    assert today(client) == [("18:00", "Morning pills", "waiting")]


def test_the_x_still_clears_an_item_that_is_done(client, pills):
    send_reports(client, report("a1", pills, "done", "08:00:30"))
    assert client.post(f"/api/reminders/{pills['id']}/hide-today").status_code == 200
    assert today(client) == []


# ---- Reports and the record of past days --------------------------------------------------------------

def test_a_day_is_written_down_with_what_the_device_reported(config, client, clock):
    clock.set("2026-12-02 07:00")
    morning, evening, tea_time = add(client, morning_pills()), add(client, evening_pills()), add(client, tea())
    send_reports(
        client,
        report("a1", morning, "done", "08:00:30"),
        report("a2", tea_time, "missed", "16:05:00"),
        report("a3", evening, "rang", "21:00:01"),     # still ringing when the day ended
    )
    clock.set("2026-12-03 00:00:05")
    client.get("/api/reminders")
    assert recorded_days(config) == {"2026-12-02": [("Morning pills", "done"), ("Tea", "missed"), ("Evening pills", "unknown")]}


def test_a_report_that_arrives_after_the_day_was_written_down_corrects_it(config, client, clock, pills):
    evening = add(client, evening_pills())
    clock.set("2026-12-03 09:00")
    client.get("/api/reminders")   # Wednesday is written down, with nothing known
    assert recorded_days(config)["2026-12-02"] == [("Morning pills", "unknown"), ("Evening pills", "unknown")]

    # The device was without internet since Wednesday morning, and is back.
    send_reports(client, report("a1", pills, "done", "08:00:30"), report("a2", evening, "missed", "21:05:00"))
    assert recorded_days(config)["2026-12-02"] == [("Morning pills", "done"), ("Evening pills", "missed")]
    # Thursday's own items are another matter.
    assert today(client) == [("08:00", "Morning pills", "unknown"), ("21:00", "Evening pills", "waiting")]


def test_the_device_can_be_the_first_to_speak_after_midnight(config, client, clock, pills):
    clock.set("2026-12-03 00:00:05")
    send_reports(client, report("a1", pills, "done", "08:00:30"))   # about Wednesday; nobody asked anything yet
    assert recorded_days(config) == {"2026-12-02": [("Morning pills", "done")]}


def test_a_removed_reminders_item_is_written_down_with_what_was_reported(config, client, clock, pills):
    send_reports(client, report("a1", pills, "done", "08:00:30"))
    client.delete(f"/api/reminders/{pills['id']}")
    clock.set("2026-12-03 00:00:05")
    client.get("/api/reminders")
    assert recorded_days(config) == {"2026-12-02": [("Morning pills", "done")]}


def test_a_report_about_a_reminder_that_was_removed_meanwhile_still_reaches_the_record(config, client, clock, pills):
    client.delete(f"/api/reminders/{pills['id']}")      # its time had passed: the line is kept, "unknown"
    send_reports(client, report("a1", pills, "done", "08:00:30"))
    clock.set("2026-12-03 00:00:05")
    client.get("/api/reminders")
    assert recorded_days(config) == {"2026-12-02": [("Morning pills", "done")]}


def test_an_item_that_rang_before_its_reminder_was_removed_is_kept_for_the_record(config, client, clock):
    clock.set("2026-12-02 20:59")
    evening = add(client, evening_pills())
    # The device's clock is a few seconds ahead: it rings, and the reminder is removed at once.
    send_reports(client, report("a1", evening, "rang", "21:00:00"))
    client.delete(f"/api/reminders/{evening['id']}")
    clock.set("2026-12-03 00:00:05")
    client.get("/api/reminders")
    assert recorded_days(config) == {"2026-12-02": [("Evening pills", "unknown")]}


# ---- A device that forgets to say that it sends JSON ---------------------------------------------------

def test_a_heartbeat_without_the_content_type_header_is_read_all_the_same(client):
    add(client, evening_pills())
    up_to = client.get("/api/device/reminders").get_json()["complete_up_to"]
    answer = client.post("/api/device/heartbeat", data='{"has": {"reminders_up_to": "%s"}}' % up_to)   # no header
    assert answer.status_code == 200
    assert what_the_pages_see_of_the_device(client)["has_up_to"] == up_to


def test_reports_without_the_content_type_header_are_read_all_the_same(client, pills):
    said = '{"reports": [{"id": "a1", "reminder_id": "%s", "date": "2026-12-02", "what": "done", "at": "2026-12-02T08:00:30"}]}' % pills["id"]
    answer = client.post("/api/device/reports", data=said, content_type="text/plain")
    assert answer.status_code == 200 and answer.get_json() == {"received": ["a1"], "refused": []}
    assert today(client) == [("08:00", "Morning pills", "done")]


def test_something_that_is_not_json_is_still_refused_whatever_it_calls_itself(client):
    for content_type in (None, "text/plain", "application/json"):
        assert client.post("/api/device/heartbeat", data="has=1", content_type=content_type).status_code == 400
        assert client.post("/api/device/reports", data="has=1", content_type=content_type).status_code == 400
