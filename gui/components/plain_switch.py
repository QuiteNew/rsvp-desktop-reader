import sys
import tkinter

from customtkinter import CTkCanvas, CTkFont, DrawEngine, ThemeManager
from customtkinter.windows.widgets.scaling.scaling_base_class import CTkScalingBaseClass

from gui.components.plain_label import background_behind, color_for_mode

# The size of a CTkSwitch at its defaults, in the app's own pixels. The widget
# is HEIGHT tall, the switch itself is SWITCH_WIDTH by SWITCH_HEIGHT at its left
# edge, and the text starts GAP to the right of it.
HEIGHT = 24
MIN_WIDTH = 100
SWITCH_WIDTH = 36
SWITCH_HEIGHT = 18
GAP = 6

# The parts CustomTkinter's drawing code tags, which get recoloured one by one.
PART_TAGS = ("border_parts", "inner_parts", "progress_parts", "slider_parts")


class PlainSwitch(CTkCanvas, CTkScalingBaseClass):
    """An on/off switch that is one native window, where a CTkSwitch is four: a
    frame, a background canvas, the canvas the switch is drawn on, and a Tk label
    for its text. Windows paints each of those separately when a list scrolls, so
    the switches add a good part of the windows that tear when Settings is
    scrolled hard at 200% display scale.

    This one is a single canvas that draws the switch and the text itself. The
    switch is drawn with CustomTkinter's own drawing code, the same call a
    CTkSwitch makes, so it looks the same as one at every display scale. It used
    to be built from two ovals and a rectangle, which Windows draws a pixel
    apart at the bottom: it fills an oval one pixel bigger than a rectangle with
    the same corners, and the track showed a step where they met.

    It takes the arguments Settings gives one: the text, font and colours, a
    command, and a minimum width and height. It answers select(), deselect(),
    toggle() and get() the same way. Clicking anywhere on it, the text included,
    toggles it. select() and deselect() change it without calling the command,
    and toggle() calls it after, as a CTkSwitch does. get() returns 1 or 0.

    It leaves out what Settings never uses: a disabled state, a variable and
    custom on and off values. The knob changes colour under the pointer when it
    has a hover colour that differs from its own.

    Like PlainLabel, it sits on whatever colour its parent shows, taken once
    when it is made, since the colour theme is settled at start-up. It follows
    CustomTkinter's display scaling the way CustomTkinter's own widgets do: the
    font, its size and the padding it was packed with are all multiplied by the
    current scale, and worked out again when the scale changes. Pack it with
    pack() and nothing else; that is all Settings does with its switches."""

    def __init__(self, master, text="", font=None, text_color=None, progress_color=None,
                 fg_color=None, button_color=None, button_hover_color=None, command=None,
                 width=MIN_WIDTH, height=HEIGHT):
        theme = ThemeManager.theme["CTkSwitch"]
        CTkCanvas.__init__(
            self, master, bg=background_behind(master), highlightthickness=0, borderwidth=0,
        )
        CTkScalingBaseClass.__init__(self, scaling_type="widget")

        self._text = text
        self._command = command
        self._desired_width = width
        self._desired_height = height
        self._text_color = theme["text_color"] if text_color is None else text_color
        self._progress_color = theme["progress_color"] if progress_color is None else progress_color
        self._fg_color = theme["fg_color"] if fg_color is None else fg_color
        self._button_color = theme["button_color"] if button_color is None else button_color
        self._button_hover_color = theme["button_hover_color"] if button_hover_color is None else button_hover_color
        self._corner_radius = theme["corner_radius"]
        self._border_width = theme["border_width"]
        self._button_length = theme["button_length"]
        self._draw_engine = DrawEngine(self)
        self._font = None
        self._on = False
        self._hovered = False
        self._pack_kwargs = None

        self._set_font(CTkFont() if font is None else font)
        cursor = {"win32": "hand2", "darwin": "pointinghand"}.get(sys.platform)
        if cursor:
            tkinter.Canvas.configure(self, cursor=cursor)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self._draw()

    # ---- the CTkSwitch-style interface ----

    def select(self) -> None:
        self._on = True
        self._draw()

    def deselect(self) -> None:
        self._on = False
        self._draw()

    def toggle(self) -> None:
        self._on = not self._on
        self._draw()
        if self._command is not None:
            self._command()

    def get(self) -> int:
        return 1 if self._on else 0

    def configure(self, cnf=None, **kwargs):
        """Accepts the same names as CTkSwitch for the ones this class supports,
        and passes anything else on to Tk. The switch is drawn again at the end
        if something it shows changed."""
        if cnf:
            kwargs = {**cnf, **kwargs}
        redraw = False
        if "text" in kwargs:
            self._text = kwargs.pop("text")
            redraw = True
        if "font" in kwargs:
            self._set_font(kwargs.pop("font"))
            redraw = True
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        for name in ("text_color", "progress_color", "fg_color", "button_color", "button_hover_color"):
            if name in kwargs:
                setattr(self, f"_{name}", kwargs.pop(name))
                redraw = True
        if "width" in kwargs:
            self._desired_width = kwargs.pop("width")
            redraw = True
        if "height" in kwargs:
            self._desired_height = kwargs.pop("height")
            redraw = True
        if kwargs:
            tkinter.Canvas.configure(self, **kwargs)
        if redraw:
            self._draw()

    def cget(self, attribute_name):
        """The values a CTkSwitch reports: the font as the CTkFont it was given,
        the colours as given, and the size in the app's own pixels, not in the
        scaled ones Tk has. Everything else is Tk's."""
        own = {
            "text": self._text, "font": self._font, "command": self._command,
            "text_color": self._text_color, "progress_color": self._progress_color,
            "fg_color": self._fg_color, "button_color": self._button_color,
            "button_hover_color": self._button_hover_color,
            "width": self._desired_width, "height": self._desired_height,
        }
        if attribute_name in own:
            return own[attribute_name]
        return tkinter.Canvas.cget(self, attribute_name)

    def pack(self, **kwargs):
        """Pack the switch with its padding multiplied by the scale. The call is
        kept, so the padding can be worked out again when the scale changes."""
        self._pack_kwargs = kwargs
        tkinter.Canvas.pack(self, **self._apply_argument_scaling(kwargs))

    def pack_forget(self):
        self._pack_kwargs = None
        tkinter.Canvas.pack_forget(self)

    def destroy(self):
        if isinstance(self._font, CTkFont):
            self._font.remove_size_configure_callback(self._update_font)
        CTkScalingBaseClass.destroy(self)
        tkinter.Canvas.destroy(self)

    # ---- scaling and fonts ----

    def _set_scaling(self, new_widget_scaling, new_window_scaling):
        super()._set_scaling(new_widget_scaling, new_window_scaling)
        self._draw()
        if self._pack_kwargs is not None:
            tkinter.Canvas.pack(self, **self._apply_argument_scaling(self._pack_kwargs))

    def _set_font(self, font) -> None:
        if isinstance(self._font, CTkFont):
            self._font.remove_size_configure_callback(self._update_font)
        self._font = font
        if isinstance(font, CTkFont):
            font.add_size_configure_callback(self._update_font)

    def _update_font(self) -> None:
        """A CTkFont this switch uses was given a new size."""
        self._draw()

    # ---- drawing ----

    def _on_click(self, event=None) -> None:
        self.toggle()

    def _on_enter(self, event=None) -> None:
        self._set_hovered(True)

    def _on_leave(self, event=None) -> None:
        self._set_hovered(False)

    def _set_hovered(self, hovered: bool) -> None:
        self._hovered = hovered
        knob = self._knob_color()
        self.itemconfig("slider_parts", fill=knob, outline=knob)

    def _knob_color(self) -> str:
        hover = self._hovered and self._button_hover_color != self._button_color
        return color_for_mode(self._button_hover_color if hover else self._button_color)

    def _draw(self) -> None:
        """Draw everything again, and size the canvas to fit: at least the
        minimum width and height, and wider if the text needs it. It is a handful
        of canvas items, so it is simpler to redraw than to move them about."""
        scale = self._get_widget_scaling()
        switch_width, switch_height = round(SWITCH_WIDTH * scale), round(SWITCH_HEIGHT * scale)
        height = round(self._desired_height * scale)
        # The row a CTkSwitch puts its switch on, which is the exact middle. This
        # was checked against a real CTkSwitch from 100% to 250% display scale.
        top = (height - switch_height) // 2
        behind = self.cget("bg")

        self.delete("all")
        self._aa_circle_canvas_ids.clear()
        scaled = self._apply_widget_scaling
        self._draw_engine.draw_rounded_slider_with_border_and_button(
            scaled(SWITCH_WIDTH), scaled(SWITCH_HEIGHT), scaled(self._corner_radius),
            scaled(self._border_width), scaled(self._button_length), scaled(self._corner_radius),
            1 if self._on else 0, "w",
        )
        for tag in PART_TAGS:
            self.move(tag, 0, top)

        # CustomTkinter draws its round parts a little past the switch's box and
        # lets the edge of the switch's own canvas cut them off. This canvas is the
        # whole widget, so strips of the colour behind it cut them off instead.
        for left, above, right, below in (
            (-2, top - 4, switch_width + 2, top),
            (-2, top + switch_height, switch_width + 2, top + switch_height + 4),
            (switch_width, top - 4, switch_width + 2, top + switch_height + 4),
        ):
            self.create_rectangle(left, above, right, below, fill=behind, width=0, tags="edge")

        # The track has no border of its own, so its border parts take the colour
        # behind the switch. The progress parts are the stretch behind the knob.
        self.itemconfig("border_parts", fill=behind, outline=behind)
        track = color_for_mode(self._fg_color)
        self.itemconfig("inner_parts", fill=track, outline=track)
        progress = color_for_mode(self._progress_color)
        self.itemconfig("progress_parts", fill=progress, outline=progress)
        knob = self._knob_color()
        self.itemconfig("slider_parts", fill=knob, outline=knob)

        self.create_text(
            switch_width + round(GAP * scale), height / 2 - 1, text=self._text, anchor="w",
            font=self._apply_font_scaling(self._font), fill=color_for_mode(self._text_color), tags="label",
        )
        text_right = self.bbox("label")[2]
        width = max(round(self._desired_width * scale), text_right + 2)
        tkinter.Canvas.configure(self, width=width, height=height)
