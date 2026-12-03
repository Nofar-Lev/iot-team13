"""The two kinds of time: the moment, in world time, and the device's date and time of day."""
from datetime import datetime, timedelta, timezone

from server.config import ServerConfig
from server.local_time import device_clock, in_device_time, real_clock, stamp_in_device_time


def test_the_device_lives_on_israel_time():
    assert ServerConfig().display_time_zone == "Asia/Jerusalem"


def test_the_real_clock_gives_the_moment_in_world_time():
    now = real_clock()
    assert now.tzinfo is not None and now.utcoffset() == timedelta(0)
    assert abs(now - datetime.now(timezone.utc)) < timedelta(seconds=5)


def test_a_moment_in_the_devices_time_is_two_or_three_hours_ahead_of_world_time():
    winter = datetime(2026, 12, 2, 10, 15, tzinfo=timezone.utc)
    summer = datetime(2026, 7, 2, 10, 15, tzinfo=timezone.utc)
    assert in_device_time(winter, "Asia/Jerusalem") == datetime(2026, 12, 2, 12, 15)
    assert in_device_time(summer, "Asia/Jerusalem") == datetime(2026, 7, 2, 13, 15)


def test_the_devices_time_carries_no_time_zone():
    # The rest of the server compares it with the dates and times of reminders, which have none.
    assert in_device_time(real_clock(), "Asia/Jerusalem").tzinfo is None


def test_the_devices_day_can_differ_from_the_worlds():
    late = datetime(2026, 12, 2, 22, 30, tzinfo=timezone.utc)          # half past midnight in Israel
    assert in_device_time(late, "Asia/Jerusalem").date().isoformat() == "2026-12-03"


def test_a_device_clock_is_made_from_the_one_clock():
    one_clock = lambda: datetime(2026, 12, 2, 10, 15, tzinfo=timezone.utc)
    assert device_clock(one_clock, "Asia/Jerusalem")() == datetime(2026, 12, 2, 12, 15)
    assert device_clock(one_clock, "UTC")() == datetime(2026, 12, 2, 10, 15)


def test_a_technical_time_is_turned_into_the_devices_time_for_the_rules():
    assert stamp_in_device_time("2026-12-02T20:00:30.250000Z", "Asia/Jerusalem") == "2026-12-02T22:00:30"


def test_a_time_that_is_in_the_devices_time_already_is_left_as_it_is():
    # The first databases kept "set_at" in the device's time, with no "Z" at its end.
    assert stamp_in_device_time("2026-12-02T22:00:30", "Asia/Jerusalem") == "2026-12-02T22:00:30"
    assert stamp_in_device_time(None, "Asia/Jerusalem") is None
