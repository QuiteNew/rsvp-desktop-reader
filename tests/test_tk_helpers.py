"""The shared helpers in tk_helpers.py that find a button and press a key."""
import customtkinter as ctk
import pytest

from tk_helpers import button_with_text, press_key, settle


def _window_with_buttons(root, *texts):
    frame = ctk.CTkFrame(root)
    frame.pack()
    buttons = [ctk.CTkButton(frame, text=text) for text in texts]
    for button in buttons:
        button.pack()
    return frame, buttons


def test_the_button_with_that_text_is_found(root):
    frame, (_, second) = _window_with_buttons(root, "One", "Two")
    assert button_with_text(frame, "Two") is second


def test_a_missing_button_is_an_error(root):
    frame, _ = _window_with_buttons(root, "One")
    with pytest.raises(AssertionError, match="0 buttons say 'Nope'"):
        button_with_text(frame, "Nope")


def test_two_buttons_with_the_same_text_are_an_error(root):
    frame, _ = _window_with_buttons(root, "Same", "Same")
    with pytest.raises(AssertionError, match="2 buttons say 'Same'"):
        button_with_text(frame, "Same")


def test_a_tab_view_is_searched_one_tab_at_a_time(root):
    tabs = ctk.CTkTabview(root)
    tabs.pack()
    inside = {}
    for name in ("A", "B"):
        tabs.add(name)
        inside[name] = ctk.CTkButton(tabs.tab(name), text="Reset")
        inside[name].pack()
    window = type("Window", (), {"tabview": tabs})  # all the helper needs from a window
    # Without a tab both tabs are searched, and each has one.
    with pytest.raises(AssertionError, match="2 buttons"):
        button_with_text(tabs, "Reset")
    assert button_with_text(window, "Reset", tab="B") is inside["B"]


def test_a_key_goes_to_the_widget_that_has_the_keyboard(shown_root):
    got = []
    first = ctk.CTkEntry(shown_root)
    first.pack()
    first._entry.bind("<Right>", lambda event: got.append("entry"))
    shown_root.bind("<Right>", lambda event: got.append("window"))
    settle(shown_root, 100)
    first._entry.focus_force()
    settle(shown_root, 100)
    press_key(shown_root, "Right")
    assert got[0] == "entry"
