"""Things in the Settings window that have to line up, in the Defaults tab.

The four colour rows (Font, Highlight, Background and Mark colour) each put a
swatch after their label. The labels were all given the same width, but two of
the names are longer than that, so those rows grew and pushed their swatch to
the right, and the swatches stood in a ragged line. The label column is now as
wide as the longest of the four names, whatever font and scale are in use.

The numbers beside the sliders (Speed, Word size, Mark length, Skip amount) sit
in boxes of the same width. The text was centred in its box, so "300 WPM" and
"35%" ended at different points. It is now pushed to the right end of the box,
where the sliders below it end.

Every position here is read back from the window on screen, at more than one
scale and with both fonts, so none of it assumes what the scale does to a size."""

import customtkinter as ctk
import pytest

import gui.components.settings_window as settings_module
from tk_helpers import settings_window, settle

SCALES = [1.0, 1.5, 2.0]
SCALE_IDS = ["100%", "150%", "200%"]
FONTS = ["standard", "dyslexia"]

SWATCHES = (
    "default_font_swatch", "default_highlight_swatch",
    "default_background_swatch", "guide_mark_color_swatch",
)
VALUE_LABELS = (
    "default_wpm_label", "default_font_size_label",
    "guide_mark_length_label", "skip_word_count_label",
)


@pytest.fixture(params=[(scale, font) for scale in SCALES for font in FONTS],
                ids=[f"{ids}-{font}" for ids in SCALE_IDS for font in FONTS])
def settings(request, root, wait_until_shown, scaling, monkeypatch):
    """A Settings window at its default size, at each scale and with each font,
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
    settle(window, 250)
    yield window
    for timer in window.tk.splitlist(window.tk.call("after", "info")):
        window.tk.call("after", "cancel", timer)
    window.destroy()
    owner.destroy()


def test_the_colour_swatches_start_at_the_same_place(settings):
    lefts = {name: getattr(settings, name).winfo_rootx() for name in SWATCHES}
    assert len(set(lefts.values())) == 1, lefts


def test_the_colour_swatches_are_all_on_screen_and_the_same_size(settings):
    sizes = {name: (getattr(settings, name).winfo_width(), getattr(settings, name).winfo_height()) for name in SWATCHES}
    assert len(set(sizes.values())) == 1, sizes
    assert all(getattr(settings, name).winfo_ismapped() for name in SWATCHES)


def test_every_colour_name_fits_before_its_swatch(settings):
    """The label column is wide enough for the longest name, so no name is cut
    off or pushed into its swatch: each swatch starts after the whole name."""
    for name in SWATCHES:
        swatch = getattr(settings, name)
        row = swatch.master
        label = next(child for child in row.winfo_children() if child is not swatch)
        assert label.winfo_rootx() + label.winfo_reqwidth() <= swatch.winfo_rootx()


def test_the_values_beside_the_sliders_end_at_the_same_place(settings):
    rights = {
        name: getattr(settings, name).winfo_rootx() + getattr(settings, name).winfo_width()
        for name in VALUE_LABELS
    }
    assert len(set(rights.values())) == 1, rights


def test_the_values_are_pushed_to_the_right_end_of_their_boxes(settings):
    for name in VALUE_LABELS:
        assert getattr(settings, name).cget("anchor") == "e", name


def test_a_longer_value_still_ends_where_the_others_do(settings):
    """A value that outgrows its box grows to the left, so the right ends stay
    together."""
    wpm = settings.default_wpm_label
    before = wpm.winfo_rootx() + wpm.winfo_width()
    wpm.configure(text="1000000 WPM maximum")
    settle(settings, 100)
    assert wpm.winfo_rootx() + wpm.winfo_width() == before
