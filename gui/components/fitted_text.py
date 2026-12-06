"""Text that is cut down to the room it has, with "…" at the end.

Tk has no built-in way to shorten a label's text, so a name longer than its
place is simply cut off mid-letter, or, worse, makes its whole column wider.
FittedText keeps a CustomTkinter label or button showing as much of its text
as fits and ends it with "…" when it doesn't all fit. The full text comes back
as soon as there is room for it again, for example when the window is made
wider.

How much fits is decided by core/text_fit.py's fit_text(). This file only
supplies the two things that need Tk: how much room there is, and how wide a
piece of text would be drawn."""
import tkinter

from core.text_fit import fit_text


def text_label_of(widget) -> tkinter.Label:
    """The plain Tk label that draws the text inside a CustomTkinter label or
    button. Both keep it in a private attribute, which differs between the two
    (customtkinter==6.0.0, pinned in requirements.txt)."""
    inner = getattr(widget, "_text_label", None)
    return inner if inner is not None else widget._label


def padding_around_text(widget) -> int:
    """How many pixels a CustomTkinter label or button keeps around its text,
    both sides together. Whatever room a widget has, the text gets that much
    less of it.

    The padding is read from the widget's own grid settings, which
    CustomTkinter makes when it builds the widget: a button keeps its text
    in a grid between padding columns of a set minimum size, and a label
    grids its text with some padx. It is not worked out from where the text
    sits inside the widget, because that is only known once Tk has laid the
    text out. On Windows the first fit can come before that, when the text
    still says it starts at 0, and a name fitted then would be a few
    letters too long for its button, cut off at the right with its "…" out
    of sight."""
    inner = text_label_of(widget)
    info = inner.grid_info()
    own_column = int(info["column"])
    columns, _ = widget.grid_size()
    padding = sum(
        int(float(widget.grid_columnconfigure(column)["minsize"]))
        for column in range(columns) if column != own_column
    )
    # Tk gives padx as one number when both sides are the same, and as a
    # pair when they differ.
    padx = info["padx"]
    if not isinstance(padx, (tuple, list)):
        padx = widget.tk.splitlist(str(padx))
    padx = [int(float(side)) for side in padx]
    return padding + (sum(padx) if len(padx) == 2 else 2 * padx[0])


class FittedText:
    """Keeps a CustomTkinter label or button showing as much of a text as fits.

    By default the room is the widget's own width less the padding it keeps on
    each side of its text, which suits a widget that is given its width by its
    row, like a name in a list. A widget whose width follows its text instead
    can pass room, a function that says how many pixels the text may take, and
    watch, the widget whose size changes when that room does. The text is
    fitted again each time watch (by default the widget itself) changes size.

    Some text can be kept whole at the end with ending, for a name that is
    followed by something that must stay readable, like the position that comes
    after a bookmark's name. Only the text is cut, and the ending stays after
    its "…".

    Widths are in real screen pixels throughout, both the room and the text, so
    the display scale never has to be applied here."""

    def __init__(self, widget, text: str, room=None, watch=None, ending: str = ""):
        self._widget = widget
        self._text = text
        self._ending = ending
        self._room = room or self._room_inside_widget
        # A plain label that is never put on screen. It is only asked how wide
        # a piece of text would be drawn, see _text_width().
        self._ruler = tkinter.Label(widget)
        # Added next to CustomTkinter's own handler, never in its place
        # (CTkLabel.bind() would bind the inner widgets instead, see
        # gui/components/wrapping_label.py).
        tkinter.Misc.bind(watch or widget, "<Configure>", self.refit, add="+")
        self.refit()

    @property
    def text(self) -> str:
        """The whole text, however much of it is showing. The ending is not
        part of it."""
        return self._text

    def set_text(self, text: str) -> None:
        self._text = text
        self.refit()

    def refit(self, event=None) -> None:
        """Show as much of the whole text as fits right now. It always starts
        again from the whole text, so a name cut short in a narrow window comes
        back in full when the window is made wider."""
        if not self._widget.winfo_exists():
            # A row can be destroyed while a resize event for it is still on
            # its way.
            return
        room = self._room()
        if room <= 1:
            # Not laid out yet. The whole text for now: the first resize brings
            # the real room and cuts it if needed.
            shown = self._text
        else:
            # The ending is measured along with every try, so the text is cut
            # to what is left of the room once the ending has taken its share.
            shown = fit_text(
                self._text, room, lambda piece: self._text_width(piece + self._ending),
            )
        shown += self._ending
        if shown != self._widget.cget("text"):
            self._widget.configure(text=shown)

    def _room_inside_widget(self) -> int:
        """The widget's width less the padding around its text."""
        return self._widget.winfo_width() - padding_around_text(self._widget)

    def _text_width(self, text: str) -> int:
        """How wide the widget would draw this text, in real screen pixels.

        It asks the hidden ruler label, set up like the one inside the widget,
        with the same font (which already has the display scale applied) and
        the same border and padding. A button's inner label has a 1 pixel
        border that a label's has not, so leaving that out made a name 2 pixels
        too wide for its room. Asking a label also gives the width the real one
        will have, which the font's own measure of the text does not quite."""
        inner = text_label_of(self._widget)
        self._ruler.configure(
            font=inner.cget("font"), text=text,
            borderwidth=inner.cget("borderwidth"), padx=inner.cget("padx"),
            highlightthickness=inner.cget("highlightthickness"),
        )
        return self._ruler.winfo_reqwidth()
