"""Keeping the last value that was fetched, and fetching a newer one beside."""
from datetime import datetime, timedelta, timezone

import pytest

from server.value_keeper import MOST_KEYS, ValueKeeper

MINUTE = timedelta(minutes=1)


class Everything:
    """A keeper with a clock that the test moves, and fetches that run when the test says."""

    def __init__(self):
        self.now = datetime(2026, 12, 2, 10, 15, tzinfo=timezone.utc)
        self.values = {"Haifa": 18}      # what the pretend service would answer
        self.fetched = []                # every key that was really fetched
        self.waiting = []                # fetches that were started and have not run yet
        self.keeper = ValueKeeper(self._fetch, lambda: self.now, fresh_for=15 * MINUTE, too_old_after=180 * MINUTE,
                                  try_again_after=MINUTE, run_aside=self.waiting.append)

    def _fetch(self, key):
        self.fetched.append(key)
        if key not in self.values:
            raise RuntimeError("the service is down")
        return self.values[key]

    def later(self, minutes):
        self.now += minutes * MINUTE

    def let_the_fetches_run(self):
        while self.waiting:
            self.waiting.pop(0)()

    def latest(self, key="Haifa"):
        kept = self.keeper.latest(key)
        return None if kept is None else kept.value


@pytest.fixture
def it():
    return Everything()


def test_the_first_answer_is_nothing_and_does_not_wait_for_the_fetch(it):
    assert it.latest() is None
    assert it.fetched == [] and len(it.waiting) == 1      # the fetch was started, beside
    it.let_the_fetches_run()
    assert it.latest() == 18


def test_a_fresh_value_is_not_fetched_again(it):
    it.latest(), it.let_the_fetches_run()
    for _ in range(50):          # a heartbeat every two seconds
        assert it.latest() == 18
    it.later(14)
    assert it.latest() == 18
    assert it.fetched == ["Haifa"] and it.waiting == []


def test_an_old_value_is_still_handed_out_while_a_new_one_is_fetched(it):
    it.latest(), it.let_the_fetches_run()
    it.values["Haifa"] = 21
    it.later(15)
    assert it.latest() == 18                # at once, with what there is
    it.let_the_fetches_run()
    assert it.latest() == 21


def test_one_fetch_at_a_time_for_the_same_thing(it):
    for _ in range(10):
        it.latest()                          # ten requests before the first fetch came back
    assert len(it.waiting) == 1


def test_a_fetch_that_fails_leaves_the_last_value(it):
    it.latest(), it.let_the_fetches_run()
    del it.values["Haifa"]                   # the service goes down
    it.later(15)
    it.latest(), it.let_the_fetches_run()
    assert it.latest() == 18


def test_a_service_that_is_down_is_not_asked_with_every_request(it):
    del it.values["Haifa"]
    for _ in range(20):
        it.latest(), it.let_the_fetches_run()
    assert it.fetched == ["Haifa"]           # once, and then left alone for a minute
    it.later(1)
    it.latest(), it.let_the_fetches_run()
    assert it.fetched == ["Haifa", "Haifa"]


def test_a_value_that_is_too_old_is_no_longer_handed_out(it):
    it.latest(), it.let_the_fetches_run()
    del it.values["Haifa"]
    it.later(179)
    assert it.latest() == 18
    it.later(1)
    assert it.latest() is None


def test_when_the_service_is_back_the_value_is_too(it):
    it.latest(), it.let_the_fetches_run()
    del it.values["Haifa"]
    it.later(200)
    it.latest(), it.let_the_fetches_run()
    assert it.latest() is None
    it.values["Haifa"] = 12
    it.later(1)
    it.latest(), it.let_the_fetches_run()
    assert it.latest() == 12


def test_it_is_known_whether_the_last_try_failed(it):
    assert not it.keeper.could_not_fetch("Haifa")          # nothing was tried yet
    it.latest()
    assert not it.keeper.could_not_fetch("Haifa")          # it is on its way
    it.let_the_fetches_run()
    assert not it.keeper.could_not_fetch("Haifa")          # it worked

    del it.values["Haifa"]                                 # the service goes down
    it.later(15)
    it.latest(), it.let_the_fetches_run()
    assert it.keeper.could_not_fetch("Haifa")
    it.values["Haifa"] = 20                                # and comes back
    it.later(1)
    it.latest(), it.let_the_fetches_run()
    assert not it.keeper.could_not_fetch("Haifa")


def test_a_person_can_ask_for_another_try_without_waiting_out_the_minute(it):
    del it.values["Haifa"]                                 # the service is down
    it.latest(), it.let_the_fetches_run()
    it.latest(), it.let_the_fetches_run()
    assert it.fetched == ["Haifa"]                         # left alone for a minute, as always

    it.values["Haifa"] = 20                                # it is back, and somebody presses "Try again"
    it.keeper.try_again_now("Haifa")
    assert not it.keeper.could_not_fetch("Haifa")          # it is on its way again
    it.latest(), it.let_the_fetches_run()
    assert it.fetched == ["Haifa", "Haifa"] and it.latest() == 20


def test_another_try_that_fails_too_is_a_failure_again(it):
    del it.values["Haifa"]
    it.latest(), it.let_the_fetches_run()
    it.keeper.try_again_now("Haifa")
    it.latest(), it.let_the_fetches_run()
    assert it.keeper.could_not_fetch("Haifa") and it.fetched == ["Haifa", "Haifa"]


def test_asking_for_another_try_of_what_works_fetches_nothing(it):
    it.latest(), it.let_the_fetches_run()
    for _ in range(5):
        it.keeper.try_again_now("Haifa")
        it.latest(), it.let_the_fetches_run()
    assert it.fetched == ["Haifa"]                         # a press of a button is no reason to pester the service


def test_each_thing_is_kept_by_itself(it):
    it.values["Tel Aviv"] = 22
    it.latest("Haifa"), it.latest("Tel Aviv"), it.let_the_fetches_run()
    assert (it.latest("Haifa"), it.latest("Tel Aviv")) == (18, 22)


def test_a_value_of_none_is_a_value(it):
    """ "There is no such city" is an answer, and is kept like one."""
    it.values["Nowhereville"] = None
    it.latest("Nowhereville"), it.let_the_fetches_run()
    kept = it.keeper.latest("Nowhereville")
    assert kept is not None and kept.value is None
    assert it.fetched == ["Nowhereville"]


def test_what_was_not_asked_for_longest_is_dropped_when_there_are_too_many(it):
    for number in range(MOST_KEYS + 5):
        it.values[number] = number
        it.latest(number)
    it.let_the_fetches_run()
    it.fetched.clear()
    it.latest(0), it.latest(MOST_KEYS + 4)
    assert len(it.waiting) == 1              # the first one is gone and is fetched again; the last is there
