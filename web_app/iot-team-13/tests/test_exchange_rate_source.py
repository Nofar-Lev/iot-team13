"""The service the exchange rates come from, with a stand-in for its answers.

These tests say what is asked, and what becomes of each kind of answer. They never ask the
real service: tools/try_the_widget_values.py does that, by hand.
"""
import pytest

from pretend_service import PretendService
from server.exchange_rate_source import Frankfurter
from server.outside_services import OutsideServiceFailed


def test_a_rate_is_asked_for_by_its_two_currencies():
    service = PretendService(frankfurter={"base": "USD", "date": "2026-12-22", "rates": {"ILS": 3.3508}})
    assert Frankfurter(service).rate("USD", "ILS") == 3.3508
    assert service.asked_for("frankfurter") == [{"base": ["USD"], "symbols": ["ILS"]}]


def test_a_currency_against_itself_is_one_and_nobody_is_asked():
    service = PretendService()
    assert Frankfurter(service).rate("USD", "USD") == 1.0
    assert service.asked == []


@pytest.mark.parametrize("broken", [{}, {"rates": {}}, {"rates": {"EUR": 0.93}}, {"rates": {"ILS": "a lot"}}, []])
def test_an_answer_without_the_rate_is_a_failure_and_not_a_wrong_value(broken):
    with pytest.raises(OutsideServiceFailed):
        Frankfurter(PretendService(frankfurter=broken)).rate("USD", "ILS")


def test_a_service_that_cannot_be_reached_is_a_failure():
    with pytest.raises(OutsideServiceFailed):
        Frankfurter(PretendService(frankfurter=OutsideServiceFailed("no internet"))).rate("USD", "ILS")
