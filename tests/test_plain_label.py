"""Tests for the one-window text label in gui/components/plain_label.py.

It takes the place of CTkLabel for plain text, which is three native windows
each. These tests check that it is one, that it answers configure() and cget()
the way the Settings code expects, that it never gets smaller than the size it
was given or than its text, and that it follows CustomTkinter's display scaling
the way CustomTkinter's own widgets do: font, wrap length, minimum size and the
padding it was packed with.

They run against a real Tk with one hidden root for the whole module. Nothing
here measures a window on screen, only what a label asks for, so no test
depends on the display being at 100%: expected sizes are worked out from the
label's own scaling, never from an assumed one."""
import tkinter

import customtkinter as ctk
import pytest

from gui.components.plain_label import PlainLabel, background_behind

LONG_TEXT = "A sentence long enough that it has to wrap onto several lines at a narrow width."


def make(root, **kwargs):
    kwargs.setdefault("text", "Speed")
    label = PlainLabel(root, **kwargs)
    label.pack()
    return label


def scaled(label, value) -> int:
    """A size in the app's own pixels as the label should now have it on screen."""
    return int(value * label._get_widget_scaling())


# ---- what it is ----

def test_it_is_a_single_native_window(root):
    label = make(root)
    try:
        assert label.winfo_children() == []
        assert isinstance(label, tkinter.Label)
    finally:
        label.destroy()


def test_it_reports_what_a_ctklabel_would(root):
    font = ctk.CTkFont(size=11)
    label = make(root, text="Hello", text_color="#123456", font=font, anchor="w",
                 wraplength=200, justify="left", width=90, height=30)
    try:
        assert label.cget("text") == "Hello"
        assert label.cget("font") is font, "the same CTkFont it was given"
        assert label.cget("text_color") == "#123456"
        assert label.cget("anchor") == "w"
        assert label.cget("justify") == "left"
        assert label.cget("wraplength") == 200, "in the app's own pixels, not scaled ones"
        assert label.cget("width") == 90 and label.cget("height") == 30
    finally:
        label.destroy()


def test_configure_changes_the_text_colour_and_font(root):
    label = make(root, text="Old", text_color="#111111")
    bigger = ctk.CTkFont(size=20)
    try:
        label.configure(text="New", text_color="#222222", font=bigger)
        assert label.cget("text") == "New"
        assert label.cget("text_color") == "#222222"
        assert label.cget("fg") == "#222222"
        assert label.cget("font") is bigger
    finally:
        label.destroy()


def test_item_assignment_works_like_configure(root):
    label = make(root, text="Old")
    try:
        label["text"] = "New"
        assert label.cget("text") == "New"
    finally:
        label.destroy()


def test_an_option_it_does_not_have_is_refused(root):
    with pytest.raises(TypeError):
        PlainLabel(root, text="x", fg_color="#ffffff")


def test_the_text_colour_can_be_a_light_and_dark_pair(root):
    label = make(root, text_color=("#aaaaaa", "#bbbbbb"))
    try:
        expected = "#aaaaaa" if ctk.get_appearance_mode() == "Light" else "#bbbbbb"
        assert label.cget("fg") == expected
    finally:
        label.destroy()


def test_without_a_text_colour_it_takes_the_themes(root):
    label = make(root)
    try:
        theme = ctk.ThemeManager.theme["CTkLabel"]["text_color"]
        expected = theme[0] if ctk.get_appearance_mode() == "Light" else theme[1]
        assert label.cget("fg") == expected
    finally:
        label.destroy()


# ---- the colour behind it ----

def test_it_sits_on_the_colour_of_a_filled_parent(root):
    frame = ctk.CTkFrame(root, fg_color="#102030")
    label = PlainLabel(frame, text="x")
    try:
        assert label.cget("bg") == "#102030"
    finally:
        frame.destroy()


def test_it_looks_through_transparent_parents_to_the_colour_behind(root):
    outer = ctk.CTkFrame(root, fg_color="#405060")
    inner = ctk.CTkFrame(outer, fg_color="transparent")
    label = PlainLabel(inner, text="x")
    try:
        assert label.cget("bg") == "#405060"
    finally:
        outer.destroy()


def test_it_takes_a_light_and_dark_pair_for_the_mode_in_use(root):
    frame = ctk.CTkFrame(root, fg_color=("#cccccc", "#222222"))
    try:
        expected = "#cccccc" if ctk.get_appearance_mode() == "Light" else "#222222"
        assert background_behind(frame) == expected
    finally:
        frame.destroy()


def test_it_takes_the_background_of_a_plain_tk_parent(root):
    frame = tkinter.Frame(root, bg="#abcdef")
    label = PlainLabel(frame, text="x")
    try:
        assert label.cget("bg") == "#abcdef"
    finally:
        frame.destroy()


def test_it_looks_through_a_scrollable_frame(root):
    outer = ctk.CTkFrame(root, fg_color="#334455")
    scroll = ctk.CTkScrollableFrame(outer, fg_color="transparent")
    label = PlainLabel(scroll, text="x")
    try:
        assert label.cget("bg") == "#334455"
    finally:
        outer.destroy()


# ---- size ----

def test_a_short_text_is_given_the_minimum_height(root):
    label = make(root, text="Speed", font=ctk.CTkFont(size=11))
    try:
        assert label.winfo_reqheight() == scaled(label, 28)
    finally:
        label.destroy()


def test_a_short_text_is_given_the_minimum_width(root):
    label = make(root, text="Speed", width=90, font=ctk.CTkFont(size=11))
    try:
        assert label.winfo_reqwidth() == scaled(label, 90)
    finally:
        label.destroy()


def test_there_is_no_minimum_width_unless_one_is_given(root):
    wide = make(root, text="A little longer", width=300)
    free = make(root, text="A little longer")
    try:
        assert free.winfo_reqwidth() < wide.winfo_reqwidth()
        assert free.winfo_reqwidth() < scaled(free, 300)
    finally:
        wide.destroy()
        free.destroy()


def test_a_text_longer_than_the_minimum_width_gets_the_room_it_needs(root):
    label = make(root, text="A text much longer than the minimum width", width=40)
    try:
        assert label.winfo_reqwidth() > scaled(label, 40)
    finally:
        label.destroy()


def test_a_font_taller_than_the_minimum_height_gets_the_room_it_needs(root):
    label = make(root, text="Big", font=ctk.CTkFont(size=60))
    try:
        assert label.winfo_reqheight() > scaled(label, 28)
    finally:
        label.destroy()


def test_a_height_of_zero_means_just_the_text(root):
    tall = make(root, text="Speed", height=28)
    snug = make(root, text="Speed", height=0)
    try:
        assert snug.winfo_reqheight() < tall.winfo_reqheight()
    finally:
        tall.destroy()
        snug.destroy()


def test_the_size_follows_a_change_of_text(root):
    label = make(root, text="1", width=10, font=ctk.CTkFont(size=11))
    try:
        small = label.winfo_reqwidth()
        assert small == scaled(label, 10)
        label.configure(text="a good deal longer than ten pixels")
        assert label.winfo_reqwidth() > small
        label.configure(text="1")
        assert label.winfo_reqwidth() == small, "and back, when the text is short again"
    finally:
        label.destroy()


def test_the_size_follows_a_change_of_the_fonts_size(root):
    font = ctk.CTkFont(size=11)
    label = make(root, text="Sized", font=font)
    try:
        before = label.winfo_reqheight()
        font.configure(size=60)
        assert label.winfo_reqheight() > before
    finally:
        label.destroy()


def test_a_wrapping_text_is_taller_than_the_same_text_on_one_line(root):
    font = ctk.CTkFont(size=11)
    wrapped = make(root, text=LONG_TEXT, font=font, wraplength=100)
    single = make(root, text=LONG_TEXT, font=font)
    try:
        assert wrapped.winfo_reqheight() > single.winfo_reqheight()
        assert wrapped.winfo_reqwidth() < single.winfo_reqwidth()
    finally:
        wrapped.destroy()
        single.destroy()


def test_a_wrap_that_gets_wider_makes_the_label_shorter_again(root):
    label = make(root, text=LONG_TEXT, font=ctk.CTkFont(size=11), wraplength=100)
    try:
        narrow = label.winfo_reqheight()
        label.configure(wraplength=1000)
        assert label.winfo_reqheight() < narrow
        assert label.cget("wraplength") == 1000
    finally:
        label.destroy()


# ---- how wide its text is ----

def test_the_width_of_its_text_is_what_the_label_asks_for_without_a_minimum(root):
    snug = make(root, text="Bottom band height")
    padded = make(root, text="Bottom band height", width=400)
    try:
        assert padded.text_width() == snug.text_width()
        assert scaled(snug, snug.text_width()) >= snug.winfo_reqwidth()
        assert snug.text_width() > 0
    finally:
        snug.destroy()
        padded.destroy()


def test_asking_for_the_width_of_its_text_leaves_the_label_as_it_was(root):
    label = make(root, text="Speed", width=90)
    try:
        before = label.winfo_reqwidth()
        label.text_width()
        assert label.winfo_reqwidth() == before
        assert label.cget("width") == 90
    finally:
        label.destroy()


def test_a_longer_text_is_wider(root):
    short = make(root, text="Speed")
    long = make(root, text="Speed of the words")
    try:
        assert long.text_width() > short.text_width()
    finally:
        short.destroy()
        long.destroy()


@pytest.mark.parametrize("factor", [1.0, 1.5, 2.0])
def test_the_width_of_its_text_is_in_the_apps_own_pixels_at_any_scale(root, scaling, factor):
    """A label of that width in the app's pixels is just wide enough for its
    text once the scale has been applied, which is what a column of them needs."""
    scaling(factor)
    label = make(root, text="Bottom band height")
    sized = make(root, text="Bottom band height", width=label.text_width())
    try:
        assert sized.winfo_reqwidth() >= label.winfo_reqwidth()
        assert sized.winfo_reqwidth() <= label.winfo_reqwidth() + factor + 1
    finally:
        label.destroy()
        sized.destroy()


# ---- scaling ----

@pytest.mark.parametrize("factor", [1.5, 2.0])
def test_it_is_scaled_for_a_scaled_display(root, scaling, factor):
    scaling(factor)
    label = make(root, text="Speed", width=90, wraplength=200, font=ctk.CTkFont(size=11))
    try:
        assert label._get_widget_scaling() >= factor
        assert label.winfo_reqheight() == scaled(label, 28)
        assert label.winfo_reqwidth() == scaled(label, 90)
        assert int(tkinter.Label.cget(label, "wraplength")) == scaled(label, 200)
        assert label.cget("wraplength") == 200
    finally:
        label.destroy()


def test_it_catches_up_when_the_scaling_changes(root, scaling):
    label = make(root, text="Speed", width=90, wraplength=200, font=ctk.CTkFont(size=11))
    try:
        before = label._get_widget_scaling()
        height = label.winfo_reqheight()
        font_before = tkinter.Label.cget(label, "font")
        scaling(2.0)
        root.update_idletasks()
        assert label._get_widget_scaling() == before * 2.0
        assert label.winfo_reqheight() == scaled(label, 28) != height
        assert label.winfo_reqwidth() == scaled(label, 90)
        assert int(tkinter.Label.cget(label, "wraplength")) == scaled(label, 200)
        assert tkinter.Label.cget(label, "font") != font_before, "the font was scaled too"
    finally:
        label.destroy()


def test_the_padding_it_was_packed_with_is_scaled(root, scaling):
    scaling(2.0)
    label = PlainLabel(root, text="x")
    label.pack(pady=(5, 10), padx=4)
    try:
        info = label.pack_info()
        assert tuple(int(v) for v in info["pady"]) == (scaled(label, 5), scaled(label, 10))
        assert int(info["padx"]) == scaled(label, 4)
    finally:
        label.destroy()


def test_the_padding_is_worked_out_again_when_the_scaling_changes(root, scaling):
    label = PlainLabel(root, text="x")
    label.pack(pady=(5, 10))
    try:
        scaling(2.0)
        root.update_idletasks()
        pady = tuple(int(v) for v in label.pack_info()["pady"])
        assert pady == (scaled(label, 5), scaled(label, 10))
    finally:
        label.destroy()


def test_a_label_that_was_taken_off_stays_off_when_the_scaling_changes(root, scaling):
    label = PlainLabel(root, text="x")
    label.pack(pady=5)
    try:
        label.pack_forget()
        scaling(1.5)
        root.update_idletasks()
        assert label.winfo_manager() == ""
    finally:
        label.destroy()


def test_a_label_that_is_gone_is_not_called_when_the_scaling_changes(root, scaling):
    label = make(root)
    label.destroy()
    scaling(1.5)
    root.update_idletasks()  # a callback left behind for the label would fail here
