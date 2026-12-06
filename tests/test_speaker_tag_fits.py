"""The speaker's name tag stays inside the reading area. The tag grows with the
word size (it is half as big), so a long name at a big word size, above all in
a wide font like OpenDyslexic, can be wider than the row it is shown in. It
used to run past the edge, above the word and in the corner. Now a name that is
too wide is cut with "…" to fit, and a name that fits is shown whole.

Like test_reader_display_speaker_cues.py, these build a reader of their own on
a small window rather than the whole app, and move reading on by calling
_advance() on a paused reader. The long name here is the longest a speaker name
can be, 30 characters. At the biggest word size the standard font's tag is wider
than the window used here too, so the tests don't depend on the OpenDyslexic
font being switched on. Each test runs at two display scales."""

import pytest

from core.reader import ReaderSession
from tk_helpers import cancel_pending_afters, settle

ELLIPSIS = "…"
LONG_NAME = "PROFESSOR ALEXANDRA MONTGOMERY"
# A name counts as a speaker once it has begun two turns (core/speakers.py).
TEXT = (
    f"{LONG_NAME}: hello there my friend\nBob: hi to you all\n"
    f"{LONG_NAME}: and so on\nBob: we go"
)
SHORT_TEXT = "Ann: hello there my friend\nBob: hi to you all\nAnn: and so on\nBob: we go"
BIGGEST_WORD_SIZE = 96


@pytest.fixture(params=[1.0, 1.5], ids=["100%", "150%"])
def scaled(request, scaling):
    scaling(request.param)
    return request.param


@pytest.fixture
def root(scaled, shown_root):
    shown_root.geometry("700x420+0+0")
    # Wait until the window has this width, so that every test starts from it.
    # On a small screen it may never get there, and then it just carries on.
    wanted = round(700 * shown_root._get_window_scaling())
    for _ in range(60):
        settle(shown_root, 50)
        if shown_root.winfo_width() == wanted:
            break
    shown_root.callback_errors = []
    shown_root.report_callback_exception = lambda *details: shown_root.callback_errors.append(details)
    yield shown_root
    assert shown_root.callback_errors == []


@pytest.fixture
def reader(root):
    from gui.components.reader_display import ReaderDisplay

    display = ReaderDisplay(root)
    display.pack(fill="both", expand=True)
    display.set_colors("#3B2E27", "#C0392B", "#F6EFE3")
    settle(root, 100)
    yield display
    cancel_pending_afters(display)
    display.destroy()
    settle(root, 50)


def _load(reader, text=TEXT, position="above", size=BIGGEST_WORD_SIZE):
    reader.set_speaker_cue_options(True, False, "off", "bell", position)
    reader.set_font_size(size)
    session = ReaderSession(text, wpm=300, speaker_cues_enabled=True)
    reader.load_session(session, start_paused=True)
    settle(reader, 150)


def _inside_the_row(reader):
    tag, row = reader.speaker_tag, reader.word_row
    return tag.winfo_rootx() >= row.winfo_rootx() and \
        tag.winfo_rootx() + tag.winfo_width() <= row.winfo_rootx() + row.winfo_width()


def _whole_or_cut(shown, full):
    return shown == full or (shown.endswith(ELLIPSIS) and full.startswith(shown[:-1]))


@pytest.mark.parametrize("position", ["above", "top_right"])
def test_a_name_too_wide_for_the_row_is_cut_to_fit(reader, position):
    _load(reader, position=position)
    shown = reader.speaker_tag.cget("text")
    assert reader.speaker_tag.winfo_ismapped()
    assert shown.endswith(ELLIPSIS) and _whole_or_cut(shown, LONG_NAME)
    assert _inside_the_row(reader)


@pytest.mark.parametrize("position", ["above", "top_right"])
def test_a_name_that_fits_is_shown_whole(reader, position):
    _load(reader, position=position, size=40)
    assert reader.speaker_tag.cget("text") == LONG_NAME
    assert _inside_the_row(reader)


def test_a_short_name_is_shown_whole_at_the_biggest_size(reader):
    _load(reader, text=SHORT_TEXT)
    assert reader.speaker_tag.cget("text") == "Ann"
    assert _inside_the_row(reader)


def test_the_whole_name_comes_back_when_the_word_size_is_made_smaller(reader):
    _load(reader)
    assert reader.speaker_tag.cget("text").endswith(ELLIPSIS)
    reader.set_font_size(40)
    settle(reader, 150)
    assert reader.speaker_tag.cget("text") == LONG_NAME


def _resize_window(reader, root, width):
    """Make the window this wide, wait until it has got there, and say how wide
    the reading row is then. The wait is for a window that is slow to follow on
    a busy machine. It stops waiting after a few seconds, because on Windows a
    window is kept within the screen and may never get there."""
    wanted = round(width * root._get_window_scaling())
    root.geometry(f"{width}x420+0+0")
    for _ in range(60):
        settle(reader, 50)
        if root.winfo_width() == wanted:
            break
    settle(reader, 150)
    return reader.word_row.winfo_width()


def test_more_of_the_name_shows_in_a_wider_window_and_less_in_a_narrower_one(reader, root):
    _load(reader)
    rows, shown = [], []
    for width in (460, 700, 1000):
        rows.append(_resize_window(reader, root, width))
        shown.append(reader.speaker_tag.cget("text"))
    if not rows[0] < rows[1] < rows[2]:
        pytest.skip("the screen is too small to try three window widths")
    narrower, middle, wider = shown
    assert len(narrower) < len(middle) < len(wider)
    for text in shown:
        assert _whole_or_cut(text, LONG_NAME)
    assert _inside_the_row(reader)


def _read_on_until_the_tag_says(reader, wanted):
    """Read on a word at a time until the tag shows the name wanted, which it
    does within a few turns."""
    for _ in range(30):
        reader._advance()
        settle(reader, 20)
        shown = reader.speaker_tag.cget("text")
        if shown == wanted or (wanted == LONG_NAME and shown.endswith(ELLIPSIS)):
            return
    raise AssertionError(f"the tag never showed {wanted!r}")


def test_the_name_of_the_next_speaker_is_fitted_too(reader):
    _load(reader)
    _read_on_until_the_tag_says(reader, "Bob")
    assert reader.speaker_tag.cget("text") == "Bob"
    _read_on_until_the_tag_says(reader, LONG_NAME)
    shown = reader.speaker_tag.cget("text")
    assert shown.endswith(ELLIPSIS) and _whole_or_cut(shown, LONG_NAME)
    assert _inside_the_row(reader)


def test_the_name_is_not_fitted_again_for_every_word(reader, monkeypatch):
    """The tag is updated with each word, but fitting is only needed when the
    name, its size or the row's width has changed."""
    _load(reader)
    fitted = []
    real = reader._speaker_name.set_text
    monkeypatch.setattr(reader._speaker_name, "set_text", lambda text: (fitted.append(text), real(text)))
    for _ in range(3):
        reader._advance()
    settle(reader, 100)
    assert fitted == []
