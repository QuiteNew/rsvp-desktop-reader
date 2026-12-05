"""The "…" on long titles in the sidebar's transcript list.

A title that is too long for its row is cut short and ends in "…". The code that
decides how much fits measured the text with the font and compared that with the
room it had. But a Tk label asks for a few pixels more than the font measures:
about 3 with the usual font and 5 to 7 with the OpenDyslexic font. A title that
measured 151 px in 154 px of room was left whole, the label needed 158, and its
last character was cut in half with no "…". At 200% with OpenDyslexic it went
the other way and the measure came out 8 px more than the label asks for, so
titles were cut shorter than they had to be.

The fix asks a label of the same kind what a text needs, so the answer is the
one the real label gives. The sidebar now does that through FittedText, the
helper the header and the space names use too, which also drops a space left
just before the "…". These tests widen and narrow a row one pixel at a time
around where a title just fits, and look at the real label each time, at more
than one display scale and with both fonts.
"""
import tkinter as tk

import customtkinter as ctk
import pytest

from gui.components.fitted_text import FittedText
from gui.theme import FONT_BODY
from tk_helpers import settle

SCALES = [1.0, 1.5, 2.0]
SCALE_IDS = ["100%", "150%", "200%"]
FONTS = {"standard": FONT_BODY, "dyslexia": "OpenDyslexic 3"}
ELLIPSIS = "…"

SHORT_TITLE = "Transcript number 0"
LONG_TITLE = "Transcript number 12345 about reading quickly"


@pytest.fixture
def owner(root, wait_until_shown):
    """A window on screen to put the rows in."""
    window = ctk.CTkToplevel(root)
    window.geometry("700x500+0+0")
    wait_until_shown(window)
    yield window
    for timer in window.tk.splitlist(window.tk.call("after", "info")):
        window.tk.call("after", "cancel", timer)
    window.destroy()


def _row(owner, title, family):
    """A row like the sidebar's: a holder of a width set one pixel at a time, and
    in it a title label that is cut to fit, the way the sidebar's rows are."""
    holder = tk.Frame(owner, height=40)
    holder.pack_propagate(False)
    holder.pack(anchor="w")
    label = ctk.CTkLabel(holder, text=title, anchor="w", font=ctk.CTkFont(family=family, size=13))
    label.pack(side="left", fill="x", expand=True)
    FittedText(label, title)
    # A plain Tk label with the same font and no padding, to ask what a text
    # needs without going through the code under test.
    asker = tk.Label(owner, font=label._label.cget("font"), padx=0, pady=0, borderwidth=0, highlightthickness=0)
    return holder, label, asker


def _needs(asker, text) -> int:
    asker.configure(text=text)
    return asker.winfo_reqwidth()


def _clipped(label) -> bool:
    inner = label._label
    return inner.winfo_width() < inner.winfo_reqwidth()


@pytest.mark.parametrize("title", [SHORT_TITLE, LONG_TITLE], ids=["short", "long"])
@pytest.mark.parametrize("font", FONTS)
@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_a_title_is_never_clipped_and_is_cut_only_as_much_as_it_must_be(owner, scaling, scale, font, title):
    scaling(scale)
    holder, label, asker = _row(owner, title, FONTS[font])
    try:
        settle(owner, 60)
        centre = _needs(asker, SHORT_TITLE)
        for width in range(centre - 10, centre + 11):
            holder.configure(width=width)
            settle(owner, 40)
            shown = label.cget("text")
            where = f"{width} px for the room, needs {_needs(asker, title)} for the whole title, shows {shown!r}"
            assert not _clipped(label), "clipped: " + where
            if _needs(asker, title) <= width:
                assert shown == title, "cut although it fits: " + where
            else:
                assert shown.endswith(ELLIPSIS) and title.startswith(shown[:-1]), "not cut with an ellipsis: " + where
                if shown != ELLIPSIS:
                    # One more letter of the title must not fit. Spaces left
                    # just before the "…" are dropped, so step over those first.
                    end = len(shown) - 1
                    while title[end:end + 1] == " ":
                        end += 1
                    longer = title[:end + 1].rstrip() + ELLIPSIS
                    assert _needs(asker, longer) > width, "cut shorter than it has to be: " + where
    finally:
        asker.destroy()
        holder.destroy()


@pytest.mark.parametrize("font", FONTS)
@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_a_title_that_fits_exactly_is_left_whole(owner, scaling, scale, font):
    scaling(scale)
    holder, label, asker = _row(owner, SHORT_TITLE, FONTS[font])
    try:
        holder.configure(width=_needs(asker, SHORT_TITLE))
        settle(owner, 80)
        assert label.cget("text") == SHORT_TITLE
        assert not _clipped(label)
    finally:
        asker.destroy()
        holder.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_a_row_too_narrow_for_anything_shows_just_the_ellipsis(owner, scaling, scale):
    scaling(scale)
    holder, label, asker = _row(owner, LONG_TITLE, FONTS["standard"])
    try:
        holder.configure(width=max(2, _needs(asker, ELLIPSIS) - 1))
        settle(owner, 80)
        assert label.cget("text") == ELLIPSIS
    finally:
        asker.destroy()
        holder.destroy()


@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_a_row_made_wider_gets_its_whole_title_back(owner, scaling, scale):
    scaling(scale)
    holder, label, asker = _row(owner, LONG_TITLE, FONTS["dyslexia"])
    try:
        holder.configure(width=_needs(asker, SHORT_TITLE))
        settle(owner, 80)
        assert label.cget("text").endswith(ELLIPSIS)
        holder.configure(width=_needs(asker, LONG_TITLE) + 20)
        settle(owner, 80)
        assert label.cget("text") == LONG_TITLE
    finally:
        asker.destroy()
        holder.destroy()
