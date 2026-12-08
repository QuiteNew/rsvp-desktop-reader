"""Keeps an eye on how many Windows handles the whole test run holds.

Windows gives one process 10,000 GDI handles and 10,000 USER handles. A test
run that uses them up dies partway with "Fail to allocate bitmap", in whatever
test happens to be running, which says nothing about where they went. So the
count is read after every test, and a run that passes LIMIT fails with the name
of the test where it first did.

conftest.py switches this on. Away from Windows there are no handles to count
and it stays quiet.
"""
import ctypes
import os

import pytest

# The whole suite peaked at about 3,300 GDI and 900 USER handles when this was
# written, so this leaves plenty of room to grow and still warns early.
LIMIT = 7000


def handle_counts():
    """The (GDI, USER) handles this process holds, (0, 0) away from Windows."""
    if os.name != "nt":
        return 0, 0
    user32, kernel32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    user32.GetGuiResources.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user32.GetGuiResources.restype = ctypes.c_uint
    process = kernel32.GetCurrentProcess()
    return user32.GetGuiResources(process, 0), user32.GetGuiResources(process, 1)


class HandleBudget:
    """A small pytest plugin. The count and the limit can be handed in, which
    is how its own test tries it without using up any real handles."""

    def __init__(self, counts=handle_counts, limit=LIMIT):
        self.counts = counts
        self.limit = limit
        self.most_gdi = 0
        self.most_user = 0
        self.passed_at = None  # the first test after which a count was too high

    def pytest_runtest_logfinish(self, nodeid):
        gdi, user = self.counts()
        self.most_gdi = max(self.most_gdi, gdi)
        self.most_user = max(self.most_user, user)
        if self.passed_at is None and max(gdi, user) > self.limit:
            self.passed_at = nodeid

    def pytest_sessionfinish(self, session):
        # Only a run that would otherwise pass is changed. One that already
        # failed or was stopped keeps its own result.
        if self.passed_at is not None and session.exitstatus == pytest.ExitCode.OK:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED

    def pytest_terminal_summary(self, terminalreporter):
        if not self.most_gdi:
            return
        terminalreporter.write_line(
            f"Windows handles, at most: {self.most_gdi} GDI and {self.most_user} USER "
            f"(this run allows {self.limit} of each, Windows stops at 10000)."
        )
        if self.passed_at is not None:
            terminalreporter.write_line(
                f"The run FAILED because the handles passed {self.limit} after {self.passed_at}. "
                "Something isn't giving them back.",
                red=True,
            )
