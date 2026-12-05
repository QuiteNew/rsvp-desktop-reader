"""A space name can be any length. A long one is cut down with "…" to the room it
has: in the bar at the bottom of the sidebar, where it used to make the whole
sidebar wider, and in the space picker and the Move window, where it used to be
cut off mid-letter. A name that fits is shown whole.

Each test builds the real app, at two display scales."""

import tkinter

import customtkinter as ctk
import pytest

from gui.components.fitted_text import text_label_of
from gui.components.move_transcript_dialog import MoveTranscriptDialog
from tk_helpers import all_widgets, settle

LONG = "Podcasts, interviews and lectures from the spring term"
OTHER_LONG = "Notes from every meeting of the reading club in 2026"
ELLIPSIS = "…"


@pytest.fixture(params=[1.0, 2.0], ids=["100%", "200%"])
def app(request, tmp_path, scaling, open_real_app):
    scaling(request.param)
    with open_real_app(tmp_path) as app:
        yield app


def _whole_or_cut(shown, full):
    """The text shown is the whole name, or its start followed by "…"."""
    return shown == full or (shown.endswith(ELLIPSIS) and full.startswith(shown[:-1]))


def _not_clipped(widget):
    inner = text_label_of(widget)
    return inner.winfo_width() >= inner.winfo_reqwidth()


def _go_to_new_space(app, name):
    app._handle_new_space(name)
    app._handle_space_selected(name)
    settle(app, 300)


def test_a_long_space_name_leaves_the_sidebar_its_width(app):
    bar = app.spaces
    before = bar.winfo_width()
    _go_to_new_space(app, LONG)
    assert bar.winfo_width() == before
    shown = bar.name_label.cget("text")
    assert shown.endswith(ELLIPSIS) and _whole_or_cut(shown, LONG)
    assert _not_clipped(bar.name_label)
    left = bar.name_label.winfo_x()
    assert left >= bar.menu_button.winfo_x() + bar.menu_button.winfo_width()
    assert left + bar.name_label.winfo_width() <= bar.add_button.winfo_x()


def test_more_of_the_name_shows_in_a_wider_sidebar_and_a_short_one_shows_whole(app):
    first = app.store.current_space
    _go_to_new_space(app, LONG)
    narrow = app.spaces.name_label.cget("text")
    app.grid_columnconfigure(0, minsize=app.spaces.winfo_width() * 2)
    settle(app, 300)
    wide = app.spaces.name_label.cget("text")
    assert len(wide) > len(narrow) and _whole_or_cut(wide, LONG)
    app._handle_space_selected(first)
    settle(app, 300)
    assert app.spaces.name_label.cget("text") == first


def _shown_for(window, full):
    """The one label or button in a window that shows this name, whole or cut."""
    (widget,) = [w for w in all_widgets(window) if isinstance(w, (ctk.CTkLabel, ctk.CTkButton))
                 and _whole_or_cut(w.cget("text"), full)]
    return widget


@pytest.mark.parametrize("text_placed", [True, False], ids=["text placed", "text not placed yet"])
def test_the_space_picker_cuts_long_names_and_shows_short_ones_whole(app, monkeypatch, text_placed):
    """With "text not placed yet", every label says its text starts at the
    left edge, as on Windows when the first fit comes before Tk has laid the
    text out inside its button. The room must not depend on that."""
    if not text_placed:
        monkeypatch.setattr(tkinter.Label, "winfo_x", lambda self: 0)
    first = app.store.current_space
    app._handle_new_space(OTHER_LONG)
    _go_to_new_space(app, LONG)
    app._open_space_selection_dialog()
    settle(app, 400)
    picker = app._space_selection_dialog
    names = {full: _shown_for(picker, full) for full in (first, LONG, OTHER_LONG)}
    assert names[first].cget("text") == first
    for full in (LONG, OTHER_LONG):
        assert names[full].cget("text").endswith(ELLIPSIS)
        assert _not_clipped(names[full])
    picker.destroy()


def test_the_move_window_cuts_long_names(app):
    store = app.store
    first = store.current_space
    app._handle_new_space(LONG)
    transcript = store.add_transcript("Something to move", first)
    store.set_transcript_text(transcript.id, "one two three")
    app._refresh_transcript_list()
    settle(app, 200)
    app._handle_move_requested(transcript)
    settle(app, 400)
    (dialog,) = [w for w in app.winfo_children() if isinstance(w, MoveTranscriptDialog)]
    button = _shown_for(dialog, LONG)
    assert button.cget("text").endswith(ELLIPSIS)
    assert _not_clipped(button)
    dialog.destroy()
