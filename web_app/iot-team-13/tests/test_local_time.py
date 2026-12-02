"""The clock of the place where the display lives."""
from datetime import datetime, timedelta, timezone

from server.config import ServerConfig
from server.local_time import clock_of


def world_time_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def test_the_display_lives_on_israel_time():
    assert ServerConfig().display_time_zone == "Asia/Jerusalem"


def test_israel_time_is_two_or_three_hours_ahead_of_world_time():
    ahead = clock_of("Asia/Jerusalem")() - world_time_now()
    hours_ahead = round(ahead / timedelta(hours=1))
    assert hours_ahead in (2, 3)   # winter and summer time


def test_the_clock_tells_the_time_of_the_zone_it_was_given():
    assert abs(clock_of("UTC")() - world_time_now()) < timedelta(seconds=5)


def test_the_moment_it_gives_is_plain_with_no_time_zone_attached():
    # The rest of the server compares it with the dates and times of reminders, which have none.
    assert clock_of("Asia/Jerusalem")().tzinfo is None
