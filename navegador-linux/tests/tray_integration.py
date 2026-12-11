#!/usr/bin/env python3
from pathlib import Path
from http.server import ThreadingHTTPServer
import os, sys, tempfile, threading, time, traceback, json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
scratch = tempfile.TemporaryDirectory(prefix="sigma-tray-test-")
for key, folder in [
    ("XDG_CONFIG_HOME", "config"),
    ("XDG_DATA_HOME", "data"),
    ("XDG_CACHE_HOME", "cache"),
]:
    os.environ[key] = str(Path(scratch.name) / folder)
from integration import Fixture
from sigma_deck import SigmaDeck, Gio, GLib, Gtk
from tray import ITEM, MENU

assert Gtk.init_check()[0]
server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
threading.Thread(target=server.serve_forever, daemon=True).start()
app = SigmaDeck(test_origin=f"http://127.0.0.1:{server.server_port}/")
app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
state = {"done": False, "error": None, "deadline": time.monotonic() + 20}


def guard(fn):
    def run(*args):
        try:
            return fn(*args)
        except Exception as error:
            traceback.print_exc()
            state["error"] = repr(error)
            app.quit()
            return False

    return run


def later(delay, fn):
    GLib.timeout_add(delay, guard(fn))


def call(path, interface, method, parameters, callback):
    @guard
    def finish(bus, result):
        callback(bus.call_finish(result).unpack())

    app.tray.bus.call(
        app.tray.name,
        path,
        interface,
        method,
        parameters,
        None,
        Gio.DBusCallFlags.NONE,
        3000,
        None,
        finish,
    )


def evaluate(callback):
    page = app.pages[state["key"]]

    @guard
    def finish(view, result):
        callback(json.loads(view.evaluate_javascript_finish(result).to_string()))

    page.view.evaluate_javascript(
        "JSON.stringify({marker,ticks})", -1, None, None, None, finish
    )


def start():
    state["key"] = app.add_account("Teste da bandeja")["id"]
    later(100, ready)
    return False


def ready():
    assert time.monotonic() < state["deadline"], (
        "Bandeja não ficou disponível no desktop"
    )
    if (
        not app.tray
        or not app.tray.is_embedded()
        or app.pages[state["key"]].view.is_loading()
    ):
        return True
    assert app.tray.ready
    call("/Menu", MENU, "GetLayout", GLib.Variant("(iias)", (0, -1, [])), layout)
    return False


def layout(data):
    children = data[1][2]
    assert [c[1]["label"] for c in children] == [
        "Abrir Idle Web",
        "Sair e encerrar contas",
    ], data
    call("/Menu", MENU, "GetGroupProperties", GLib.Variant("(aias)", ([], [])), group)


def group(data):
    assert len(data[0]) == 3, data
    evaluate(hide)


def hide(data):
    state["before"] = data
    state["view"] = app.pages[state["key"]].view
    app.recollect()
    assert not app.window.get_visible() and not app.window.get_mapped()
    assert app.animation_timer is None
    later(600, hidden)


def hidden():
    def checked(data):
        assert data["marker"] == state["before"]["marker"]
        assert data["ticks"] > state["before"]["ticks"], (
            "Timer do jogo parou ao ocultar a janela"
        )
        call(
            "/StatusNotifierItem",
            ITEM,
            "Activate",
            GLib.Variant("(ii)", (0, 0)),
            lambda _data: later(150, restored),
        )

    evaluate(checked)
    return False


def restored():
    assert app.window.get_visible() and app.window.get_mapped()
    assert app.pages[state["key"]].view is state["view"]
    app.recollect()
    assert not app.window.get_visible()
    call(
        "/Menu",
        MENU,
        "Event",
        GLib.Variant("(isvu)", (1, "clicked", GLib.Variant("i", 0), 0)),
        lambda _data: later(150, menu_restored),
    )
    return False


def menu_restored():
    assert app.window.get_visible()
    state["exit_called"] = False
    app.tray.exit_app = lambda: state.update(exit_called=True)
    call(
        "/Menu",
        MENU,
        "Event",
        GLib.Variant("(isvu)", (2, "clicked", GLib.Variant("i", 0), 0)),
        lambda _data: later(150, exit_checked),
    )
    return False


def exit_checked():
    assert time.monotonic() < state["deadline"], "O clique em Sair não foi despachado"
    if not state["exit_called"]:
        return True
    app.recollect()
    assert not app.window.get_visible()
    app.tray.set_ready(False)
    assert app.window.get_visible(), (
        "Janela não voltou quando a bandeja ficou indisponível"
    )
    app.recollect()
    assert app.window.get_visible(), "Sem bandeja, a janela não deve desaparecer"
    state["done"] = True
    app.quit()
    return False


app.connect("activate", lambda *_: later(150, start))
app.run([sys.argv[0]])
server.shutdown()
server.server_close()
scratch.cleanup()
assert state["error"] is None, state["error"]
assert state["done"]
print(
    "PASS: bandeja Wayland real, menu, ocultar/restaurar, timer em segundo plano e perda de bandeja."
)
