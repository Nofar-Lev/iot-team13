"""Knowing that the device is there, by its heartbeats. Time moves only when a test says so."""
import pytest

from clock_the_test_moves import ClockTheTestMoves
from live_channel import waiting_news
from server.device_heartbeats import DeviceHeartbeats
from server.live_updates import LiveUpdates

INTERVAL = 2
GONE_AFTER_SECONDS = 5.0


@pytest.fixture
def clock():
    return ClockTheTestMoves()


@pytest.fixture
def live_updates():
    return LiveUpdates()


@pytest.fixture
def heartbeats(live_updates, clock):
    return DeviceHeartbeats(live_updates, clock, GONE_AFTER_SECONDS)


def test_the_device_is_offline_before_any_heartbeat(heartbeats, live_updates):
    assert not live_updates.device_is_online()


def test_one_heartbeat_puts_the_device_online_and_everyone_is_told(heartbeats, live_updates):
    home = live_updates.add_listener("home")
    heartbeats.one_arrived()
    assert live_updates.device_is_online()
    assert waiting_news(home) == [("device", {"online": True})]


def test_more_heartbeats_are_not_news(heartbeats, live_updates, clock):
    home = live_updates.add_listener("home")
    for _ in range(5):
        heartbeats.one_arrived()
        clock.advance(INTERVAL)
    assert waiting_news(home) == [("device", {"online": True})]


def test_the_device_stays_online_while_heartbeats_keep_coming(heartbeats, live_updates, clock):
    for _ in range(20):
        heartbeats.one_arrived()
        clock.advance(INTERVAL)
    assert live_updates.device_is_online()
    assert clock.timers_waiting() == 1   # one wait at a time, not one for every heartbeat


def test_one_lost_heartbeat_does_not_make_the_device_look_gone(heartbeats, live_updates, clock):
    heartbeats.one_arrived()
    clock.advance(2 * INTERVAL + 0.5)   # one heartbeat was lost on the way, and the next is a little late
    assert live_updates.device_is_online()
    heartbeats.one_arrived()
    clock.advance(2 * INTERVAL + 0.5)
    assert live_updates.device_is_online()


def test_silence_puts_the_device_offline_and_everyone_is_told(heartbeats, live_updates, clock):
    heartbeats.one_arrived()
    home = live_updates.add_listener("home")
    clock.advance(GONE_AFTER_SECONDS - 0.1)
    assert live_updates.device_is_online()
    clock.advance(0.2)
    assert not live_updates.device_is_online()
    assert waiting_news(home) == [("device", {"online": False})]


def test_the_device_comes_back_with_its_next_heartbeat(heartbeats, live_updates, clock):
    heartbeats.one_arrived()
    clock.advance(GONE_AFTER_SECONDS + 1)
    home = live_updates.add_listener("home")
    heartbeats.one_arrived()
    assert live_updates.device_is_online()
    assert waiting_news(home) == [("device", {"online": True})]


def test_a_page_that_plays_the_device_keeps_it_online_when_heartbeats_stop(heartbeats, live_updates, clock):
    home = live_updates.add_listener("home")
    device_page = live_updates.add_listener("device")
    heartbeats.one_arrived()
    clock.advance(GONE_AFTER_SECONDS + 1)
    assert live_updates.device_is_online()
    assert waiting_news(home) == [("device", {"online": True})]   # said once, when the page came

    live_updates.remove_listener(device_page)
    assert not live_updates.device_is_online()


def test_heartbeats_keep_the_device_online_when_the_page_that_plays_it_leaves(heartbeats, live_updates):
    device_page = live_updates.add_listener("device")
    heartbeats.one_arrived()
    home = live_updates.add_listener("home")
    live_updates.remove_listener(device_page)
    assert live_updates.device_is_online()
    assert waiting_news(home) == []


# ---- Any request of the device is a sign of life, also while it is being answered ----------------------------

def test_a_request_that_is_being_answered_keeps_the_device_online_however_long_it_takes(heartbeats, live_updates, clock):
    """A recording is answered when it was understood, which takes many seconds. The device
    cannot send a heartbeat meanwhile: it makes one request at a time."""
    heartbeats.a_request_arrived()
    clock.advance(10 * GONE_AFTER_SECONDS)
    assert live_updates.device_is_online()
    assert clock.timers_waiting() == 0   # nobody is counting the silence yet


def test_the_silence_is_counted_from_the_moment_the_answer_went_out(heartbeats, live_updates, clock):
    heartbeats.a_request_arrived()
    clock.advance(30)
    heartbeats.its_answer_went_out()
    clock.advance(GONE_AFTER_SECONDS - 0.1)
    assert live_updates.device_is_online()
    clock.advance(0.2)
    assert not live_updates.device_is_online()


def test_a_request_that_arrives_stops_a_count_that_was_running(heartbeats, live_updates, clock):
    heartbeats.one_arrived()
    clock.advance(GONE_AFTER_SECONDS - 1)
    heartbeats.a_request_arrived()                # a long one, just before the time ran out
    clock.advance(20)
    assert live_updates.device_is_online()


def test_with_two_requests_open_the_count_starts_when_the_last_one_is_answered(heartbeats, live_updates, clock):
    heartbeats.a_request_arrived()
    heartbeats.a_request_arrived()
    heartbeats.its_answer_went_out()
    clock.advance(2 * GONE_AFTER_SECONDS)
    assert live_updates.device_is_online()        # one is still being answered
    heartbeats.its_answer_went_out()
    clock.advance(GONE_AFTER_SECONDS + 0.1)
    assert not live_updates.device_is_online()


def test_an_answer_with_no_request_before_it_does_no_harm(heartbeats, live_updates, clock):
    heartbeats.its_answer_went_out()
    heartbeats.one_arrived()
    clock.advance(GONE_AFTER_SECONDS + 0.1)
    assert not live_updates.device_is_online()
    assert clock.timers_waiting() == 0


def test_a_request_that_arrives_is_news_only_when_the_device_was_away(heartbeats, live_updates, clock):
    home = live_updates.add_listener("home")
    heartbeats.a_request_arrived()
    heartbeats.its_answer_went_out()
    heartbeats.a_request_arrived()
    heartbeats.its_answer_went_out()
    assert waiting_news(home) == [("device", {"online": True})]
