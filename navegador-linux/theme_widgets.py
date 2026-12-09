import time, json, math
from functools import lru_cache
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, GdkPixbuf, GLib
from themes import THEMES, get_theme, ASSET_ROOT

ART_ROOT = ASSET_ROOT
ANIMATION_FPS = 16


def scaled(image, size):
    factor = min(size / image.get_width(), size / image.get_height())
    return image.scale_simple(
        max(1, round(image.get_width() * factor)),
        max(1, round(image.get_height() * factor)),
        GdkPixbuf.InterpType.BILINEAR,
    )


@lru_cache(maxsize=52)
def pixbuf(theme_id, size=44):
    image = GdkPixbuf.Pixbuf.new_from_file(str(ART_ROOT / (theme_id + ".png")))
    return scaled(image, size)


@lru_cache(maxsize=1)
def animation_metadata():
    return json.loads((ART_ROOT / "animations.json").read_text())


def timestamp(microseconds):
    value = GLib.TimeVal()
    value.tv_sec = microseconds // 1_000_000
    value.tv_usec = microseconds % 1_000_000
    return value


def animation_frames(theme_id, size=44):
    return cached_animation_frames(theme_id, size)


@lru_cache(maxsize=52)
def cached_animation_frames(theme_id, size):
    metadata = animation_metadata()[theme_id]
    animation = GdkPixbuf.PixbufAnimation.new_from_file(
        str(ART_ROOT / (theme_id + ".gif"))
    )

    count = min(32, max(12, math.ceil(metadata["duration_ms"] * ANIMATION_FPS / 1000)))
    anchor = int(time.time()) * 1_000_000
    iterator = animation.get_iter(timestamp(anchor))
    frames = []
    for index in range(count):
        offset = index * metadata["duration_ms"] / count
        iterator.advance(timestamp(anchor + int(offset) * 1000 + 1000))
        frames.append(scaled(iterator.get_pixbuf(), size))
    return tuple(frames)


def on_screen(widget):

    if not widget.get_mapped():
        return False
    parent = widget.get_parent()
    while parent:
        if isinstance(parent, Gtk.Viewport):
            point = widget.translate_coordinates(parent, 0, 0)
            if point is None:
                return False
            x, y = point
            area = parent.get_allocation()
            if (
                x + widget.get_allocated_width() <= 0
                or y + widget.get_allocated_height() <= 0
                or x >= area.width
                or y >= area.height
            ):
                return False
        parent = parent.get_parent()
    return True


class Mascot(Gtk.Image):
    def __init__(self, theme_id, size=44):
        super().__init__()
        self.size = size
        self.set_size_request(size, size)
        self.frames_rendered = 0
        self.playing = False
        self.set_theme(theme_id)

    def set_theme(self, theme_id):
        self.theme_id = get_theme(theme_id)["id"]
        self.frames = animation_frames(self.theme_id, self.size)
        self.duration = animation_metadata()[self.theme_id]["duration_ms"] / 1000
        self.still = self.frames[0]
        self.pause()

    def pause(self):
        self.playing = False
        self.epoch = None
        self.frame_index = 0
        self.set_from_pixbuf(self.still)

    def advance(self, now=None):
        if not self.get_mapped():
            return
        now = time.monotonic() if now is None else now
        if self.epoch is None:
            self.epoch = now
        self.playing = True
        index = min(
            len(self.frames) - 1,
            int(
                ((now - self.epoch) % self.duration) / self.duration * len(self.frames)
            ),
        )
        if index != self.frame_index:
            self.frame_index = index
            self.set_from_pixbuf(self.frames[index])
            self.frames_rendered += 1


class ThemeDialog(Gtk.Dialog):
    def __init__(self, parent, theme_ids, first_run=False):
        super().__init__(
            title="Escolha seus parceiros" if first_run else "Mascotes das contas",
            transient_for=parent,
            modal=True,
        )
        self.set_default_size(740, 760)
        self.add_buttons(
            "Depois" if first_run else "Cancelar",
            Gtk.ResponseType.CANCEL,
            "Aplicar mascote",
            Gtk.ResponseType.OK,
        )
        self.set_default_response(Gtk.ResponseType.OK)
        self.draft = list(theme_ids)
        self.account = 0
        self.updating = False
        self.tiles = {}
        box = self.get_content_area()
        box.set_spacing(12)
        box.set_border_width(16)
        label = Gtk.Label(
            label="Escolha um Pokémon para representar a conta na lateral e no cabeçalho.",
            xalign=0,
        )
        label.set_line_wrap(True)
        box.pack_start(label, False, False, 0)
        tabs = Gtk.Box(spacing=8)
        self.tabs = []
        for i in range(len(theme_ids)):
            button = Gtk.ToggleButton(
                label=f"Conta {i + 1}" if len(theme_ids) > 1 else "Mascote da conta"
            )
            button.connect("clicked", lambda _b, n=i: self.select_account(n))
            self.tabs.append(button)
            tabs.pack_start(button, True, True, 0)
        box.pack_start(tabs, False, False, 0)
        previews = Gtk.Box(spacing=14)
        self.previews = []
        for i in range(len(theme_ids)):
            card = Gtk.Box(spacing=8)
            image = Gtk.Image()
            name = Gtk.Label(xalign=0)
            card.pack_start(image, False, False, 0)
            card.pack_start(name, True, True, 0)
            previews.pack_start(card, True, True, 0)
            self.previews.append((image, name))
        box.pack_start(previews, False, False, 0)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_min_content_height(290)
        flow = Gtk.FlowBox()
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_min_children_per_line(4)
        flow.set_max_children_per_line(4)
        flow.set_column_spacing(8)
        flow.set_row_spacing(8)
        for theme in THEMES:
            button = Gtk.ToggleButton()
            button.set_size_request(146, 112)
            button.get_style_context().add_class("theme-tile-" + theme["id"])
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            content.pack_start(
                Gtk.Image.new_from_pixbuf(pixbuf(theme["id"], 64)), False, False, 0
            )
            content.pack_start(Gtk.Label(label=theme["name"]), False, False, 0)
            region = Gtk.Label(label=theme["region"])
            region.get_style_context().add_class("muted")
            content.pack_start(region, False, False, 0)
            button.add(content)
            button.set_tooltip_text(theme["kind"] + " · " + theme["region"])
            button.connect(
                "clicked", lambda _b, key=theme["id"]: self.select_theme(key)
            )
            self.tiles[theme["id"]] = button
            flow.add(button)
        scroller.add(flow)
        box.pack_start(scroller, True, True, 0)
        hint = Gtk.Label(
            label="Animações leves apenas nos mascotes. Desative em Preferências quando quiser.",
            xalign=0,
        )
        hint.set_line_wrap(True)
        hint.get_style_context().add_class("muted")
        box.pack_start(hint, False, False, 0)
        self.update_preview()
        box.show_all()

    def select_account(self, index):
        if self.updating:
            return
        self.account = index
        self.update_preview()

    def select_theme(self, theme_id):
        if self.updating:
            return
        self.draft[self.account] = get_theme(theme_id)["id"]
        self.update_preview()

    def update_preview(self):
        self.updating = True
        for i, button in enumerate(self.tabs):
            button.set_active(i == self.account)
        for theme_id, button in self.tiles.items():
            button.set_active(theme_id == self.draft[self.account])
        for i, (image, label) in enumerate(self.previews):
            theme = get_theme(self.draft[i])
            image.set_from_pixbuf(pixbuf(theme["id"], 64))
            label.set_text(
                f"Conta {i + 1}\n{theme['name']}"
                if len(self.draft) > 1
                else theme["name"]
            )
        self.updating = False
