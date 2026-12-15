"""What the answers to the device hold: the time, the layout, a reminder."""
from datetime import datetime, timezone

from server.device_answers import (
    layout_for_the_device, reminder_for_the_device, seconds_as_a_number, the_time_now,
)
from server.layout_store import SavedLayout

ISRAEL = "Asia/Jerusalem"


def world_time(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def test_the_time_is_told_where_the_device_is():
    assert the_time_now(world_time("2026-12-02 10:15:07.250000"), ISRAEL) == {
        "server_time": "2026-12-02T10:15:07.250000Z",
        "device_date": "2026-12-02",
        "device_time": "12:15:07",
        "device_weekday": "wed",
        "utc_offset_minutes": 120,
    }


def test_in_summer_the_device_is_three_hours_from_world_time():
    now = the_time_now(world_time("2026-07-01 10:15:00"), ISRAEL)
    assert (now["device_time"], now["utc_offset_minutes"]) == ("13:15:00", 180)


def test_late_in_the_evening_the_device_is_already_in_the_next_day():
    # Saturday, 23:30 in world time, is Sunday, 01:30, in Israel.
    now = the_time_now(world_time("2026-12-05 23:30:00"), ISRAEL)
    assert (now["device_date"], now["device_time"], now["device_weekday"]) == ("2026-12-06", "01:30:00", "sun")
    assert now["server_time"] == "2026-12-05T23:30:00.000000Z"


def test_a_device_west_of_world_time_gets_a_negative_offset():
    now = the_time_now(world_time("2026-12-02 10:15:00"), "America/New_York")
    assert (now["device_time"], now["utc_offset_minutes"]) == ("05:15:00", -300)


def test_every_weekday_has_the_name_that_reminders_use():
    names = [the_time_now(world_time(f"2026-12-{day:02d} 10:00:00"), ISRAEL)["device_weekday"] for day in range(6, 13)]
    assert names == ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]


def test_the_layout_says_where_each_background_is(catalog, default_layout):
    for_the_device = layout_for_the_device(SavedLayout(default_layout, revision=7, saved_at="..."), catalog)
    assert for_the_device["revision"] == 7
    assert for_the_device["grid"] == {"columns": 6, "rows": 4, "cell_pixels": 80}
    files = {background["id"]: background["file"] for background in catalog.raw["backgrounds"]}
    assert len(for_the_device["screens"]) == len(default_layout["screens"])
    for screen, as_saved in zip(for_the_device["screens"], default_layout["screens"]):
        assert screen["background"] == {
            "id": as_saved["background"], "address": "static/backgrounds/" + files[as_saved["background"]],
        }
        assert screen["widgets"] == as_saved["widgets"]


def test_the_layout_has_nothing_that_only_a_page_uses(catalog, one_clock_layout):
    for_the_device = layout_for_the_device(SavedLayout(one_clock_layout, revision=1, saved_at="..."), catalog)
    assert set(for_the_device) == {"revision", "grid", "screens"}
    assert set(for_the_device["screens"][0]) == {"background", "widgets"}


def test_a_background_the_catalog_no_longer_has_gets_no_address(catalog, one_clock_layout):
    one_clock_layout["screens"][0]["background"] = "a-picture-that-was-removed"
    for_the_device = layout_for_the_device(SavedLayout(one_clock_layout, revision=1, saved_at="..."), catalog)
    assert for_the_device["screens"][0]["background"] == {"id": "a-picture-that-was-removed", "address": None}


def test_a_reminder_goes_out_without_the_servers_own_times():
    kept = {
        "id": "eejpryZh", "text": "Morning pills", "time": "08:00", "repeat": {"kind": "daily"}, "icon": "pill",
        "set_at": "2026-12-02T07:00:00", "created_at": "2026-12-02T05:00:00.000000Z",
        "last_modified": "2026-12-02T05:00:00.000000Z",
    }
    assert reminder_for_the_device(kept) == {
        "id": "eejpryZh", "text": "Morning pills", "time": "08:00", "repeat": {"kind": "daily"}, "icon": "pill",
        "set_at": "2026-12-02T07:00:00",
    }


def test_whole_seconds_go_out_as_a_whole_number():
    assert seconds_as_a_number(3.0) == 3 and isinstance(seconds_as_a_number(3.0), int)
    assert seconds_as_a_number(0.2) == 0.2
