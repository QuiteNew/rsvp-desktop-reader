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
from tk_helpers import button_with_text, settle

SCALES = [1.0, 1.5, 2.0]
SCALE_IDS = ["100%", "150%", "200%"]

# The screen's real size, taken before any test swaps the methods out. A system
# may cut a window down to the screen, and then there is nothing to check.
_REAL_SCREEN_HEIGHT = tkinter.Misc.winfo_screenheight
_REAL_SCREEN_WIDTH = tkinter.Misc.winfo_screenwidth


def _skip_if_cut_short(window, needed):
    """Skip when the window needs to be taller than the screen and really did
    come out shorter than that. Where the system lets a window run past the
    screen, which Windows can, the test goes on and checks it."""
    if _REAL_SCREEN_HEIGHT(window) < needed > window.winfo_height():
        pytest.skip("the screen cut this window short, so it can't be checked here")


def _skip_if_cut_narrow(window, needed):
    """The same for the width."""
    if _REAL_SCREEN_WIDTH(window) < needed > window.winfo_width():
        pytest.skip("the screen cut this window narrow, so it can't be checked here")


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
def huge_screen(monkeypatch):
    """The tests of the uncapped size must not depend on the screen they run on,
    which on a small or high-DPI one is smaller than a popup. The app caps a
    popup at the screen size Tk reports, so it is told the screen is huge. The
    tests of the cap set a small screen of their own over this one."""
    monkeypatch.setattr(tkinter.Misc, "winfo_screenheight", lambda self: 100000)
    monkeypatch.setattr(tkinter.Misc, "winfo_screenwidth", lambda self: 100000)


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


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_a_minimum_height_keeps_a_small_popup_from_shrinking(owner, scaling, scale):
    scaling(scale)
    window, close = _build_popup(owner, 2)
    try:
        height = size_to_content(window, 320, min_height=250)
        settle(window, 100)
        assert height == 250
        assert window.winfo_reqheight() < round(250 * _window_scale(window)), "the minimum is what sets the height"
        _skip_if_cut_short(window, round(250 * _window_scale(window)))
        assert window.winfo_height() == round(250 * _window_scale(window))
        assert _inside(window, close)
    finally:
        window.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_a_minimum_height_gives_way_to_taller_content(owner, scaling, scale):
    scaling(scale)
    window, close = _build_popup(owner, 6)
    try:
        height = size_to_content(window, 320, min_height=100)
        settle(window, 100)
        assert height > 100
        _skip_if_cut_short(window, window.winfo_reqheight())
        assert 0 <= window.winfo_height() - window.winfo_reqheight() <= math.ceil(_window_scale(window)) + 1
        assert _inside(window, close)
    finally:
        window.destroy()


def test_a_minimum_height_gives_way_to_a_short_screen(owner, monkeypatch):
    """A screen with less room than the minimum wins: the popup is never taller
    than the screen allows."""
    window, _ = _build_popup(owner, 3)
    try:
        monkeypatch.setattr(tkinter.Misc, "winfo_screenheight", lambda self: round(300 * _window_scale(self)))
        assert size_to_content(window, 320, min_height=400) == 300 - SCREEN_ROOM_PX
    finally:
        window.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_a_popup_with_a_line_wider_than_it_grows_when_asked_to(owner, scaling, scale):
    scaling(scale)
    window, _ = _build_popup(owner, 2)
    try:
        ctk.CTkLabel(window, text="A line that does not wrap " * 3).pack()
        window.update_idletasks()
        factor = _window_scale(window)
        assert window.winfo_reqwidth() > round(320 * factor), "the line really is wider than 320"
        size_to_content(window, 320, widen=True)
        settle(window, 100)
        _skip_if_cut_narrow(window, window.winfo_reqwidth())
        assert window.winfo_width() >= window.winfo_reqwidth()
    finally:
        window.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_growing_the_width_stops_at_the_width_of_the_screen(owner, scaling, monkeypatch, scale):
    """A line wider than the screen does not make a window wider than it."""
    scaling(scale)
    window, _ = _build_popup(owner, 2)
    try:
        ctk.CTkLabel(window, text="A line that does not wrap " * 12).pack()
        factor = _window_scale(window)
        monkeypatch.setattr(tkinter.Misc, "winfo_screenwidth", lambda self: round(350 * _window_scale(self)))
        size_to_content(window, 320, widen=True)
        settle(window, 100)
        _skip_if_cut_narrow(window, round(350 * factor))
        assert window.winfo_width() == round(350 * factor)
        assert window.winfo_reqwidth() > window.winfo_width(), "the line really is wider than the screen"
    finally:
        window.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_the_width_stays_as_given_unless_asked_to_grow(owner, scaling, scale):
    scaling(scale)
    window, _ = _build_popup(owner, 2)
    try:
        ctk.CTkLabel(window, text="A line that does not wrap " * 3).pack()
        size_to_content(window, 320)
        settle(window, 100)
        assert window.winfo_width() == round(320 * _window_scale(window))
    finally:
        window.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_growing_the_width_leaves_a_narrow_popup_as_wide_as_given(owner, scaling, scale):
    scaling(scale)
    window, _ = _build_popup(owner, 2)
    try:
        size_to_content(window, 320, widen=True)
        settle(window, 100)
        assert window.winfo_width() == round(320 * _window_scale(window))
    finally:
        window.destroy()


# ---- the Chunking window ----

def _chunking(owner, transcript=None):
    from gui.components.chunking_settings_window import ChunkingSettingsWindow

    window = ChunkingSettingsWindow(owner, False, 2, "fixed", 14, transcript, lambda *arguments: None)
    settle(window, 200)
    return window


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_the_chunking_window_fits_its_content_with_its_buttons_in_view(owner, scaling, scale):
    scaling(scale)
    window = _chunking(owner)
    try:
        assert 0 <= window.winfo_height() - window.winfo_reqheight() <= math.ceil(_window_scale(window)) + 1
        assert _inside(window, button_with_text(window, "Apply"))
        assert _inside(window, button_with_text(window, "Close"))
    finally:
        window.destroy()


@pytest.mark.parametrize("notes", ["the real ones", "a short one and a long one"])
@pytest.mark.parametrize("font", ["standard", "dyslexia"])
@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_the_two_notes_under_the_chunking_selector_take_the_same_room(owner, scaling, monkeypatch, scale, font, notes):
    """A note has one line or two, depending on its text and the font. Flipping
    the selector must not move what is under it, however the lines fall.

    On Windows at 100% the real notes came out 28 and 32 pixels tall, because
    a label is 28 pixels tall unless its text needs more and a line there is 16
    pixels. That can't be seen on Linux, where a line is 14, so the second kind
    of test gives one note a text of a single line to get the same difference
    from a taller font."""
    from types import SimpleNamespace
    from gui.components import chunking_settings_window as module

    scaling(scale)
    if font == "dyslexia":
        monkeypatch.setattr(module, "FONT_BODY", "OpenDyslexic 3")
    if notes != "the real ones":
        monkeypatch.setattr(module, "NOTE_DEFAULTS", "Applies to new transcripts.")
    transcript = SimpleNamespace(chunking_enabled=False, chunk_size=2, chunk_mode="fixed", chunk_char_target=14)
    window = _chunking(owner, transcript)
    try:
        note_heights, switch_tops = set(), set()
        for target in (module.TARGET_DEFAULTS, module.TARGET_CURRENT):
            window.target_selector.set(target)
            window._handle_target_changed(target)
            settle(window, 60)
            note_heights.add(window.target_note.winfo_reqheight())
            switch_tops.add(window.group_switch.winfo_y())
        assert len(note_heights) == 1, f"the two notes ask for {sorted(note_heights)} pixels"
        assert len(switch_tops) == 1, f"the controls under the note moved between {sorted(switch_tops)}"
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
        assert _inside(window, button_with_text(window, "Apply"))
        assert _inside(window, button_with_text(window, "Close"))
    finally:
        window.destroy()
