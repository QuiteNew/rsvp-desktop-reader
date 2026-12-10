"""The small dialogs that used to have a size picked by hand: the import
confirmation, the "Importing" note, the delete-transcript confirmation, About,
the message popup, the profile confirmation and the delete-space confirmation.
The last three were found in a later sweep, cut the same way with a long file
path, profile name or space name.

With the usual font each of them had room to spare, but the wider OpenDyslexic
font (or a long transcript title) makes the text take more lines and more
width, and the window did not grow with it. The Replace and Expand buttons of
the import confirmation were pushed out of the window altogether, and the other
three lost their buttons or the end of a line. Now each one asks its content
for a size, the way the Chunking window does, and is never smaller than it
used to be.

Every size here is read back from the windows on screen, with both fonts, at
more than one scale, so none of it assumes what the scale does to a size. The
OpenDyslexic font is asked for by name; where it isn't installed Tk falls back
to another font, so that pass then proves less but never fails for it."""
import importlib

import customtkinter as ctk
import pytest
import tkinter

from gui.theme import SCREEN_ROOM_PX
from tk_helpers import all_widgets, button_with_text, settle

# The screen's real size, taken before any test swaps the methods out. A system
# may cut a window down to the screen, and then there is nothing to check.
_REAL_SCREEN_HEIGHT = tkinter.Misc.winfo_screenheight
_REAL_SCREEN_WIDTH = tkinter.Misc.winfo_screenwidth

SCALES = [1.0, 1.5, 2.0]
SCALE_IDS = ["100%", "150%", "200%"]
FONTS = ["standard", "dyslexia"]

LONG_TITLE = "A rather long transcript title about reading quickly and remembering it afterwards"
LONGER_TITLE = (LONG_TITLE + " ") * 3
LONG_PATH = r"C:\Users\Someone\Documents\RSVP Reader exports\rsvp-reader-export-2026-12-04-195833.json"
LONG_PROFILE = "Evening reading, big letters W"  # 30 characters, the most a name can have
LONG_SPACE = "Podcasts, interviews and lectures from the spring term"


def _nothing(*arguments):
    return None


# name -> (module, how to open it from an owner, the size it always had)
DIALOGS = {
    "import confirm": (
        "gui.components.import_confirm_dialog",
        lambda module, owner: module.ImportConfirmDialog(owner, _nothing, _nothing),
        (420, 280),
    ),
    "importing": (
        "gui.components.importing_dialog",
        lambda module, owner: module.ImportingDialog(owner, "a_long_file_name_from_youtube.vtt"),
        (340, 150),
    ),
    "delete transcript": (
        "gui.components.delete_transcript_dialog",
        lambda module, owner: module.DeleteTranscriptDialog(owner, LONG_TITLE, _nothing),
        (360, 170),
    ),
    "about": (
        "gui.components.about_dialog",
        lambda module, owner: module.AboutDialog(owner),
        (460, 262),
    ),
    "message": (
        "gui.components.message_dialog",
        lambda module, owner: module.MessageDialog(owner, "Export complete", f"Your data was exported to:\n\n{LONG_PATH}"),
        (380, 190),
    ),
    "profile confirm": (
        "gui.components.profile_confirm_dialog",
        lambda module, owner: module.ProfileConfirmDialog(
            owner, "Update Profile",
            f'Replace what "{LONG_PROFILE}" holds with the settings you are using now? The old settings can\'t be brought back.',
            "Update", _nothing,
        ),
        (360, 180),
    ),
    "delete space": (
        "gui.components.delete_space_dialog",
        lambda module, owner: module.DeleteSpaceDialog(owner, LONG_SPACE, _nothing),
        (360, 170),
    ),
}
NAMES = list(DIALOGS)
# The ones with Cancel / Close and the like, which must stay in view.
BUTTONS = {
    "import confirm": ("Cancel", "Expand", "Replace"),
    "importing": (),
    "delete transcript": ("Cancel", "Delete"),
    "about": ("Close",),
    "message": ("OK",),
    "profile confirm": ("Cancel", "Update"),
    "delete space": ("Cancel", "Delete"),
}


@pytest.fixture
def owner(root, wait_until_shown):
    """A window on screen to open the dialogs from, since Tk keeps a popup hidden
    while its owner is hidden (the same set-up as test_size_to_content.py)."""
    window = ctk.CTkToplevel(root)
    window.geometry("700x700+0+0")
    wait_until_shown(window)
    yield window
    for timer in window.tk.splitlist(window.tk.call("after", "info")):
        window.tk.call("after", "cancel", timer)
    window.destroy()


@pytest.fixture(autouse=True)
def huge_screen(monkeypatch):
    """The tests of the uncapped size must not depend on the screen they run on,
    which on a small or high-DPI one is smaller than a dialog. The app caps a
    dialog at the screen size Tk reports, so it is told the screen is huge. The
    tests of the cap set a short screen of their own over this one."""
    monkeypatch.setattr(tkinter.Misc, "winfo_screenheight", lambda self: 100000)
    monkeypatch.setattr(tkinter.Misc, "winfo_screenwidth", lambda self: 100000)


def _use_font(monkeypatch, module, font):
    if font == "dyslexia":
        monkeypatch.setattr(module, "FONT_BODY", "OpenDyslexic 3")
        if hasattr(module, "FONT_HEADING"):
            monkeypatch.setattr(module, "FONT_HEADING", "OpenDyslexic3")


def _skip_if_the_screen_cut_it(window):
    """Skip when the window needs more than the screen and really did come out
    smaller than it needs. Where the system lets a window run past the screen,
    which Windows can, the test goes on and checks it."""
    too_short = _REAL_SCREEN_HEIGHT(window) < window.winfo_reqheight() > window.winfo_height()
    too_narrow = _REAL_SCREEN_WIDTH(window) < window.winfo_reqwidth() > window.winfo_width()
    if too_short or too_narrow:
        window.destroy()
        pytest.skip("the screen cut this window down, so it can't be checked here")


def _open(name, owner, monkeypatch, font, fits_the_screen=True):
    """Opens one of the dialogs. Unless fits_the_screen is False (for the tests
    that cap the height on purpose), it is skipped if the screen cut it down."""
    module_name, make, _ = DIALOGS[name]
    module = importlib.import_module(module_name)
    _use_font(monkeypatch, module, font)
    window = make(module, owner)
    settle(window, 300)
    if fits_the_screen:
        _skip_if_the_screen_cut_it(window)
    return window


def _factor(window) -> float:
    return window._get_window_scaling()


def _what_it_looks_like(window):
    """For a failed check that a button is on screen: whether the window itself
    was hidden at that moment, where CustomTkinter's own hide and show of a
    window on Windows had got to, and whether settle() really ran its wait.
    A button counts as not shown when the whole window is hidden, and the other
    checks of that test can't tell the two apart."""
    try:
        alpha = window.attributes("-alpha")
    except tkinter.TclError:
        alpha = "unknown"
    buttons = {text: button_with_text(window, text).winfo_ismapped() for text in ("Cancel", "Delete")}
    return (
        f"The dialog's state is {window.state()!r}, viewable {window.winfo_viewable()}, "
        f"mapped {window.winfo_ismapped()}, alpha {alpha}. "
        f"CustomTkinter's title bar routine is running: "
        f"{getattr(window, '_windows_set_titlebar_color_called', 'not on this system')}. "
        f"Buttons mapped: {buttons}. Last settle(): {settle.last}."
    )


def _past_the_window(window):
    """Every widget in the window that reaches over its right or bottom edge,
    with how far, in screen pixels."""
    right = window.winfo_rootx() + window.winfo_width()
    bottom = window.winfo_rooty() + window.winfo_height()
    over = {}
    for widget in all_widgets(window)[1:]:
        if not widget.winfo_ismapped():
            continue
        past_right = widget.winfo_rootx() + widget.winfo_width() - right
        past_bottom = widget.winfo_rooty() + widget.winfo_height() - bottom
        if past_right > 0 or past_bottom > 0:
            over[str(widget)] = (max(past_right, 0), max(past_bottom, 0))
    return over


@pytest.fixture(params=[(scale, font) for scale in SCALES for font in FONTS],
                ids=[f"{ids}-{font}" for ids in SCALE_IDS for font in FONTS])
def conditions(request, scaling):
    scale, font = request.param
    scaling(scale)
    return font


# ---- the content fits ----

@pytest.mark.parametrize("name", NAMES)
def test_everything_in_the_dialog_is_inside_its_window(name, owner, monkeypatch, conditions):
    window = _open(name, owner, monkeypatch, conditions)
    try:
        assert _past_the_window(window) == {}
    finally:
        window.destroy()


@pytest.mark.parametrize("name", NAMES)
def test_the_window_is_as_big_as_its_content_asks_for(name, owner, monkeypatch, conditions):
    window = _open(name, owner, monkeypatch, conditions)
    try:
        assert window.winfo_height() >= window.winfo_reqheight()
        assert window.winfo_width() >= window.winfo_reqwidth()
    finally:
        window.destroy()


@pytest.mark.parametrize("name", [n for n in NAMES if BUTTONS[n]])
def test_every_button_is_in_view(name, owner, monkeypatch, conditions):
    window = _open(name, owner, monkeypatch, conditions)
    try:
        for text in BUTTONS[name]:
            button = button_with_text(window, text)
            assert button.winfo_ismapped(), text
            assert button.winfo_rooty() + button.winfo_height() <= window.winfo_rooty() + window.winfo_height(), text
            assert button.winfo_rootx() + button.winfo_width() <= window.winfo_rootx() + window.winfo_width(), text
    finally:
        window.destroy()


# ---- never smaller than it was ----

@pytest.mark.parametrize("name", NAMES)
def test_the_dialog_is_not_smaller_than_it_always_was(name, owner, monkeypatch, conditions):
    window = _open(name, owner, monkeypatch, conditions)
    try:
        width, height = DIALOGS[name][2]
        factor = _factor(window)
        assert window.winfo_width() >= round(width * factor)
        assert window.winfo_height() >= round(height * factor)
    finally:
        window.destroy()


# ---- a long title ----

@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
@pytest.mark.parametrize("font", FONTS)
def test_a_very_long_transcript_title_does_not_push_the_buttons_out(owner, monkeypatch, scaling, scale, font):
    """The delete confirmation names the transcript, and a title can wrap onto
    many lines. The window grows with it and Cancel and Delete stay in view."""
    scaling(scale)
    from gui.components import delete_transcript_dialog as module

    _use_font(monkeypatch, module, font)
    window = module.DeleteTranscriptDialog(owner, LONGER_TITLE, _nothing)
    settle(window, 300)
    _skip_if_the_screen_cut_it(window)
    try:
        assert _past_the_window(window) == {}
        assert window.winfo_height() >= window.winfo_reqheight()
        for text in ("Cancel", "Delete"):
            assert button_with_text(window, text).winfo_ismapped(), _what_it_looks_like(window)
    finally:
        window.destroy()


# ---- a short screen ----

@pytest.mark.parametrize("name", ["import confirm", "delete transcript", "about", "message", "profile confirm", "delete space"])
@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_on_a_short_screen_the_buttons_stay_and_the_window_stays_on_it(name, owner, monkeypatch, scaling, scale):
    """When the screen cannot hold everything, the window is capped at what the
    screen allows, even when that is less than the size it always had, and the
    buttons, packed first at the bottom, are what stays."""
    scaling(scale)
    monkeypatch.setattr(tkinter.Misc, "winfo_screenheight", lambda self: round(260 * _factor(self)))
    window = _open(name, owner, monkeypatch, "dyslexia", fits_the_screen=False)
    try:
        assert window.winfo_height() == round((260 - SCREEN_ROOM_PX) * _factor(window))
        for text in BUTTONS[name]:
            button = button_with_text(window, text)
            assert button.winfo_rooty() + button.winfo_height() <= window.winfo_rooty() + window.winfo_height(), text
    finally:
        window.destroy()


# ---- the old behaviour that has to stay ----

@pytest.mark.parametrize("scale", SCALES, ids=SCALE_IDS)
def test_with_the_usual_font_the_dialogs_keep_their_old_width(owner, monkeypatch, scaling, scale):
    """The usual font fits in the old widths, so they stay the same."""
    scaling(scale)
    for name in NAMES:
        window = _open(name, owner, monkeypatch, "standard")
        try:
            width = DIALOGS[name][2][0]
            assert window.winfo_width() == round(width * _factor(window)), name
        finally:
            window.destroy()
