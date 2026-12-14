"""The rules a report from the device has to follow."""
import pytest

from server.report_validation import problem_of_report, tidied_report


def done():
    return {"id": "a1", "reminder_id": "eejpryZh", "date": "2026-12-04", "what": "done", "at": "2026-12-04T08:02:10"}


def snoozed():
    return {**done(), "what": "snoozed", "until": "08:10"}


@pytest.mark.parametrize("what", ["rang", "done", "missed"])
def test_a_report_of_each_kind_is_good(what):
    assert problem_of_report({**done(), "what": what}) is None


def test_a_snoozed_report_says_until_when():
    assert problem_of_report(snoozed()) is None
    assert "until" in problem_of_report({**done(), "what": "snoozed"})
    assert "until" in problem_of_report({**snoozed(), "until": "soon"})
    assert "until" in problem_of_report({**snoozed(), "until": "25:00"})


@pytest.mark.parametrize("field, wrong", [
    ("id", None), ("id", ""), ("id", 12), ("id", "x" * 65),
    ("reminder_id", None), ("reminder_id", ""), ("reminder_id", ["r1"]),
    ("date", None), ("date", "4.12.2026"), ("date", "2026-12-4"), ("date", "2026-02-30"), ("date", 20261204),
    ("what", None), ("what", "eaten"), ("what", "Done"), ("what", "ringing"),
    ("at", None), ("at", "08:02"), ("at", "2026-12-04 08:02:10"), ("at", "2026-12-04T08:02"),
    ("at", "2026-12-04T08:02:10Z"), ("at", "2026-12-04T08:02:10+02:00"), ("at", 1796371330),
])
def test_a_report_that_breaks_a_rule_is_named_by_its_field(field, wrong):
    problem = problem_of_report({**done(), field: wrong})
    assert problem is not None and f'"{field}"' in problem


def test_a_field_that_is_left_out_is_a_problem_too():
    for field in ("id", "reminder_id", "date", "what", "at"):
        without = {name: value for name, value in done().items() if name != field}
        assert f'"{field}"' in problem_of_report(without)


@pytest.mark.parametrize("not_a_report", [None, "done", 12, ["a1"], []])
def test_something_that_is_not_a_report_at_all_is_refused(not_a_report):
    assert problem_of_report(not_a_report) is not None


def test_a_tidy_report_keeps_only_what_is_kept():
    assert tidied_report({**done(), "battery": 80, "until": "09:00"}) == {**done(), "until": None}
    assert tidied_report(snoozed()) == snoozed()
