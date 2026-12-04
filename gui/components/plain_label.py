import math
import tkinter

import customtkinter as ctk
from customtkinter import CTkFont, ThemeManager
from customtkinter.windows.widgets.core_widget_classes import CTkBaseClass
from customtkinter.windows.widgets.scaling.scaling_base_class import CTkScalingBaseClass


def background_behind(master) -> str:
    """The colour showing behind a transparent widget placed in master. It is
    worked out the way CustomTkinter's own widgets do it: the nearest parent
    with a real fill colour, and a (light, dark) pair resolved for the mode
    the app started in. Anything that isn't a CustomTkinter widget is asked
    for its own background."""
    if isinstance(master, (CTkBaseClass, ctk.CTk, ctk.CTkToplevel, ctk.CTkScrollableFrame)):
        fill = master.cget("fg_color")
        if fill is not None and fill != "transparent":
            return color_for_mode(fill)
        if isinstance(master, ctk.CTkScrollableFrame):
            # The frame is inside a canvas, inside a CTkFrame, inside the real parent.
            return background_behind(master.master.master.master)
        return background_behind(master.master)
    return master.cget("bg")


def color_for_mode(color) -> str:
    """A CustomTkinter colour can be a (light, dark) pair. This gives the one for
    the mode the app started in, and a single colour as it is."""
    if isinstance(color, (tuple, list)):
        return color[0] if ctk.get_appearance_mode() == "Light" else color[1]
    return color


class PlainLabel(tkinter.Label, CTkScalingBaseClass):
    """A text label that is one native window, where a CTkLabel is three: a
    frame, a canvas for the rounded corners it never needs here, and the Tk
    label that draws the text. Windows paints every one of those separately
    when a list scrolls, and with a few dozen labels on screen that is a good
    part of why hard scrolling in Settings tears at 200% display scale.

    It takes the arguments of a CTkLabel that Settings uses, and answers
    configure() and cget() the same way, so it can take a CTkLabel's place: the
    text, font and text colour, the wrap length, the anchor and justify, and
    a minimum width and height in the app's own pixels. The size is never
    smaller than that, but grows to fit the text, which is how a CTkLabel
    behaves. It has no corners, border or fill of its own. It sits on whatever
    colour its parent shows, taken once when it is made. The colour theme is
    settled at start-up, so that doesn't change while the app runs.

    CustomTkinter scales its own widgets for the display, and moves them to a
    new scale when the window changes screen. A plain Tk widget knows nothing
    about that, so this one joins the same mechanism the way CTkScrollableFrame
    does: its font, wrap length, minimum size and the padding it was packed with
    are all multiplied by the current scale, and worked out again when the
    scale changes. Pack it with pack() and nothing else; that is all Settings
    does with its labels.

    Tk only counts a label's size in pixels when it shows an image, so it
    shows a transparent 1 by 1 one. It is made per label, because a picture
    belongs to one Tk root and the tests make several."""

    def __init__(self, master, text="", width=0, height=28, text_color=None, font=None,
                 anchor="center", wraplength=0, justify="center"):
        self._blank = tkinter.PhotoImage(master=master, width=1, height=1)
        tkinter.Label.__init__(
            self, master, text=text, image=self._blank, compound="center", anchor=anchor, justify=justify,
            padx=0, pady=0, borderwidth=0, highlightthickness=0, bg=background_behind(master),
        )
        CTkScalingBaseClass.__init__(self, scaling_type="widget")

        self._desired_width = width
        self._desired_height = height
        self._wraplength = wraplength
        self._text_color = ThemeManager.theme["CTkLabel"]["text_color"] if text_color is None else text_color
        self._font = None
        self._pack_kwargs = None

        self._set_font(CTkFont() if font is None else font)
        tkinter.Label.configure(self, fg=color_for_mode(self._text_color))
        self._apply_scale_to_content()

    # ---- the CTkLabel-style interface ----

    def configure(self, cnf=None, **kwargs):
        """Accepts the same names as CTkLabel for the ones this class supports,
        and passes anything else on to Tk, so label["text"] = "..." works too.
        A size a changed value could affect is worked out again at the end."""
        if cnf:
            kwargs = {**cnf, **kwargs}
        refit = False
        if "text" in kwargs:
            refit = True
        if "font" in kwargs:
            self._set_font(kwargs.pop("font"))
            refit = True
        if "text_color" in kwargs:
            self._text_color = kwargs.pop("text_color")
            kwargs["fg"] = color_for_mode(self._text_color)
        if "wraplength" in kwargs:
            self._wraplength = kwargs.pop("wraplength")
            kwargs["wraplength"] = self._apply_widget_scaling(self._wraplength)
            refit = True
        if "width" in kwargs:
            self._desired_width = kwargs.pop("width")
            refit = True
        if "height" in kwargs:
            self._desired_height = kwargs.pop("height")
            refit = True
        if kwargs:
            tkinter.Label.configure(self, **kwargs)
        if refit:
            self._fit_size()

    def cget(self, attribute_name):
        """The values a CTkLabel reports: the font as the CTkFont it was given,
        the text colour as given, and the wrap length and size in the app's own
        pixels, not in the scaled ones Tk has. Everything else is Tk's."""
        if attribute_name == "font":
            return self._font
        if attribute_name == "text_color":
            return self._text_color
        if attribute_name == "wraplength":
            return self._wraplength
        if attribute_name == "width":
            return self._desired_width
        if attribute_name == "height":
            return self._desired_height
        return tkinter.Label.cget(self, attribute_name)

    def text_width(self) -> int:
        """The width its text alone asks for, in the app's own pixels, whatever
        minimum width it was given. A column of labels can be sized to the
        longest of its texts by asking each one this. It is the label's own
        answer, so unlike the font's measure of the text it never comes out a
        few pixels short: a Tk label asks for a little more than the font
        measures, about 3 pixels with the usual font and more with OpenDyslexic."""
        tkinter.Label.configure(self, width=0)
        asked = self.winfo_reqwidth()
        self._fit_size()
        return math.ceil(self._reverse_widget_scaling(float(asked)))

    def pack(self, **kwargs):
        """Pack the label with its padding multiplied by the scale. The call is
        kept, so the padding can be worked out again when the scale changes."""
        self._pack_kwargs = kwargs
        tkinter.Label.pack(self, **self._apply_argument_scaling(kwargs))

    def pack_forget(self):
        self._pack_kwargs = None
        tkinter.Label.pack_forget(self)

    def destroy(self):
        if isinstance(self._font, CTkFont):
            self._font.remove_size_configure_callback(self._update_font)
        CTkScalingBaseClass.destroy(self)
        tkinter.Label.destroy(self)

    # ---- scaling ----

    def _set_scaling(self, new_widget_scaling, new_window_scaling):
        super()._set_scaling(new_widget_scaling, new_window_scaling)
        self._apply_scale_to_content()
        if self._pack_kwargs is not None:
            tkinter.Label.pack(self, **self._apply_argument_scaling(self._pack_kwargs))

    def _apply_scale_to_content(self) -> None:
        tkinter.Label.configure(
            self, font=self._apply_font_scaling(self._font),
            wraplength=self._apply_widget_scaling(self._wraplength),
        )
        self._fit_size()

    def _set_font(self, font) -> None:
        if isinstance(self._font, CTkFont):
            self._font.remove_size_configure_callback(self._update_font)
        self._font = font
        if isinstance(font, CTkFont):
            font.add_size_configure_callback(self._update_font)
        tkinter.Label.configure(self, font=self._apply_font_scaling(font))

    def _update_font(self) -> None:
        """A CTkFont this label uses was given a new size."""
        tkinter.Label.configure(self, font=self._apply_font_scaling(self._font))
        self._fit_size()

    def _fit_size(self) -> None:
        """Make the label at least its minimum width and height, and no smaller
        than its text. Tk is asked for the size of the text alone first, and the
        minimum is only set when the text is smaller than it, so a longer text
        or a bigger font still gets its room. Tk works out a label's size as
        soon as it is configured, so the answer can be read straight away."""
        tkinter.Label.configure(self, width=0, height=0)
        minimum_width = self._apply_widget_scaling(self._desired_width)
        minimum_height = self._apply_widget_scaling(self._desired_height)
        if self.winfo_reqwidth() < minimum_width:
            tkinter.Label.configure(self, width=minimum_width)
        if self.winfo_reqheight() < minimum_height:
            tkinter.Label.configure(self, height=minimum_height)
