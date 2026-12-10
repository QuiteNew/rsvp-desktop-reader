"""Whether the detached window follows the settings that belong to the whole app.

Settings changes the canvas (gui/components/canvas.py), the canvas hands each
one on to the detached window, and the window applies it
(gui/components/detached_window.py). Here each setting is changed through the
canvas, the way Settings does it, and the test looks at what the detached
window's reader, edit box or window ended up with. Every setting is tried twice:
with the window already open, and changed before the window was opened, so the
window has it from the start.

The hand-offs were found by switching each one off in turn and running the other
tests: nothing noticed for the guide marks (all but the thickness), length
pacing, long paragraphs, warm up, scrub pause or the ribbon, and more. A new
setting that the detached window should follow goes in the table below.
"""
import pytest

from test_detached_window_controls import _add, _detach

# What the speaker cue options end up as on the reader.
CUES_A = (True, True, "change", "bell", "above")
CUES_B = (False, False, "per_speaker", "glass", "top_right")


def _cue_options(window):
    reader = window.reader_display
    return (
        reader._speaker_tag_enabled, reader._speaker_flash_enabled,
        reader._speaker_sound, reader._speaker_style, reader._speaker_tag_position,
    )


# The setting's method on the canvas, two sets of values for it, what the window
# should show for each, and how to look at that on the window. The two sets
# differ, so whichever one is what the window starts with by itself, the other
# shows whether the setting got through.
SETTINGS = [
    ("set_highlight_offset", (4,), 4, (9,), 9,
     lambda window: window.reader_display._highlight_offset_px),
    ("set_guide_mark_horizontal_enabled", (True,), True, (False,), False,
     lambda window: window.reader_display._guide_mark_horizontal_enabled),
    ("set_guide_mark_thickness", (3,), 3, (6,), 6,
     lambda window: window.reader_display._guide_mark_thickness_px),
    ("set_guide_mark_length_percent", (50,), 0.5, (80,), 0.8,
     lambda window: window.reader_display._guide_mark_length_ratio),
    ("set_guide_mark_color", ("#112233",), "#112233", ("#445566",), "#445566",
     lambda window: window.reader_display.guide_mark_above.cget("fg_color")),
    ("set_skip_word_count", (7,), 7, (15,), 15,
     lambda window: window.skip_word_count),
    ("set_pause_on_skip", (True,), True, (False,), False,
     lambda window: window.pause_on_skip),
    ("set_length_pacing_enabled", (True,), True, (False,), False,
     lambda window: window.reader_display.session.length_pacing_enabled),
    ("set_split_long_paragraphs_enabled", (True,), True, (False,), False,
     lambda window: window.input_view._split_long_paragraphs),
    ("set_warm_up_enabled", (True,), True, (False,), False,
     lambda window: window.reader_display.session.warm_up_enabled),
    ("set_scrub_pause", (True,), True, (False,), False,
     lambda window: window.reader_display._scrub_pause_enabled),
    ("set_peripheral_context_enabled", (True,), True, (False,), False,
     lambda window: window.reader_display._peripheral_context_enabled),
    ("set_letter_spacing_level", (1,), 1, (2,), 2,
     lambda window: window.reader_display._letter_spacing_level),
    ("set_bold_starts_enabled", (True,), True, (False,), False,
     lambda window: window.input_view._bold_starts),
    ("set_resume_rewind", (True, 4), (True, 4), (False, 9), (False, 9),
     lambda window: (window.reader_display._resume_rewind_enabled, window.reader_display._resume_rewind_words)),
    ("set_speaker_cues_enabled", (True,), True, (False,), False,
     lambda window: window.reader_display.session.speaker_cues_enabled),
    ("set_speaker_cue_options", CUES_A, CUES_A, CUES_B, CUES_B, _cue_options),
]

@pytest.fixture
def detached(tmp_path, open_real_app):
    """The app, and a window that has a transcript detached."""
    with open_real_app(tmp_path) as app:
        transcript = _add(app)
        yield app, _detach(app, transcript)


OPEN_WINDOW = [pytest.param(*case, id=case[0]) for case in SETTINGS]

BEFORE_OPENING = [
    pytest.param(case[0], args, expected, case[5], id=f"{case[0]}-{which}")
    for case in SETTINGS
    for which, args, expected in (("first", case[1], case[2]), ("second", case[3], case[4]))
]


@pytest.mark.parametrize("setter, first, first_shown, second, second_shown, look", OPEN_WINDOW)
def test_a_setting_reaches_the_window_that_is_open(detached, setter, first, first_shown, second, second_shown, look):
    app, window = detached
    getattr(app.canvas, setter)(*first)
    assert look(window) == first_shown
    getattr(app.canvas, setter)(*second)
    assert look(window) == second_shown


@pytest.mark.parametrize("setter, args, shown, look", BEFORE_OPENING)
def test_a_setting_changed_before_the_window_opened_is_there_from_the_start(
    tmp_path, open_real_app, setter, args, shown, look,
):
    with open_real_app(tmp_path) as app:
        transcript = _add(app)
        getattr(app.canvas, setter)(*args)
        window = _detach(app, transcript)
        assert look(window) == shown
