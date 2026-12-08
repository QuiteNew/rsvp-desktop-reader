import time
import tkinter.font as tkfont

import customtkinter as ctk
from core.reader import ReaderSession, assemble_chunk_text
from core.chime import CHIME_STYLES, ChimeGap, chime_length_ms, chime_notes, speaker_patterns
from core.colors import blend_colors
from core.letter_spacing import GAP_UNIT_CHARS, NO_SPACING, PLAIN_SPACE, SpacingPlan, build_plan, clamp_level, space_chunk
from core.scroll import scrollbar_fractions, pan_from_fraction, clamp_pan
from core.settings_store import SPEAKER_CUE_TAG_POSITIONS
from core.speakers import UNNAMED_SPEAKER
from gui.components.fitted_text import FittedText, padding_around_text
from gui.icons import center_icon
from gui.theme import FONT_HEADING, COCOA_INK, EMBER_GLOW, EMBER_GLOW_HOVER, HEARTH_PAPER

class ReaderDisplay(ctk.CTkFrame):
    """Displays the flashing word, with the ORP letter rendered in a
    distinct color from the rest of the word.

    The ORP letter's horizontal center is pinned to one fixed x
    position (the row's own center) for every word, regardless of word
    length. This is the actual point of RSVP: the eye rests at one spot
    and never has to relocate itself between words. Words are positioned
    with .place() rather than .pack(), since pack only knows how to
    center the word as a whole block, not anchor one specific letter
    inside it at a fixed point.

    Two short guide marks (fixed at that same x) are shown above and
    below the letter, but only while a session is actively flashing:
    paused, stopped, or finished states hide them, since there's nothing
    to anchor the eye to when nothing is advancing.

    An optional pair of horizontal ticks can also be shown, one at the
    outer tip of each vertical mark, forming a crosshair. They stay
    centered on the same fixed anchor x as everything else. Their length
    is constant regardless of the current word: it's derived from the
    reading row's own width, shrunk by a fixed margin on each side so
    the ticks sit close to the row's left/right edges without touching
    them (see _guide_mark_horizontal_length()). Thickness and color are
    fixed constants (GUIDE_MARK_HORIZONTAL_*), not user-configurable;
    only whether they're shown at all is, via
    set_guide_mark_horizontal_enabled().

    An optional peripheral context ribbon can be shown below the focal
    word: the current word centred under the same anchor x, dimmed, with
    a few previous words to its left and upcoming words to its right, so
    peripheral vision keeps the thread of the sentence. Off by default;
    see set_peripheral_context() and _update_peripheral_context().

    Letter spacing (off by default) puts a little extra room between the
    letters of the flashing word. Tk has no such setting, so the room is made
    of thin space characters added to the text that gets drawn, around the
    focus letter rather than inside it: the focus letter is never touched, so
    it stays pinned at the anchor and none of the placement code has to know
    about spacing. The fit measurement uses the same spaced text, so what is
    measured is exactly what is drawn. See set_letter_spacing() and
    core/letter_spacing.py. The peripheral ribbon stays unspaced.

    Speaker cues (off unless the session has them on, see
    ReaderSession.speaker_cues_enabled) show who is speaking in a labelled
    transcript. A name tag, small and dimmed like the ribbon, stays on screen
    while paused. By default it sits centred above the word, just clear of the
    highest a guide mark can reach, and slides with the word when the reader
    is panned. Or it can sit in the top right corner of the reader, where it
    stays put however the reader is panned (see SPEAKER_CUE_TAG_POSITIONS in
    core/settings_store.py). When reading steps forward into a new speaker's turn,
    the tag lights up in the highlight colour and the background warms toward
    it for a moment, and a chime plays through the chime player the app hands
    over (see set_chime_player() and gui/chime_player.py). Skipping, scrubbing,
    jumping and restarting move the tag to the right speaker without any of
    that: only reading on into a new speaker cues it. See
    set_speaker_cue_options() and set_speaker_cues().
    """

    DEFAULT_FONT_COLOR = COCOA_INK
    DEFAULT_HIGHLIGHT_COLOR = EMBER_GLOW
    DEFAULT_FONT_SIZE = 32

    GUIDE_MARK_THICKNESS = 2        # px, construction-time default only; the live value comes
                                     # from Settings via set_guide_mark_thickness(). This is a
                                     # plain logical-pixel constant (like a font size), not
                                     # derived from winfo_width(), so CTk's normal DPI
                                     # auto-scaling applies to it correctly. It must not be
                                     # routed through _configure_physical_width().
    GUIDE_MARK_MIN_GAP_PX = 6       # px, safely above HIGHLIGHT_OFFSET_RANGE's max
                                     # magnitude (3), so marks never touch the letter
                                     # even at the largest vertical offset setting
    GUIDE_MARK_LENGTH_RATIO = 0.35  # construction-time default only, as a fraction (not %).
                                     # The live value comes from Settings via
                                     # set_guide_mark_length_percent(). Deliberately kept as a
                                     # ratio of the current font size (not a fixed px value like
                                     # GUIDE_MARK_THICKNESS), so the marks keep scaling with word
                                     # size; see set_guide_mark_length_percent() docstring.

    GUIDE_MARK_HORIZONTAL_THICKNESS_PX = 2     # px, fixed. Kept at 2 rather than 1: CTkFrame's
                                                # canvas-based rounded-rect draw routine doesn't
                                                # reliably paint a visible fill at 1 physical
                                                # pixel of thickness.
    GUIDE_MARK_HORIZONTAL_EDGE_MARGIN_PX = 34  # px kept clear between each tick's end and the
                                                # reading row's left/right edge: the "close to
                                                # the wall but not touching it" gap. The one
                                                # number worth tuning by eye.
    GUIDE_MARK_HORIZONTAL_MIN_LENGTH_PX = 20   # px floor, in case the row is ever narrower
                                                # than the margins (e.g. a very small detached
                                                # window)
    GUIDE_MARK_HORIZONTAL_COLOR = "#9A9A9A"    # fixed neutral grey, deliberately outside
                                                # gui/theme.py's warm palette (which has no
                                                # neutral grey token). Not user-configurable:
                                                # these ticks are meant to stay visually
                                                # constant regardless of theme or per-transcript
                                                # colors, receding into the background rather
                                                # than drawing attention.

    PERIPHERAL_CONTEXT_SIZE_RATIO = 0.5    # ribbon font size as a fraction of the word font size
    PERIPHERAL_CONTEXT_DIM = 0.55          # blend fraction toward the background (0 = full font colour, 1 = background)
    PERIPHERAL_CONTEXT_WORD_GAP_PX = 10    # gap between the current word and each flanking side
    PERIPHERAL_CONTEXT_TOP_MARGIN_PX = 8   # breathing space below the lowest guide-mark tip

    FIT_FLOOR_RATIO = 0.6          # auto-fit shrinks the rendered font no smaller than this
                                    # fraction of the chosen Word size; anything that still
                                    # overflows past the floor is the scrollbar's job (later)
    FIT_SIDE_MARGIN_PX = 8         # px kept clear on each side of the reading row, so a fitted
                                    # flash sits just inside the edges rather than flush to them
    FIT_WIDEST_CANDIDATES = 12     # how many of the longest chunks (by character length) to
                                    # measure in real pixels when finding the widest one
    SCROLL_UNIT_PX = 24            # how far one scrollbar "unit" (an arrow click or a wheel
                                    # notch) slides the flash; a trough click pans a full row

    CENTER_BUTTON_SIZE = 20        # px, the centre button is a small square, smaller than
                                    # the other controls
    CENTER_BUTTON_RADIUS = 4       # px, just enough corner curve to soften the square
    SPEAKER_TAG_SIZE_RATIO = 0.5       # name tag font size as a fraction of the word font size, the
                                        # same as the ribbon below the word
    SPEAKER_TAG_BOTTOM_MARGIN_PX = 8   # px between the tag and the highest point a guide mark reaches
    SPEAKER_TAG_MIN_TOP_PX = 4         # px the tag always keeps from the top edge of the reading row
    SPEAKER_TAG_CORNER_MARGIN_PX = 12  # how far the tag keeps from the top and right edges when it sits in the
                                        # top right corner, before display scaling
    SPEAKER_TAG_SIDE_MARGIN_PX = 12    # how far the tag keeps from the left and right edges of the row, before
                                        # display scaling. A name too long to fit between them is cut with "…"
    SPEAKER_FLASH_MS = 330             # how long a new speaker's flash lasts, about a third of a second
    SPEAKER_FLASH_WARMTH = 0.18        # how far the background moves toward the highlight colour
                                        # during the flash (0 is no change, 1 the highlight itself)
    CENTER_BUTTON_ICON_PX = 12     # px, the crosshair drawn inside it
    CENTER_BUTTON_MARGIN_PX = 6    # px, gap from the row's left edge and from the scrollbar
                                    # sitting just below it

    SPACING_MEASURE_SIZE_PX = 120  # px, the large size the spacing characters are measured at,
                                    # so Tk's whole-pixel widths turn into em values that are
                                    # accurate to well under 0.01 em
    SPACING_MEASURE_SAMPLE = "reading"  # the word the characters are measured between; seven
                                         # letters give six gaps to average over

    def __init__(self, master, on_position_changed=None, on_session_stats=None, on_progress=None):
        super().__init__(master, fg_color="transparent")
        self.session: ReaderSession | None = None
        self._after_id: str | None = None
        self._is_paused = False
        self._resume_rewind_enabled = False
        self._resume_rewind_words = 3
        self._scrub_pause_enabled = True
        # Peripheral context ribbon (dim words around the current one),
        # off by default
        self._peripheral_context_enabled = False
        self._peripheral_context_before = 1
        self._peripheral_context_after = 2
        # Letter spacing. _spacing_plan is what actually gets drawn: the gap
        # strings for the current level, worked out from how wide the gap
        # characters measure in this font. The widths (in em) are measured
        # once per font and kept in _gap_widths_em, keyed by the font they
        # came from, since neither the level nor the font size changes them.
        self._letter_spacing_level = 0
        self._spacing_plan: SpacingPlan = NO_SPACING
        self._gap_widths_em: dict | None = None
        self._gap_widths_font: tuple | None = None
        # Scrubber drag state (see scrub_move/scrub_end). _scrubbing is True
        # between the first move of a drag and its release; _scrub_was_playing
        # records whether reading was playing when that drag began, so
        # scrub_end knows whether to resume.
        self._scrubbing = False
        self._scrub_was_playing = False
        self._highlight_offset_px = 0
        self._guide_mark_horizontal_enabled = False
        self._guide_mark_length_ratio = self.GUIDE_MARK_LENGTH_RATIO
        self._guide_mark_thickness_px = self.GUIDE_MARK_THICKNESS
        # The current transcript's reading colours, kept so the context
        # ribbon can dim the font toward the background. Updated by
        # set_colors(); the defaults match the label defaults below.
        self._font_color = self.DEFAULT_FONT_COLOR
        self._highlight_color = self.DEFAULT_HIGHLIGHT_COLOR
        self._background_color = HEARTH_PAPER
        # Speaker cues: how they show and sound (see set_speaker_cue_options()),
        # the player that sounds them (set_chime_player()), and the pattern
        # each speaker of the current session gets.
        self._speaker_tag_enabled = True
        self._speaker_tag_position = SPEAKER_CUE_TAG_POSITIONS[0]
        self._speaker_flash_enabled = True
        self._speaker_sound = "off"
        self._speaker_style = CHIME_STYLES[0]
        self._chime_player = None
        self._chime_gap = ChimeGap()
        self._speaker_patterns: dict = {}
        self._flash_after_id: str | None = None
        self._flashing = False
        self._tag_shown = False
        self._tag_y = 0.0
        # The clock the chime gap reads, in milliseconds. Kept as an attribute
        # rather than calling time.monotonic() in place, so a test can hand in
        # its own.
        self._now_ms = lambda: time.monotonic() * 1000
        self.on_position_changed = on_position_changed
        self.on_session_stats = on_session_stats
        self.on_progress = on_progress

        # Per-session stats tracking: see load_session(),
        # finalize_session(), _start_active_span()/_end_active_span(),
        # and _advance(). words/active-seconds accumulate for whatever
        # session is currently loaded and are reset at the start of the
        # next load_session() call, right after being reported by
        # finalize_session(). _active_span_start is None whenever
        # nothing is actively playing right now (paused, finished, or no
        # session at all); while it's set, it's the time.monotonic()
        # moment the current unpaused stretch began.
        self._session_words_read = 0
        self._session_active_seconds = 0.0
        self._active_span_start: float | None = None

        # Anchor geometry from the most recent _position_word() call.
        # None until the row has been sized at least once. Guide marks
        # read these rather than recomputing, so they always match
        # exactly where the letter actually was last placed. _focus_width
        # is kept so a pan can re-place before/after around the focus
        # letter without re-measuring it (see _apply_pan()).
        self._anchor_x: float | None = None
        self._focus_y: float | None = None
        self._focus_half_height: float = 0
        self._focus_width: float = 0
        self._row_width: float = 0

        self.word_row = ctk.CTkFrame(self, fg_color="transparent")
        self.word_row.pack(fill="both", expand=True)
        self.word_row.bind("<Configure>", self._handle_row_resized)

        self.word_font = ctk.CTkFont(family=FONT_HEADING, size=self.DEFAULT_FONT_SIZE)

        # Positioned with .place() in _position_word(), not .pack();
        # see the class docstring for why.
        self.before_label = ctk.CTkLabel(self.word_row, text="", font=self.word_font, text_color=self.DEFAULT_FONT_COLOR)
        self.focus_label = ctk.CTkLabel(self.word_row, text="", font=self.word_font, text_color=self.DEFAULT_HIGHLIGHT_COLOR)
        self.after_label = ctk.CTkLabel(self.word_row, text="", font=self.word_font, text_color=self.DEFAULT_FONT_COLOR)

        # Auto-fit state. The chosen Word size is what the user set; the font is
        # rendered at a size <= it so the widest chunk still fits the reading
        # row. Only the render size ever changes, the chosen size is never
        # written back. _fit_widest is the (before, focus, after) of the widest
        # chunk and _fit_required_per_size its required width per unit of font
        # size; _fit_left_reach_per_size / _fit_right_reach_per_size are how far
        # that chunk reaches each side of the centre anchor, also per unit of
        # font size, which the scrollbar uses to size its travel. All are
        # recomputed only when the chunks change (a load or a re-group).
        # _fit_measure_label is an off-screen label used only to size a chunk in
        # real pixels (winfo_reqwidth); it is never placed, so it never disturbs
        # the three visible labels.
        self._chosen_font_size = self.DEFAULT_FONT_SIZE
        self._fit_widest: tuple[str, str, str] | None = None
        self._fit_required_per_size: float | None = None
        self._fit_left_reach_per_size: float | None = None
        self._fit_right_reach_per_size: float | None = None
        self._fit_measure_font = ctk.CTkFont(family=FONT_HEADING, size=self.DEFAULT_FONT_SIZE)
        self._fit_measure_label = ctk.CTkLabel(self.word_row, text="", font=self._fit_measure_font)

        # Horizontal pan. When the widest chunk still spills past the reading
        # row even after the font has been shrunk to its floor, this pixel
        # offset is added to the centre anchor so the flash can be slid left or
        # right to bring the hidden part into view. Reset to centred (0) on each
        # load. The scrollbar below drives it and is packed in only while a
        # flash actually overflows; its travel is sized to the widest chunk, so
        # a position set once comfortably holds for the whole session.
        self._pan_offset_px = 0.0
        self._scrollbar_visible = False
        # No colours of its own: it takes CustomTkinter's default grey, the
        # same one every other scrollbar in the app uses (the transcript list,
        # Settings, the dialogs), so they all look alike.
        self._scrollbar = ctk.CTkScrollbar(
            self, orientation="horizontal", command=self._handle_scroll,
            fg_color="transparent",
        )

        # A small button that snaps the flash back to centred. It floats over
        # the bottom-left corner of the reading row, just above the scrollbar,
        # and is shown and hidden together with the scrollbar (see
        # _update_scrollbar()). It is a child of this display rather than of
        # the row, so it is stacked above everything the row draws.
        self._center_button = ctk.CTkButton(
            self, text="", image=center_icon(self.CENTER_BUTTON_ICON_PX, COCOA_INK),
            width=self.CENTER_BUTTON_SIZE, height=self.CENTER_BUTTON_SIZE,
            corner_radius=self.CENTER_BUTTON_RADIUS,
            fg_color=EMBER_GLOW, hover_color=EMBER_GLOW_HOVER,
            command=self.center_pan,
        )

        # Not placed yet: _update_guide_marks() shows/positions them
        # only while a session is actively running.
        self.guide_mark_above = ctk.CTkFrame(
            self.word_row, width=self.GUIDE_MARK_THICKNESS, height=8,
            fg_color=self.DEFAULT_FONT_COLOR, corner_radius=0,
        )
        self.guide_mark_below = ctk.CTkFrame(
            self.word_row, width=self.GUIDE_MARK_THICKNESS, height=8,
            fg_color=self.DEFAULT_FONT_COLOR, corner_radius=0,
        )

        # Fixed-style horizontal ticks: a crosshair at the outer tip of
        # each vertical mark. Thickness and color are hardcoded constants
        # (see GUIDE_MARK_HORIZONTAL_* above); width is recomputed on
        # every resize/frame in _update_guide_marks() to track the
        # reading row's own width. The width given here is just a
        # placeholder until the first _update_guide_marks() call
        # reconfigures it.
        self.guide_line_above = ctk.CTkFrame(
            self.word_row, width=self.GUIDE_MARK_HORIZONTAL_MIN_LENGTH_PX, height=self.GUIDE_MARK_HORIZONTAL_THICKNESS_PX,
            fg_color=self.GUIDE_MARK_HORIZONTAL_COLOR, corner_radius=0,
        )
        self.guide_line_below = ctk.CTkFrame(
            self.word_row, width=self.GUIDE_MARK_HORIZONTAL_MIN_LENGTH_PX, height=self.GUIDE_MARK_HORIZONTAL_THICKNESS_PX,
            fg_color=self.GUIDE_MARK_HORIZONTAL_COLOR, corner_radius=0,
        )

        # Peripheral context ribbon labels: the current word centred under
        # the same anchor x as the focal word, flanked by dim previous and
        # upcoming words. Placed (or hidden) by _update_peripheral_context();
        # not shown at all until enabled. Uses a smaller font than the
        # reading word, sized as a fraction of it at update time.
        self.context_font = ctk.CTkFont(
            family=FONT_HEADING,
            size=max(8, round(self.DEFAULT_FONT_SIZE * self.PERIPHERAL_CONTEXT_SIZE_RATIO)),
        )
        self.context_before = ctk.CTkLabel(self.word_row, text="", font=self.context_font, text_color=self.DEFAULT_FONT_COLOR)
        self.context_current = ctk.CTkLabel(self.word_row, text="", font=self.context_font, text_color=self.DEFAULT_FONT_COLOR)
        self.context_after = ctk.CTkLabel(self.word_row, text="", font=self.context_font, text_color=self.DEFAULT_FONT_COLOR)

        # Cached ribbon placement from the last _update_peripheral_context(),
        # so a pan can slide the ribbon sideways by the same offset as the word
        # without re-measuring or re-drawing it. _ctx_side_offset is the gap
        # from the centred current word out to each flanking side.
        self._ctx_shown = False
        self._ctx_before_shown = False
        self._ctx_after_shown = False
        self._ctx_ribbon_y = 0.0
        self._ctx_side_offset = 0.0
        self.speaker_tag_font = ctk.CTkFont(
            family=FONT_HEADING,
            size=max(8, round(self.DEFAULT_FONT_SIZE * self.SPEAKER_TAG_SIZE_RATIO)),
        )
        self.speaker_tag = ctk.CTkLabel(self.word_row, text="", font=self.speaker_tag_font, text_color=self.DEFAULT_FONT_COLOR)
        # Cuts a name that is wider than the row (see _update_speaker_tag).
        # _speaker_fit_key is what the name was last fitted for, so that the
        # fitting is only done again when one of those has changed.
        self._speaker_name = FittedText(self.speaker_tag, "", room=self._speaker_name_room)
        self._speaker_fit_key = None

    def load_session(self, session: ReaderSession, start_paused: bool = False) -> None:
        self._cancel_pending()
        self.session = session
        self._is_paused = start_paused
        self._scrubbing = False
        self._session_words_read = 0
        self._session_active_seconds = 0.0
        self._active_span_start = None
        if not start_paused:
            self._start_active_span()
        self._pan_offset_px = 0.0
        self._end_speaker_flash()
        self._speaker_patterns = speaker_patterns(session.speaker_turns.speakers)
        self._prepare_chimes()
        self._recompute_fit_widest()
        self._apply_fit()
        self._update_scrollbar()
        self._show_current_frame()
        self._schedule_next()
        self._update_guide_marks()
        self._report_progress()

    def stop(self) -> None:
        self.finalize_session()
        self._cancel_pending()
        self._end_speaker_flash()
        self.session = None
        self._is_paused = False
        self._scrubbing = False
        self._update_guide_marks()
        # Session is gone, so the ribbon and the name tag (if they were
        # showing) must clear too.
        self._update_peripheral_context()
        self._update_speaker_tag()

    def destroy(self) -> None:
        # The next word, or the end of a flash, can still be waiting when the
        # window closes. The timer would otherwise fire on a widget that no
        # longer exists.
        self._cancel_pending()
        self._cancel_speaker_flash_timer()
        super().destroy()

    def finalize_session(self) -> None:
        """Report this session's accumulated words-read/active-time via
        on_session_stats (ultimately reaching
        core/transcript_store.py's add_session_stats(), through
        gui/app.py), then reset the per-session counters so a later
        call, whether from stop() below or from an external caller,
        never double-reports what's already been sent.

        Safe to call when nothing is loaded (self.session is None): a
        no-op, since Canvas.load_transcript() unconditionally calls
        stop() even before anything has ever been loaded. Also safe to
        call while a session is still actively playing: closes out
        whatever active span is currently open first (see
        _end_active_span()).

        This is split out from stop() specifically because gui/app.py's
        WM_DELETE_WINDOW close handler is the one real exit path that
        does not go through stop(), since quitting mid-read never
        explicitly stops playback first, the app is about to close
        anyway, so without a way to call just this part, closing the app
        while a transcript is actively running would silently lose that
        tail end of the session's stats."""
        if self.session is None:
            return
        self._end_active_span()
        if self.on_session_stats:
            self.on_session_stats(self._session_words_read, self._session_active_seconds)
        self._session_words_read = 0
        self._session_active_seconds = 0.0

    def toggle_pause(self) -> bool:
        if self.session is None or self.session.is_finished:
            return self._is_paused
        self._is_paused = not self._is_paused
        if self._is_paused:
            self._cancel_pending()
            self._end_active_span()
        else:
            # Resuming. If resume-rewind is on, step back a few words first
            # so reading re-enters with a little context rather than exactly
            # where it left off. seek() clamps at the first word, and the
            # top-of-method guard already ruled out a finished session, so
            # stepping back can never land past the end. The re-rendered
            # position is reported so the saved position matches where
            # reading actually resumed.
            if self._resume_rewind_enabled:
                self.session.seek(-self._resume_rewind_words)
                self._show_current_frame()
                self._report_position()
            self._schedule_next()
            self._start_active_span()
        self._update_guide_marks()
        return self._is_paused

    def restart(self) -> None:
        if self.session is None:
            return
        self._cancel_pending()
        self.session.reset()
        self._is_paused = False
        # restart() always leaves playback unpaused, whatever state it
        # was in before (playing, paused, or finished), so it always
        # needs an open active span afterward. _end_active_span() is a
        # no-op if one wasn't already open (the paused/finished cases);
        # for the already-playing case this is a same-instant close and
        # reopen, losing no real time.
        self._end_active_span()
        self._start_active_span()
        self._show_current_frame()
        self._report_position()
        self._schedule_next()
        self._update_guide_marks()

    def skip(self, delta: int, force_pause: bool = False) -> bool:
        if self.session is None:
            return self._is_paused
        self._cancel_pending()
        self.session.seek(delta)
        self._show_current_frame()
        self._report_position()
        if force_pause and not self._is_paused:
            # Only an actual not-paused -> paused transition needs the
            # active span closed: if it was already paused, skip()
            # forcing "paused" again isn't a new transition, and the
            # span (if any) is already closed. This bypasses
            # toggle_pause() entirely (force_pause sets _is_paused
            # directly), so it needs this same bookkeeping on its own.
            self._is_paused = True
            self._end_active_span()
        if not self._is_paused:
            self._schedule_next()
        self._update_guide_marks()
        return self._is_paused

    def scrub_move(self, index: int) -> bool:
        """Live scrub to an absolute word index while the user drags the
        progress bar. Playback is held for the whole drag: the first move
        remembers whether reading was playing and closes the active span,
        and every move cancels any pending advance and shows the landed
        word, so the reader never advances under the moving thumb. The new
        position is reported so it's saved. Always returns paused (True)
        while dragging; scrub_end() decides the final state on release.
        Safe to call many times per drag."""
        if self.session is None:
            return self._is_paused
        if not self._scrubbing:
            self._scrubbing = True
            self._scrub_was_playing = not self._is_paused
            if not self._is_paused:
                self._is_paused = True
                self._end_active_span()
        self._cancel_pending()
        self.session.seek_to(index)
        self._show_current_frame()
        self._report_position()
        self._update_guide_marks()
        return self._is_paused

    def scrub_end(self) -> bool:
        """Called when the user lets go of the progress bar. If the
        "pause after scrubbing" setting is on, or reading wasn't playing
        when the drag began, it stays paused on the landed word; otherwise
        it resumes playing from there. A release with no preceding move
        (self._scrubbing still False, e.g. a click that didn't change the
        value) is a no-op. Returns the resulting paused state so the
        caller can sync its toolbar's play/pause button."""
        if self.session is None or not self._scrubbing:
            return self._is_paused
        self._scrubbing = False
        if self._scrub_pause_enabled or not self._scrub_was_playing or self.session.is_finished:
            self._is_paused = True
        else:
            self._is_paused = False
            self._start_active_span()
            self._schedule_next()
        self._update_guide_marks()
        return self._is_paused

    def jump_to(self, index: int) -> bool:
        """Jump the reader to an absolute word index and land paused there,
        used by bookmarks. Mirrors how a scrub release that pauses behaves:
        any pending advance is cancelled, the active-time span is closed if
        reading was playing, and the landed word is shown and its position
        reported. Returns the resulting paused state (always True) so the
        caller can sync its toolbar and persist the pause, the same shape
        as skip() and scrub_end()."""
        if self.session is None:
            return self._is_paused
        self._cancel_pending()
        if not self._is_paused:
            self._is_paused = True
            self._end_active_span()
        self.session.seek_to(index)
        self._show_current_frame()
        self._report_position()
        self._update_guide_marks()
        return self._is_paused

    def current_bookmark_target(self) -> tuple[int, str] | None:
        """The current word's index and a short snippet of the words around
        it, for creating a bookmark at the reader's current position.
        Returns None when there's no live word to bookmark (no session
        loaded, or the session has finished). The snippet reuses
        ReaderSession.peripheral_context(), the same surrounding-words
        helper the context ribbon uses."""
        if self.session is None or self.session.is_finished:
            return None
        context = self.session.peripheral_context(3, 3)
        snippet = " ".join([*context.before, context.current or "", *context.after]).strip()
        return self.session.index, snippet

    def set_wpm(self, wpm: int) -> None:
        if self.session:
            self.session.set_wpm(wpm)
            self._report_progress()  # a faster/slower rate changes the time remaining

    def set_length_pacing_enabled(self, enabled: bool) -> None:
        if self.session:
            self.session.set_length_pacing_enabled(enabled)
            self._report_progress()  # switches which estimate table is used

    def set_warm_up_enabled(self, enabled: bool) -> None:
        if self.session:
            self.session.set_warm_up_enabled(enabled)

    def set_chunking(self, enabled: bool, size: int, mode: str | None = None, char_target: int | None = None) -> None:
        """Re-group the current session with new chunking settings and refresh
        what's on screen, without restarting the session or disturbing its
        stats, pause state or word position. The session snaps the word index
        to its new chunk's start (see ReaderSession.set_chunking), so reading
        continues from the same place, just grouped differently, and the
        snapped position is reported so it's saved. While actually playing, the
        pending advance is cancelled and rescheduled against the new chunk's
        dwell, so a change made mid-flight takes effect from the current chunk
        forward; while paused, finished or mid-scrub the timing is left alone
        and the normal resume/scrub-end path picks up the new grouping.

        enabled and size always apply. mode and char_target are optional and
        passed straight through to ReaderSession.set_chunking, which keeps the
        session's current values when they are None, so the footer's two-arg
        call leaves the mode and adaptive width untouched while the
        Configure-chunking dialog passes them to switch mode or width. A no-op
        when no session is loaded."""
        if self.session is None:
            return
        self.session.set_chunking(enabled, size, mode, char_target)
        self._recompute_fit_widest()
        self._apply_fit()
        self._update_scrollbar()
        self._show_current_frame()
        self._report_position()
        if self._is_running() and not self._scrubbing:
            self._cancel_pending()
            self._schedule_next()
        self._update_guide_marks()

    def set_speaker_cues(self, enabled: bool, custom: dict[str, str] | None = None) -> None:
        """Turn Speaker cues on or off for the current session, or give it a
        different speaker list, without restarting it: the same as
        set_chunking() does for chunking. The session works the turns out
        again and may re-group its chunks (a chunk never crosses into a new
        speaker), so the fit, the frame and the position are refreshed the same
        way, and the pending advance is rescheduled while actually playing. A
        no-op when no session is loaded."""
        if self.session is None:
            return
        self.session.set_speaker_cues(enabled, custom)
        self._end_speaker_flash()
        self._speaker_patterns = speaker_patterns(self.session.speaker_turns.speakers)
        self._prepare_chimes()
        self._recompute_fit_widest()
        self._apply_fit()
        self._update_scrollbar()
        self._show_current_frame()
        self._report_position()
        if self._is_running() and not self._scrubbing:
            self._cancel_pending()
            self._schedule_next()
        self._update_guide_marks()

    def set_speaker_cue_options(
        self, name_tag: bool, flash: bool, sound: str, style: str, tag_position: str = SPEAKER_CUE_TAG_POSITIONS[0],
    ) -> None:
        """How Speaker cues show and sound: whether the name tag is shown and
        where (one of core/settings_store.py's SPEAKER_CUE_TAG_POSITIONS;
        anything else means above the word), whether a new speaker flashes,
        which chime plays (one of SPEAKER_CUE_SOUNDS there) and in which style
        (one of core/chime.py's CHIME_STYLES; anything else means the default).
        Applies at once, including to a flash already under way. Whether there
        are speaker cues at all is the session's (see set_speaker_cues())."""
        self._speaker_tag_enabled = name_tag
        self._speaker_tag_position = (
            tag_position if tag_position in SPEAKER_CUE_TAG_POSITIONS else SPEAKER_CUE_TAG_POSITIONS[0]
        )
        self._speaker_flash_enabled = flash
        self._speaker_sound = sound
        self._speaker_style = style if style in CHIME_STYLES else CHIME_STYLES[0]
        if not flash:
            self._end_speaker_flash()
        self._prepare_chimes()
        self._update_speaker_tag()

    def set_chime_player(self, player) -> None:
        """The chime player the app shares between its readers (see
        gui/chime_player.py), or None for no sound at all."""
        self._chime_player = player
        self._prepare_chimes()

    def set_resume_rewind(self, enabled: bool, words: int) -> None:
        """Whether resuming from a pause first steps back `words` words for
        re-entry context, and by how many. Read at resume time in
        toggle_pause(); nothing changes about the currently displayed word
        until the next resume."""
        self._resume_rewind_enabled = enabled
        self._resume_rewind_words = words

    def set_scrub_pause(self, enabled: bool) -> None:
        """Whether releasing the progress scrubber pauses reading (on) or
        keeps its prior play state (off). Read at release time in
        scrub_end(); nothing changes about the current word until the next
        scrub is released."""
        self._scrub_pause_enabled = enabled

    def set_peripheral_context(self, enabled: bool, before: int = 1, after: int = 2) -> None:
        """Show or hide the peripheral context ribbon and set how many
        words flank the current one. Off by default. Read live: the ribbon
        redraws immediately, so this can be called any time, whether or not
        a session is loaded. Counts are clamped to >= 0."""
        self._peripheral_context_enabled = enabled
        self._peripheral_context_before = max(0, before)
        self._peripheral_context_after = max(0, after)
        self._update_peripheral_context()

    @property
    def letter_spacing_level(self) -> int:
        return self._letter_spacing_level

    def set_letter_spacing(self, level: int) -> None:
        """Set how much room goes between the letters of the flashing word:
        0 is Off, up to the top level in core/letter_spacing.py. A value that
        isn't a valid level is pulled to the nearest one (or to Off).

        Applied live, with nothing about the session touched: the position, the
        pause state and the timing all stay as they are, and only the drawn text
        and the fit change. The widest chunk is measured again, because the same
        words now need more room and so may be drawn a little smaller, or pan
        sooner. Can be called any time, before a session is loaded too, and the
        level is used from the first word. Asking for the level that is already
        set does nothing."""
        level = clamp_level(level)
        if level == self._letter_spacing_level:
            return
        self._letter_spacing_level = level
        self._spacing_plan = self._build_spacing_plan(level)
        if self.session is None:
            return
        self._recompute_fit_widest()
        self._apply_fit()
        self._update_scrollbar()
        self._show_current_frame()
        self._update_guide_marks()

    def _build_spacing_plan(self, level: int) -> SpacingPlan:
        """The gap strings for a level in the font on screen. Off needs no
        measuring at all. For the other levels the gap characters are measured
        the first time they are needed and reused after that."""
        if level == 0:
            return NO_SPACING
        font_key = (self.word_font.cget("family"), self.word_font.cget("weight"))
        if self._gap_widths_em is None or self._gap_widths_font != font_key:
            self._gap_widths_em = self._measure_gap_widths_em()
            self._gap_widths_font = font_key
        return build_plan(level, self._gap_widths_em)

    def _measure_gap_widths_em(self) -> dict:
        """How wide a plain space and each of the gap characters is in this
        font, in em (a fraction of the font size), keyed by character.

        Most fonts have no glyph of their own for the thin spaces, so Windows
        draws them from another font and how wide they come out differs from
        font to font and from machine to machine. That is why they are measured
        here, rather than assumed. Each one is measured by putting it between
        the letters of a sample word and comparing with the plain word, the way
        a letter gap is really used, at a large size so the whole-pixel widths
        Tk reports are accurate. This measures with a throwaway font of the same
        family, not the label's own font, so the display's DPI scaling and the
        font's current size don't come into it: the answer is a ratio."""
        measure_font = tkfont.Font(
            root=self, family=self.word_font.cget("family"), weight=self.word_font.cget("weight"),
            size=-self.SPACING_MEASURE_SIZE_PX,
        )
        sample = self.SPACING_MEASURE_SAMPLE
        plain = measure_font.measure(sample)
        gaps = len(sample) - 1
        widths = {}
        for char in (PLAIN_SPACE, *GAP_UNIT_CHARS):
            spaced = measure_font.measure(char.join(sample))
            widths[char] = (spaced - plain) / gaps / self.SPACING_MEASURE_SIZE_PX
        return widths

    def set_colors(self, font_color: str, highlight_color: str, background_color: str) -> None:
        # A flash under way ends here, so it never leaves the old background
        # behind once the new one is painted.
        self._end_speaker_flash()
        self._font_color = font_color
        self._highlight_color = highlight_color
        self._background_color = background_color
        self.configure(fg_color=background_color)
        self.word_row.configure(fg_color=background_color)
        # The button's rounded corners are painted in this colour, so they blend
        # into the reading background rather than showing as small tinted notches.
        self._center_button.configure(bg_color=background_color)
        self.before_label.configure(text_color=font_color)
        self.after_label.configure(text_color=font_color)
        self.focus_label.configure(text_color=highlight_color)
        # Vertical guide marks are not touched here: their color is a
        # flat global value from Settings (see set_guide_mark_color()),
        # independent of the current transcript's font color, same as
        # the horizontal ticks are independent via a fixed constant.
        # The ribbon does follow the reading colours, dimmed, so refresh it.
        # The name tag is dimmed the same way.
        self._update_peripheral_context()
        self._update_speaker_tag()

    def set_font_size(self, size: int) -> None:
        """Set the chosen Word size. The font is then rendered at the fitted
        size (never larger than this), so a wide chunk still fits the reading
        row; the chosen size is only stored here, never read back as the display
        size. The chunks are unchanged, so only the render size is re-derived,
        not the widest chunk."""
        self._chosen_font_size = size
        self._apply_fit()
        self._update_scrollbar()
        self._position_word()
        self._update_guide_marks()

    def set_highlight_offset(self, offset_px: int) -> None:
        """Shift only the highlighted (focus) letter vertically, relative
        to before/after which stay at the row's normal vertical center.
        Positive = up, negative = down, 0 = default.

        Guide marks track this too: their gap is measured from the
        letter's actual current top/bottom edge, so they keep a constant
        clearance from wherever the letter ends up rather than staying
        fixed at the un-offset center."""
        self._highlight_offset_px = offset_px
        self._position_word()
        self._update_guide_marks()

    def set_guide_mark_horizontal_enabled(self, enabled: bool) -> None:
        """Show/hide the horizontal crosshair ticks. This is the only
        configurable property they have. Thickness and color are
        fixed constants, and length is a constant derived from the
        reading row's own width (see GUIDE_MARK_HORIZONTAL_* and
        _guide_mark_horizontal_length())."""
        self._guide_mark_horizontal_enabled = enabled
        self._update_guide_marks()

    def set_guide_mark_thickness(self, thickness_px: int) -> None:
        """Width of the two vertical guide marks (above/below the
        highlighted letter). Stored and applied in _update_guide_marks()
        as an even physical-pixel width, rather than configured directly
        here, because a thin logical width scales to a fragile ~2px value
        that Tk fails to paint at fractional DPI such as 125%."""
        self._guide_mark_thickness_px = thickness_px
        self._update_guide_marks()

    def set_guide_mark_length_percent(self, percent: int) -> None:
        """Length of the two vertical guide marks, as a percentage of
        the current word-size font (e.g. 35 means 0.35 * font size).
        Kept as a ratio rather than a fixed px value unlike the
        horizontal ticks, which are deliberately fixed-style and
        window-relative, the vertical marks anchor the eye to the
        letter itself, so they're meant to keep growing and shrinking
        together with the Word Size setting."""
        self._guide_mark_length_ratio = percent / 100
        self._update_guide_marks()
        # The ribbon sits below the tips of the marks, so it moves with them.
        self._update_peripheral_context()

    def set_guide_mark_color(self, color: str) -> None:
        """Color of the two vertical guide marks (above/below the
        highlighted letter). A flat global value from Settings: unlike
        before/after text and the highlight letter, these marks no
        longer follow the current transcript's font color (see
        set_colors())."""
        self.guide_mark_above.configure(fg_color=color)
        self.guide_mark_below.configure(fg_color=color)

    # Auto-fit: shrink the displayed font so the widest chunk fits the row,
    # without changing the chosen Word size.

    def _apply_fit(self) -> None:
        """Set the font's rendered size to the fitted size for the reading
        row's current width. Render-only: it changes what's on screen, never
        the chosen Word size. Cheap enough to call on every resize, since it
        reuses the widest-chunk measurement cached by _recompute_fit_widest()."""
        self.word_font.configure(size=self._fit_render_size())

    def _fit_render_size(self) -> int:
        """The size to actually render at: the chosen Word size when the widest
        chunk already fits, otherwise the largest size that does fit, down to
        the floor (FIT_FLOOR_RATIO of the chosen size). Falls back to the chosen
        size when there is nothing measured yet or the row has not been sized.
        The widest chunk's required width grows with the font size, so the
        stored width-per-size scales it: the size that just fits is
        usable_width / required_per_size."""
        chosen = self._chosen_font_size
        per_size = self._fit_required_per_size
        if per_size is None or per_size <= 0:
            return chosen
        usable = self.word_row.winfo_width() - 2 * self.FIT_SIDE_MARGIN_PX
        if usable <= 1:
            return chosen  # row not sized yet; the resize handler refits later
        floor = max(8, round(chosen * self.FIT_FLOOR_RATIO))
        fit = int(usable / per_size)
        return max(floor, min(chosen, fit))

    def _recompute_fit_widest(self) -> None:
        """Find the chunk that needs the most horizontal room and remember how
        wide it is per unit of font size, so _fit_render_size() can size the
        font to it. Done only when the chunks change (a load or a re-group),
        not on a resize or a plain size nudge. Character length is a close but
        imperfect stand-in for rendered width (wide and narrow letters differ),
        so this shortlists the longest chunks by characters and then measures
        those few in real pixels, keeping the widest. The measuring is done on
        the text as it will be drawn, with the letter spacing already in it, so
        a wider setting is reflected in the fit; the shortlist itself still goes
        by the plain character count, which the spacing scales evenly."""
        self._fit_widest = None
        self._fit_required_per_size = None
        self._fit_left_reach_per_size = None
        self._fit_right_reach_per_size = None
        if self.session is None:
            return
        texts = self.session.chunk_texts()
        if not texts:
            return
        candidates = sorted(texts, key=lambda t: max(len(t[0]), len(t[2])), reverse=True)
        widest = None
        widest_reaches = (0.0, 0.0)
        widest_width = -1.0
        for before, focus, after in candidates[:self.FIT_WIDEST_CANDIDATES]:
            before, focus, after = space_chunk(before, focus, after, self._spacing_plan)
            left_reach, right_reach = self._measure_reaches(self._chosen_font_size, before, focus, after)
            width = 2 * max(left_reach, right_reach)
            if width > widest_width:
                widest_width = width
                widest = (before, focus, after)
                widest_reaches = (left_reach, right_reach)
        if widest is None or self._chosen_font_size <= 0:
            return
        self._fit_widest = widest
        self._fit_required_per_size = widest_width / self._chosen_font_size
        self._fit_left_reach_per_size = widest_reaches[0] / self._chosen_font_size
        self._fit_right_reach_per_size = widest_reaches[1] / self._chosen_font_size

    def _measure_reaches(self, size: int, before: str, focus: str, after: str) -> tuple[float, float]:
        """How far a chunk reaches left and right of the centre anchor at a given
        font size, in real pixels. The flash is centred on the ORP letter, not on
        the chunk's middle, so the left reach is the before part plus half the
        focus letter and the right reach is the trailing after part plus half the
        focus letter. The reading row must hold twice the larger of the two, and
        each side's reach is what the scrollbar needs to know its overflow. Each
        part is measured on its own off-screen label, the same way the three
        visible labels are sized, so the measurement matches what gets drawn."""
        self._fit_measure_font.configure(size=size)
        widths = []
        for text in (before, focus, after):
            self._fit_measure_label.configure(text=text)
            self._fit_measure_label.update_idletasks()
            widths.append(self._fit_measure_label.winfo_reqwidth())
        before_w, focus_w, after_w = widths
        return before_w + focus_w / 2, after_w + focus_w / 2

    # Horizontal scroll: a bottom scrollbar that pans the flash sideways when
    # the widest chunk still overflows the row after the font has been fitted.

    def _widest_reaches(self) -> tuple[float, float]:
        """How far the widest chunk reaches left and right of the centre anchor
        at the current render size, in real pixels. Scaled from the per-size
        reaches cached by _recompute_fit_widest(), so it is pure arithmetic with
        no measuring, cheap to call on every resize. Returns (0, 0) when there
        is no widest chunk yet."""
        left_per = self._fit_left_reach_per_size
        right_per = self._fit_right_reach_per_size
        if left_per is None or right_per is None:
            return 0.0, 0.0
        size = self.word_font.cget("size")
        return left_per * size, right_per * size

    def _pan_overflows(self) -> tuple[float, float, float]:
        """The (overflow_left, overflow_right, viewport) that drive the pan: how
        far the widest chunk spills past each edge of the reading row at the
        current render size, and the row's usable width. Both overflows are 0
        when the widest chunk fits, which is the usual case once the font has
        been fitted; they go positive only when even the floor size still leaves
        the chunk wider than the row."""
        usable = self.word_row.winfo_width() - 2 * self.FIT_SIDE_MARGIN_PX
        if usable <= 1:
            return 0.0, 0.0, 0.0
        left_reach, right_reach = self._widest_reaches()
        half = usable / 2
        return max(0.0, left_reach - half), max(0.0, right_reach - half), usable

    def _update_scrollbar(self) -> None:
        """Show the horizontal scrollbar only while the widest chunk still spills
        past the reading row after fitting, size its thumb to how much overflows,
        and keep the pan offset clamped to what there is to reveal. When nothing
        overflows the pan is reset to centred and the scrollbar is removed, so it
        never lingers once a narrower grouping or a smaller font makes everything
        fit again. The centre button appears and disappears with the scrollbar,
        since there is nothing to centre while the flash fits."""
        overflow_left, overflow_right, usable = self._pan_overflows()
        if overflow_left + overflow_right <= 0:
            self._pan_offset_px = 0.0
            if self._scrollbar_visible:
                self._scrollbar.pack_forget()
                self._center_button.place_forget()
                self._scrollbar_visible = False
            return
        self._pan_offset_px = clamp_pan(self._pan_offset_px, overflow_left, overflow_right)
        first, last = scrollbar_fractions(usable, overflow_left, overflow_right, self._pan_offset_px)
        self._scrollbar.set(first, last)
        if not self._scrollbar_visible:
            self._scrollbar.pack(side="bottom", fill="x", before=self.word_row)
            # Anchored to the row's bottom-left corner, which sits directly above
            # the scrollbar, so the button always rides just over it.
            self._center_button.place(
                in_=self.word_row, relx=0.0, rely=1.0,
                x=self.CENTER_BUTTON_MARGIN_PX, y=-self.CENTER_BUTTON_MARGIN_PX, anchor="sw",
            )
            self._scrollbar_visible = True

    def _handle_scroll(self, *args) -> None:
        """The scrollbar's Tk command. A drag sends ("moveto", fraction); an
        arrow or trough click sends ("scroll", amount, "units"|"pages"). Both
        become a new pan offset that slides the flash and re-syncs the thumb.
        Scrolling right (a positive amount) reveals content that spilled off the
        right, which is a leftward slide of the flash, i.e. a more negative pan."""
        overflow_left, overflow_right, usable = self._pan_overflows()
        if overflow_left + overflow_right <= 0:
            return
        if args and args[0] == "moveto":
            self._pan_offset_px = pan_from_fraction(float(args[1]), usable, overflow_left, overflow_right)
        elif args and args[0] == "scroll":
            amount = int(args[1])
            what = args[2] if len(args) > 2 else "units"
            step = usable if what == "pages" else self.SCROLL_UNIT_PX
            self._pan_offset_px = clamp_pan(self._pan_offset_px - amount * step, overflow_left, overflow_right)
        else:
            return
        self._apply_pan()
        self._update_scrollbar()

    def center_pan(self) -> None:
        """Snap the flash back to the centred position, as if the scrollbar had
        been dragged to the middle of its travel. Used by the centre button and
        the C shortcut. A no-op when the flash is already centred, which is also
        the case whenever nothing overflows. Centring brings the guide marks
        back (they are hidden only while panned) and re-syncs the thumb."""
        if self._pan_offset_px == 0:
            return
        self._pan_offset_px = 0.0
        self._apply_pan()
        self._update_scrollbar()

    def _apply_pan(self) -> None:
        """Slide the current flash (and the context ribbon under it) to the
        current pan offset, re-placing them at the new x without re-measuring or
        re-sizing anything. The guide marks are not slid: they bracket the fixed
        centre eye point, so a pan hides them instead (see _update_guide_marks()).

        A pan changes only the horizontal anchor, not the text or the font, so
        every size from the last full layout still holds: this just moves what
        is already on screen. It deliberately avoids the update_idletasks()
        reflow that the full layout does on every call, which is what made a drag
        flicker the words. Falls back to a full layout if one has not run yet
        (the row was never sized), and does nothing for the short "(finished)"
        message, which never overflows and so is never panned."""
        if self.session is None or self.session.is_finished:
            return
        if self._anchor_x is None:
            self._position_word()
            self._update_guide_marks()
            return
        # winfo_width()/winfo_height() are read without an update_idletasks()
        # flush: the window is not resizing during a pan, so the last reported
        # size is current and reading it forces no redraw.
        row_width = self.word_row.winfo_width()
        row_height = self.word_row.winfo_height()
        if row_width <= 1 or row_height <= 1:
            return
        center_y = row_height / 2
        focus_y = center_y - self._highlight_offset_px
        anchor_x = row_width / 2 + self._pan_offset_px

        self._place_physical(self.before_label, x=anchor_x - self._focus_width / 2, y=center_y, anchor="e")
        self._place_physical(self.focus_label, x=anchor_x, y=focus_y, anchor="center")
        self._place_physical(self.after_label, x=anchor_x + self._focus_width / 2, y=center_y, anchor="w")
        self._anchor_x = anchor_x
        self._focus_y = focus_y
        self._row_width = row_width

        # The guide marks stay put at the centre eye point rather than following
        # the pan: _update_guide_marks() hides them while panned (pan != 0) and
        # restores them when the pan returns to 0. This is also what keeps the
        # solid mark frames from leaving ghost trails along the drag. While
        # panned this is just a cheap set of place_forget() calls.
        self._update_guide_marks()

        # The ribbon, if shown, slides by the same offset, using the width it
        # was last measured at.
        if self._ctx_shown:
            self._place_physical(self.context_current, x=anchor_x, y=self._ctx_ribbon_y, anchor="center")
            if self._ctx_before_shown:
                self._place_physical(self.context_before, x=anchor_x - self._ctx_side_offset, y=self._ctx_ribbon_y, anchor="e")
            if self._ctx_after_shown:
                self._place_physical(self.context_after, x=anchor_x + self._ctx_side_offset, y=self._ctx_ribbon_y, anchor="w")

        # So does the name tag, at the height it was last placed at, when it
        # sits above the word. In the top right corner it stays where it is.
        if self._tag_shown and self._speaker_tag_position == "above":
            self._place_physical(self.speaker_tag, x=anchor_x, y=self._tag_y, anchor="center")

    def _show_current_frame(self) -> None:
        if self.session is None:
            return
        if self.session.is_finished:
            self.before_label.configure(text="(finished)")
            self.focus_label.configure(text="")
            self.after_label.configure(text="")
        else:
            # The chunk currently on screen, assembled the one shared way (see
            # core.reader.assemble_chunk_text): with chunking off this is a
            # single word, and in a chunk only the first word keeps its ORP
            # split and anchored highlight while the rest trail to its right in
            # the after-label. Using the same assembler the font-fit measures
            # keeps the drawn chunk and the measured chunk identical. The letter
            # spacing goes in last, around the focus letter and never into it, and
            # the fit applies it to the very same text.
            before, focus, after = space_chunk(
                *assemble_chunk_text(self.session.current_chunk()), self._spacing_plan,
            )
            self.before_label.configure(text=before)
            self.focus_label.configure(text=focus)
            self.after_label.configure(text=after)
        self._position_word()

    def _place_physical(self, widget, *, x, y, anchor) -> None:
        """place() a child of word_row at a position expressed in real
        on-screen pixels: the same space winfo_width()/winfo_height()
        report, which is what all our anchor math is computed in.

        CustomTkinter's CTkBaseClass.place() silently multiplies x/y by
        the widget's DPI scaling factor before handing them to real
        Tkinter (see customtkinter's ctk_base_class.py place() and
        scaling_base_class.py's _apply_argument_scaling()). Since our
        x/y here are already real physical pixels (derived from
        winfo_width()/winfo_reqwidth(), which report post-scaling
        sizes), passing them to .place() directly gets them scaled a
        second time, which on a 200%-scaled display pushes every word
        roughly twice as far right/down as intended, off the visible
        edge.

        Dividing by that same factor here via CTk's own
        _reverse_widget_scaling() (the exact inverse it uses internally)
        cancels the doubling out, so the widget lands at the physical
        position we actually computed. Every place() call in this file
        must go through this method: calling .place(x=, y=) directly on
        a child of word_row will reintroduce this bug on any
        non-100%-scaled display.
        """
        widget.place(
            x=self._reverse_widget_scaling(x),
            y=self._reverse_widget_scaling(y),
            anchor=anchor,
        )

    def _configure_physical_height(self, widget, height) -> None:
        """Height counterpart to _configure_physical_width: sets a CTk
        widget's height in real physical pixels, cancelling CTk's DPI
        auto-scaling the same way. Used for the horizontal ticks' thickness,
        which otherwise scales to a fragile ~2px value that Tk fails to paint
        at fractional DPI such as 125%."""
        widget.configure(height=self._reverse_widget_scaling(height))

    def _configure_physical_width(self, widget, width) -> None:
        """configure(width=...) on a CTk widget applies the exact same
        DPI auto-scaling that _place_physical() above has to cancel for
        x/y: setting width=1412 (a physical-pixel value, computed from
        winfo_width()) renders an actual on-screen width of 2824, exactly
        double, on a 200%-scaled display. Dividing by the same factor
        here cancels that out, the same way _place_physical does for
        position. Use this instead of widget.configure(width=) directly
        whenever the width being set was computed from
        winfo_width()/winfo_reqwidth() (i.e. is already physical) rather
        than being a plain logical constant like GUIDE_MARK_THICKNESS.
        """
        widget.configure(width=self._reverse_widget_scaling(width))

    def _position_word(self) -> None:
        """Places before/focus/after so the focus letter's horizontal
        center always lands at the row's fixed center x. Recomputed on
        every frame, since both the word's text and the font size can
        change the letter's rendered width, and on resize."""
        self.word_row.update_idletasks()
        row_width = self.word_row.winfo_width()
        row_height = self.word_row.winfo_height()
        if row_width <= 1 or row_height <= 1:
            return  # not yet mapped/sized, nothing sensible to compute

        center_x = row_width / 2
        center_y = row_height / 2
        # Positive offset = up = smaller y.
        focus_y = center_y - self._highlight_offset_px

        if self.session is not None and self.session.is_finished:
            # No ORP letter to anchor around here: before_label holds
            # the whole "(finished)" message with focus/after emptied.
            # The normal anchor="e" placement below assumes an actual
            # focus_width to butt up against; with that width near 0 it
            # left the message sitting to the left of center instead of
            # centered on it. Center it directly instead. The pan offset
            # is deliberately not applied: "(finished)" is short and never
            # overflows, so it stays on the centre line rather than sliding
            # with a pan left over from the last wide chunk.
            self.focus_label.place_forget()
            self.after_label.place_forget()
            self._place_physical(self.before_label, x=center_x, y=center_y, anchor="center")
            self._anchor_x = center_x
            self._focus_y = focus_y
            self._focus_half_height = 0
            self._row_width = row_width
            # Finished: peripheral_context has no current word, so this
            # clears the ribbon, and there's no speaker, so the name tag too.
            self._update_peripheral_context()
            self._update_speaker_tag()
            return

        # The live flash is anchored at the row centre plus the current pan, so
        # a chunk too wide for the row can be slid sideways into view. The pan
        # is 0 (centred) unless the widest chunk overflows and the user has
        # dragged the scrollbar; see _update_scrollbar().
        anchor_x = center_x + self._pan_offset_px
        focus_width = self.focus_label.winfo_reqwidth()
        focus_height = self.focus_label.winfo_reqheight()

        self._place_physical(self.before_label, x=anchor_x - focus_width / 2, y=center_y, anchor="e")
        self._place_physical(self.focus_label, x=anchor_x, y=focus_y, anchor="center")
        self._place_physical(self.after_label, x=anchor_x + focus_width / 2, y=center_y, anchor="w")

        self._anchor_x = anchor_x
        self._focus_y = focus_y
        self._focus_half_height = focus_height / 2
        self._focus_width = focus_width
        self._row_width = row_width

        # Redraw the context ribbon against the freshly placed word. This
        # single call at the end of _position_word() covers every case
        # that moves or re-renders the word (load, advance, skip, scrub,
        # restart, resume-rewind, resize, font size, highlight offset),
        # since they all route through here. The name tag rides along the
        # same way.
        self._update_peripheral_context()
        self._update_speaker_tag()

    def _update_guide_marks(self) -> None:
        # Hidden whenever there is no live anchor, and also whenever the flash is
        # panned off centre. The marks bracket the one fixed centre eye point, so
        # off centre they have nothing to bracket; and because they are solid
        # canvas-backed frames, sliding them sideways leaves uncleared ghost
        # copies along the drag (the vacated pixels are not always repainted).
        # Hiding them while panned sidesteps both. They reappear the moment the
        # pan returns to centred.
        if not self._is_running() or self._anchor_x is None or self._pan_offset_px != 0:
            self.guide_mark_above.place_forget()
            self.guide_mark_below.place_forget()
            self.guide_line_above.place_forget()
            self.guide_line_below.place_forget()
            return

        length = self._guide_mark_length()
        gap = self.GUIDE_MARK_MIN_GAP_PX
        # Width is set as an even physical-pixel value with a floor, not a
        # plain logical configure(width=). The default thickness of 2 scales
        # to about 2 physical px at 125% DPI, which Tk's canvas fails to paint
        # (the marks vanish), while 150% lands on ~3px and shows. The draw
        # engine also floors width to an even number, so the floor is kept
        # even. The horizontal ticks already size themselves physically for
        # the same reason.
        scale = self._get_widget_scaling()
        mark_width = max(4, round(self._guide_mark_thickness_px * scale / 2) * 2)
        self._configure_physical_width(self.guide_mark_above, mark_width)
        self._configure_physical_width(self.guide_mark_below, mark_width)
        self.guide_mark_above.configure(height=length)
        self.guide_mark_below.configure(height=length)

        # Inner edge = nearest the letter, where each vertical mark
        # starts. Outer edge = its far tip, where the matching
        # horizontal tick sits, forming a crosshair.
        inner_top_y = self._focus_y - self._focus_half_height - gap
        inner_bottom_y = self._focus_y + self._focus_half_height + gap
        # The vertical marks render at length * scale physical px tall (their
        # height is a logical value CTk scales up), so the tick that caps each
        # one must sit length * scale away, not an unscaled length, or on a
        # scaled display it lands partway down the mark instead of at the tip.
        outer_top_y = inner_top_y - length * scale
        outer_bottom_y = inner_bottom_y + length * scale

        self._place_physical(self.guide_mark_above, x=self._anchor_x, y=inner_top_y, anchor="s")
        self._place_physical(self.guide_mark_below, x=self._anchor_x, y=inner_bottom_y, anchor="n")

        if self._guide_mark_horizontal_enabled:
            horizontal_length = self._guide_mark_horizontal_length()
            # Thickness gets the same even physical-pixel floor the vertical
            # marks' width does: a 2px-tall tick scales to a fragile value that
            # Tk fails to paint at 125% DPI (the ticks vanish into the
            # background), so it's forced to an even physical height of 4.
            tick_thickness = max(4, round(self.GUIDE_MARK_HORIZONTAL_THICKNESS_PX * scale / 2) * 2)
            self._configure_physical_width(self.guide_line_above, horizontal_length)
            self._configure_physical_width(self.guide_line_below, horizontal_length)
            self._configure_physical_height(self.guide_line_above, tick_thickness)
            self._configure_physical_height(self.guide_line_below, tick_thickness)
            self._place_physical(self.guide_line_above, x=self._anchor_x, y=outer_top_y, anchor="center")
            self._place_physical(self.guide_line_below, x=self._anchor_x, y=outer_bottom_y, anchor="center")
        else:
            self.guide_line_above.place_forget()
            self.guide_line_below.place_forget()

    def _guide_mark_length(self) -> int:
        size = self.word_font.cget("size")
        return max(8, round(size * self._guide_mark_length_ratio))

    def _guide_mark_horizontal_length(self) -> int:
        """How wide the horizontal ticks should be: a constant length
        derived from the reading row's own current width, not from the
        word being shown. Shrinking row_width by a fixed margin on each
        side keeps the ticks close to the row's left/right edges without
        ever touching them; the MIN_LENGTH_PX floor only matters if the
        row is ever narrower than the two margins combined."""
        length = self._row_width - (2 * self.GUIDE_MARK_HORIZONTAL_EDGE_MARGIN_PX)
        return max(self.GUIDE_MARK_HORIZONTAL_MIN_LENGTH_PX, round(length))

    def _update_peripheral_context(self) -> None:
        """Draw the dim context ribbon below the focal word: the current
        word centred under the same anchor x, with up to a few previous
        words to its left and upcoming words to its right, all dimmed
        toward the background. Off unless enabled, and hidden whenever
        there's no word on screen (no session, not yet sized, or
        finished). It sits below the farthest point a guide mark can reach,
        plus its own half-height and a margin, so the two never overlap
        whether or not the marks are currently shown."""
        if (not self._peripheral_context_enabled
                or self.session is None
                or self._anchor_x is None):
            self._hide_peripheral_context()
            return
        # Context around the whole current chunk (before its first word, after
        # its last). With chunking off a chunk is one word, so this matches the
        # plain word-centered context.
        context = self.session.chunk_peripheral_context(
            self._peripheral_context_before, self._peripheral_context_after
        )
        if context.current is None:
            self._hide_peripheral_context()
            return

        dim_color = blend_colors(self._font_color, self._background_color, self.PERIPHERAL_CONTEXT_DIM)
        size = max(8, round(self.word_font.cget("size") * self.PERIPHERAL_CONTEXT_SIZE_RATIO))
        self.context_font.configure(size=size)

        before_text = " ".join(context.before)
        after_text = " ".join(context.after)
        self.context_current.configure(text=context.current, text_color=dim_color)
        self.context_before.configure(text=before_text, text_color=dim_color)
        self.context_after.configure(text=after_text, text_color=dim_color)

        # The lowest point a guide mark can reach (its outer tip),
        # computed the same way _update_guide_marks() does, so the ribbon
        # clears it even when the marks are hidden (paused). The marks are
        # drawn length * scale tall, so the length is scaled here too. With
        # the plain length the ribbon started partway down the marks on a
        # scaled display, and a horizontal tick ran through the words.
        gap = self.GUIDE_MARK_MIN_GAP_PX
        scale = self._get_widget_scaling()
        outer_bottom_y = self._focus_y + self._focus_half_height + gap + self._guide_mark_length() * scale

        self.context_current.update_idletasks()
        current_width = self.context_current.winfo_reqwidth()
        current_height = self.context_current.winfo_reqheight()
        ribbon_y = outer_bottom_y + current_height / 2 + self.PERIPHERAL_CONTEXT_TOP_MARGIN_PX

        self._place_physical(self.context_current, x=self._anchor_x, y=ribbon_y, anchor="center")

        word_gap = self.PERIPHERAL_CONTEXT_WORD_GAP_PX
        if before_text:
            self._place_physical(
                self.context_before, x=self._anchor_x - current_width / 2 - word_gap,
                y=ribbon_y, anchor="e",
            )
        else:
            self.context_before.place_forget()
        if after_text:
            self._place_physical(
                self.context_after, x=self._anchor_x + current_width / 2 + word_gap,
                y=ribbon_y, anchor="w",
            )
        else:
            self.context_after.place_forget()

        # Remember where the ribbon landed so a pan can shift it without a
        # re-measure (see _apply_pan()).
        self._ctx_shown = True
        self._ctx_ribbon_y = ribbon_y
        self._ctx_side_offset = current_width / 2 + word_gap
        self._ctx_before_shown = bool(before_text)
        self._ctx_after_shown = bool(after_text)

    def _hide_peripheral_context(self) -> None:
        self.context_before.place_forget()
        self.context_current.place_forget()
        self.context_after.place_forget()

    def _update_speaker_tag(self) -> None:
        """Show the current speaker's name, above the word or in the top right
        corner, or hide it. Hidden when the tag is switched off, before the
        first speaker, for a ">>" change (no name to show), once the reading is
        finished, and before the row has been sized. Otherwise shown while
        reading and while paused.

        Above the word, it sits centred on the same anchor as the word, below
        the top of the row and above the highest point a guide mark can reach
        (worked out the same way _update_guide_marks() does, so the two never
        overlap whether or not the marks are showing). In the corner, its top
        right sits a fixed distance in from the row's top and right edges, and
        it doesn't follow the word, so it holds still while reading and while
        panning. Dimmed toward the background like the ribbon, or in the
        highlight colour while a new speaker flashes.

        A name too long to fit across the row, less a margin on each side, is
        cut with "…". That can happen with a big word size and a wide font such
        as OpenDyslexic, since the tag grows with the word."""
        # A finished session has no current speaker, so this covers that too.
        speaker = self.session.current_speaker if self.session is not None else None
        if (not self._speaker_tag_enabled or speaker is None or speaker == UNNAMED_SPEAKER
                or self._anchor_x is None):
            self.speaker_tag.place_forget()
            self._tag_shown = False
            return

        size = max(8, round(self.word_font.cget("size") * self.SPEAKER_TAG_SIZE_RATIO))
        if self.speaker_tag_font.cget("size") != size:
            self.speaker_tag_font.configure(size=size)
        if self._flashing:
            color = self._highlight_color
        else:
            color = blend_colors(self._font_color, self._background_color, self.PERIPHERAL_CONTEXT_DIM)
        if self.speaker_tag.cget("text_color") != color:
            self.speaker_tag.configure(text_color=color)
        # The name is fitted to the row again only when something it depends
        # on has changed, not on every word, since this runs for each one.
        fit_key = (speaker, size, self._row_width)
        if fit_key != self._speaker_fit_key:
            self._speaker_fit_key = fit_key
            self._speaker_name.set_text(speaker)

        self.speaker_tag.update_idletasks()
        scale = self._get_widget_scaling()
        if self._speaker_tag_position == "top_right":
            margin = self.SPEAKER_TAG_CORNER_MARGIN_PX * scale
            self._place_physical(self.speaker_tag, x=self._row_width - margin, y=margin, anchor="ne")
            self._tag_shown = True
            return
        tag_height = self.speaker_tag.winfo_reqheight()
        highest_mark_y = (self._focus_y - self._focus_half_height - self.GUIDE_MARK_MIN_GAP_PX
                          - self._guide_mark_length() * scale)
        tag_y = highest_mark_y - self.SPEAKER_TAG_BOTTOM_MARGIN_PX - tag_height / 2
        tag_y = max(tag_y, self.SPEAKER_TAG_MIN_TOP_PX + tag_height / 2)
        self._place_physical(self.speaker_tag, x=self._anchor_x, y=tag_y, anchor="center")
        self._tag_shown = True
        self._tag_y = tag_y

    def _speaker_name_room(self) -> int:
        """How many pixels the name in the tag can take: the row's width less a
        margin on each side and the padding the label keeps around its text. It
        is worked out from the row's own width, the same for both positions of
        the tag. Above the word the tag is centred on the row when the word
        isn't panned, and in the corner it ends at the right margin, so a name
        this wide stays inside the row either way."""
        margin = self.SPEAKER_TAG_SIDE_MARGIN_PX * self._get_widget_scaling()
        return round(self._row_width - 2 * margin - padding_around_text(self.speaker_tag))

    def _cue_new_speaker(self) -> None:
        """Reading has just stepped into a new speaker's turn: flash and
        chime, each if it's switched on."""
        self._start_speaker_flash()
        self._play_chime()

    def _start_speaker_flash(self) -> None:
        if not self._speaker_flash_enabled:
            return
        self._cancel_speaker_flash_timer()
        self._flashing = True
        self._paint_background(blend_colors(self._background_color, self._highlight_color, self.SPEAKER_FLASH_WARMTH))
        self._update_speaker_tag()
        self._flash_after_id = self.after(self.SPEAKER_FLASH_MS, self._end_speaker_flash)

    def _end_speaker_flash(self) -> None:
        """Put the background and the tag's colour back after a flash. Safe to
        call when nothing is flashing."""
        self._cancel_speaker_flash_timer()
        if not self._flashing:
            return
        self._flashing = False
        self._paint_background(self._background_color)
        self._update_speaker_tag()

    def _cancel_speaker_flash_timer(self) -> None:
        if self._flash_after_id is not None:
            self.after_cancel(self._flash_after_id)
            self._flash_after_id = None

    def _paint_background(self, color: str) -> None:
        """The reading background, in the same three places set_colors()
        paints it."""
        self.configure(fg_color=color)
        self.word_row.configure(fg_color=color)
        self._center_button.configure(bg_color=color)

    def _play_chime(self) -> None:
        """Play the chime for the speaker now on screen, if the sound setting
        has one and the last chime has had its time (see core/chime.py's
        ChimeGap). A chime that isn't ready yet is simply missed (see
        gui/chime_player.py), never waited for."""
        player = self._chime_player
        if player is None or not player.available or self.session is None:
            return
        notes = chime_notes(self._speaker_sound, self.session.current_speaker, self._speaker_patterns)
        if notes is None:
            return
        if not self._chime_gap.allow(self._now_ms(), chime_length_ms(notes, self._speaker_style)):
            return
        player.play(notes, self._speaker_style)

    def _prepare_chimes(self) -> None:
        """Have the player make this style's chimes in the background, so they
        are ready by the first new speaker. Only when there is a sound to play
        and the session has speakers at all."""
        if (self._chime_player is None or self._speaker_sound == "off"
                or self.session is None or not self.session.speaker_turns.starts):
            return
        self._chime_player.prepare(self._speaker_style)
        self._ctx_shown = False

    def _is_running(self) -> bool:
        return self.session is not None and not self.session.is_finished and not self._is_paused

    def _handle_row_resized(self, event=None) -> None:
        # A wider or narrower row changes how much the font can fill, so refit
        # before repositioning. The widest chunk is unchanged by a resize, so
        # this only re-derives the render size, it does not re-scan the chunks.
        self._apply_fit()
        self._update_scrollbar()
        self._position_word()
        self._update_guide_marks()

    def _schedule_next(self) -> None:
        if self.session is None or self.session.is_finished or self._is_paused:
            self._after_id = None
            return
        # Schedule by the current chunk's dwell: the sum of its words' delays.
        # With chunking off a chunk is one word, so this equals the single
        # word's delay and the timing is unchanged.
        delay = self.session.current_chunk_delay_ms()
        self._after_id = self.after(delay, self._advance)

    def _advance(self) -> None:
        if self.session is None:
            return
        # advance() steps a whole chunk (one word with chunking off). Count the
        # words actually passed, the move in the index, so stats stay word-based.
        before_index = self.session.index
        self.session.advance()
        self._session_words_read += self.session.index - before_index
        # Only reading on into a new speaker cues it. A turn always starts a
        # chunk (chunks never cross into a new speaker), so the chunk just
        # stepped onto is where to look. Once finished, the index is past the
        # last word, where no turn can start.
        new_speaker = self.session.speaker_turns.is_turn_start(self.session.index)
        if self.session.is_finished:
            # Reading has genuinely stopped here, even though nothing
            # set _is_paused. Close the active span now rather than
            # leaving it open and silently counting whatever idle time
            # passes before the user eventually navigates away or
            # closes the app.
            self._end_active_span()
        self._show_current_frame()
        if new_speaker:
            self._cue_new_speaker()
        self._report_position()
        self._schedule_next()
        self._update_guide_marks()

    def _report_position(self) -> None:
        if self.on_position_changed and self.session:
            self.on_position_changed(self.session.index)
        # Progress read-outs move with the position, so they're reported
        # from the same points. Kept as its own guarded call (not gated on
        # on_position_changed) so a reader with only on_progress still
        # updates.
        self._report_progress()

    def _report_progress(self) -> None:
        """Push estimated time remaining and progress percent to on_progress,
        for the reader's read-outs. Called wherever the position or the
        estimate changes (advancing, seeking, scrubbing, resuming with
        rewind, restarting, loading, and on a WPM or length-pacing change).
        Percent is the current word's position through the transcript, 100
        once finished."""
        if self.on_progress is None or self.session is None:
            return
        total = self.session.total_words
        percent = max(0, min(100, round(100 * self.session.index / total))) if total else 0
        self.on_progress(self.session.remaining_ms(), percent)

    def _start_active_span(self) -> None:
        self._active_span_start = time.monotonic()

    def _end_active_span(self) -> None:
        if self._active_span_start is not None:
            self._session_active_seconds += time.monotonic() - self._active_span_start
            self._active_span_start = None

    def _cancel_pending(self) -> None:
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None
