"""How far the scroll bars in the Settings window reach.

CustomTkinter keeps a scrolling list's bar six pixels from the list's top and
bottom, as if the list had rounded corners. The lists in Settings are
transparent, so that was just a gap the thumb could never cross. Below the list
there was a second gap: the red line for error messages kept a line of height
even when it was empty. Together the bar stopped well short of the window's
buttons, most of all at the bottom.

The bar now runs the whole height of its list, and the red line only takes room
while it has something to say.

Positions are read back from the real window at more than one scale, since the
scale changes every size. The window is opened through the real app, the way
test_settings_search.py does it."""

import customtkinter as ctk
import pytest

from tk_helpers import all_widgets, settle

SCALES = [1.0, 1.5, 2.0]
SCROLLING_TABS = [
    ("Defaults", "_defaults_scroll"),
    ("Appearance", "_appearance_scroll"),
]


@pytest.fixture(params=SCALES, ids=[f"{int(s * 100)}%" for s in SCALES])
def settings(request, tmp_path, open_real_app, scaling):
    scaling(request.param)
    with open_real_app(tmp_path) as app:
        app._open_settings_window()
        settle(app, 300)
        window = app._settings_window
        window.geometry("560x720+0+0")
        settle(window, 400)
        yield window


def _top(widget):
    return widget.winfo_rooty()


def _bottom(widget):
    return widget.winfo_rooty() + widget.winfo_height()


@pytest.mark.parametrize("tab, name", SCROLLING_TABS, ids=[tab for tab, _ in SCROLLING_TABS])
def test_the_bar_runs_the_whole_height_of_its_list(settings, tab, name):
    settings.tabview.set(tab)
    settle(settings, 300)
    scroll = getattr(settings, name)
    frame = scroll._parent_frame
    bar = scroll._scrollbar
    assert abs(_top(bar) - _top(frame)) <= 1
    assert abs(_bottom(bar) - _bottom(frame)) <= 1


@pytest.mark.parametrize("tab, name", SCROLLING_TABS, ids=[tab for tab, _ in SCROLLING_TABS])
def test_the_bar_reaches_past_the_ends_of_what_it_scrolls(settings, tab, name):
    """The list's contents keep their place, so the bar now starts above the
    first line of the contents and ends below the last."""
    settings.tabview.set(tab)
    settle(settings, 300)
    scroll = getattr(settings, name)
    assert _top(scroll._scrollbar) < _top(scroll._parent_canvas)
    assert _bottom(scroll._scrollbar) > _bottom(scroll._parent_canvas)


def test_the_stats_list_gets_the_same_bar(settings):
    settings.tabview.set("Stats")
    settle(settings, 300)
    scrolls = [
        widget for widget in all_widgets(settings.tabview.tab("Stats"))
        if isinstance(widget, ctk.CTkScrollableFrame)
    ]
    assert len(scrolls) == 1
    bar, frame = scrolls[0]._scrollbar, scrolls[0]._parent_frame
    assert abs(_top(bar) - _top(frame)) <= 1
    assert abs(_bottom(bar) - _bottom(frame)) <= 1


def test_an_empty_error_line_takes_no_room(settings):
    assert settings.error_label.cget("text") == ""
    assert not settings.error_label.winfo_manager()


def test_the_tabs_end_just_above_the_buttons_when_there_is_no_message(settings):
    gap = _top(settings.button_row) - _bottom(settings.tabview)
    scale = settings.tabview._apply_widget_scaling(1)
    assert 0 <= gap <= 8 * scale


def test_a_message_gets_its_line_between_the_tabs_and_the_buttons(settings):
    height_before = settings.tabview.winfo_height()
    settings._show_message("Something to fix.")
    settle(settings, 300)
    assert settings.error_label.winfo_manager() == "pack"
    assert settings.error_label.winfo_ismapped()
    assert _bottom(settings.tabview) <= _top(settings.error_label)
    assert _bottom(settings.error_label) <= _top(settings.button_row)
    assert settings.tabview.winfo_height() < height_before


def test_clearing_the_message_gives_the_room_back(settings):
    height_before = settings.tabview.winfo_height()
    settings._show_message("Something to fix.")
    settle(settings, 300)
    settings._show_message("")
    settle(settings, 300)
    assert not settings.error_label.winfo_manager()
    assert settings.tabview.winfo_height() == height_before


def test_a_second_message_does_not_pack_the_line_twice(settings):
    settings._show_message("One.")
    settings._show_message("Two.")
    settle(settings, 200)
    assert settings.error_label.cget("text") == "Two."
    assert settings.error_label.winfo_manager() == "pack"
