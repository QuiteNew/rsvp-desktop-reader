import customtkinter as ctk
from gui.components.fitted_text import FittedText
from gui.theme import WARM_TAUPE, COCOA_INK, WARM_LINE, FONT_HEADING, FONT_BODY


class Header(ctk.CTkFrame):
    """Slim top row: active transcript name (left) and a settings button (right).

    A title is cut down with an ellipsis when it is longer than the room beside
    the button, so a long one (a file import names the transcript after the
    file) can never push the button out of the row."""

    def __init__(self, master, on_settings=None):
        super().__init__(master, fg_color=WARM_TAUPE, corner_radius=0)
        self.on_settings = on_settings

        # The button is packed before the title on purpose. Pack gives space
        # in the order widgets are packed, and a label asks for as much width
        # as its whole text needs, so a long title packed first would take the
        # entire row and leave the button none. Packed first, the button keeps
        # its place, and the title only gets what is left.
        button_font = ctk.CTkFont(family=FONT_BODY, size=12)
        self.settings_button = ctk.CTkButton(
            self, text="Settings", width=80, corner_radius=10,
            fg_color="transparent", border_width=1, border_color=WARM_LINE,
            text_color=COCOA_INK, hover_color=WARM_LINE, font=button_font,
            command=self._handle_settings,
        )
        self.settings_button.pack(side="right", padx=15, pady=18)

        title_font = ctk.CTkFont(family=FONT_HEADING, size=16)
        self.title_label = ctk.CTkLabel(
            self, text="No transcript selected", anchor="w", text_color=COCOA_INK, font=title_font,
        )
        self.title_label.pack(side="left", fill="x", expand=True, padx=(15, 0), pady=18)
        # Cut down with "…" to the room beside the button, and fitted again
        # whenever that room changes, such as when the window is resized. The
        # sidebar's titles and space names use the same helper.
        self._title = FittedText(self.title_label, "No transcript selected")

    @property
    def _full_title(self) -> str:
        """The whole title, however much of it is showing."""
        return self._title.text

    def set_title(self, title: str) -> None:
        self._title.set_text(title)

    def _handle_settings(self) -> None:
        if self.on_settings:
            self.on_settings()