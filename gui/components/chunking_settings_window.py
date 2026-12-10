import math

import customtkinter as ctk

from core.reader import CHUNK_MODE_FIXED, CHUNK_MODE_ADAPTIVE
from core.settings_store import CHUNK_SIZE_RANGE, CHUNK_CHAR_TARGET_RANGE
from gui.components.dialog_keys import bind_dialog_keys
from gui.theme import (
    HEARTH_PAPER, COCOA_INK, WARM_TAUPE, WARM_LINE, EMBER_GLOW, EMBER_GLOW_HOVER,
    FONT_BODY, apply_app_icon, size_to_content,
)

# The window is this wide; its height is whatever its content needs.
WINDOW_WIDTH = 470

# The two things a change here can land on, shown on the selector at the top
# of the window and passed back to the caller as "current" / "defaults".
TARGET_CURRENT = "This transcript"
TARGET_DEFAULTS = "New transcripts"

# The note under the selector says what Apply is about to change, so it is
# known before the click, because the window closes once Apply is pressed and
# can't say it afterwards.
NOTE_CURRENT = ("Apply changes the transcript that is open now, and the reader "
                "picks it up as you read.")
NOTE_DEFAULTS = ("Apply sets what transcripts created later start with. The open "
                 "transcript stays as it is.")
NOTE_DEFAULTS_ONLY = ("No transcript is open, so Apply sets what transcripts created "
                      "later start with. Open one to change it on its own.")


class ChunkingSettingsWindow(ctk.CTkToplevel):
    """Every chunking setting in one place: whether words are grouped, whether
    the group size is a fixed number of words or an adaptive character width,
    and the size for each.

    The selector at the top chooses what a change lands on, the transcript
    open right now or the defaults new transcripts start from. The controls
    load from whichever is selected and Apply writes back to it, so the same
    window serves both. When nothing is open, only the defaults can be set.

    Apply closes the window, the same as Apply in Settings. The note under the
    selector says what it will change, since nothing is left on screen to say
    it afterwards."""

    def __init__(
        self, master,
        default_enabled, default_size, default_mode, default_char_target,
        transcript,
        on_apply,
    ):
        super().__init__(master)

        # Hidden until the whole window is built and painted, then revealed in
        # one step, so it never flashes half-drawn (the same approach the
        # other windows in this app use).
        self.attributes("-alpha", 0)

        self.on_apply = on_apply
        self._has_transcript = transcript is not None

        # The starting values behind each target, so flipping the selector can
        # reload the controls from the one chosen. The current-transcript entry
        # only exists when a transcript is open. They are never changed here,
        # since Apply closes the window.
        self._values = {
            TARGET_DEFAULTS: {
                "enabled": default_enabled, "size": default_size,
                "mode": default_mode, "char_target": default_char_target,
            },
        }
        if transcript is not None:
            self._values[TARGET_CURRENT] = {
                "enabled": transcript.chunking_enabled, "size": transcript.chunk_size,
                "mode": transcript.chunk_mode, "char_target": transcript.chunk_char_target,
            }

        self.title("Chunking")
        apply_app_icon(self)
        self.resizable(False, False)
        self.configure(fg_color=HEARTH_PAPER)

        self.label_font = ctk.CTkFont(family=FONT_BODY, size=13)
        self.small_font = ctk.CTkFont(family=FONT_BODY, size=11)
        self.button_font = ctk.CTkFont(family=FONT_BODY, size=13)

        # The buttons are packed first, at the bottom, so that if the window is
        # ever cut short to fit the screen it is the content that gets cut and
        # Close and Apply stay.
        button_row = ctk.CTkFrame(self, fg_color="transparent")
        button_row.pack(side="bottom", fill="x", padx=18, pady=(14, 16))
        self._styled_button(button_row, "Close", self.destroy, width=90).pack(side="left")
        self._styled_button(button_row, "Apply", self._handle_apply, width=90).pack(side="right")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=(16, 0))

        # ---- Apply-to selector ----
        ctk.CTkLabel(
            body, text="Apply to", text_color=COCOA_INK, font=self.label_font,
        ).pack(anchor="w")
        selector_values = [TARGET_CURRENT, TARGET_DEFAULTS] if self._has_transcript else [TARGET_DEFAULTS]
        self.target_selector = ctk.CTkSegmentedButton(
            body, values=selector_values,
            fg_color=WARM_TAUPE, selected_color=EMBER_GLOW, selected_hover_color=EMBER_GLOW_HOVER,
            unselected_color=WARM_TAUPE, unselected_hover_color=WARM_LINE,
            text_color=COCOA_INK, font=self.label_font,
            command=self._handle_target_changed,
        )
        self.target_selector.pack(fill="x", pady=(4, 4))
        self.target_note = ctk.CTkLabel(
            body, text="", text_color=COCOA_INK, font=self.small_font,
            wraplength=430, justify="left",
        )
        self.target_note.pack(anchor="w", pady=(0, 16))

        # ---- Group words on/off ----
        self.group_switch = self._styled_switch(body, "Group words together")
        self.group_switch.pack(anchor="w", pady=(0, 4))
        ctk.CTkLabel(
            body,
            text=("When on, the reader flashes several words at once instead of one at a time, "
                  "so your eyes move less across each flash."),
            text_color=COCOA_INK, font=self.small_font, wraplength=430, justify="left",
        ).pack(anchor="w", pady=(0, 16))

        # ---- Mode ----
        ctk.CTkLabel(body, text="Group size", text_color=COCOA_INK, font=self.label_font).pack(anchor="w")
        self.mode_selector = ctk.CTkSegmentedButton(
            body, values=["Fixed", "Adaptive"],
            fg_color=WARM_TAUPE, selected_color=EMBER_GLOW, selected_hover_color=EMBER_GLOW_HOVER,
            unselected_color=WARM_TAUPE, unselected_hover_color=WARM_LINE,
            text_color=COCOA_INK, font=self.label_font,
        )
        self.mode_selector.pack(fill="x", pady=(4, 4))
        ctk.CTkLabel(
            body,
            text=("Fixed shows a set number of words per group. Adaptive instead fills each group "
                  "up to a character width, so short words pack together and long ones don't crowd "
                  "the line. Either way a group never runs past the end of a sentence."),
            text_color=COCOA_INK, font=self.small_font, wraplength=430, justify="left",
        ).pack(anchor="w", pady=(0, 16))

        # ---- Fixed word count ----
        fixed_row = ctk.CTkFrame(body, fg_color="transparent")
        fixed_row.pack(fill="x")
        ctk.CTkLabel(fixed_row, text="Words per group", width=120, anchor="w", text_color=COCOA_INK, font=self.label_font).pack(side="left")
        self.size_label = ctk.CTkLabel(fixed_row, text="", width=70, text_color=COCOA_INK, font=self.label_font)
        self.size_label.pack(side="right")
        self.size_slider = self._styled_slider(
            body, CHUNK_SIZE_RANGE[0], CHUNK_SIZE_RANGE[1], CHUNK_SIZE_RANGE[1] - CHUNK_SIZE_RANGE[0],
            lambda v: self.size_label.configure(text=f"{int(v)} words"),
        )
        self.size_slider.pack(fill="x", pady=(2, 2))
        ctk.CTkLabel(
            body, text="Used in Fixed mode.",
            text_color=COCOA_INK, font=self.small_font, wraplength=430, justify="left",
        ).pack(anchor="w", pady=(0, 14))

        # ---- Adaptive width ----
        width_row = ctk.CTkFrame(body, fg_color="transparent")
        width_row.pack(fill="x")
        ctk.CTkLabel(width_row, text="Group width", width=120, anchor="w", text_color=COCOA_INK, font=self.label_font).pack(side="left")
        self.width_label = ctk.CTkLabel(width_row, text="", width=70, text_color=COCOA_INK, font=self.label_font)
        self.width_label.pack(side="right")
        self.width_slider = self._styled_slider(
            body, CHUNK_CHAR_TARGET_RANGE[0], CHUNK_CHAR_TARGET_RANGE[1],
            CHUNK_CHAR_TARGET_RANGE[1] - CHUNK_CHAR_TARGET_RANGE[0],
            lambda v: self.width_label.configure(text=f"{int(v)} chars"),
        )
        self.width_slider.pack(fill="x", pady=(2, 2))
        ctk.CTkLabel(
            body, text="Used in Adaptive mode, counting letters and the spaces between words.",
            text_color=COCOA_INK, font=self.small_font, wraplength=430, justify="left",
        ).pack(anchor="w", pady=(0, 10))

        # Load the controls for the target shown first: the defaults when a
        # transcript is open (the window is reached from the defaults screen),
        # or the only option otherwise.
        self._initial_target = TARGET_DEFAULTS
        self.target_selector.set(self._initial_target)
        self._give_the_note_room_for_the_longest_text()
        self._load_target(self._initial_target)

        # As tall as the content needs, now that all of it is built.
        size_to_content(self, WINDOW_WIDTH)

        # Esc does what Close does. There is no Enter, so a key press can't
        # apply anything by accident.
        bind_dialog_keys(self, on_escape=self.destroy)

        self.lift()
        self.transient(master)
        self.after(10, self.grab_set)
        self.focus_force()
        self.after(80, self._reveal_now)

    def _reveal_now(self) -> None:
        if not self.winfo_exists():
            return
        self.update_idletasks()
        self.attributes("-alpha", 1)

    def _styled_slider(self, master, from_, to, steps, command) -> ctk.CTkSlider:
        return ctk.CTkSlider(
            master, from_=from_, to=to, number_of_steps=steps,
            progress_color=EMBER_GLOW, button_color=EMBER_GLOW, button_hover_color=EMBER_GLOW_HOVER,
            fg_color=WARM_LINE, command=command,
        )

    def _styled_switch(self, master, text) -> ctk.CTkSwitch:
        return ctk.CTkSwitch(
            master, text=text, font=self.label_font, text_color=COCOA_INK,
            progress_color=EMBER_GLOW, fg_color=WARM_LINE,
            button_color=COCOA_INK, button_hover_color=COCOA_INK,
        )

    def _styled_button(self, master, text, command, width=140) -> ctk.CTkButton:
        return ctk.CTkButton(
            master, text=text, width=width, corner_radius=10,
            fg_color=EMBER_GLOW, hover_color=EMBER_GLOW_HOVER, text_color=COCOA_INK,
            font=self.button_font, command=command,
        )

    def _load_target(self, target: str) -> None:
        """Fill the controls from the stored values for the chosen target."""
        v = self._values[target]
        (self.group_switch.select() if v["enabled"] else self.group_switch.deselect())
        self.mode_selector.set("Adaptive" if v["mode"] == CHUNK_MODE_ADAPTIVE else "Fixed")
        self.size_slider.set(v["size"])
        self.size_label.configure(text=f"{v['size']} words")
        self.width_slider.set(v["char_target"])
        self.width_label.configure(text=f"{v['char_target']} chars")
        self.target_note.configure(text=self._note_for(target))

    def _give_the_note_room_for_the_longest_text(self) -> None:
        """Makes the note under the selector as tall as the tallest of its texts,
        so the controls below it stay put when the selector is flipped. A label
        is 28 pixels tall unless its text needs more. That held two lines of the
        note on one system, but on Windows at 100% two lines are 32 pixels, and
        the note with one line stayed at 28."""
        tallest = 0
        for target in self.target_selector.cget("values"):
            self.target_note.configure(text=self._note_for(target))
            self.update_idletasks()
            tallest = max(tallest, self.target_note.winfo_reqheight())
        scale = ctk.ScalingTracker.get_widget_scaling(self.target_note)
        self.target_note.configure(height=math.ceil(tallest / scale))

    def _note_for(self, target: str) -> str:
        """What Apply will change when the given target is selected."""
        if not self._has_transcript:
            return NOTE_DEFAULTS_ONLY
        return NOTE_CURRENT if target == TARGET_CURRENT else NOTE_DEFAULTS

    def _handle_target_changed(self, target: str) -> None:
        self._load_target(target)

    def _handle_apply(self) -> None:
        target = self.target_selector.get()
        enabled = bool(self.group_switch.get())
        mode = CHUNK_MODE_ADAPTIVE if self.mode_selector.get() == "Adaptive" else CHUNK_MODE_FIXED
        size = int(self.size_slider.get())
        char_target = int(self.width_slider.get())

        target_key = "current" if target == TARGET_CURRENT else "defaults"
        self.on_apply(target_key, enabled, size, mode, char_target)
        # If on_apply raised, we never get here and the window stays open.
        self.destroy()