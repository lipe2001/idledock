#!/usr/bin/env python3

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json, os, subprocess, sys, tempfile, threading, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"""<!doctype html><meta charset="utf-8"><title>Idle de teste</title><style>body{background:#17232c;color:#d4e6ef;font:18px sans-serif;padding:24px}small{color:#a2bbc9}</style><h1>Idle de teste local</h1><p>Perfil temporario independente.</p><small>Nenhuma conta real conectada.</small><script>window.marker=Math.random().toString();window.ticks=0;setInterval(()=>ticks++,100);</script>"""
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def worker(phase, url):
    from sigma_deck import SigmaDeck, Gio, GLib, Gtk, Gdk
    from account_dialog import AccountDialog
    from theme_widgets import animation_frames
    from themes import THEMES

    assert Gtk.init_check()[0]
    app = SigmaDeck(test_origin=url)
    app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
    state = {"error": None, "done": False}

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

    def later(ms, fn):
        GLib.timeout_add(ms, guard(fn))

    def evaluate(key, code, callback):
        view = app.pages[key].view

        @guard
        def result(v, r):
            callback(json.loads(v.evaluate_javascript_finish(r).to_string()))

        view.evaluate_javascript(
            "JSON.stringify(" + code + ")", -1, None, None, None, result
        )

    @guard
    def begin():
        if phase == "write":
            assert not app.pages and not app.settings["accounts"]
            assert app.content.get_visible_child_name() == "empty"
            dialog = AccountDialog(app.window)
            assert dialog.values()["url"] == "https://poke.sigmaproject.online/"
            dialog.idle_combo.set_active(1)
            dialog.url_entry.set_text("http://bad.example")
            try:
                dialog.values()
                raise AssertionError("invalid URL accepted")
            except ValueError:
                pass
            dialog.url_entry.set_text("https://custom-idle.example/play")
            assert dialog.values()["url"] == "https://custom-idle.example/play"
            dialog.response(Gtk.ResponseType.CANCEL)
            dialog.destroy()
            assert not app.settings["accounts"]
            for i, theme in enumerate(("treecko", "mudkip", "pikachu")):
                app.add_account(
                    "Conta " + str(i + 1),
                    "https://idle" + str(i) + ".example/play",
                    theme,
                )
        else:
            assert len(app.settings["accounts"]) == 3
            assert len(app.pages) == 2, (
                "restart should lazily restore only visible pages"
            )
            assert [a["theme"] for a in app.settings["accounts"]] == [
                "bulbasaur",
                "mudkip",
                "pikachu",
            ]
            for account in app.settings["accounts"]:
                app.select(account["id"])
        state["keys"] = [a["id"] for a in app.settings["accounts"]]
        state["deadline"] = __import__("time").monotonic() + 25
        later(100, loaded)
        return False

    def loaded():
        if any(
            p.view.is_loading() or p.recovery.status != "Página carregada"
            for p in app.pages.values()
        ):
            assert __import__("time").monotonic() < state["deadline"], (
                "fixture load timeout"
            )
            return True
        state["pending"] = list(state["keys"])
        identities()
        return False

    def identities():
        if not state["pending"]:
            checks()
            return
        key = state["pending"].pop(0)
        js = (
            "(()=>{const before=localStorage.getItem('identity');const cookie=document.cookie;localStorage.setItem('identity',%s);document.cookie='identity='+%s+';path=/;max-age=3600';return {before,cookie,after:localStorage.getItem('identity'),marker,ticks};})()"
            % (json.dumps(key), json.dumps(key))
        )

        def result(data):
            assert data["before"] == (key if phase == "read" else None), data
            assert data["cookie"] == ("identity=" + key if phase == "read" else ""), (
                data
            )
            assert data["after"] == key
            state.setdefault("snapshots", {})[key] = data
            identities()

        evaluate(key, js, result)

    def checks():
        keys = state["keys"]
        a, b, c = keys
        assert app.sidebar.get_children()[0].get_allocated_height() > 400, (
            "settings scroller must fill sidebar"
        )
        sidebar_box = app.sidebar.get_children()[0].get_child().get_child()
        sections = [w for w in sidebar_box.get_children() if isinstance(w, Gtk.Expander)]
        assert [w.get_label_widget().get_text() for w in sections] == [
            "Opções da conta", "Visualização", "Preferências"
        ]
        assert not any(w.get_expanded() for w in sections)
        sections[0].set_expanded(True)
        sections[1].set_expanded(True)
        assert not sections[0].get_expanded() and sections[1].get_expanded()
        sections[1].set_expanded(False)
        assert len(app.pages) == 3 and len(app.settings["visible_ids"]) == 2
        assert sum(p.get_mapped() for p in app.pages.values()) <= 2
        views = {k: p.view for k, p in app.pages.items()}
        app.select(a)
        app.select(b)
        app.select(c)
        assert a not in app.settings["visible_ids"]
        assert app.pages[a].view.get_is_muted()
        assert not app.pages[c].view.get_is_muted()
        app.select(a)
        assert app.pages[a].view is views[a]
        assert not app.pages[a].view.get_is_muted()
        event = Gdk.Event.new(Gdk.EventType.SCROLL)
        event.state = Gdk.ModifierType.CONTROL_MASK
        event.direction = Gdk.ScrollDirection.UP
        before = app.workspace.find(a)["zoom"]
        assert app.pages[a].view.emit("scroll-event", event)
        assert abs(app.pages[a].view.get_zoom_level() - before - 0.1) < 0.001
        event.direction = Gdk.ScrollDirection.DOWN
        assert app.on_account_scroll(a, event)
        assert abs(app.workspace.find(a)["zoom"] - before) < 0.001
        event.direction = Gdk.ScrollDirection.SMOOTH
        event.delta_x = 0
        event.delta_y = -1
        assert app.on_account_scroll(a, event)
        assert abs(app.workspace.find(a)["zoom"] - before - 0.1) < 0.001
        app.change_zoom(-0.1, a)
        event.state = 0
        assert not app.on_account_scroll(a, event)
        app.change_zoom(100, a)
        assert app.workspace.find(a)["zoom"] == 2
        app.change_zoom(-100, a)
        assert app.workspace.find(a)["zoom"] == 0.5
        app.change_zoom(0.5, a)
        pair = list(app.settings["visible_ids"])
        zoom = app.workspace.find(a)["zoom"]
        app.pages[a].focus_button.clicked()
        assert app.settings["visible_ids"] == [a]
        assert "Voltar" in app.pages[a].focus_button.get_tooltip_text()
        app.pages[a].focus_button.clicked()
        assert app.settings["visible_ids"] == pair
        assert app.workspace.find(a)["zoom"] == zoom
        assert all(app.pages[k].view is views[k] for k in views)
        app.apply_layout(False)
        assert app.settings["visible_ids"] == [a]
        assert not app.pages[b].get_mapped()
        app.select(b)
        assert app.settings["visible_ids"] == [b]
        app.apply_layout(True)
        assert len(app.settings["visible_ids"]) == 2
        app.toggle_panel("sidebar_visible")
        assert not app.sidebar.get_visible() and app.restore_bar.get_visible()
        app.toggle_panel("header_visible")
        assert all(not p.header.get_visible() for p in app.pages.values())
        assert app.animation_timer is not None, (
            "rail mascots should keep animating when headers are hidden"
        )
        app.do_activate()
        assert not app.sidebar.get_visible() and app.parking.get_visible() == False
        app.toggle_panel("sidebar_visible")
        app.toggle_panel("header_visible")
        for theme in THEMES:
            frames = animation_frames(theme["id"])
            assert 12 <= len(frames) <= 32, theme["id"]
            assert len({bytes(f.get_pixels()) for f in frames}) >= 8, theme["id"]
        app.select(a)

        def cancel():
            if not app.theme_dialog:
                return True
            app.theme_dialog.select_theme("charmander")
            app.theme_dialog.response(Gtk.ResponseType.CANCEL)
            return False

        original = app.active_account()["theme"]
        later(40, cancel)
        app.choose_themes()
        assert app.active_account()["theme"] == original
        app.update_account(
            a, dict(name="Conta 1", url=app.active_account()["url"], theme="bulbasaur")
        )
        assert app.pages[a].view is views[a] and not app.pages[a].view.is_loading()
        for appearance in ("black", "light", "coffee", "ocean"):
            app.palette_combo.set_active_id(appearance)
            assert app.settings["palette"] == appearance
            assert app.pages[a].view is views[a]
        app.open_detached(a)
        assert app.pages[a].get_toplevel() is app.detached_window
        app.select(c)
        assert a in app.settings["visible_ids"]
        assert sum(p.get_mapped() for p in app.pages.values()) <= 2
        display = app.window.get_display()
        removed = app.detached_monitor = display.get_monitor(0)
        if removed:
            area = removed.get_workarea()
            assert app.fit_workarea(removed, area.width + 100, area.height + 100) == (area.width, area.height)
        app.on_monitor_removed(display, removed)
        assert (
            app.pages[a].view is views[a] and app.pages[a].get_toplevel() is app.window
        )
        app.update_account(
            a,
            dict(
                name="Conta 1",
                url=app.workspace.find(a)["url"],
                theme="bulbasaur",
                group="Plantão",
            ),
        )
        app.update_account(
            b,
            dict(
                name="Conta 2",
                url=app.workspace.find(b)["url"],
                theme="mudkip",
                group="Plantão",
            ),
        )
        app.group_combo.set_active_id("group:Plantão")
        assert set(app.rows) == {a, b}
        assert set(app.settings["visible_ids"]) == {a, b}
        app.group_combo.set_active_id("all")
        assert set(app.rows) == {a, b, c}
        app.select(b)
        app.select(c)
        sidebar_scroll = app.sidebar.get_children()[0]
        sidebar_scroll.get_vadjustment().set_value(0)
        state["hidden"] = a
        state["frames"] = {k: p.mascot.frames_rendered for k, p in app.pages.items()}
        state["sample"] = {k: set() for k in app.rendered_ids}
        state["sidebar_samples"] = {k: set() for k in app.rows}
        state["sidebar_initial"] = {
            k: r[3].frames_rendered for k, r in app.rows.items()
        }

        def sample():
            for k in state["sample"]:
                state["sample"][k].add(
                    bytes(app.pages[k].mascot.get_pixbuf().get_pixels())
                )
            for k, r in app.rows.items():
                state["sidebar_samples"][k].add(bytes(r[3].get_pixbuf().get_pixels()))
            return True

        state["sample_timer"] = GLib.timeout_add(150, sample)
        print(
            phase
            + ": cadastro, perfis isolados, seleção sem recriar, foco/grade, zoom, temas e painéis OK",
            flush=True,
        )
        later(2200, background_check)

    def background_check():
        a = state["hidden"]
        assert app.pages[a].mascot.frames_rendered == state["frames"][a]
        assert all(len(s) >= 2 for s in state["sample"].values()), (
            "visible mascots must change pixels"
        )
        assert all(
            len(samples) >= 3 for samples in state["sidebar_samples"].values()
        ), "sidebar mascots must actually animate"
        GLib.source_remove(state["sample_timer"])

        def result(data):
            assert data["marker"] == state["snapshots"][a]["marker"], (
                "switch reloaded page"
            )
            assert data["ticks"] > state["snapshots"][a]["ticks"], (
                "hidden game timer stopped"
            )
            app.select(a)
            assert not app.pages[a].view.get_is_muted()
            app.set_option("animations", False)
            assert app.animation_timer is None
            app.set_option("animations", True)
            assert app.animation_timer is not None
            app.window.hide()
            assert app.animation_timer is None
            app.do_activate()
            extra = app.add_account("Descartável")
            app.remove_account(extra["id"])
            assert len(app.settings["accounts"]) == 3 and len(app.pages) == 3
            assert sum(p.get_mapped() for p in app.pages.values()) <= 2
            app.save_preferences()
            print(
                phase
                + ": timer em segundo plano, áudio, mascotes visíveis/ocultos, remoção e persistência OK",
                flush=True,
            )
            later(1000, finish)

        evaluate(a, "({marker,ticks})", result)
        return False

    def finish():
        state["done"] = True
        app.quit()
        return False

    def timeout():
        raise AssertionError("integration timeout")

    app.connect("activate", lambda *_: later(100, begin))
    later(45000, timeout)
    app.run([sys.argv[0]])
    assert state["error"] is None, state["error"]
    assert state["done"]


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(sys.argv[2], sys.argv[3])
        return
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(prefix="sigma-integration-") as scratch:
        env = os.environ.copy()
        for variable, folder in [
            ("XDG_CONFIG_HOME", "config"),
            ("XDG_DATA_HOME", "data"),
            ("XDG_CACHE_HOME", "cache"),
        ]:
            env[variable] = str(Path(scratch) / folder)
        for phase in ("write", "read"):
            subprocess.run(
                [
                    sys.executable,
                    __file__,
                    "--worker",
                    phase,
                    f"http://127.0.0.1:{server.server_port}/",
                ],
                env=env,
                check=True,
                timeout=55,
            )
    server.shutdown()
    print("PASS: integração em dois processos; nenhum perfil real alterado.")


if __name__ == "__main__":
    main()
