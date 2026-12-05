import customtkinter as ctk
from gui.components.dialog_keys import bind_dialog_keys
from gui.theme import HEARTH_PAPER, COCOA_INK, EMBER_GLOW, EMBER_GLOW_HOVER, FONT_BODY, apply_app_icon, size_to_content


class DeleteSpaceDialog(ctk.CTkToplevel):
    """Confirmation popup before permanently deleting a space. Only ever
    opened for a space gui/app.py has already confirmed is safe to delete
    (empty of transcripts, and not the only space left; see
    _handle_space_delete_requested()), so this dialog itself has no
    validation to do. It's purely an "are you sure" step, same as
    DeleteTranscriptDialog, just naming the space in its message.

    The height comes from the message, never less than the 170 it always had,
    the same as DeleteTranscriptDialog: a space name can be any length, and
    with a long one, or the wider OpenDyslexic font, the message takes more
    lines and used to push Cancel and Delete partly out of the window."""

    WIDTH = 360
    MIN_HEIGHT = 170

    def __init__(self, master, space_name: str, on_confirm):
        super().__init__(master)

        # Hidden until fully built (see the matching alpha restore at the
        # end of __init__, and gui/components/settings_window.py for the
        # fuller explanation of why this uses -alpha rather than
        # withdraw()/deiconify()).
        self.attributes("-alpha", 0)

        self.title("Space deletion")
        apply_app_icon(self)
        self.resizable(False, False)
        self.configure(fg_color=HEARTH_PAPER)
        self.on_confirm = on_confirm

        message_font = ctk.CTkFont(family=FONT_BODY, size=13)
        button_font = ctk.CTkFont(family=FONT_BODY, size=13)

        # The buttons go in before the message, at the bottom, so they are the
        # last thing to lose room on a screen too short for everything.
        button_row = ctk.CTkFrame(self, fg_color="transparent")
        button_row.pack(side="bottom", fill="x", padx=20, pady=(0, 20))

        ctk.CTkLabel(
            self, text=f"Are you sure you want to permanently delete \"{space_name}\"?",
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