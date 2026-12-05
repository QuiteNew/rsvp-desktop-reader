"""The wording of the grey notes in the Settings window.

Three things were off. The note under the Word size slider talked about "the WPM
slider", though it is about everything above it that waits for Apply (the
speed, the three colours and the word size). The note above the skip controls
was the only one that stopped without a full stop. And the Mark length text
wrote the setting as "Word Size" where the setting itself says "Word size".

These read the texts back from a Settings window on screen, so they check what
a person reads."""

import pytest

import gui.components.settings_window as settings_module
from gui.components.wrapping_label import WrappingLabel
from tk_helpers import all_widgets, settle


@pytest.fixture
def settings(tmp_path, open_real_app):
    """The Settings window of the real app, open. It is opened the way the
    other Settings tests that follow a real-app module do (see
    test_settings_search.py): a Settings window built on the tests' hidden root
    took the keyboard focus in a way that crashed Tk when it came straight after
    a module that had used the real app."""
    with open_real_app(tmp_path) as app:
        app._open_settings_window()
        settle(app, 300)
        window = app._settings_window
        settle(window, 150)
        yield window


def _own_text(widget):
    try:
        text = widget.cget("text")
    except Exception:
        return ""
    return text if isinstance(text, str) else ""


def _texts(window, kind=None):
    found = []
    for widget in all_widgets(window):
        if kind is not None and not isinstance(widget, kind):
            continue
        try:
            text = widget.cget("text")
        except Exception:
            continue
        if isinstance(text, str) and text:
            found.append(text)
    return found


def test_the_note_under_word_size_names_what_waits_for_apply(settings):
    notes = [text for text in _texts(settings) if "take effect after clicking Apply" in text]
    assert len(notes) == 1
    note = notes[0].lower()
    for word in ("speed", "colours", "word size"):
        assert word in note
    assert "wpm" not in note


def test_that_note_sits_below_the_word_size_slider_it_speaks_for(settings):
    note = next(
        widget for widget in all_widgets(settings)
        if _own_text(widget).startswith("Changes to the") and "take effect after clicking Apply" in _own_text(widget)
    )
    assert note.winfo_rooty() > settings.default_font_size_slider.winfo_rooty()
    assert note.winfo_rooty() > settings.default_wpm_slider.winfo_rooty()


@pytest.mark.parametrize("font", [None, "OpenDyslexic 3"], ids=["standard", "dyslexia"])
def test_that_note_wraps_and_shows_whole_in_the_narrowest_window(tmp_path, open_real_app, monkeypatch, font):
    """It used to be one line that ran past the window's edge with the wider
    OpenDyslexic letters, or in a narrow window. The OpenDyslexic font is asked
    for by name; where it isn't installed Tk falls back to another font, so that
    pass then proves less but never fails for it."""
    if font:
        monkeypatch.setattr(settings_module, "FONT_BODY", font)
    with open_real_app(tmp_path) as app:
        app._open_settings_window()
        settle(app, 300)
        window = app._settings_window
        window.geometry("450x420")
        settle(window, 400)
        note = next(
            widget for widget in all_widgets(window)
            if "take effect after clicking Apply" in _own_text(widget)
        )
        assert note.winfo_width() >= note.winfo_reqwidth()
        assert note.winfo_height() >= note.winfo_reqheight()
        assert isinstance(note, WrappingLabel)
        window.destroy()


def test_every_grey_note_ends_like_a_sentence(settings):
    """A note is a sentence, so it ends with a full stop, or a colon where it
    leads into the buttons or the folder shown under it. A label with fewer than
    four words is a value, like the folder's path, and not a note."""
    notes = [text for text in _texts(settings, WrappingLabel) if len(text.split()) >= 4]
    assert len(notes) > 5
    for text in notes:
        assert text.rstrip().endswith((".", ":")), text


def test_the_skip_note_is_one_of_them_and_ends_with_a_full_stop(settings):
    skip = [text for text in _texts(settings, WrappingLabel) if text.startswith("Skip controls below")]
    assert len(skip) == 1
    assert skip[0].endswith(".")


def test_the_mark_length_text_writes_the_setting_the_way_it_is_labelled(settings):
    texts = _texts(settings)
    assert "Word size" in texts
    mark_length = [text for text in texts if text.startswith("Length of the vertical guide marks")]
    assert len(mark_length) == 1
    assert "Word size setting" in mark_length[0]
    assert "Word Size" not in mark_length[0]
