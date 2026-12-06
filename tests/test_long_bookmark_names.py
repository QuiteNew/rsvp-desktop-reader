"""A bookmark's name can be up to 44 letters long (the list cuts anything longer
before it is even drawn), and in the list's rows that can still be more than
the row has room for. It used to be cut off at the edge, mid-letter, and
"word X of Y" after it went with it. Now the name is cut with "…" and the
position stays whole after it. A name that fits is shown whole.

Each test builds the real app, at two display scales, and opens the bookmarks
list from the main window. The detached window opens the very same class."""

import pytest

from gui.components.bookmarks_popover import BookmarksPopover
from gui.components.fitted_text import text_label_of
from tk_helpers import settle

ELLIPSIS = "…"
WORDS = [f"w{i}" for i in range(1200)]
# Exactly as long as a name can be shown, so it is as wide as one can get.
LONG = "Chapter nine, the long way round the harbour"
SHORT = "Chapter two"


@pytest.fixture(params=[1.0, 2.0], ids=["100%", "200%"])
def popover(request, tmp_path, scaling, open_real_app):
    scaling(request.param)
    with open_real_app(tmp_path) as app:
        store = app.store
        transcript = store.add_transcript("A", store.current_space)
        store.set_transcript_text(transcript.id, " ".join(WORDS))
        store.set_transcript_paused(transcript.id, True)
        store.add_bookmark(transcript.id, 300, "w297 w298 w299 w300 w301 w302 w303")
        store.set_bookmark_label(transcript.id, 300, LONG)
        store.add_bookmark(transcript.id, 70, "w67 w68 w69 w70 w71 w72 w73")
        store.set_bookmark_label(transcript.id, 70, SHORT)
        app._refresh_transcript_list()
        settle(app, 300)
        app._handle_open_transcript(transcript)
        settle(app, 300)
        app.canvas.open_bookmarks()
        settle(app, 400)
        window = app.canvas._bookmarks_popover
        window.app = app
        yield window


def _label_of_row(popover, position):
    """The text label of the row that ends with this position."""
    for row in popover.list_frame.winfo_children():
        if row is popover.empty_label:
            continue
        label = row.winfo_children()[1]
        if label.cget("text").endswith(position):
            return label
    raise AssertionError(f"no row ends with {position!r}")


def _widen_to(popover, width):
    popover.geometry(f"{width}x{BookmarksPopover.HEIGHT}")
    settle(popover.app, 300)


def _not_clipped(label):
    inner = text_label_of(label)
    return inner.winfo_width() >= inner.winfo_reqwidth()


def test_a_name_too_long_for_its_row_is_cut_and_the_position_stays_whole(popover):
    label = _label_of_row(popover, "word 301 of 1,200")
    shown = label.cget("text")
    assert shown.endswith(f"{ELLIPSIS}   word 301 of 1,200")
    name = shown[: -len("   word 301 of 1,200")]
    assert name.endswith(ELLIPSIS) and LONG.startswith(name[:-1])
    assert len(name) < len(LONG)
    assert _not_clipped(label)


def test_a_short_name_is_shown_whole(popover):
    label = _label_of_row(popover, "word 71 of 1,200")
    assert label.cget("text") == f"{SHORT}   word 71 of 1,200"
    assert _not_clipped(label)


def test_more_of_the_name_shows_in_a_wider_list_and_all_of_it_when_there_is_room(popover):
    narrow = _label_of_row(popover, "word 301 of 1,200").cget("text")
    _widen_to(popover, 520)
    wider = _label_of_row(popover, "word 301 of 1,200").cget("text")
    assert len(wider) > len(narrow)
    assert wider.endswith(f"{ELLIPSIS}   word 301 of 1,200") or wider == f"{LONG}   word 301 of 1,200"
    _widen_to(popover, 1000)
    label = _label_of_row(popover, "word 301 of 1,200")
    assert label.cget("text") == f"{LONG}   word 301 of 1,200"
    assert _not_clipped(label)


def test_the_name_is_cut_again_when_the_list_is_made_narrower(popover):
    _widen_to(popover, 1000)
    assert _label_of_row(popover, "word 301 of 1,200").cget("text") == f"{LONG}   word 301 of 1,200"
    _widen_to(popover, 300)
    label = _label_of_row(popover, "word 301 of 1,200")
    assert label.cget("text").endswith(f"{ELLIPSIS}   word 301 of 1,200")
    assert _not_clipped(label)


def test_a_row_without_a_name_shows_the_words_around_the_bookmark_and_its_position(popover):
    popover.on_rename(70, "")
    settle(popover.app, 300)
    label = _label_of_row(popover, "word 71 of 1,200")
    shown = label.cget("text")
    assert shown.endswith("   word 71 of 1,200")
    assert shown.startswith("w67")
    assert _not_clipped(label)
