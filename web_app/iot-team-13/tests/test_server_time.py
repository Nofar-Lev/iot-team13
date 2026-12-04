"""Technical times: the server's time, written so that they sort in the order of time, and
never given out twice."""
from datetime import datetime, timedelta, timezone

import pytest

from server.database import Database
from server.server_time import THE_BEGINNING, is_a_stamp, moment_of, newest_stamp, next_stamp, stamp_of

NOON = datetime(2026, 12, 2, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "smart_screen.db")


def test_a_time_is_written_in_world_time_down_to_the_millionth_of_a_second():
    assert stamp_of(NOON) == "2026-12-02T12:00:00.000000Z"
    assert stamp_of(NOON + timedelta(microseconds=250)) == "2026-12-02T12:00:00.000250Z"


def test_a_moment_from_another_time_zone_is_written_in_world_time():
    in_israel = NOON.astimezone(timezone(timedelta(hours=2)))        # 14:00 there
    assert stamp_of(in_israel) == "2026-12-02T12:00:00.000000Z"


def test_a_time_can_be_read_back_as_the_moment_it_was():
    assert moment_of(stamp_of(NOON)) == NOON


def test_the_written_times_sort_in_the_order_of_time():
    moments = [NOON + timedelta(seconds=seconds) for seconds in (0, 1, 59, 3600, 86400, 400 * 86400)]
    stamps = [stamp_of(moment) for moment in moments]
    assert stamps == sorted(stamps)
    assert THE_BEGINNING < stamps[0]                                 # the beginning is before every time


@pytest.mark.parametrize("text, is_one", [
    ("2026-12-02T12:00:00.000000Z", True),
    ("", True),                                  # the beginning
    ("2026-12-02T12:00:00Z", False),             # not down to the millionth
    ("2026-12-02 12:00:00.000000", False),
    ("2026-13-02T12:00:00.000000Z", False),      # no such month
    ("yesterday", False), (None, False), (12, False),
])
def test_telling_a_time_from_what_is_not_one(text, is_one):
    assert is_a_stamp(text) is is_one


def test_the_time_of_a_change_is_the_moment_it_is(database):
    with database.changing() as connection:
        assert next_stamp(connection, NOON) == "2026-12-02T12:00:00.000000Z"


def test_two_changes_in_the_same_instant_get_different_times_in_order(database):
    with database.changing() as connection:
        first, second, third = (next_stamp(connection, NOON) for _ in range(3))
    assert first < second < third
    assert third == "2026-12-02T12:00:00.000002Z"


def test_a_clock_that_stepped_back_does_not_bring_an_earlier_time(database):
    with database.changing() as connection:
        first = next_stamp(connection, NOON)
        second = next_stamp(connection, NOON - timedelta(hours=1))
    assert second > first


def test_the_newest_time_is_kept_in_the_database(database, tmp_path):
    with database.changing() as connection:
        assert newest_stamp(connection) == THE_BEGINNING
        given = next_stamp(connection, NOON)
    with Database(tmp_path / "smart_screen.db").reading() as connection:      # as after a restart
        assert newest_stamp(connection) == given


def test_a_time_given_inside_a_change_that_failed_is_given_again(database):
    with pytest.raises(RuntimeError):
        with database.changing() as connection:
            next_stamp(connection, NOON)
            raise RuntimeError("the power went out")
    with database.changing() as connection:
        assert next_stamp(connection, NOON) == "2026-12-02T12:00:00.000000Z"
