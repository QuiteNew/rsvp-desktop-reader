"""Opening and closing windows must not use up Windows drawing handles.

Windows gives one process 10,000 GDI handles. apply_app_icon() used to load a
new pair of icons for every window and never let go of them, 6 GDI and 2 USER
handles each time. In a long test run that added up until Tk stopped with
"Fail to allocate bitmap".

The windows here are plain Tk ones, so the count only measures our icon step
and nothing CustomTkinter does on its own windows.
"""
import ctypes
import os
import tkinter

import pytest

from gui.theme import apply_app_icon

pytestmark = pytest.mark.skipif(os.name != "nt", reason="GDI and USER handles only exist on Windows")

WARM_UP = 3   # the first windows load things that are then kept for good
ROUNDS = 20


def handle_counts():
    """The GDI and USER handles this process holds right now."""
    user32, kernel32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    user32.GetGuiResources.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user32.GetGuiResources.restype = ctypes.c_uint
    process = kernel32.GetCurrentProcess()
    return user32.GetGuiResources(process, 0), user32.GetGuiResources(process, 1)


def test_the_app_icon_leaves_no_handles_behind(root):
    def open_and_close():
        window = tkinter.Toplevel(root)
        window.update()  # the icon step needs the real window to exist
        apply_app_icon(window)
        window.update()
        window.destroy()
        root.update()

    for _ in range(WARM_UP):
        open_and_close()
    gdi_before, user_before = handle_counts()
    for _ in range(ROUNDS):
        open_and_close()
    gdi_after, user_after = handle_counts()

    # Less than one handle per window, which leaves room for Windows keeping a
    # few things of its own. The old icon step added 120 and 40 here.
    assert gdi_after - gdi_before < ROUNDS
    assert user_after - user_before < ROUNDS
