#!/usr/bin/env python3

from pathlib import Path
import sys, traceback

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from theme_widgets import Gtk, GLib, Mascot, on_screen

assert Gtk.init_check()[0]
window = Gtk.Window()
window.set_default_size(220, 220)
scroll = Gtk.ScrolledWindow()
scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
mascots = [Mascot("pikachu", 32) for _ in range(20)]
for mascot in mascots:
    box.pack_start(mascot, False, False, 0)
scroll.add(box)
window.add(scroll)
window.show_all()
state = {"done": False, "error": None}


def guard(fn):
    def run():
        try:
            return fn()
        except Exception as error:
            traceback.print_exc()
            state["error"] = error
            Gtk.main_quit()
            return False

    return run


def tick():
    for mascot in mascots:
        if on_screen(mascot):
            mascot.advance()
        elif mascot.playing:
            mascot.pause()
    return True


@guard
def top():
    assert on_screen(mascots[0]) and not on_screen(mascots[-1])
    assert mascots[-1].get_mapped(), "mapped alone must not imply visible"
    assert mascots[0].frames_rendered >= 2
    assert mascots[-1].frames_rendered == 0
    adjustment = scroll.get_vadjustment()
    adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())
    state["first_count"] = mascots[0].frames_rendered
    GLib.timeout_add(600, bottom)
    return False


@guard
def bottom():
    assert not on_screen(mascots[0]) and on_screen(mascots[-1])
    assert mascots[0].frames_rendered == state["first_count"]
    assert mascots[-1].frames_rendered >= 2
    window.hide()
    assert not any(on_screen(m) for m in mascots)
    state["done"] = True
    Gtk.main_quit()
    return False


GLib.timeout_add(63, tick)
GLib.timeout_add(600, top)
Gtk.main()
window.destroy()
assert state["error"] is None, state["error"]
assert state["done"]
print("PASS: somente ícones dentro da área visível animam; rolagem alterna os ativos.")
