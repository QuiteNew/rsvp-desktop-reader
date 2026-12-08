"""Keeps CustomTkinter's own timers from outliving their widgets in the tests.

A CustomTkinter textbox checks every 200 ms whether it needs scrollbars, a
button redraws itself 100 ms after a click, and a tab view tidies up 100 ms
after a switch. None of them cancels its timer when it's destroyed, so the
timer fires later and Tcl prints "invalid command name". It does no harm, in
the app either, but a test run printed dozens of those lines, enough to bury
one that mattered.

Only timers set by CustomTkinter's own code, on those three widgets, are
cancelled. One that the app forgets to cancel still shows up.
"""
import os
import sys
import tkinter

import customtkinter

_LIBRARY = os.path.dirname(customtkinter.__file__) + os.sep
_WIDGETS = (customtkinter.CTkTextbox, customtkinter.CTkButton, customtkinter.CTkTabview)


def install():
    """Start cancelling them. Returns a function that undoes this."""
    after, destroy = tkinter.Misc.after, tkinter.Misc.destroy

    def after_and_note(self, ms, func=None, *args):
        after_id = after(self, ms, func, *args)
        if func is not None and isinstance(self, _WIDGETS):
            caller = sys._getframe(1)
            if caller.f_code.co_name == "after_idle":
                caller = caller.f_back
            if caller.f_code.co_filename.startswith(_LIBRARY):
                self.__dict__.setdefault("_library_timers", []).append(after_id)
        return after_id

    def cancel_then_destroy(self):
        for after_id in self.__dict__.pop("_library_timers", []):
            self.after_cancel(after_id)  # does nothing for one that has run
        destroy(self)

    tkinter.Misc.after, tkinter.Misc.destroy = after_and_note, cancel_then_destroy

    def undo():
        tkinter.Misc.after, tkinter.Misc.destroy = after, destroy

    return undo
