"""The scroll bar of the transcript list in the sidebar.

It was CustomTkinter's usual bar: 16 px wide with the thumb drawn 4 px in from
each side, so a thick thumb stood 8 px from the edge of the sidebar. It is now
10 px wide with the thumb 2 px in, so the thumb is 6 px thick, and it sits closer
to the sidebar's right edge. The rows were fine where they were and have to stay
exactly there: the canvas that holds them gives up on its right the room the
bar no longer takes.

Everything is measured on the real sidebar at more than one display scale."""

import pytest

from gui.components.transcript_list_body import (
    ROWS_TO_BAR_PX, SCROLLBAR_SPACING_PX, SCROLLBAR_WIDTH_PX, slim_scrollbar,
)
from tk_helpers import settle

SCALES = [1.0, 1.5, 2.0]

# Where the first row stood, in the app's own pixels, with the sidebar at its
# default width, before the bar was changed. The rows must not have moved.
ROW_LEFT_PX = 16
ROW_WIDTH_PX = 196


@pytest.fixture(params=SCALES, ids=[f"{int(s * 100)}%" for s in SCALES])
def sidebar(request, tmp_path, open_real_app, scaling):
    scaling(request.param)
    with open_real_app(tmp_path) as app:
        store = app.store
        for number in range(14):
            transcript = store.add_transcript(f"Transcript number {number}", store.current_space)
            store.set_transcript_text(transcript.id, "Some words to read.")
        app._refresh_transcript_list()
        settle(app, 500)
        body = app.list_body
        body.scale = body.entries_frame._get_widget_scaling()
        yield body


def _left(widget, body):
    return widget.winfo_rootx() - body.winfo_rootx()


def _first_row(body):
    return body.entries_frame.winfo_children()[0]


def test_the_rows_have_not_moved(sidebar):
    row = _first_row(sidebar)
    scale = sidebar.scale
    assert abs(_left(row, sidebar) - ROW_LEFT_PX * scale) <= 1
    assert abs(row.winfo_width() - ROW_WIDTH_PX * scale) <= 2


def test_the_bar_is_thinner_than_before(sidebar):
    bar = sidebar.entries_frame._scrollbar
    assert bar.cget("width") == SCROLLBAR_WIDTH_PX < 16
    assert bar.cget("border_spacing") == SCROLLBAR_SPACING_PX < 4
    assert abs(bar.winfo_width() - SCROLLBAR_WIDTH_PX * sidebar.scale) <= 1


def test_the_thumb_is_six_pixels_thick(sidebar):
    bar = sidebar.entries_frame._scrollbar
    thumb = bar.winfo_width() - 2 * SCROLLBAR_SPACING_PX * sidebar.scale
    assert abs(thumb - 6 * sidebar.scale) <= 1


def test_the_thumb_is_closer_to_the_right_edge_than_before(sidebar):
    """It stood 8 px from the sidebar's edge. Now it stands about 4, and is
    never cut off by the edge."""
    bar = sidebar.entries_frame._scrollbar
    scale = sidebar.scale
    thumb_right = _left(bar, sidebar) + bar.winfo_width() - SCROLLBAR_SPACING_PX * scale
    gap = sidebar.winfo_width() - thumb_right
    assert 3 * scale - 1 <= gap <= 5 * scale + 1
    assert _left(bar, sidebar) + bar.winfo_width() <= sidebar.winfo_width()


def test_the_bar_is_to_the_right_of_the_rows_with_a_gap(sidebar):
    bar = sidebar.entries_frame._scrollbar
    row = _first_row(sidebar)
    gap = _left(bar, sidebar) - (_left(row, sidebar) + row.winfo_width())
    assert gap >= (ROWS_TO_BAR_PX - 2) * sidebar.scale


def test_the_bar_stays_inside_the_lists_frame(sidebar):
    """Only the bar's width and its place across changed, not its place up and
    down, so it is still inside the frame it belongs to, top and bottom. How
    much of the frame it fills depends on the size of the window, which this
    does not test."""
    entries = sidebar.entries_frame
    bar, frame = entries._scrollbar, entries._parent_frame
    assert bar.winfo_height() > 0
    assert bar.winfo_rooty() >= frame.winfo_rooty()
    assert bar.winfo_rooty() + bar.winfo_height() <= frame.winfo_rooty() + frame.winfo_height()


def test_the_helper_leaves_a_scrolling_list_alone_if_its_inner_names_change():
    class Stranger:
        pass

    slim_scrollbar(Stranger())
