"""How far one turn of the mouse wheel scrolls a list, in the scroll units the
list's canvas counts in.

CustomTkinter's scrollable frame decides this for itself, and what it does
depends on the system (see _mouse_wheel_all() in its ctk_scrollable_frame.py):

- Windows: the canvas scrolls one pixel per unit, and a normal wheel notch
  reports a delta of 120, so one notch is 120 / 6 = 20 pixels.
- macOS: the canvas counts in 8-pixel units, and the delta is already a small
  number of those, so it is used as it is.
- Linux: the wheel arrives as button 4 or 5 with no delta, and every notch is
  one unit (30 pixels there).

CustomTkinter's sliders and scrollbars do not scroll the list when the wheel is
over them, so the Settings window catches the wheel on a slider and scrolls the
list itself. That code needs the same amounts, or the page would crawl over a
slider and run at full speed everywhere else. Keeping the rule here, apart from
the window, means it can be checked without a display.
"""

# What a normal wheel notch reports. Linux has no delta, so the caller turns its
# button 4 and 5 into this much, up or down, before asking.
NOTCH = 120


def wheel_units(delta: int, platform: str) -> int:
    """The number of scroll units to move for a wheel event, as the argument of
    the canvas's yview_scroll(..., "units"). Negative scrolls up, positive
    scrolls down, so it has the opposite sign to delta (a positive delta means
    the wheel was turned away from you).

    On Windows a delta smaller than 6, which a precision touchpad can send, is
    worth less than a pixel and rounds to 0, the same as it does in
    CustomTkinter's own handler, so the slider and the rest of the page agree.

    platform is sys.platform. Anything that isn't Windows or macOS is treated
    like Linux: one unit for each notch, whichever way it went."""
    if platform.startswith("win"):
        return -int(delta / 6)
    if platform == "darwin":
        return -delta
    return -1 if delta > 0 else 1 if delta < 0 else 0
