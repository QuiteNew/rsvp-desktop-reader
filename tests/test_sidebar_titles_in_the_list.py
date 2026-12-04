"""The titles in the real sidebar list, with both fonts at more than one display
scale: none of them is clipped, and a title too long for its row ends in "…".

The rule itself, one pixel at a time, is in test_sidebar_title_ellipsis.py. This
one looks at the list the way a person does, at its usual width. It is a file of
its own because it builds the whole app, which does not mix with the plain
windows that file uses.
"""
import customtkinter as ctk
import pytest

from tk_helpers import all_widgets, settle

SCALES = [1.0, 1.5, 2.0]
SCALE_IDS = ["100%", "150%", "200%"]
FONTS = {"standard": None, "dyslexia": "OpenDyslexic 3"}
ELLIPSIS = "…"


def _clipped(label) -> bool:
    inner = label._label
    return inner.winfo_width() < inner.winfo_reqwidth()


@pytest.fixture(params=[(scale, font) for scale in SCALES for font in FONTS],
                ids=[f"{ids}-{font}" for ids in SCALE_IDS for font in FONTS])
def sidebar(request, tmp_path, open_real_app, monkeypatch, scaling):
    from gui.components import transcript_list_body
    scale, font = request.param
    scaling(scale)
    monkeypatch.setattr(transcript_list_body, "FONT_BODY", FONTS[font] or transcript_list_body.FONT_BODY)
    with open_real_app(tmp_path) as app:
        store = app.store
        for number in range(10):
            transcript = store.add_transcript(f"Transcript number {number}", store.current_space)
            store.set_transcript_text(transcript.id, "Some words to read.")
        transcript = store.add_transcript("A rather long transcript title about reading quickly", store.current_space)
        store.set_transcript_text(transcript.id, "Some words to read.")
        app._refresh_transcript_list()
        settle(app, 800)
        yield app.list_body


def test_no_title_in_the_sidebar_is_clipped(sidebar):
    titles = [
        widget for widget in all_widgets(sidebar.entries_frame)
        if isinstance(widget, ctk.CTkLabel) and widget.cget("text").startswith(("Transcript", "A rather"))
    ]
    assert len(titles) >= 5, "the rows are on screen"
    assert [widget.cget("text") for widget in titles if _clipped(widget)] == []
    assert any(widget.cget("text").endswith(ELLIPSIS) for widget in titles), "a long title is cut with an ellipsis"
