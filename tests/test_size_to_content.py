"""Popups that size themselves to their content: size_to_content() in
gui/theme.py, and the Chunking window and Speaker cues window that use it.

They used to be given a height picked by hand, which left empty space under the
content with the usual font and pushed Close and Apply out of the window with
the wider OpenDyslexic font or on a short screen. Now the height is what the
content asks for, never more than the screen allows, and the buttons are packed
first so that they are the part that stays when the screen is short.

All the sizes here are read back from the windows on screen, at more than one
scale, so none of them assumes what the scale does to a size."""
import math

import customtkinter as ctk
import pytest
import tkinter

from gui.theme import SCREEN_ROOM_PX, size_to_content
from tk_helpers import settle

SCALES = [1.0, 1.5, 2.0]
SCALE_IDS = ["100%", "150%", "200%"]


@pytest.fixture
def owner(root, wait_until_shown):
    """A window on screen to open the popups from, since Tk keeps a popup hidden
    while its owner is hidden and takes the keyboard focus for it in a way that
    can crash Tk if the owner never was shown (the same set-up as
    test_window_esc.py and test_speaker_cues_window.py)."""
    window = ctk.CTkToplevel(root)
    window.geometry("700x700+0+0")
    wait_until_shown(window)
    yield window
    for timer in window.tk.splitlist(window.tk.call("after", "info")):
        window.tk.call("after", "cancel", timer)
    window.destroy()


@pytest.fixture(autouse=True)
def tall_screen(monkeypatch):
    """The tests of the uncapped size must not depend on the screen they run on,
    which on a small or high-DPI one is shorter than a popup. The tests of the
    cap set a short screen of their own over this one."""
    monkeypatch.setattr(tkinter.Misc, "winfo_screenheight", lambda self: 100000)


def _window_scale(window) -> float:
    return window._get_window_scaling()


def _build_popup(owner, lines):
    """A popup with its buttons packed first at the bottom and some lines of
    text above them, the way the real ones are built."""
    window = ctk.CTkToplevel(owner)
    window.resizable(False, False)
    buttons = ctk.CTkFrame(window)
    buttons.pack(side="bottom", fill="x", padx=10, pady=10)
    close = ctk.CTkButton(buttons, text="Close")
    close.pack(side="left")
    for number in range(lines):
        ctk.CTkLabel(window, text=f"Line {number}").pack(anchor="w")
    return window, close


def _inside(window, widget) -> bool:
    return widget.winfo_rooty() + widget.winfo_height() <= window.winfo_rooty() + window.winfo_height()


# ---- the helper ----

@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_the_popup_is_as_tall_as_its_content_and_as_wide_as_asked(owner, scaling, scale):
    scaling(scale)
    window, close = _build_popup(owner, 5)
    try:
        height = size_to_content(window, 320)
        settle(window, 100)
        factor = _window_scale(window)
        assert window.winfo_width() == round(320 * factor)
        assert window.winfo_height() == round(height * factor)
        assert 0 <= window.winfo_height() - window.winfo_reqheight() <= math.ceil(factor) + 1
        assert _inside(window, close)
    finally:
        window.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_more_content_makes_a_taller_popup(owner, scaling, scale):
    scaling(scale)
    few, _ = _build_popup(owner, 3)
    many, _ = _build_popup(owner, 12)
    try:
        assert size_to_content(many, 320) > size_to_content(few, 320)
    finally:
        few.destroy()
        many.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_a_short_screen_caps_the_height_and_the_buttons_stay(owner, scaling, monkeypatch, scale):
    """Content taller than the screen leaves room for is cut off at the bottom,
    and the button row, packed first, is still inside the window."""
    scaling(scale)
    window, close = _build_popup(owner, 60)
    try:
        monkeypatch.setattr(tkinter.Misc, "winfo_screenheight", lambda self: round(400 * _window_scale(self)))
        height = size_to_content(window, 320)
        settle(window, 100)
        assert height == 400 - SCREEN_ROOM_PX
        assert window.winfo_height() == round(height * _window_scale(window))
        assert window.winfo_reqheight() > window.winfo_height(), "the content really is cut"
        assert _inside(window, close)
    finally:
        window.destroy()


def test_it_is_never_less_than_a_pixel_tall(owner, monkeypatch):
    window, _ = _build_popup(owner, 3)
    try:
        monkeypatch.setattr(tkinter.Misc, "winfo_screenheight", lambda self: 50)
        assert size_to_content(window, 320) == 1
    finally:
        window.destroy()


# ---- the Chunking window ----

def _chunking(owner, transcript=None):
    from gui.components.chunking_settings_window import ChunkingSettingsWindow

    window = ChunkingSettingsWindow(owner, False, 2, "fixed", 14, transcript, lambda *arguments: None)
    settle(window, 200)
    return window


def _button(window, text):
    from tk_helpers import all_widgets

    (button,) = [w for w in all_widgets(window) if isinstance(w, ctk.CTkButton) and w.cget("text") == text]
    return button


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_the_chunking_window_fits_its_content_with_its_buttons_in_view(owner, scaling, scale):
    scaling(scale)
    window = _chunking(owner)
    try:
        assert 0 <= window.winfo_height() - window.winfo_reqheight() <= math.ceil(_window_scale(window)) + 1
        assert _inside(window, _button(window, "Apply"))
        assert _inside(window, _button(window, "Close"))
    finally:
        window.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_the_chunking_window_on_a_short_screen_keeps_close_and_apply(owner, scaling, monkeypatch, scale):
    scaling(scale)
    monkeypatch.setattr(tkinter.Misc, "winfo_screenheight", lambda self: round(500 * _window_scale(self)))
    window = _chunking(owner)
    try:
        assert window.winfo_height() == round((500 - SCREEN_ROOM_PX) * _window_scale(window))
        assert window.winfo_reqheight() > window.winfo_height()
        assert _inside(window, _button(window, "Apply"))
        assert _inside(window, _button(window, "Close"))
    finally:
        window.destroy()
