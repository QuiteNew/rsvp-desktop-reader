"""The limit on Windows handles for a whole test run (handle_budget.py). The
counts are made up here, so these run on every system."""
import types

import pytest

from handle_budget import HandleBudget


def run(counts, exitstatus=pytest.ExitCode.OK):
    """A pretend run with one test for each (GDI, USER) pair, and a limit of
    100. Hands back the budget and the status the run would end with."""
    readings = iter(counts)
    budget = HandleBudget(counts=lambda: next(readings), limit=100)
    for number in range(len(counts)):
        budget.pytest_runtest_logfinish(f"test_{number}")
    session = types.SimpleNamespace(exitstatus=exitstatus)
    budget.pytest_sessionfinish(session)
    return budget, session.exitstatus


def test_a_run_that_stays_within_the_limit_passes():
    budget, status = run([(40, 10), (100, 100), (60, 20)])

    assert status == pytest.ExitCode.OK
    assert (budget.most_gdi, budget.most_user) == (100, 100)


@pytest.mark.parametrize("too_many", [(101, 10), (10, 101)], ids=["GDI", "USER"])
def test_passing_the_limit_fails_the_run_even_if_the_count_comes_back_down(too_many):
    budget, status = run([(40, 10), too_many, (200, 200), (40, 10)])

    assert status == pytest.ExitCode.TESTS_FAILED
    assert budget.passed_at == "test_1"


def test_a_stopped_run_keeps_its_own_result():
    _, status = run([(101, 10)], exitstatus=pytest.ExitCode.INTERRUPTED)

    assert status == pytest.ExitCode.INTERRUPTED
