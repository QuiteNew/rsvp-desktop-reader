"""The mouse wheel over a slider on the Defaults tab. A slider catches the wheel
itself, so Settings scrolls the list for it (see
SettingsWindow._redirect_scroll_to_defaults_frame()), and has to move the page
as far as the wheel moves it anywhere else. core/wheel_scroll.py holds the rule;
the second half checks the window really uses it."""
import sys
from types import SimpleNamespace

from core.wheel_scroll import NOTCH, wheel_units
from gui.components.settings_window import SettingsWindow


# ---- the rule ----

def test_one_windows_notch_is_twenty_pixels():
    # The list scrolls one pixel per unit on Windows, and a notch is 120.
    assert wheel_units(-NOTCH, "win32") == 20
    assert wheel_units(NOTCH, "win32") == -20


def test_windows_follows_a_touchpad_in_smaller_steps():
    assert wheel_units(-60, "win32") == 10
    assert wheel_units(-12, "win32") == 2
    assert wheel_units(30, "win32") == -5


def test_windows_steps_under_a_pixel_scroll_nothing():
    # Same as CustomTkinter's own handler, so a slider doesn't behave differently.
    assert wheel_units(-5, "win32") == 0
    assert wheel_units(5, "win32") == 0
    assert wheel_units(0, "win32") == 0


def test_macos_uses_the_delta_as_it_is():
    # A single click there reports 1, which the old formula rounded down to 0.
    assert wheel_units(-1, "darwin") == 1
    assert wheel_units(3, "darwin") == -3


def test_linux_moves_one_unit_for_each_notch():
    assert wheel_units(-NOTCH, "linux") == 1
    assert wheel_units(NOTCH, "linux") == -1
    assert wheel_units(0, "linux") == 0


def test_down_is_always_positive_and_up_negative():
    for platform in ("win32", "darwin", "linux"):
        assert wheel_units(-NOTCH, platform) > 0, platform
        assert wheel_units(NOTCH, platform) < 0, platform


# ---- the window uses it ----

class _Canvas:
    def __init__(self):
        self.scrolled = []

    def yview_scroll(self, amount, what):
        self.scrolled.append((amount, what))


def _redirect(monkeypatch, platform, **event):
    """Run the slider's wheel handler on a stand-in window and return what it
    asked the list to do, and what it returned to Tk."""
    canvas = _Canvas()
    window = SimpleNamespace(_defaults_scroll=SimpleNamespace(_parent_canvas=canvas))
    monkeypatch.setattr(sys, "platform", platform)
    event.setdefault("num", "??")  # Tk's value for an event that has no button number
    event.setdefault("delta", 0)
    result = SettingsWindow._redirect_scroll_to_defaults_frame(window, SimpleNamespace(**event))
    return canvas.scrolled, result


def test_a_windows_notch_over_a_slider_scrolls_twenty_pixels(monkeypatch):
    scrolled, result = _redirect(monkeypatch, "win32", delta=-120)
    assert scrolled == [(20, "units")]
    assert result == "break", "the slider doesn't also take the wheel"


def test_a_windows_notch_up_over_a_slider_scrolls_back_up(monkeypatch):
    scrolled, _ = _redirect(monkeypatch, "win32", delta=120)
    assert scrolled == [(-20, "units")]


def test_a_macos_click_over_a_slider_scrolls(monkeypatch):
    scrolled, _ = _redirect(monkeypatch, "darwin", delta=-1)
    assert scrolled == [(1, "units")]


def test_linux_buttons_over_a_slider_scroll_one_unit(monkeypatch):
    assert _redirect(monkeypatch, "linux", num=5)[0] == [(1, "units")]
    assert _redirect(monkeypatch, "linux", num=4)[0] == [(-1, "units")]


def test_the_wheel_over_a_slider_is_still_swallowed_without_a_list(monkeypatch):
    # If CustomTkinter ever renames the canvas this reaches into, the wheel does
    # nothing over a slider, rather than crashing or moving the slider.
    window = SimpleNamespace(_defaults_scroll=SimpleNamespace())
    monkeypatch.setattr(sys, "platform", "win32")
    event = SimpleNamespace(num="??", delta=-120)
    assert SettingsWindow._redirect_scroll_to_defaults_frame(window, event) == "break"
