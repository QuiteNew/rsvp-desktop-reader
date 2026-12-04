"""The boxes in the Layout tab of the Settings window start at the same place.

Window width, Window height, Sidebar width and Bottom band height each put a box
after their label. The labels were all given the same width, but with the wider
OpenDyslexic font "Bottom band height" is longer than that. Its label grew and
pushed its box to the right of the other three. The label column is now as wide
as the longest of the four names, whatever font and scale are in use, the same
way the colour names in the Defaults tab are handled.

Every position here is read back from the window on screen, at more than one
scale and with both fonts, so none of it assumes what the scale does to a size."""

import customtkinter as ctk
import pytest

import gui.components.settings_window as settings_module
from tk_helpers import settings_window, settle

SCALES = [1.0, 1.5, 2.0]
SCALE_IDS = ["100%", "150%", "200%"]
FONTS = ["standard", "dyslexia"]

BOXES = (
    "window_width_entry", "window_height_entry",
    "sidebar_width_entry", "bottom_band_height_entry",
)


@pytest.fixture(params=[(scale, font) for scale in SCALES for font in FONTS],
                ids=[f"{ids}-{font}" for ids in SCALE_IDS for font in FONTS])
def layout(request, root, wait_until_shown, scaling, monkeypatch):
    """A Settings window on its Layout tab, at each scale and with each font,
    opened from a window that is fully shown first, because Tk keeps a
    transient window hidden while its owner is hidden. The wider OpenDyslexic
    font is asked for by name. Where it isn't installed Tk falls back to
    another one, so that pass then proves less but never fails for it."""
    scale, font = request.param
    scaling(scale)
    if font == "dyslexia":
        monkeypatch.setattr(settings_module, "FONT_BODY", "OpenDyslexic 3")
    owner = ctk.CTkToplevel(root)
    owner.geometry("600x700+0+0")
    wait_until_shown(owner)
    window = settings_window(owner)
    window.geometry("500x650+10+10")
    wait_until_shown(window)
    window.tabview.set("Layout")
    settle(window, 250)
    yield window
    for timer in window.tk.splitlist(window.tk.call("after", "info")):
        window.tk.call("after", "cancel", timer)
    window.destroy()
    owner.destroy()


def _label_of(box):
    """The name in front of a box: the other thing in its row."""
    return next(child for child in box.master.winfo_children() if child is not box)


def test_the_four_boxes_start_at_the_same_place(layout):
    lefts = {name: getattr(layout, name).winfo_rootx() for name in BOXES}
    assert len(set(lefts.values())) == 1, lefts


def test_the_four_boxes_are_on_screen_and_the_same_size(layout):
    sizes = {name: (getattr(layout, name).winfo_width(), getattr(layout, name).winfo_height()) for name in BOXES}
    assert len(set(sizes.values())) == 1, sizes
    assert all(getattr(layout, name).winfo_ismapped() for name in BOXES)


def test_every_name_fits_before_its_box(layout):
    """No name is cut off or pushed into its box: each box starts after the
    whole name."""
    for name in BOXES:
        box = getattr(layout, name)
        label = _label_of(box)
        assert label.winfo_rootx() + label.winfo_reqwidth() <= box.winfo_rootx(), name


def test_the_names_the_column_is_sized_for_are_the_names_on_screen(layout):
    """The column is as wide as the longest of the names it is told about, so
    that list must be the names the rows really show."""
    shown = {_label_of(getattr(layout, name)).cget("text") for name in BOXES}
    assert shown == set(settings_module.LAYOUT_ROW_NAMES)
