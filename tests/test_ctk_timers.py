"""tests/ctk_timers.py, which the whole run switches on: CustomTkinter's timers
go with their widgets, and anyone else's stay where they can be seen."""
import customtkinter as ctk
import pytest


def _waiting(root):
    return set(root.tk.splitlist(root.tk.call("after", "info")))


def _timers_of(widget):
    """The waiting timers that were set through this widget."""
    names = set(widget._tclCommands or ())
    return {
        timer for timer in _waiting(widget)
        if str(widget.tk.splitlist(widget.tk.call("after", "info", timer))[0]) in names
    }


def _textbox(root):
    return ctk.CTkTextbox(root)


def _clicked_button(root):
    button = ctk.CTkButton(root)
    button._on_enter()
    button._on_release()
    return button


def _switched_tabs(root):
    tabs = ctk.CTkTabview(root)
    tabs.add("One")
    tabs.set("One")
    return tabs


@pytest.mark.parametrize("make", [_textbox, _clicked_button, _switched_tabs])
def test_a_destroyed_widget_leaves_no_library_timer_behind(root, make):
    widget = make(root)
    its_timers = _timers_of(widget)
    assert its_timers, "it set a timer of its own"
    widget.destroy()
    assert not its_timers & _waiting(root)


def test_a_timer_customtkinter_did_not_set_is_left_to_show(root):
    box = ctk.CTkTextbox(root)
    mine = box.after(60000, lambda: None)
    box.destroy()
    assert mine in _waiting(root)
