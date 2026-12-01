"""Tests for the one-window switch in gui/components/plain_switch.py.

It takes the place of CTkSwitch in Settings, which is four native windows each.
These tests check that it is one, that it answers select(), deselect(), toggle()
and get() the way the Settings code expects, that a click anywhere on it toggles
it and calls the command, that it is drawn the way a CTkSwitch is (the round knob
at the left when off and the right when on, in the colours it was given, by
CustomTkinter's own drawing code and on the same row), and that it follows
CustomTkinter's display scaling the way CustomTkinter's own widgets do.

They run against a real Tk with one hidden root for the whole module. Nothing
here measures a window on screen, only what the switch asks for and what it has
drawn on its canvas, so no test depends on the display being at 100%: expected
sizes are worked out from the switch's own scaling, never from an assumed one.
A hidden window never receives mouse events, so the tests that click build the
switch in a mapped CTkToplevel."""
import tkinter

import customtkinter as ctk
import pytest

from gui.components.plain_switch import GAP, HEIGHT, MIN_WIDTH, SWITCH_HEIGHT, SWITCH_WIDTH, PlainSwitch

from tk_helpers import settle

LONG_TEXT = "A switch label that is a good deal longer than the minimum width of a switch"

OFF, ON, KNOB, HOVER = "#aaaaaa", "#cc7722", "#222222", "#ff0000"


def make(root, **kwargs):
    kwargs.setdefault("text", "Slow down")
    kwargs.setdefault("fg_color", OFF)
    kwargs.setdefault("progress_color", ON)
    kwargs.setdefault("button_color", KNOB)
    switch = PlainSwitch(root, **kwargs)
    switch.pack()
    return switch


def scaled(switch, value) -> int:
    """A size in the app's own pixels as the switch should now have it on screen."""
    return round(value * switch._get_widget_scaling())


def knob_centre(switch) -> tuple:
    """Where the middle of the knob is, from the top left of the switch's canvas."""
    x, y = switch.coords(switch.find_withtag("slider_parts")[0])[:2]
    return x, y


def knob_rest(switch, on) -> float:
    """Where the middle of the knob should be: half its width in from the left
    end when off, and from the right end when on. A scaled size can come out a
    pixel off when the scale does not divide the size evenly, so tests compare
    this to within a pixel."""
    half = scaled(switch, SWITCH_HEIGHT) / 2
    return scaled(switch, SWITCH_WIDTH) - half if on else half


def real_knob_centre_y(root) -> float:
    """Where a real CTkSwitch of the same size puts the middle of its knob, from
    the top of the widget: its canvas's place in the widget plus the knob's place
    in the canvas."""
    top = ctk.CTkToplevel(root)
    top.geometry("400x200")
    real = ctk.CTkSwitch(top, text="x")
    real.pack()
    try:
        settle(top, 200)  # only a window on screen has its widgets placed
        (slider, *_) = real._canvas.find_withtag("slider_parts")
        return real._canvas.winfo_y() + real._canvas.coords(slider)[1]
    finally:
        top.destroy()


def colours(switch, tag) -> set:
    return {switch.itemcget(item, "fill") for item in switch.find_withtag(tag)}


def knob_colour(switch) -> str:
    (colour,) = colours(switch, "slider_parts")
    return colour


def progress_reaches_the_end(switch) -> bool:
    """Whether the on colour runs the whole length of the track, as it does when
    the switch is on, and not just up to the knob at the left, as when off."""
    return switch.bbox("progress_parts")[2] >= switch.bbox("inner_parts")[2]


def shown(root, **kwargs):
    """A switch packed into a mapped window, which is what lets it receive a
    click. Returns (window, switch); the caller destroys the window."""
    top = ctk.CTkToplevel(root)
    top.geometry("400x200")
    switch = make(top, **kwargs)
    settle(top, 200)
    return top, switch


def click(switch, x=5, y=5):
    switch.event_generate("<Button-1>", x=x, y=y)
    switch.update()


# ---- what it is ----

def test_it_is_a_single_native_window(root):
    switch = make(root)
    try:
        assert switch.winfo_children() == []
        assert isinstance(switch, tkinter.Canvas)
    finally:
        switch.destroy()


def test_it_starts_off_with_the_knob_at_the_left(root):
    switch = make(root)
    try:
        assert switch.get() == 0
        assert knob_centre(switch)[0] == pytest.approx(knob_rest(switch, False), abs=1)
        assert colours(switch, "inner_parts") == {OFF}
        assert not progress_reaches_the_end(switch)
        assert knob_colour(switch) == KNOB
    finally:
        switch.destroy()


def test_select_turns_it_on_with_the_knob_at_the_right(root):
    switch = make(root)
    try:
        switch.select()
        assert switch.get() == 1
        assert knob_centre(switch)[0] == pytest.approx(knob_rest(switch, True), abs=1)
        assert colours(switch, "progress_parts") == {ON}
        assert progress_reaches_the_end(switch)
    finally:
        switch.destroy()


def test_deselect_turns_it_off_again(root):
    switch = make(root)
    try:
        switch.select()
        switch.deselect()
        assert switch.get() == 0
        assert knob_centre(switch)[0] == pytest.approx(knob_rest(switch, False), abs=1)
        assert colours(switch, "inner_parts") == {OFF}
        assert not progress_reaches_the_end(switch)
    finally:
        switch.destroy()


def test_it_draws_its_text_to_the_right_of_the_switch(root):
    switch = make(root, text="Slow down")
    try:
        (item,) = switch.find_withtag("label")
        assert switch.itemcget(item, "text") == "Slow down"
        assert switch.coords(item)[0] == scaled(switch, SWITCH_WIDTH) + scaled(switch, GAP)
    finally:
        switch.destroy()


# ---- how it is drawn ----

def test_the_switch_is_not_built_from_ovals(root):
    """Windows fills an oval one pixel bigger at the right and bottom than a
    rectangle with the same corners, so a track made of two ovals and a rectangle
    showed a step along its bottom edge there. CustomTkinter's drawing code gets
    round ends right on every system, so nothing here may be an oval or an arc."""
    switch = make(root)
    try:
        switch.select()
        kinds = {switch.type(item) for item in switch.find_all()}
        assert not kinds & {"oval", "arc"}, kinds
    finally:
        switch.destroy()


@pytest.mark.parametrize("factor", [1.0, 1.25, 1.5, 1.75, 2.0, 2.5])
def test_the_knob_is_on_the_same_row_as_a_ctkswitchs(root, scaling, factor):
    """It used to sit a pixel higher than a CTkSwitch's, which showed next to the
    footer's real switch. A CTkSwitch puts it in the middle of its height."""
    scaling(factor)
    switch = make(root, text="x")
    try:
        assert knob_centre(switch)[1] == real_knob_centre_y(root)
    finally:
        switch.destroy()


def test_the_strips_that_cut_off_the_spill_stay_outside_the_switch(root):
    """CustomTkinter draws its round parts a little past the switch's box. The
    strips of the colour behind it hide that, so they must lie above, below or to
    the right of the box and never over the switch itself."""
    behind = "#102030"
    frame = ctk.CTkFrame(root, fg_color=behind)
    switch = PlainSwitch(frame, text="x")
    switch.pack()
    try:
        height = scaled(switch, HEIGHT)
        top = (height - scaled(switch, SWITCH_HEIGHT)) // 2
        strips = switch.find_withtag("edge")
        assert len(strips) == 3
        for strip in strips:
            left, above, right, below = switch.coords(strip)
            assert switch.itemcget(strip, "fill") == behind
            assert below <= top or above >= top + scaled(switch, SWITCH_HEIGHT) or left >= scaled(switch, SWITCH_WIDTH)
    finally:
        frame.destroy()


# ---- clicking and the command ----

def test_toggle_flips_it_and_calls_the_command_once_after(root):
    seen = []
    switch = make(root, command=lambda: seen.append(switch.get()))
    try:
        switch.toggle()
        assert seen == [1], "the command sees the new state"
        switch.toggle()
        assert seen == [1, 0]
    finally:
        switch.destroy()


def test_select_and_deselect_do_not_call_the_command(root):
    seen = []
    switch = make(root, command=lambda: seen.append(1))
    try:
        switch.select()
        switch.deselect()
        assert seen == []
    finally:
        switch.destroy()


def test_a_click_on_the_switch_toggles_it_and_calls_the_command(root):
    seen = []
    top, switch = shown(root, command=lambda: seen.append(switch.get()))
    try:
        click(switch)
        assert switch.get() == 1 and seen == [1]
        click(switch)
        assert switch.get() == 0 and seen == [1, 0]
    finally:
        top.destroy()


def test_a_click_on_the_text_toggles_it_too(root):
    top, switch = shown(root, text="Slow down for long words")
    try:
        click(switch, x=scaled(switch, SWITCH_WIDTH + GAP + 10), y=5)
        assert switch.get() == 1
    finally:
        top.destroy()


def test_it_works_without_a_command(root):
    top, switch = shown(root)
    try:
        switch.toggle()
        click(switch)
        assert switch.get() == 0
    finally:
        top.destroy()


def test_the_command_can_be_changed_afterwards(root):
    seen = []
    switch = make(root)
    try:
        switch.configure(command=lambda: seen.append("new"))
        switch.toggle()
        assert seen == ["new"]
    finally:
        switch.destroy()


# ---- reporting and configuring it ----

def test_it_reports_what_a_ctkswitch_would(root):
    font = ctk.CTkFont(size=11)
    command = lambda: None  # noqa: E731
    switch = make(
        root, text="Hello", font=font, text_color="#123456", button_hover_color=HOVER,
        command=command, width=120, height=30,
    )
    try:
        assert switch.cget("text") == "Hello"
        assert switch.cget("font") is font, "the same CTkFont it was given"
        assert switch.cget("text_color") == "#123456"
        assert switch.cget("fg_color") == OFF
        assert switch.cget("progress_color") == ON
        assert switch.cget("button_color") == KNOB
        assert switch.cget("button_hover_color") == HOVER
        assert switch.cget("command") is command
        assert switch.cget("width") == 120 and switch.cget("height") == 30
    finally:
        switch.destroy()


def test_what_it_does_not_report_itself_comes_from_tk(root):
    switch = make(root)
    try:
        assert switch.cget("highlightthickness") in (0, "0")
    finally:
        switch.destroy()


def test_without_colours_it_takes_the_themes(root):
    switch = PlainSwitch(root, text="x")
    try:
        theme = ctk.ThemeManager.theme["CTkSwitch"]
        assert switch.cget("fg_color") == theme["fg_color"]
        assert switch.cget("progress_color") == theme["progress_color"]
        assert switch.cget("button_color") == theme["button_color"]
    finally:
        switch.destroy()


def test_a_colour_can_be_a_light_and_dark_pair(root):
    pair = ("#111111", "#eeeeee")
    expected = pair[0] if ctk.get_appearance_mode() == "Light" else pair[1]
    switch = make(root, fg_color=pair, button_color=pair)
    try:
        assert colours(switch, "inner_parts") == {expected}
        assert knob_colour(switch) == expected
        assert switch.cget("fg_color") == pair, "reported as given"
    finally:
        switch.destroy()


def test_configure_changes_the_text_and_the_colours(root):
    switch = make(root, text="Old")
    try:
        switch.select()
        switch.configure(text="New", progress_color="#00ff00", text_color="#0000ff")
        (label,) = switch.find_withtag("label")
        assert switch.cget("text") == "New"
        assert switch.itemcget(label, "text") == "New"
        assert switch.itemcget(label, "fill") == "#0000ff"
        assert colours(switch, "progress_parts") == {"#00ff00"}
    finally:
        switch.destroy()


def test_configure_keeps_the_state(root):
    switch = make(root)
    try:
        switch.select()
        switch.configure(text="Changed", font=ctk.CTkFont(size=20))
        assert switch.get() == 1
    finally:
        switch.destroy()


def test_an_option_tk_has_is_passed_on(root):
    switch = make(root)
    try:
        switch.configure(cursor="arrow")
        assert str(switch.cget("cursor")) == "arrow"
    finally:
        switch.destroy()


# ---- the colour behind it ----

def test_it_sits_on_the_colour_of_a_filled_parent(root):
    frame = ctk.CTkFrame(root, fg_color="#102030")
    switch = PlainSwitch(frame, text="x")
    try:
        assert switch.cget("bg") == "#102030"
    finally:
        frame.destroy()


def test_it_looks_through_transparent_parents_to_the_colour_behind(root):
    outer = ctk.CTkFrame(root, fg_color="#405060")
    inner = ctk.CTkFrame(outer, fg_color="transparent")
    switch = PlainSwitch(inner, text="x")
    try:
        assert switch.cget("bg") == "#405060"
    finally:
        outer.destroy()


# ---- the knob under the pointer ----

# The pointer's own Enter and Leave events are not sent here (Tk drops generated
# ones on some systems, see click_button() in tk_helpers.py), so the handlers
# are called as the events would, and a separate test checks they are bound.

def test_the_knob_takes_the_hover_colour_under_the_pointer(root):
    switch = make(root, button_hover_color=HOVER)
    try:
        switch._on_enter()
        assert knob_colour(switch) == HOVER
        switch._on_leave()
        assert knob_colour(switch) == KNOB
    finally:
        switch.destroy()


def test_the_hover_colour_stays_when_the_switch_is_toggled_under_the_pointer(root):
    switch = make(root, button_hover_color=HOVER)
    try:
        switch._on_enter()
        switch.toggle()
        assert knob_colour(switch) == HOVER
    finally:
        switch.destroy()


def test_with_the_same_hover_colour_nothing_changes(root):
    switch = make(root, button_hover_color=KNOB)
    try:
        switch._on_enter()
        assert knob_colour(switch) == KNOB
    finally:
        switch.destroy()


def test_the_pointer_and_the_mouse_button_are_bound(root):
    switch = make(root)
    try:
        assert "_on_click" in switch.bind("<Button-1>")
        assert "_on_enter" in switch.bind("<Enter>")
        assert "_on_leave" in switch.bind("<Leave>")
    finally:
        switch.destroy()


# ---- size ----

def test_it_has_the_height_of_a_ctkswitch(root):
    switch = make(root)
    try:
        assert switch.winfo_reqheight() == scaled(switch, HEIGHT)
    finally:
        switch.destroy()


def test_a_short_text_is_given_the_minimum_width(root):
    switch = make(root, text="x")
    try:
        assert switch.winfo_reqwidth() == scaled(switch, MIN_WIDTH)
    finally:
        switch.destroy()


def test_a_text_longer_than_the_minimum_width_gets_the_room_it_needs(root):
    switch = make(root, text=LONG_TEXT)
    try:
        assert switch.winfo_reqwidth() > scaled(switch, MIN_WIDTH)
        text_right = switch.bbox("label")[2]
        assert switch.winfo_reqwidth() >= text_right, "the text is not cut off"
    finally:
        switch.destroy()


def test_a_given_minimum_size_is_used(root):
    switch = make(root, text="x", width=150, height=40)
    try:
        assert switch.winfo_reqwidth() == scaled(switch, 150)
        assert switch.winfo_reqheight() == scaled(switch, 40)
    finally:
        switch.destroy()


def test_the_size_follows_a_change_of_text(root):
    switch = make(root, text="x")
    try:
        short = switch.winfo_reqwidth()
        switch.configure(text=LONG_TEXT)
        assert switch.winfo_reqwidth() > short
        switch.configure(text="x")
        assert switch.winfo_reqwidth() == short
    finally:
        switch.destroy()


def test_the_size_follows_a_change_of_the_fonts_size(root):
    font = ctk.CTkFont(size=11)
    switch = make(root, text=LONG_TEXT, font=font)
    try:
        before = switch.winfo_reqwidth()
        font.configure(size=22)
        assert switch.winfo_reqwidth() > before
    finally:
        switch.destroy()


# ---- scaling ----

@pytest.mark.parametrize("factor", [1.5, 2.0])
def test_it_is_scaled_for_a_scaled_display(root, scaling, factor):
    scaling(factor)
    switch = make(root, text="x")
    try:
        switch.select()
        assert switch._get_widget_scaling() >= factor
        assert switch.winfo_reqheight() == scaled(switch, HEIGHT)
        assert switch.winfo_reqwidth() == scaled(switch, MIN_WIDTH)
        assert knob_centre(switch)[0] == pytest.approx(knob_rest(switch, True), abs=1)
        assert knob_centre(switch)[1] == real_knob_centre_y(root)
    finally:
        switch.destroy()


def test_it_catches_up_when_the_scaling_changes(root, scaling):
    switch = make(root, text="x", font=ctk.CTkFont(size=11))
    try:
        switch.select()
        before = switch._get_widget_scaling()
        height = switch.winfo_reqheight()
        (label,) = switch.find_withtag("label")
        font_before = switch.itemcget(label, "font")
        scaling(2.0)
        root.update_idletasks()
        assert switch._get_widget_scaling() == before * 2.0
        assert switch.winfo_reqheight() == scaled(switch, HEIGHT) != height
        assert switch.get() == 1, "still on"
        assert knob_centre(switch)[0] == pytest.approx(knob_rest(switch, True), abs=1)
        (label,) = switch.find_withtag("label")
        assert switch.itemcget(label, "font") != font_before, "the font was scaled too"
    finally:
        switch.destroy()


def test_the_padding_it_was_packed_with_is_scaled(root, scaling):
    scaling(2.0)
    switch = PlainSwitch(root, text="x")
    switch.pack(pady=(5, 10), padx=4)
    try:
        info = switch.pack_info()
        assert tuple(int(v) for v in info["pady"]) == (scaled(switch, 5), scaled(switch, 10))
        assert int(info["padx"]) == scaled(switch, 4)
    finally:
        switch.destroy()


def test_the_padding_is_worked_out_again_when_the_scaling_changes(root, scaling):
    switch = PlainSwitch(root, text="x")
    switch.pack(pady=(5, 10))
    try:
        scaling(2.0)
        root.update_idletasks()
        pady = tuple(int(v) for v in switch.pack_info()["pady"])
        assert pady == (scaled(switch, 5), scaled(switch, 10))
    finally:
        switch.destroy()


def test_a_switch_that_was_taken_off_stays_off_when_the_scaling_changes(root, scaling):
    switch = PlainSwitch(root, text="x")
    switch.pack(pady=5)
    try:
        switch.pack_forget()
        scaling(1.5)
        root.update_idletasks()
        assert switch.winfo_manager() == ""
    finally:
        switch.destroy()


def test_a_switch_that_is_gone_is_not_called_when_the_scaling_changes(root, scaling):
    switch = make(root)
    switch.destroy()
    scaling(1.5)
    root.update_idletasks()  # a callback left behind for the switch would fail here


def test_a_font_the_switch_no_longer_uses_does_not_redraw_it(root):
    first, second = ctk.CTkFont(size=11), ctk.CTkFont(size=14)
    switch = make(root, text=LONG_TEXT, font=first)
    try:
        switch.configure(font=second)
        redraws = []
        switch._draw = lambda: redraws.append(1)
        first.configure(size=30)
        assert redraws == [], "a change to the old font should not reach the switch"
        second.configure(size=20)
        assert redraws == [1], "a change to the font it uses does"
    finally:
        switch.destroy()
