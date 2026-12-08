"""Loads the fonts that ship with the app, for the whole test run.

main.py loads them when the app starts, but the tests never go through main.py,
so Tk quietly drew with some other font in their place, a different one from
system to system. A test about what fits could then pass on one machine and
fail on another, and the ones about OpenDyslexic never saw OpenDyslexic.

conftest.py calls load() before any test file is loaded.
"""
import ctypes
import os
import shutil
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

_FR_PRIVATE = 0x10  # only this process sees the font


def load():
    """Make every bundled font usable, and hand back a function that undoes it.
    Has to run before the first Tk window is made.

    On Windows it loads copies of the font files. The app unloads its fonts
    when it closes, by the path of each file, and several tests close it. The
    copies have other paths, so they stay for the rest of the run.

    On Linux the fonts folder is added to the font settings that Tk reads when
    it starts, keeping whatever settings were already in use."""
    scratch = Path(tempfile.mkdtemp(prefix="rsvp_test_fonts_"))
    if os.name == "nt":
        undo = _load_on_windows(scratch)
    elif sys.platform.startswith("linux"):
        undo = _load_on_linux(scratch)
    else:
        undo = None

    def unload():
        if undo is not None:
            undo()
        shutil.rmtree(scratch, ignore_errors=True)

    return unload


def _load_on_windows(scratch):
    gdi32 = ctypes.WinDLL("gdi32")
    copies = [shutil.copy(font, scratch) for font in sorted(FONT_DIR.glob("*.ttf"))]
    for copy in copies:
        gdi32.AddFontResourceExW(ctypes.c_wchar_p(copy), _FR_PRIVATE, 0)

    def undo():
        for copy in copies:
            gdi32.RemoveFontResourceExW(ctypes.c_wchar_p(copy), _FR_PRIVATE, 0)

    return undo


def _load_on_linux(scratch):
    before = os.environ.get("FONTCONFIG_FILE")
    settings = scratch / "fonts.conf"
    settings.write_text(
        '<?xml version="1.0"?>\n'
        '<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n'
        "<fontconfig>\n"
        f'  <include ignore_missing="yes">{escape(before or "/etc/fonts/fonts.conf")}</include>\n'
        f"  <dir>{escape(str(FONT_DIR))}</dir>\n"
        "</fontconfig>\n",
        encoding="utf-8",
    )
    os.environ["FONTCONFIG_FILE"] = str(settings)

    def undo():
        if before is None:
            os.environ.pop("FONTCONFIG_FILE", None)
        else:
            os.environ["FONTCONFIG_FILE"] = before

    return undo
