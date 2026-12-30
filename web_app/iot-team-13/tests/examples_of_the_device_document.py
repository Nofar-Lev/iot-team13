"""The examples of the document for the device's programmers, made by the real server.

Documentation/server_api_for_the_device.md shows a request or an answer in every section.
Each of them is made here: a small story is played against the server (reminders are added,
a layout is saved, time passes), and what the device would send and get is collected under
the name the document gives it. test_document_for_the_device.py compares the two.

The story, on the device's clock:

    Tuesday    1 December  09:12:00   "Water the plants" is added
    Wednesday  2 December  22:00:30   "Morning pills" is added
    Thursday   3 December  11:05:10   "Dentist" is added, and a layout is saved
                           15:40:02   "Morning pills" is cleared from today's list
                           17:43:58   the device sends a heartbeat, fetches, and reports

The server makes up a reminder's id. The document shows the same three ids every time, so
the real ones are swapped for those.
"""
import json

from live_channel import save_as_an_editor
from reminder_helpers import ClockTheTestSets
from server.app import create_app
from stand_in_values import stand_in_widget_values

WATER_THE_PLANTS = {"text": "Water the plants", "time": "17:00",
                    "repeat": {"kind": "weekly", "days": ["sun", "wed", "thu", "sat"]}, "icon": "water"}
MORNING_PILLS = {"text": "Morning pills", "time": "08:00", "repeat": {"kind": "daily"}, "icon": "pill"}
DENTIST = {"text": "Dentist", "time": "14:30", "repeat": {"kind": "once", "date": "2026-12-09"}, "icon": "calendar"}

# The ids the document shows, in the order the reminders are added.
IDS_IN_THE_DOCUMENT = ["Yy_B_FT_", "eejpryZh", "k3Lm0pQz"]

THE_LAYOUT = {
    "version": 1,
    "grid": {"columns": 6, "rows": 4},
    "screens": [{
        "background": "calm-sea",
        "widgets": [
            {"type": "clock", "size": "4x2", "col": 1, "row": 0,
             "settings": {"format": "24h", "show_seconds": False}},
            {"type": "reminders", "size": "4x2", "col": 0, "row": 2, "settings": {}},
            {"type": "weather", "size": "2x1", "col": 4, "row": 2,
             "settings": {"city": "Haifa", "units": "celsius"}},
            {"type": "exchange_rate", "size": "2x1", "col": 4, "row": 3,
             "settings": {"from": "USD", "to": "ILS"}},
        ],
    }],
}


def real_examples(config) -> dict:
    """Play the story on a server of its own, and give every example by its name."""
    return _the_story(config)[0]


def examples_of_following_by_version(config) -> dict:
    """The same story, for a device that keeps the widgets' values and the background pictures
    by their versions: what it sends in a heartbeat, what comes back, and the two answers it
    fetches when a version is not the one it has."""
    examples, client = _the_story(config)
    values = client.get("/api/device/widget-values").get_json()
    backgrounds = client.get("/api/device/backgrounds").get_json()
    request = {"has": {
        **examples["heartbeat-request"]["has"],
        "widget_values_version": values["version"],
        "backgrounds_version": backgrounds["version"],
    }}
    return {
        "heartbeat-request-by-version": request,
        "heartbeat-answer-by-version": client.post("/api/device/heartbeat", json=request).get_json(),
        "widget-values": values,
        "backgrounds": backgrounds,
    }


def _the_story(config):
    clock = ClockTheTestSets("2026-12-01 09:12:00")
    # The weather and the rates come from stand-ins: the same values every time, and no internet.
    app = create_app(config, clock=clock, widget_values=stand_in_widget_values(clock))
    client = app.test_client()

    def add(reminder, at):
        clock.set(at)
        return client.post("/api/reminders", json=reminder).get_json()["reminder"]["id"]

    water = add(WATER_THE_PLANTS, "2026-12-01 09:12:00")
    pills = add(MORNING_PILLS, "2026-12-02 22:00:30")
    dentist = add(DENTIST, "2026-12-03 11:05:10")
    saved = save_as_an_editor(app, THE_LAYOUT)
    assert saved["save"][0] == 200, saved
    clock.set("2026-12-03 15:40:02")
    assert client.post(f"/api/reminders/{pills}/hide-today").status_code == 200
    clock.set("2026-12-03 17:43:58")

    examples = {}
    examples["layout"] = client.get("/api/device/layout").get_json()
    examples["reminders"] = client.get("/api/device/reminders").get_json()
    examples["heartbeat-request"] = {"has": {
        "layout_revision": examples["layout"]["revision"],
        "reminders_up_to": examples["reminders"]["complete_up_to"],
    }}
    examples["heartbeat-answer"] = client.post("/api/device/heartbeat", json=examples["heartbeat-request"]).get_json()

    wrong = client.post("/api/device/heartbeat", json={"has": {"reminders_up_to": "yesterday"}})
    assert wrong.status_code == 400
    examples["error"] = wrong.get_json()

    examples["reports-request"] = {"reports": [
        {"id": "a1", "reminder_id": pills, "date": "2026-12-03", "what": "done", "at": "2026-12-03T08:02:10"},
        {"id": "a2", "reminder_id": water, "date": "2026-12-03", "what": "snoozed", "at": "2026-12-03T17:00:05", "until": "17:10"},
    ]}
    examples["reports-answer"] = client.post("/api/device/reports", json=examples["reports-request"]).get_json()
    examples["reports-refused"] = client.post("/api/device/reports", json={"reports": [
        {"id": "a3", "reminder_id": water, "date": "2026-12-03", "what": "done", "at": "2026-12-03T17:10:20"},
        {"id": "a4", "reminder_id": water, "date": "2026-12-03", "what": "eaten", "at": "2026-12-03T17:10:21"},
    ]}).get_json()

    # The same ids every time, as the document shows them.
    as_text = json.dumps(examples)
    for real_id, shown_id in zip((water, pills, dentist), IDS_IN_THE_DOCUMENT):
        as_text = as_text.replace(real_id, shown_id)
    return json.loads(as_text), client
