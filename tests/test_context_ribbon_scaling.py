"""Where the dim context ribbon sits under the reader when the display is scaled.

The ribbon has to start below the lowest thing the guide marks draw, whether or
not the marks are on screen at that moment. The marks are drawn at their length
times the display scaling, but the ribbon used to work out where they end with
the length alone. At 100% that is the same thing. At 200% the ribbon started
partway down the marks, and with the horizontal ticks on, the tick ran through
the words.

Like test_reader_display_speaker_cues.py, these build a reader of their own on a
window rather than the whole app, since the reader is all they need. They run at
more than one scale, and look at where the marks and the ribbon really are on
screen, so none of them assumes what the scale does to a size."""

import pytest

from core.reader import ReaderSession
from tk_helpers import cancel_pending_afters, settle

TEXT = "one two three four five six seven eight nine ten"
SCALES = [1.0, 1.5, 2.0]


@pytest.fixture(params=SCALES, ids=[f"{int(s * 100)}%" for s in SCALES])
def reader(request, scaling, shown_root):
    """A reader on a window of its own, at each scale, with the ribbon on and
    the horizontal ticks on, reading, so the marks are on screen."""
    from gui.components.reader_display import ReaderDisplay

    scaling(request.param)
    shown_root.geometry("700x520+0+0")
    display = ReaderDisplay(shown_root)
    display.pack(fill="both", expand=True)
    display.set_peripheral_context(True, 1, 2)
    display.set_guide_mark_horizontal_enabled(True)
    settle(shown_root, 150)
    display.load_session(ReaderSession(TEXT, wpm=60), start_paused=False)
    settle(shown_root, 250)
    yield display
    cancel_pending_afters(display)
    display.destroy()
    settle(shown_root, 50)


def _bottom(widget) -> int:
    return widget.winfo_rooty() + widget.winfo_height()


def _lowest_mark(reader) -> int:
    """The lowest screen row the guide marks and their ticks cover."""
    drawn = [w for w in (reader.guide_mark_below, reader.guide_line_below) if w.winfo_ismapped()]
    assert len(drawn) == 2, "the marks are on screen"
    return max(_bottom(w) for w in drawn)


def _ribbon_top(reader) -> int:
    return reader.context_current.winfo_rooty()


def test_the_ribbon_starts_below_the_guide_marks(reader):
    assert reader._is_running()
    assert reader.context_current.winfo_ismapped()
    assert _ribbon_top(reader) >= _lowest_mark(reader)


def test_the_ribbon_keeps_its_margin_below_the_ticks(reader):
    """The set breathing space under the lowest tip, less the half of the tick
    that hangs below the point it is centred on, and a pixel of rounding."""
    margin = reader.PERIPHERAL_CONTEXT_TOP_MARGIN_PX
    tick_below_centre = reader.guide_line_below.winfo_height() / 2
    assert _ribbon_top(reader) - _lowest_mark(reader) >= margin - tick_below_centre - 1


def test_a_long_mark_at_a_big_size_still_clears_the_ribbon(reader):
    """The case that was worst: a big word and long marks, where the unscaled
    length was furthest off."""
    reader.set_font_size(74)
    reader.set_guide_mark_length_percent(60)
    settle(reader, 250)
    assert _ribbon_top(reader) >= _lowest_mark(reader)


def test_changing_the_mark_length_moves_the_ribbon_with_the_marks(reader):
    """The ribbon used to stay where it was until the next word, so longer marks
    reached into it for that long."""
    before = _ribbon_top(reader)
    reader.set_guide_mark_length_percent(60)
    settle(reader, 150)
    assert _ribbon_top(reader) > before
    assert _ribbon_top(reader) >= _lowest_mark(reader)


def test_the_ribbon_still_clears_the_marks_when_they_are_hidden(reader):
    """The marks are off the screen while paused, and the ribbon must not move
    up into where they were. Paused, it keeps the place it had."""
    running_top = _ribbon_top(reader)
    lowest = _lowest_mark(reader)
    assert reader.toggle_pause() is True, "now paused"
    settle(reader, 150)
    assert not reader.guide_mark_below.winfo_ismapped()
    assert _ribbon_top(reader) == running_top
    assert _ribbon_top(reader) >= lowest
