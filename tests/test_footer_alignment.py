"""Things in the control band at the bottom (gui/components/footer.py) that have
to line up.

The Font and Background colour swatches stood one under the other, but each row
was centred on its own, and "Background" is a longer word than "Font", so the
two swatches were a different distance from the left. They now share a column.

The bottom row of the middle (the Group switch and its stepper) sat two pixels
from the bottom edge of the band, where the speed above it has ten from the top.
It now has as much room underneath as the top has above.

A footer of its own is built on a window, since the footer is all these need. The positions are read back
from the window on screen at more than one scale, so none of it assumes what the
scale does to a size."""

import pytest

from tk_helpers import cancel_pending_afters, settle

SCALES = [1.0, 1.5, 2.0]


@pytest.fixture(params=SCALES, ids=[f"{int(s * 100)}%" for s in SCALES])
def footer(request, scaling, root, wait_until_shown):
    """A footer at the bottom of a window of its own, wide enough for all three
    columns, at each scale."""
    import customtkinter as ctk
    from gui.components.footer import Footer

    scaling(request.param)
    window = ctk.CTkToplevel(root)
    window.geometry("900x300+0+0")
    wait_until_shown(window)
    band = Footer(window)
    band.pack(side="bottom", fill="x")
    settle(window, 300)
    yield band
    cancel_pending_afters(window)
    window.destroy()


def _top(widget, footer):
    return widget.winfo_rooty() - footer.winfo_rooty()


def _bottom(widget, footer):
    return _top(widget, footer) + widget.winfo_height()


def _has_text(widget):
    try:
        return bool(widget.cget("text"))
    except Exception:
        return False


def _label_before(swatch):
    """The name written in front of a swatch: the text beside it, on its row,
    to its left."""
    middle = swatch.winfo_rooty() + swatch.winfo_height() / 2
    beside = [
        child for child in swatch.master.winfo_children()
        if child is not swatch and _has_text(child) and child.winfo_rootx() < swatch.winfo_rootx()
        and child.winfo_rooty() <= middle <= child.winfo_rooty() + child.winfo_height()
    ]
    assert len(beside) == 1
    return beside[0]


def test_the_font_and_background_swatches_start_at_the_same_place(footer):
    assert footer.font_swatch.winfo_rootx() == footer.background_swatch.winfo_rootx()


def test_the_font_and_background_names_start_at_the_same_place(footer):
    assert _label_before(footer.font_swatch).winfo_rootx() == _label_before(footer.background_swatch).winfo_rootx()


def test_each_name_ends_before_its_swatch(footer):
    for swatch in (footer.font_swatch, footer.background_swatch):
        label = _label_before(swatch)
        assert label.winfo_rootx() + label.winfo_width() <= swatch.winfo_rootx()


def test_the_swatches_stay_one_under_the_other(footer):
    """Font above Background, with the gap there always was between the rows."""
    assert footer.font_swatch.winfo_rooty() < footer.background_swatch.winfo_rooty()
    gap = _top(footer.background_swatch, footer) - _bottom(footer.font_swatch, footer)
    assert gap >= 1


def test_the_group_row_has_as_much_room_below_as_the_speed_has_above(footer):
    """The lowest control is the Group row's, and the highest is the speed
    label. The room under the first is at least the room over the second, give
    or take the pixel the scale rounds away."""
    height = footer.winfo_height()
    above = _top(footer.wpm_label, footer)
    below = height - max(
        _bottom(widget, footer)
        for widget in (footer.chunk_switch, footer.chunk_decrease_button, footer.chunk_increase_button)
    )
    assert below >= above - 1, (above, below)


def test_nothing_in_the_band_is_cut_off_at_the_bottom(footer):
    height = footer.winfo_height()
    for name in ("font_swatch", "background_swatch", "highlight_swatch", "chunk_switch",
                 "chunk_decrease_button", "chunk_increase_button", "size_decrease_button"):
        widget = getattr(footer, name)
        assert _bottom(widget, footer) <= height, name
