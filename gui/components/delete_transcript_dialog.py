import customtkinter as ctk
from gui.components.dialog_keys import bind_dialog_keys
from gui.theme import HEARTH_PAPER, COCOA_INK, EMBER_GLOW, EMBER_GLOW_HOVER, FONT_BODY, apply_app_icon, size_to_content


class DeleteTranscriptDialog(ctk.CTkToplevel):
    """Confirmation popup before permanently deleting a transcript. Names
    the transcript in its message, same reasoning as DeleteSpaceDialog's
    class docstring: with several transcripts open across spaces, "are you
    sure you want to delete the transcript?" doesn't say which one, which
    matters most right when the user is about to confirm something
    irreversible.

    The height comes from the message, never less than the 170 it always had. A
    long title, or the wider OpenDyslexic font, takes more lines, and the
    window used to stay the same size and cut Cancel and Delete off. The
    buttons are packed first, at the bottom, so on a screen too short for
    everything it is the message that loses its end."""

    WIDTH = 360
    MIN_HEIGHT = 170

    def __init__(self, master, transcript_title: str, on_confirm):
        super().__init__(master)

        # Hidden until fully built (see the matching alpha restore at the
        # end of __init__, and gui/components/settings_window.py for the
        # fuller explanation of why this uses -alpha rather than
        # withdraw()/deiconify()).
        self.attributes("-alpha", 0)

        self.title("Transcript deletion")
        apply_app_icon(self)
        self.resizable(False, False)
        self.configure(fg_color=HEARTH_PAPER)
        self.on_confirm = on_confirm

        message_font = ctk.CTkFont(family=FONT_BODY, size=13)
        button_font = ctk.CTkFont(family=FONT_BODY, size=13)

        # The buttons go in before the message, at the bottom, so they are the
        # last thing to lose room (see the class docstring).
        button_row = ctk.CTkFrame(self, fg_color="transparent")
        button_row.pack(side="bottom", fill="x", padx=20, pady=(0, 20))

        ctk.CTkLabel(
            self, text=f"Are you sure you want to permanently delete \"{transcript_title}\"?",
            text_color=COCOA_INK, font=message_font,
            wraplength=320, justify="left",
        ).pack(padx=20, pady=(25, 20))

        ctk.CTkButton(
            button_row, text="Cancel", width=90, corner_radius=10,
            fg_color=EMBER_GLOW, hover_color=EMBER_GLOW_HOVER, text_color=COCOA_INK,
            font=button_font, command=self.destroy,
        ).pack(side="left")
        ctk.CTkButton(
            button_row, text="Delete", width=90, corner_radius=10,
            fg_color="#A33636", hover_color="#7E2929", text_color="#FFFFFF",
            font=button_font, command=self._handle_delete,
        ).pack(side="right")

        # Esc cancels. There is no Enter: deleting can't be undone, so it
        # takes a click on the button.
        bind_dialog_keys(self, on_escape=self.destroy)

        size_to_content(self, self.WIDTH, min_height=self.MIN_HEIGHT)

        self.lift()
        self.transient(master)
        self.after(10, self.grab_set)
        self.focus_force()

        # Reveal now that everything above is built, colored, and
        # comfortably past CustomTkinter's own internal titlebar dance
        # (see the alpha note near the top of __init__). update_idletasks()
        # right before flipping alpha forces any still-queued layout/redraw
        # work, including CTk widgets that defer their own first paint via
        # their own internal after() calls, to actually finish first.
        # Otherwise the reveal can catch some of that mid-flight, showing
        # pieces of the window popping in over a white background instead
        # of one clean paint.
        self.after(80, self._reveal_now)

    def _reveal_now(self) -> None:
        self.update_idletasks()
        self.attributes("-alpha", 1)

    def _handle_delete(self) -> None:
        self.on_confirm()
        self.destroy()