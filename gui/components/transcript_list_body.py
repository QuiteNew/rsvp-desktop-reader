import tkinter as tk

import customtkinter as ctk
from core.colors import blend_colors
from core.transcript_sort import DEFAULT_SORT, SORT_ORDERS, known_sort, sort_transcripts
from gui.components.divider import Divider
from gui.components.search_box import SearchBox
from gui.theme import WARM_TAUPE, HEARTH_PAPER, COCOA_INK, WARM_LINE, EMBER_GLOW, EMBER_GLOW_HOVER, FONT_BODY

# The row of the transcript that is open in the reader: the paper colour with a
# little of the ember accent mixed in, and an ember border, so it is easy to
# find in the list in both themes. Every row has a border of this width; on the
# other rows it is the same colour as the row, so it doesn't show, and a row
# doesn't move when it becomes the open one.
OPEN_ROW_FILL = blend_colors(HEARTH_PAPER, EMBER_GLOW, 0.18)
OPEN_ROW_BORDER = EMBER_GLOW
ROW_BORDER_WIDTH = 2

# The list's scroll bar. CustomTkinter's is 16 px wide with the thumb drawn 4 px
# in from each side, which made a thick thumb standing 8 px from the sidebar's
# edge. This one is 10 px wide with the thumb 2 px in, so the thumb is 6 px
# thick, and it sits 2 px from the edge of the list's frame, which leaves the
# thumb 4 px from the sidebar's edge. The rows stay where they were: the
# canvas that holds them gives up on its right the room the bar no longer
# uses (ROWS_TO_BAR_PX), so only the bar changes.
SCROLLBAR_WIDTH_PX = 10
SCROLLBAR_SPACING_PX = 2
SCROLLBAR_EDGE_PX = 2
ROWS_TO_BAR_PX = 8


def slim_scrollbar(scroll: ctk.CTkScrollableFrame) -> None:
    """Make a scrolling list's bar thinner and push it to the right, without
    moving the list's contents. It reaches into the scrollable frame's `_scrollbar`
    and `_parent_canvas`, the same way gui/components/profiles_tab.py does; if
    CustomTkinter's inner names ever change, the bar simply stays as it was."""
    try:
        scroll._scrollbar.configure(width=SCROLLBAR_WIDTH_PX, border_spacing=SCROLLBAR_SPACING_PX)
        scroll._scrollbar.grid_configure(padx=0)
        left = scroll._apply_widget_scaling(scroll._parent_frame.cget("corner_radius"))
        scroll._parent_canvas.grid_configure(padx=(left, scroll._apply_widget_scaling(ROWS_TO_BAR_PX)))
    except AttributeError:
        pass


class TranscriptListBody(ctk.CTkFrame):
    """Scrollable list of saved transcripts, with a search box and sort
    menu pinned above it. Each row has a delete ("X") button that only
    becomes clearly visible when hovering that row, a double-click-to-
    rename title, and a right-click menu to move the transcript to
    another space.

    sort is the order to start in, one of the ids in core/transcript_sort.py.
    on_sort_changed, if given, is called with the new id whenever another
    order is picked from the sort menu, so the app can save it."""

    def __init__(
        self, master, on_select=None, on_delete_requested=None, on_rename_requested=None,
        on_move_requested=None, sort=DEFAULT_SORT, on_sort_changed=None,
    ):
        super().__init__(master, fg_color=WARM_TAUPE, corner_radius=0)
        self.on_select = on_select
        self.on_delete_requested = on_delete_requested
        self.on_rename_requested = on_rename_requested
        self.on_move_requested = on_move_requested
        self.on_sort_changed = on_sort_changed

        # The full, unfiltered and unsorted list handed in by the most recent
        # render_transcripts() call. Search and sort both work out what to
        # show from this each time (see _rerender()), so app.py doesn't have
        # to hand the list over again on every keystroke or menu pick. The
        # search text starts empty at every launch. The sort is remembered:
        # the app passes in the saved one, and saves a new one through
        # on_sort_changed.
        self._all_transcripts: list = []
        self._sort = known_sort(sort)

        # The id of the transcript open in the reader, or None, and the row
        # frame shown for each transcript in the list right now, so the open
        # one can be marked without building the list again (see
        # set_current()).
        self._current_id = None
        self._rows: dict = {}

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=8, pady=(8, 6))

        # sort_button is packed before search_entry, same reasoning as
        # delete_button before title_label in add_entry() below: reserve
        # the fixed-size icon's cavity first so search_entry, which fills
        # whatever's left, can never push it out of the toolbar, even at
        # the sidebar's minimum width (SIDEBAR_WIDTH_RANGE in
        # core/settings_store.py allows down to 120px, far too narrow for
        # a text-labeled sort dropdown to reliably fit).
        sort_font = ctk.CTkFont(family=FONT_BODY, size=13)
        sort_button = ctk.CTkButton(
            toolbar, text="⇅", width=28, height=28, corner_radius=8,
            fg_color=EMBER_GLOW, hover_color=EMBER_GLOW_HOVER, text_color=COCOA_INK,
            font=sort_font, command=self._show_sort_menu,
        )
        sort_button.pack(side="right")
        self._sort_button = sort_button

        # The search box is the shared SearchBox (also used by the Settings
        # window), a bordered entry with a small clear "X". It reports every
        # change to its text (typing, pasting, cutting, the X) through
        # on_change; render_transcripts() (called by app.py on every
        # add/delete/rename/move/space-switch) already triggers its own
        # _rerender(). Between the two, a changed search text, a changed sort
        # mode, and new data from app.py all re-derive the list, none of which
        # app.py needs to know about.
        self._search_box = SearchBox(toolbar, placeholder_text="Search…", on_change=self._rerender)
        self._search_box.pack(side="left", fill="x", expand=True, padx=(0, 6))

        # Purely decorative: separates the search/sort toolbar above from
        # the scrollable list below so the two don't visually run
        # together. Reuses the same Divider used for the app's actual
        # resize handles (the sidebar/bottom-band splits in gui/app.py),
        # but never calls set_resizable(True) on it, so it stays in its
        # default disabled state: _enabled is False from construction,
        # and every one of Divider's press/motion handlers early-returns
        # whenever _enabled is False (see divider.py), so there's no
        # hover cursor, no drag, nothing to grab. Just the thin
        # WARM_LINE line itself.
        divider = Divider(self, orientation="horizontal")
        divider.pack(fill="x", padx=8)

        self.entries_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.entries_frame.pack(fill="both", expand=True, padx=(8, SCROLLBAR_EDGE_PX), pady=(6, 8))
        slim_scrollbar(self.entries_frame)

    def _show_sort_menu(self) -> None:
        """Popup menu of every sort mode, opened from sort_button: the
        same fresh-tk.Menu-per-click pattern as add_entry()'s right-click
        move menu below, for the same reason (CustomTkinter has no themed
        popup-menu widget of its own, and building a new plain tk.Menu on
        each click is cheap and avoids keeping a persistent one around).

        Uses add_radiobutton bound to a fresh StringVar seeded with the
        currently active sort, rather than add_command, purely for
        the free radio-dot next to whichever mode is already selected: a
        small, genuinely useful "what am I sorted by right now" cue that
        a plain command menu wouldn't give without extra work. The
        StringVar only needs to last for as long as the menu is open, so
        unlike self._search_var it doesn't need to be a persistent
        attribute; it's referenced by the menu's own radiobutton items,
        which keeps it alive until the menu (and this function's local
        scope, which is what actually holds it) is done."""
        menu = tk.Menu(self, tearoff=0)
        sort_var = tk.StringVar(value=self._sort)
        for sort_id, order in SORT_ORDERS.items():
            menu.add_radiobutton(
                label=order.label, value=sort_id, variable=sort_var,
                command=lambda chosen=sort_id: self._handle_sort_selected(chosen),
            )
        x = self._sort_button.winfo_rootx()
        y = self._sort_button.winfo_rooty() + self._sort_button.winfo_height()
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _handle_sort_selected(self, sort_id: str) -> None:
        self._sort = sort_id
        self._rerender()
        if self.on_sort_changed:
            self.on_sort_changed(sort_id)

    def _rerender(self) -> None:
        """Re-derive the displayed rows from self._all_transcripts,
        applying the current search text and sort mode. Called after
        render_transcripts() stores a fresh list from app.py, and also
        directly whenever the search box or sort menu changes, since
        neither of those needs new data, just a different view of what's
        already here."""
        search_text = self._search_box.get().strip().lower()
        filtered = [t for t in self._all_transcripts if search_text in t.title.lower()]

        ordered = sort_transcripts(filtered, self._sort)

        self.clear()

        if search_text and not ordered:
            # Only for a search that matched nothing: a space with zero
            # transcripts and no active search still renders as a plain
            # empty list, exactly as it always has (that's pre-existing
            # behavior this feature was never asked to change). This
            # message exists specifically to distinguish "nothing here"
            # from "nothing matches what you typed," a distinction that
            # only becomes possible to confuse once search exists at all.
            ctk.CTkLabel(
                self.entries_frame, text="No transcripts match your search.",
                text_color=WARM_LINE, font=ctk.CTkFont(family=FONT_BODY, size=13),
            ).pack(pady=20)
            return

        for t in ordered:
            self.add_entry(t)

    def add_entry(self, transcript) -> None:
        row = ctk.CTkFrame(
            self.entries_frame, fg_color=HEARTH_PAPER, corner_radius=10,
            border_width=ROW_BORDER_WIDTH, border_color=HEARTH_PAPER,
        )
        row.pack(fill="x", pady=3, padx=2)
        self._rows[transcript.id] = row
        self._style_row(transcript.id)

        # delete_button is packed before title_label, even though it sits
        # on the right visually: Tk's pack carves cavity in packing
        # order, not visual order. title_label uses fill="x" + expand=True
        # with no wraplength, so its natural width grows to fit however
        # long transcript.title is; a file import seeds the title from
        # the file's own name (see gui/app.py's
        # _handle_add_from_file_requested()), which runs much longer than
        # a typical short typed-by-hand title. Packing title_label first
        # would let it claim the row's entire cavity before delete_button
        # got a chance to reserve its own space on the right, pushing
        # delete_button fully out of the row for any long-enough title.
        # Reserving delete_button's fixed-size cavity first guarantees
        # it's always visible; title_label then just fills, and gets
        # visually clipped inside, whatever width remains, rather than
        # the button vanishing.
        delete_button = ctk.CTkButton(
            row, text="X", width=20, height=20, corner_radius=8,
            fg_color="transparent", hover_color=WARM_LINE,
            text_color=WARM_TAUPE, cursor="hand2",
            command=lambda t=transcript: self._handle_delete_requested(t),
        )
        delete_button.pack(side="right", padx=(0, 10))

        title_font = ctk.CTkFont(family=FONT_BODY, size=13)
        title_label = ctk.CTkLabel(
            row, text=transcript.title, anchor="w",
            text_color=COCOA_INK, font=title_font, cursor="hand2",
        )
        title_label.pack(side="left", fill="x", expand=True, padx=(12, 4), pady=8)
        self._bind_truncating_label(title_label, transcript.title)

        # Rename entry, built up front but never packed until a
        # double-click on title_label starts an edit (see start_rename()
        # below). It swaps into title_label's exact pack slot for the
        # duration of the edit, then swaps back out on commit or cancel,
        # so the row's layout never shifts around it.
        title_entry = ctk.CTkEntry(row, text_color=COCOA_INK, font=title_font)

        # A plain closure flag rather than title_entry.winfo_ismapped():
        # committing or cancelling both end with pack_forget(), which can
        # itself raise a synchronous <FocusOut> on the entry, and relying
        # on "is it currently mapped" to tell a real edit-in-progress
        # apart from that self-triggered follow-up event depends on
        # exactly when Tkinter updates the mapped state relative to
        # firing the event, which isn't something to depend on. This flag
        # is set False before pack_forget() runs, so both commit_rename()
        # and cancel_rename() are safe to call a second time and simply
        # no-op.
        rename_state = {"editing": False}

        def start_rename(event=None):
            if rename_state["editing"]:
                return
            rename_state["editing"] = True
            title_entry.delete(0, "end")
            title_entry.insert(0, transcript.title)
            title_label.pack_forget()
            title_entry.pack(side="left", fill="x", expand=True, padx=(12, 4), pady=8)
            title_entry.focus_set()
            title_entry.select_range(0, "end")
            title_entry.icursor("end")

        def end_rename():
            rename_state["editing"] = False
            title_entry.pack_forget()
            title_label.pack(side="left", fill="x", expand=True, padx=(12, 4), pady=8)

        def commit_rename(event=None):
            if not rename_state["editing"]:
                return
            new_title = title_entry.get().strip()
            end_rename()
            if new_title and new_title != transcript.title:
                self._handle_rename_requested(transcript, new_title)

        def cancel_rename(event=None):
            if not rename_state["editing"]:
                return
            end_rename()

        title_entry.bind("<Return>", commit_rename)
        title_entry.bind("<FocusOut>", commit_rename)
        title_entry.bind("<Escape>", cancel_rename)

        def reveal(event=None):
            delete_button.configure(text_color=WARM_LINE)

        def unreveal(event=None):
            delete_button.configure(text_color=WARM_TAUPE)

        for widget in (row, title_label, delete_button):
            widget.bind("<Enter>", reveal)
            widget.bind("<Leave>", unreveal)

        title_label.bind("<Button-1>", lambda event, t=transcript: self._handle_select(t))
        title_label.bind("<Double-Button-1>", start_rename)

        # Right-click ("<Button-3>", the standard Windows/Linux secondary-
        # click event; macOS's Ctrl-click also maps to it under Tk) on
        # either the row's own background or the title opens a plain
        # context menu with the transcript's only currently-menu-only
        # action. A fresh tk.Menu is built per click rather than one
        # reused instance, which is cheap and sidesteps having to keep a
        # per-row menu object around just to close over `transcript`.
        # This is a native/undecorated tk.Menu, not a themed CTk widget:
        # CustomTkinter doesn't provide a themed popup menu, but a plain
        # OS-native context menu here is normal and expected, the same
        # way even most fully-themed desktop apps still show the
        # system's native right-click menu.
        def show_context_menu(event):
            menu = tk.Menu(self, tearoff=0)
            menu.add_command(label="Move to Space...", command=lambda: self._handle_move_requested(transcript))
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

        row.bind("<Button-3>", show_context_menu)
        title_label.bind("<Button-3>", show_context_menu)

    @staticmethod
    def _bind_truncating_label(label: ctk.CTkLabel, full_text: str) -> None:
        """CTkLabel, like a plain Tk label, never truncates long text on
        its own: with no wraplength set it just requests whatever width
        the full string needs. That's what let delete_button get
        squeezed out of the row entirely for long (e.g. filename-
        derived) titles, fixed above by reserving delete_button's own
        space first; once that's fixed, a too-long title instead just
        renders with its raw end cut off wherever space runs out, which
        still isn't great, so this replaces that raw cutoff with a
        "…"-truncated version sized to actually fit.

        Tkinter has no built-in ellipsis truncation (unlike native OS
        controls), so this asks how much room a text needs and rebuilds
        the text to fit the label's own current on-screen width. It's
        bound to <Configure> rather than computed once because the
        sidebar is user-resizable (see gui/app.py's sidebar drag
        handlers): a character-count cutoff chosen for today's width
        would be wrong, either still overflowing or needlessly
        aggressive, the moment the sidebar is dragged to a different
        width.

        The room a text needs is asked of a Tk label, not worked out from
        the font. It used to be the font's own measure of the text, but a
        Tk label asks for a few pixels more than that (about 3 with the
        usual font, 5 to 7 with the OpenDyslexic font), so a title that
        "just fit" was left whole and its last character was cut in half
        with no "...". At 200% the measure also came out some pixels more
        than the label asks for, which cut titles shorter than they had to
        be. A label of the same kind as the one inside the CTkLabel,
        given the same font and never put on screen, answers with exactly
        what the real one would ask for, so the two cannot disagree. It is
        made the first time it is needed, as a child of the label so that
        it goes when the row does, and given the label's current font each
        time, since a font can change size (at another display scale, say).

        The font is read straight off the label's own internal
        tkinter.Label (label._label) rather than rebuilt from the
        family/size passed into CTkFont: CustomTkinter applies its own
        DPI/widget-scaling on top of that font before it's actually
        drawn (see _apply_font_scaling in customtkinter's ctk_label.py),
        and this guarantees the pixel measurements below match what's
        really on screen instead of drifting at a non-default scaling
        setting. This app already has to fight DPI-scaling quirks
        elsewhere (see gui/theme.py's set_dpi_awareness()/
        apply_linux_dpi_scaling()), so this doesn't add a second,
        independent place that can disagree with Windows about scale.
        _label is private/undocumented, same caveat as
        AddTranscriptDialog._use_chevron_dropdown_arrow()'s reliance on
        CTkOptionMenu's internals; verified against
        customtkinter==6.0.0 (pinned in requirements.txt)."""
        ellipsis = "…"
        asker = None

        def apply_truncation(event=None) -> None:
            nonlocal asker
            if not label.winfo_exists():
                # A re-render can destroy this row's label before the
                # scheduled after(10) or a late <Configure> fires; without
                # this guard winfo_width() below raises on the dead widget.
                return
            available_px = label.winfo_width()
            if available_px <= 1:
                return  # not laid out yet; a later <Configure> will fire once it is
            if asker is None:
                # Set up like CustomTkinter's own inner label: no padding,
                # border or highlight, so what it asks for is only the text.
                asker = tk.Label(label, padx=0, pady=0, borderwidth=0, highlightthickness=0)
            asker.configure(font=label._label.cget("font"))

            def needs(text: str) -> int:
                asker.configure(text=text)
                return asker.winfo_reqwidth()

            if needs(full_text) <= available_px:
                truncated = full_text
            else:
                # Find how much of the start of the title fits with the
                # ellipsis after it. "fits" is known to fit (0 meaning the
                # ellipsis alone, which is shown even when there is no room
                # for it), "too_long" is known not to.
                fits, too_long = 0, len(full_text)
                while too_long - fits > 1:
                    middle = (fits + too_long) // 2
                    if needs(full_text[:middle] + ellipsis) <= available_px:
                        fits = middle
                    else:
                        too_long = middle
                # Two neighbouring letters can differ by a pixel in how they
                # sit together, so the sizes don't grow perfectly evenly. Step
                # back until it really fits.
                while fits and needs(full_text[:fits] + ellipsis) > available_px:
                    fits -= 1
                truncated = full_text[:fits] + ellipsis
            if label.cget("text") != truncated:
                label.configure(text=truncated)

        label.bind("<Configure>", apply_truncation)
        label.after(10, apply_truncation)

    def set_current(self, transcript_id) -> None:
        """Mark the transcript open in the reader, or none when given None.
        Only the row losing the mark and the row getting it are changed, so the
        list keeps its scroll position. The id is kept, so the mark comes back
        whenever the list is built again (a search, a new sort, a rename). A
        transcript that isn't in the list shown, say after a switch to another
        space, simply has no row to mark."""
        previous, self._current_id = self._current_id, transcript_id
        for changed in {previous, transcript_id}:
            if changed in self._rows:
                self._style_row(changed)

    def _style_row(self, transcript_id) -> None:
        row = self._rows[transcript_id]
        if transcript_id == self._current_id:
            row.configure(fg_color=OPEN_ROW_FILL, border_color=OPEN_ROW_BORDER)
        else:
            row.configure(fg_color=HEARTH_PAPER, border_color=HEARTH_PAPER)

    def clear(self) -> None:
        self._rows = {}
        for widget in self.entries_frame.winfo_children():
            widget.destroy()

    def render_transcripts(self, transcripts) -> None:
        self._all_transcripts = list(transcripts)
        self._rerender()

    def _handle_select(self, transcript) -> None:
        if self.on_select:
            self.on_select(transcript)

    def _handle_delete_requested(self, transcript) -> None:
        if self.on_delete_requested:
            self.on_delete_requested(transcript)

    def _handle_rename_requested(self, transcript, new_title: str) -> None:
        if self.on_rename_requested:
            self.on_rename_requested(transcript, new_title)

    def _handle_move_requested(self, transcript) -> None:
        if self.on_move_requested:
            self.on_move_requested(transcript)