import customtkinter as ctk
from gui.components.fitted_text import FittedText
from gui.theme import WARM_MOCHA, COCOA_INK, EMBER_GLOW, EMBER_GLOW_HOVER, FONT_HEADING, FONT_BODY


class Spaces(ctk.CTkFrame):
    """Space switcher: 'v' button (left) opens a dialog to pick, rename, or
    delete a space, current name (center, large), '+' (right).

    Doesn't build SpaceSelectionDialog itself: exactly like Header
    forwards its settings-gear click to gui/app.py's
    _open_settings_window() rather than owning SettingsWindow, the 'v'
    button here just forwards to on_open_spaces, and app.py owns creating
    (and holding a live reference to) the dialog. That reference is what
    lets app.py correctly parent any DeleteSpaceDialog/MessageDialog it
    opens from inside that dialog to the dialog itself rather than to this
    (possibly hidden-behind-it) main window, same reasoning as
    _handle_export_requested()'s docstring in app.py. Since this widget no
    longer builds the dialog, it also no longer needs to track the full
    list of space names, just the current one, for the label.

    A space name can be any length, so the name is cut down with "…" to the
    room between the two buttons (see _name_room()). It is placed in the
    middle of the bar rather than put in the grid with the buttons: in the
    grid its whole width counted towards how wide the bar asked to be, and the
    sidebar's column only has a minimum width, so a long name used to make the
    whole sidebar wider and squeeze the reading area and the footer."""

    def __init__(self, master, current_space: str, on_add=None, on_open_spaces=None):
        super().__init__(master, fg_color=WARM_MOCHA, corner_radius=0)
        self.on_add = on_add
        self.on_open_spaces = on_open_spaces
        self._current_space = current_space

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        menu_font = ctk.CTkFont(family=FONT_BODY, size=13, weight="bold")
        self.menu_button = ctk.CTkButton(
            self, text="v", width=32, corner_radius=8,
            fg_color=EMBER_GLOW, hover_color=EMBER_GLOW_HOVER, text_color=COCOA_INK,
            font=menu_font, command=self._handle_open_spaces,
        )
        self.menu_button.grid(row=0, column=0, sticky="w", padx=10)

        self.add_button = ctk.CTkButton(
            self, text="+", width=32, corner_radius=10,
            fg_color=EMBER_GLOW, hover_color=EMBER_GLOW_HOVER, text_color=COCOA_INK,
            command=self._handle_add,
        )
        self.add_button.grid(row=0, column=1, sticky="e", padx=10)

        # Placed, not gridded, so it never adds to the width the bar asks for
        # (see the class docstring). A placed widget is drawn at the size it
        # asks for, which is the size of the name as it is shown, cut or not.
        name_font = ctk.CTkFont(family=FONT_HEADING, size=20)
        self.name_label = ctk.CTkLabel(self, text=current_space, font=name_font, text_color=COCOA_INK)
        self.name_label.place(relx=0.5, rely=0.5, anchor="center")
        self._name = FittedText(self.name_label, current_space, room=self._name_room, watch=self)

    def set_current_space(self, name: str) -> None:
        self._current_space = name
        self._name.set_text(name)

    def _name_room(self) -> int:
        """How wide the name may be, in real screen pixels. The name stays in
        the middle of the bar, so it gets the same room on both sides of the
        middle: the bar's width less, on each side, the wider of the two
        buttons and the gap on either side of a button (the 10 each button is
        gridded with, scaled like the buttons are)."""
        gap = self._apply_widget_scaling(10)
        button = max(self.menu_button.winfo_reqwidth(), self.add_button.winfo_reqwidth())
        return int(self.winfo_width() - 2 * (button + 2 * gap))

    def _handle_add(self) -> None:
        if self.on_add:
            self.on_add()

    def _handle_open_spaces(self) -> None:
        if self.on_open_spaces:
            self.on_open_spaces()