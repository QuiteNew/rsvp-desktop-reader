"""The tests have to draw with the fonts the app ships (app_fonts.py). Without
them Tk uses a stand-in and every measurement of text is about that instead."""
import tkinter.font as tkfont

import pytest

from core.font_choice import DYSLEXIA_FONTS, STANDARD_FONTS
from gui import theme

# The family each name asks for, and what the name Tk reports back starts with.
# Windows and Linux spell the rest of it differently.
FAMILIES = [
    (STANDARD_FONTS.heading, "Fredoka"),
    (STANDARD_FONTS.body, "Quicksand"),
    (DYSLEXIA_FONTS.heading, "OpenDyslexic"),
    (DYSLEXIA_FONTS.body, "OpenDyslexic"),
]


def family_in_use(root, family, size):
    return tkfont.Font(root=root, family=family, size=size).actual("family")


@pytest.mark.parametrize("family, starts_with", FAMILIES, ids=[family for family, _ in FAMILIES])
def test_a_bundled_font_is_the_one_tk_draws_with(root, family, starts_with):
    assert family_in_use(root, family, 13).startswith(starts_with)


def test_the_fonts_stay_after_the_app_has_unloaded_its_own(root):
    theme.unregister_fonts()  # what closing the app does

    # A size no other test asks for, so Tk has to look the font up again.
    assert family_in_use(root, STANDARD_FONTS.body, 29).startswith("Quicksand")
