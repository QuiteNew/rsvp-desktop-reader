"""The Settings window at the smallest size it can be made, with both fonts.

With the wider OpenDyslexic letters the Layout tab used to need more height than
the smallest window had, and the Close and Apply buttons were squeezed to make
up for it. Its switch ran past the window's right edge, and so could a long
message on the red line. Now the buttons get their room first, the smallest
height fits the Layout tab with a message showing, and the red line wraps.

Only at 100%: at 200% the smallest window is taller than some real screens, and
a window cut by the screen can't show whether it fits. The OpenDyslexic font is
asked for by name; where it isn't installed Tk falls back to another font, so
that pass then proves less but never fails for it."""

import pytest

import gui.components.settings_window as settings_module
from gui.components.plain_switch import PlainSwitch
from tk_helpers import all_widgets, settle


@pytest.fixture(params=[None, "OpenDyslexic 3"], ids=["standard", "dyslexia"])
def settings(request, tmp_path, open_real_app, monkeypatch):
    if request.param:
        monkeypatch.setattr(settings_module, "FONT_BODY", request.param)
    with open_real_app(tmp_path) as app:
        app._open_settings_window()
        settle(app, 300)
        window = app._settings_window
        window.geometry(f"{settings_module.MIN_WIDTH}x{settings_module.MIN_HEIGHT}")
        settle(window, 400)
        yield window
        if window.winfo_exists():
            window.destroy()


def _whole(widget):
    return widget.winfo_width() >= widget.winfo_reqwidth() and widget.winfo_height() >= widget.winfo_reqheight()


def _buttons(window):
    return [button for button in window.button_row.winfo_children() if button.winfo_manager()]


def test_a_wrong_number_on_the_layout_tab_leaves_everything_in_view(settings):
    """A wrong number in a Layout box puts a message on the red line and shows
    the Layout tab, the tallest tab that doesn't scroll."""
    entry = settings.bottom_band_height_entry
    entry.delete(0, "end")
    entry.insert(0, "5000")
    settings._handle_apply_clicked()
    settle(settings, 400)
    assert settings.tabview.get() == "Layout"
    assert "Bottom band height" in settings.error_label.cget("text")

    assert all(_whole(button) for button in _buttons(settings))
    assert _whole(settings.error_label)
    tab = settings.tabview.tab("Layout")
    rows = [child for child in tab.winfo_children() if child.winfo_manager()]
    tab_bottom = tab.winfo_rooty() + tab.winfo_height()
    assert max(row.winfo_rooty() + row.winfo_height() for row in rows) <= tab_bottom
    for switch in (w for w in all_widgets(tab) if isinstance(w, PlainSwitch)):
        assert _whole(switch), switch.cget("text")


def test_a_long_message_wraps_instead_of_running_past_the_edge(settings):
    settings.tabview.set("Profiles")
    settings._show_message('There is already a profile called "Evening reading, big letters W".')
    settle(settings, 300)
    assert _whole(settings.error_label)
    right = settings.error_label.winfo_rootx() + settings.error_label.winfo_width()
    assert right <= settings.winfo_rootx() + settings.winfo_width()
    assert all(_whole(button) for button in _buttons(settings))
