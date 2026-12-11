#!/usr/bin/env python3


import argparse
import json
import threading
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit
from accounts import Workspace, POKESIGMA_URL, backup_url_key, clean_group
from deck_features import (
    PALETTES,
    VERSION,
    DISPLAY_VERSION,
    ProcessUsage,
    check_updates,
    export_settings,
    read_backup,
)
from account_dialog import AccountDialog

import preferences
from themes import THEMES, get_theme
from theme_widgets import Mascot, ThemeDialog, pixbuf, on_screen
from policy import Recovery, allowed
from tray import TrayIcon
import time

ASSETS = Path(__file__).resolve().parent / "assets"

GAME_URL = "https://poke.sigmaproject.online/"
APP_ID = "online.sigmaproject.SigmaBrowser"


def dependencies():
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_version("WebKit2", "4.1")
        from gi.repository import Gdk, Gio, GLib, Gtk, WebKit2

        return Gdk, Gio, GLib, Gtk, WebKit2
    except (ImportError, ValueError) as error:
        print(
            "Não foi possível carregar GTK/WebKitGTK.\n"
            "No Ubuntu/Debian, instale: sudo apt install python3-gi "
            "gir1.2-gtk-3.0 gir1.2-webkit2-4.1\n"
            f"Detalhe: {error}",
            file=sys.stderr,
        )
        raise SystemExit(1) from error


Gdk, Gio, GLib, Gtk, WebKit2 = dependencies()
import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf


def private_directory(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)
    return path


def account_context(data_root, cache_root, profile):
    if not preferences.SAFE_PROFILE.fullmatch(profile):
        raise ValueError("Perfil inválido")
    data = private_directory(Path(data_root) / profile)
    cache = private_directory(Path(cache_root) / profile)
    manager = WebKit2.WebsiteDataManager(
        base_data_directory=str(data), base_cache_directory=str(cache)
    )
    context = WebKit2.WebContext.new_with_website_data_manager(manager)
    context.get_cookie_manager().set_persistent_storage(
        str(data / "cookies.sqlite"), WebKit2.CookiePersistentStorage.SQLITE
    )
    return context


class AccountPage(Gtk.Box):
    def __init__(self, app, account, context, test_origin=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.get_style_context().add_class("account-card")
        self.app, self.key, self.context = app, account["id"], context
        self.started = False
        self.root_url = account["url"]
        self.background = False
        self.test_origin = test_origin
        self.recovery = Recovery(app.settings["auto_retry"])
        self.failed = False
        self.header = Gtk.Box(spacing=7)
        self.header.set_border_width(4)
        self.header.get_style_context().add_class("account-header")
        self.theme_id = None
        self.mascot = Mascot(account["theme"], 44)
        self.header.pack_start(self.mascot, False, False, 0)
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.name = Gtk.Label(xalign=0)
        self.name.set_ellipsize(3)
        self.name.set_max_width_chars(22)
        self.name.get_style_context().add_class("account-name")
        self.state = Gtk.Label(label="Iniciando", xalign=0)
        self.state.set_ellipsize(3)
        self.state.set_max_width_chars(35)
        self.state.get_style_context().add_class("status")
        labels.pack_start(self.name, False, False, 0)
        labels.pack_start(self.state, False, False, 0)
        self.header.pack_start(labels, True, True, 0)
        self.audio_button = None
        for icon, tooltip, callback in [
            (
                "view-refresh-symbolic",
                "Recarregar esta conta",
                lambda: app.reload(self.key, True),
            ),
            (
                "audio-volume-high-symbolic",
                "Alternar áudio desta conta",
                lambda: app.mute_account(self.key),
            ),
            (
                "view-fullscreen-symbolic",
                "Focar esta conta",
                lambda: app.focus_account(self.key),
            ),
        ]:
            button = app.icon_button(icon, tooltip, callback)
            if icon.startswith("audio-"):
                self.audio_button = button
            if icon == "view-fullscreen-symbolic":
                self.focus_button = button
            self.header.pack_start(button, False, False, 0)
        self.pack_start(self.header, False, False, 0)
        self.apply_theme(account["theme"])
        self.view = WebKit2.WebView.new_with_context(context)
        settings = self.view.get_settings()
        settings.set_enable_write_console_messages_to_stdout(False)
        settings.set_enable_developer_extras(False)
        settings.set_javascript_can_open_windows_automatically(False)
        settings.set_javascript_can_access_clipboard(False)
        self.view.connect("load-changed", self.on_load_changed)
        self.view.connect("load-failed", self.on_load_failed)
        self.view.connect("load-failed-with-tls-errors", self.on_tls_failed)
        self.view.connect("web-process-terminated", self.on_process_terminated)
        self.view.connect("decide-policy", self.on_policy)
        self.view.connect(
            "permission-request", lambda _v, request: request.deny() or True
        )
        self.view.add_events(
            Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK
        )
        self.view.connect(
            "scroll-event", lambda _view, event: app.on_account_scroll(self.key, event)
        )
        self.view.connect("focus-in-event", lambda *_: app.page_focused(self.key))
        self.pack_start(self.view, True, True, 0)

    def apply_theme(self, theme_id):
        theme = get_theme(theme_id)
        if self.theme_id == theme["id"]:
            return
        style = self.get_style_context()
        if self.theme_id:
            style.remove_class("theme-" + self.theme_id)
        self.theme_id = theme["id"]
        style.add_class("theme-" + self.theme_id)
        if self.mascot.theme_id != self.theme_id:
            self.mascot.set_theme(self.theme_id)
        self.mascot.set_tooltip_text(theme["name"] + " · " + theme["region"])

    def on_load_changed(self, _view, event):
        if event == WebKit2.LoadEvent.STARTED:
            self.failed = False
            self.recovery.loading(time.monotonic())
        elif event == WebKit2.LoadEvent.FINISHED and not self.failed:
            self.recovery.loaded()
        self.app.refresh()

    def fail(self, recoverable=True):
        self.failed = True
        self.recovery.fail(time.monotonic(), recoverable)
        if self.recovery.attempts <= 1 or self.recovery.retry_at is None:
            self.app.notify(self.key, self.recovery.status)
        self.app.refresh()

    def on_load_failed(self, _view, _event, _uri, error):
        if error.matches(WebKit2.NetworkError.quark(), WebKit2.NetworkError.CANCELLED):
            return True
        self.fail()
        return True

    def on_tls_failed(self, _view, _uri, _certificate, _errors):
        self.fail(False)
        self.recovery.stop("Certificado inválido · confira data e conexão")
        return True

    def on_process_terminated(self, _view, _reason):
        self.fail()

    def on_policy(self, view, decision, kind):
        if kind == WebKit2.PolicyDecisionType.RESPONSE:
            if decision.is_main_frame_main_resource():
                status = decision.get_response().get_status_code()
                if status >= 400:
                    self.fail(status not in (401, 403, 429))
            if not decision.is_mime_type_supported():
                decision.ignore()
                return True
            return False
        if kind not in (
            WebKit2.PolicyDecisionType.NAVIGATION_ACTION,
            WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION,
        ):
            return False
        action = decision.get_navigation_action()
        uri = action.get_request().get_uri()
        if not allowed(uri, self.test_origin):
            decision.ignore()
            self.app.message.set_text("Link bloqueado: use um endereço HTTPS válido.")
            return True
        if kind == WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION:
            decision.ignore()
            if action.is_user_gesture():
                GLib.idle_add(lambda: view.load_uri(uri))
            return True
        return False


class SigmaDeck(Gtk.Application):
    def __init__(self, test_origin=None):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.test_origin = test_origin
        self.settings_path = (
            Path(GLib.get_user_config_dir()) / "sigma-browser" / "preferences.json"
        )
        self.settings = preferences.load(self.settings_path)
        self.workspace = Workspace(self.settings)
        self.pages = {}
        self.rows = {}
        self.rendered_ids = []
        self.window = None
        self.started = time.monotonic()
        self.inhibitor = 0
        self.timer = self.geometry_timer = self.animation_timer = self.split_source = (
            None
        )
        self.is_fullscreen = self.fullscreen_transition = self.shutting_down = (
            self.syncing
        ) = False
        self.closing_dialog = self.theme_dialog = self.tray = None
        self.last_split_width = 0
        self.detached_window = None
        self.detached_box = None
        self.detached_monitor = None
        self.monitor_signal = None
        self.usage_dialog = None
        self.credentials_dialog = None
        self.checking_update = False

    @staticmethod
    def icon_button(icon, tooltip, callback):
        button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.MENU)
        button.set_tooltip_text(tooltip)
        button.connect("clicked", lambda _b: callback())
        return button

    @staticmethod
    def label(text, style="muted"):
        label = Gtk.Label(label=text, xalign=0)
        label.get_style_context().add_class(style)
        return label

    def install_style(self):
        css = """
        window, dialog { background: @deck_background; color: @deck_foreground; font-family: 'Noto Sans', sans-serif; font-size: 12px; }
        .rail { background: @deck_sidebar; border-right: 1px solid @deck_border; }
        .sidebar { background: @deck_sidebar; border-right: 1px solid @deck_border; }
        button { background: @deck_surface; color: @deck_foreground; border: 1px solid @deck_border; border-radius: 5px; padding: 4px 6px; box-shadow: none; }
        button:hover { background: @deck_selected; border-color: @deck_border; }
        button.selected, button:checked { background: @deck_selected; color: @deck_foreground; border-color: @deck_border; }
        .brand { font: bold 22px 'Lato'; color: @deck_foreground; }
        .eyebrow { font-size: 10px; font-weight: bold; color: @deck_muted; }
        .muted { font-size: 10px; color: @deck_muted; }
        .status { font-size: 10px; color: @deck_muted; }
        .account-card { background: @deck_background; border: 1px solid @deck_border; }
        .account-header { background: @deck_surface; }
        .account-name { font-size: 13px; font-weight: bold; color: @deck_foreground; }
        .section-title { font-size: 12px; font-weight: bold; color: @deck_foreground; }
        .sidebar expander { border-top: 1px solid @deck_border; }
        .sidebar expander > title { padding: 8px 4px; }
        combobox, entry { color: @deck_foreground; }
        """
        palette = PALETTES[self.settings["palette"]]
        gtk = Gtk.Settings.get_default()
        gtk.set_property("gtk-application-prefer-dark-theme", palette["id"] != "light")
        css = (
            "\n".join(
                f"@define-color deck_{key} {value};"
                for key, value in palette.items()
                if key not in {"id", "name"}
            )
            + css
        )
        for theme in THEMES:
            css += f".theme-{theme['id']} .account-header {{ background: @deck_surface; border-bottom: 1px solid {theme['accent']}; }}\n"
            css += (
                f".theme-{theme['id']} .account-name {{ color: @deck_foreground; }}\n"
            )
            css += f"button.theme-tile-{theme['id']} {{ border-bottom: 2px solid {theme['accent']}; }} button.theme-tile-{theme['id']}:checked {{ background: @deck_selected; border-color: {theme['accent']}; }}\n"
        if not hasattr(self, "style_provider"):
            self.style_provider = Gtk.CssProvider()
            Gtk.StyleContext.add_provider_for_screen(
                Gdk.Screen.get_default(),
                self.style_provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
        self.style_provider.load_from_data(css.encode())

    def do_activate(self):
        if self.window:
            self.window.show_all()
            if self.detached_window:
                self.detached_window.show_all()
            self.apply_chrome_visibility()
            self.window.present()
            self.sync_animation_timer()
            return
        Gtk.Settings.get_default().set_property(
            "gtk-application-prefer-dark-theme", True
        )
        self.install_style()
        self.window = Gtk.ApplicationWindow(application=self)
        self.window.set_title(f"Idle Web {DISPLAY_VERSION} · idles")
        self.window.set_icon_from_file(str(ASSETS / "idleweb.png"))
        geometry = self.settings["window"]
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        self.window.set_default_size(*self.fit_workarea(monitor, geometry["width"], geometry["height"]))
        self.monitor_signal = display.connect("monitor-removed", self.on_monitor_removed)
        root = Gtk.Box()
        self.restore_bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.restore_bar.set_border_width(3)
        self.restore_bar.get_style_context().add_class("rail")
        self.restore_bar.pack_start(
            self.icon_button(
                "go-next-symbolic",
                "Mostrar configurações · Ctrl+,",
                lambda: self.toggle_panel("sidebar_visible"),
            ),
            False,
            False,
            0,
        )
        self.rail_accounts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        rail_scroll = Gtk.ScrolledWindow()
        rail_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        rail_scroll.add(self.rail_accounts)
        self.restore_bar.pack_start(rail_scroll, True, True, 0)
        self.restore_bar.pack_start(
            self.icon_button(
                "list-add-symbolic", "Adicionar conta", self.show_account_editor
            ),
            False,
            False,
            0,
        )
        self.sidebar = self.build_settings()
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.grid = Gtk.Paned.new(Gtk.Orientation.HORIZONTAL)
        self.grid.set_wide_handle(True)
        self.grid.set_border_width(4)
        self.grid.connect("size-allocate", self.on_grid_size)
        self.empty = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.empty.set_halign(Gtk.Align.CENTER)
        self.empty.set_valign(Gtk.Align.CENTER)
        self.empty.add(Gtk.Label(label="Seu espaço para jogar", name="welcome"))
        self.empty.add(
            Gtk.Label(
                label="Adicione uma conta para começar. Você pode cadastrar vários idles."
            )
        )
        add = Gtk.Button(label="Adicionar primeira conta")
        add.connect("clicked", lambda *_: self.show_account_editor())
        self.empty.add(add)
        self.content = Gtk.Stack()
        self.content.add_named(self.empty, "empty")
        self.content.add_named(self.grid, "games")
        body.pack_start(self.content, True, True, 0)

        self.parking = Gtk.Box()
        self.parking.set_no_show_all(True)
        body.pack_start(self.parking, False, False, 0)
        self.summary = self.label("")
        self.summary.set_margin_start(8)
        body.pack_start(self.summary, False, False, 0)
        self.message = self.label(
            "Contas fora da tela continuam abertas e ficam sem som."
        )
        self.message.set_margin_start(8)
        self.message.set_margin_bottom(4)
        body.pack_start(self.message, False, False, 0)
        root.pack_start(self.restore_bar, False, False, 0)
        root.pack_start(self.sidebar, False, False, 0)
        root.pack_start(body, True, True, 0)
        self.window.add(root)
        self.window.connect("configure-event", self.on_configure)
        self.window.connect("window-state-event", self.on_window_state)
        self.window.connect("delete-event", self.on_close)
        self.window.connect(
            "map-event", lambda *_: self.sync_animation_timer() or False
        )
        self.window.connect("unmap-event", lambda *_: self.stop_animation() or False)
        self.window.connect("hide", lambda *_: self.stop_animation())
        self.install_actions()
        self.setup_tray()
        self.rebuild_rows()
        self.window.show_all()
        self.sync_workspace()
        self.apply_chrome_visibility()
        if geometry["maximized"]:
            self.window.maximize()
        self.timer = GLib.timeout_add_seconds(1, self.tick)
        self.sync_animation_timer()

    def build_settings(self):
        wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        wrapper.set_size_request(218, -1)
        wrapper.get_style_context().add_class("sidebar")
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        box.set_border_width(12)
        top = Gtk.Box(spacing=7)
        logo = GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(ASSETS / "idleweb.png"), 24, 24, True
        )
        top.pack_start(Gtk.Image.new_from_pixbuf(logo), False, False, 0)
        top.pack_start(self.label(f"Idle Web {DISPLAY_VERSION}", "account-name"), True, True, 0)
        top.pack_end(
            self.icon_button(
                "go-previous-symbolic",
                "Recolher configurações",
                lambda: self.toggle_panel("sidebar_visible"),
            ),
            False,
            False,
            0,
        )
        box.add(top)

        target = box
        sections = []

        def section(title):
            expander = Gtk.Expander()
            expander.set_label_widget(self.label(title, "section-title"))
            expander.set_label_fill(True)
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            body.set_margin_top(4)
            body.set_margin_bottom(8)
            expander.add(body)
            expander.connect("notify::expanded", open_section)
            sections.append(expander)
            box.add(expander)
            return body

        def open_section(current, _property):
            if current.get_expanded():
                for other in sections:
                    if other is not current:
                        other.set_expanded(False)

        def action(text, callback, selected=False):
            b = Gtk.Button(label=text)
            b.connect("clicked", lambda *_: callback())
            target.pack_start(b, False, False, 0)
            if selected:
                self.account_controls.append(b)
            return b

        self.account_controls = []
        action("＋ Adicionar conta", self.show_account_editor)
        self.group_combo = Gtk.ComboBoxText()
        self.group_combo.set_tooltip_text("Filtrar contas por grupo")
        self.group_combo.connect("changed", self.on_group_changed)
        box.add(self.group_combo)
        self.account_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        account_scroll = Gtk.ScrolledWindow()
        account_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        account_scroll.set_min_content_height(42)
        account_scroll.set_max_content_height(210)
        account_scroll.set_propagate_natural_height(True)
        account_scroll.add(self.account_list)
        box.pack_start(account_scroll, False, False, 0)
        target = section("Opções da conta")
        self.selected_account_label = self.label("", "eyebrow")
        target.add(self.selected_account_label)
        action("Editar conta / idle", lambda: self.show_account_editor(True), True)
        action("Credenciais da conta", self.show_credentials, True)
        action("Escolher mascote", self.choose_themes, True)
        zoom = Gtk.Box(spacing=5)
        zoom.add(
            self.icon_button(
                "zoom-out-symbolic",
                "Diminuir zoom · Ctrl + scroll",
                lambda: self.change_zoom(-0.1),
            )
        )
        self.zoom_label = Gtk.Label(label="100%")
        zoom.pack_start(self.zoom_label, True, True, 0)
        zoom.add(
            self.icon_button(
                "zoom-in-symbolic",
                "Aumentar zoom · Ctrl + scroll",
                lambda: self.change_zoom(0.1),
            )
        )
        self.account_controls.append(zoom)
        target.add(zoom)
        self.audio_toggle = Gtk.CheckButton(label="Som desta conta")
        self.audio_toggle.connect(
            "toggled",
            lambda *_: (
                None
                if self.syncing
                else self.mute_account(self.settings["selected_id"])
            ),
        )
        self.account_controls.append(self.audio_toggle)
        target.add(self.audio_toggle)
        action("Início do jogo", self.go_home, True)
        action("Remover conta", self.remove_selected, True)

        target = section("Visualização")
        action("Mostrar duas contas", lambda: self.apply_layout(True))
        action("Focar selecionada", lambda: self.apply_layout(False), True)
        action("Segundo monitor", self.detach_selected, True)
        action(
            "Ocultar / mostrar cabeçalhos", lambda: self.toggle_panel("header_visible")
        )
        action("Tela cheia · F11", self.toggle_fullscreen)

        target = section("Preferências")
        target.add(self.label("TEMA DO LAYOUT", "eyebrow"))
        self.palette_combo = Gtk.ComboBoxText()
        for palette in PALETTES.values():
            self.palette_combo.append(palette["id"], palette["name"])
        self.palette_combo.set_active_id(self.settings["palette"])
        self.palette_combo.connect("changed", self.change_palette)
        target.add(self.palette_combo)
        action("Exportar configurações", lambda: self.transfer_settings(False))
        action("Importar configurações", lambda: self.transfer_settings(True))
        for key, label in [
            ("auto_retry", "Recuperar falhas"),
            ("animations", "Animar mascotes"),
            ("notifications", "Notificações"),
        ]:
            toggle = Gtk.CheckButton(label=label)
            toggle.set_active(self.settings[key])
            toggle.connect(
                "toggled", lambda b, k=key: self.set_option(k, b.get_active())
            )
            target.add(toggle)
        self.awake_toggle = Gtk.CheckButton(label="Manter PC acordado")
        self.awake_toggle.connect("toggled", self.toggle_awake)
        target.add(self.awake_toggle)
        action("Recolher janela", self.recollect)
        action("Sair", self.request_exit)
        scroller.add(box)
        wrapper.pack_start(scroller, True, True, 0)
        quick_actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        quick_actions.set_border_width(8)
        for label, callback in (
            ("Painel de consumo", self.show_usage),
            ("Verificar atualização", self.request_update),
        ):
            button = Gtk.Button(label=label)
            button.connect("clicked", lambda _, run=callback: run())
            quick_actions.pack_start(button, False, False, 0)
        wrapper.pack_end(quick_actions, False, False, 0)
        return wrapper

    def on_group_changed(self, combo):
        chosen = combo.get_active_id()
        if self.syncing or not chosen:
            return
        self.return_detached(layout=False)
        self.workspace.activate_group(
            chosen.removeprefix("group:") if chosen != "all" else ""
        )
        self.rebuild_rows()
        self.sync_workspace()
        self.save_preferences()

    def change_palette(self, combo):
        palette = combo.get_active_id()
        if palette in PALETTES and palette != self.settings["palette"]:
            self.settings["palette"] = palette
            self.install_style()
            self.save_preferences()

    def detach_selected(self):
        account = self.active_account()
        if not account:
            return
        if self.detached_window:
            self.return_detached()
            return
        display = self.window.get_display()
        current = display.get_monitor_at_window(self.window.get_window())
        target = next(
            (
                i
                for i in range(display.get_n_monitors())
                if display.get_monitor(i) != current
            ),
            None,
        )
        if target is None:
            self.inform(
                "Segundo monitor", "Conecte um segundo monitor para mover a conta."
            )
            return
        self.open_detached(account["id"], target)

    def open_detached(self, key, monitor=None):
        self.workspace.set_grid(True)
        self.workspace.detached_id = key
        self.detached_window = Gtk.ApplicationWindow(application=self)
        if monitor is not None:
            self.detached_monitor = self.window.get_display().get_monitor(monitor)
        self.detached_window.set_title("Idle Web · segundo monitor")
        self.detached_window.connect(
            "delete-event", lambda *_: self.return_detached() or True
        )
        self.detached_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        restore = Gtk.Button(label="Voltar à janela principal")
        restore.connect("clicked", lambda *_: self.return_detached())
        self.detached_box.pack_start(restore, False, False, 0)
        self.detached_window.add(self.detached_box)
        self.sync_workspace()
        self.detached_window.show_all()
        self.apply_chrome_visibility()
        if monitor is not None:
            self.detached_window.fullscreen_on_monitor(
                self.window.get_screen(), monitor
            )
        self.save_preferences()

    def return_detached(self, layout=True):
        window = self.detached_window
        if not window:
            return
        page = self.pages.get(self.workspace.detached_id)
        if page is not None and page.get_parent() == self.detached_box:
            self.detached_box.remove(page)
            self.parking.add(page)
        self.detached_window = self.detached_box = None
        self.detached_monitor = None
        self.workspace.detached_id = None
        self.rendered_ids = []
        window.destroy()
        if layout:
            self.sync_workspace()

    def inform(self, title, detail):
        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            modal=True,
            buttons=Gtk.ButtonsType.OK,
            text=title,
        )
        dialog.format_secondary_text(detail)
        dialog.run()
        dialog.destroy()

    def transfer_settings(self, importing):
        title = "Importar configurações" if importing else "Exportar configurações"
        dialog = Gtk.FileChooserNative.new(
            title,
            self.window,
            Gtk.FileChooserAction.OPEN if importing else Gtk.FileChooserAction.SAVE,
            "Importar" if importing else "Salvar",
            "Cancelar",
        )
        if not importing:
            dialog.set_current_name("idleweb-configuracoes.json")
            dialog.set_do_overwrite_confirmation(True)
        file_filter = Gtk.FileFilter()
        file_filter.set_name("Configurações JSON")
        file_filter.add_pattern("*.json")
        dialog.add_filter(file_filter)
        path = (
            dialog.get_filename() if dialog.run() == Gtk.ResponseType.ACCEPT else None
        )
        dialog.destroy()
        if not path:
            return
        try:
            if not importing:
                Path(path).write_text(
                    json.dumps(
                        export_settings(self.settings), ensure_ascii=False, indent=2
                    )
                    + "\n",
                    encoding="utf-8",
                )
                self.inform(
                    title,
                    "Arquivo salvo com cadastros e preferências. O login continua sendo feito no jogo.",
                )
                return
            accounts, palette = read_backup(path)
            existing = {
                (a["name"], backup_url_key(a["url"]), a["group"])
                for a in self.settings["accounts"]
            }
            planned = []
            for a in accounts:
                identity = (a["name"], backup_url_key(a["url"]), a["group"])
                if identity in existing:
                    continue
                existing.add(identity)
                planned.append(a)
            detail = (
                f"Novas contas: {len(planned)}\nCadastros repetidos: {len(accounts) - len(planned)}\n"
                "As sessões ficam nos perfis locais."
            )
            if palette:
                detail += f"\nTema do layout: {PALETTES[palette]['name']}"
            confirm = Gtk.MessageDialog(
                transient_for=self.window, modal=True, text="Importar configurações?"
            )
            confirm.format_secondary_text(detail)
            confirm.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Importar", Gtk.ResponseType.OK)
            confirm.set_default_response(Gtk.ResponseType.CANCEL)
            response = confirm.run()
            confirm.destroy()
            if response != Gtk.ResponseType.OK:
                return
            for a in planned:
                account = self.workspace.register(
                    a["name"], a["url"], a["theme"], a["group"], activate=False
                )
                account.update(zoom=a["zoom"], muted=a["muted"])
            if palette:
                self.palette_combo.set_active_id(palette)
            self.rebuild_rows()
            self.refresh()
            if self.save_preferences():
                self.inform(
                    title,
                    f"Contas adicionadas: {len(planned)}. Os cadastros existentes foram preservados.",
                )
        except (ValueError, OSError) as error:
            self.inform(title, str(error))

    def show_usage(self):
        if self.usage_dialog:
            self.usage_dialog.present()
            return
        dialog = self.usage_dialog = Gtk.Dialog(
            title="Painel de consumo", transient_for=self.window, modal=False
        )
        dialog.add_button("Fechar", Gtk.ResponseType.CLOSE)
        dialog.set_default_size(400, 170)
        box = dialog.get_content_area()
        box.set_border_width(16)
        usage = Gtk.Label(label="Medindo consumo…", xalign=0)
        box.add(usage)
        monitor = ProcessUsage()
        measuring = False

        def sample():
            nonlocal measuring
            if not measuring:
                measuring = True
                threading.Thread(target=measure, daemon=True).start()
            return True

        def measure():
            try:
                reading = monitor.sample()
            except OSError:
                reading = None
            GLib.idle_add(show_sample, reading)

        def show_sample(reading):
            nonlocal measuring
            measuring = False
            if self.usage_dialog is not dialog:
                return False
            if reading is None:
                usage.set_text("Não foi possível medir o consumo nesta sessão.")
                return False
            cpu, memory, count, measured = reading
            percent = "medindo…" if cpu is None else f"{cpu:.1f}%"
            pss = f"{memory:.0f} MiB" if measured else "indisponível"
            if 0 < measured < count:
                pss += f" ({measured} de {count} processos)"
            usage.set_text(
                f"CPU do computador usada pelo app: {percent}\n"
                f"RAM proporcional (PSS): {pss}\n"
                f"Processos do app e do navegador: {count}\n"
                f"Páginas abertas: {len(self.pages)}"
            )
            return False

        sample()
        timer = GLib.timeout_add_seconds(2, sample)
        dialog.connect("response", lambda *_: dialog.destroy())
        def closed(*_):
            self.usage_dialog = None
            GLib.source_remove(timer)

        dialog.connect("destroy", closed)
        dialog.set_destroy_with_parent(True)
        dialog.show_all()

    def request_update(self):
        if self.checking_update:
            return
        self.checking_update = True
        self.message.set_text("Consultando versões do Idle Web…")

        def worker():
            try:
                result = check_updates()
            except (OSError, ValueError, TypeError):
                result = None
            GLib.idle_add(self.update_checked, result)

        threading.Thread(target=worker, daemon=True).start()

    def update_checked(self, result):
        self.checking_update = False
        if self.shutting_down:
            return False
        if result and result[2]:
            version, url, _ = result
            dialog = Gtk.MessageDialog(
                transient_for=self.window,
                modal=True,
                buttons=Gtk.ButtonsType.CANCEL,
                text=f"Idle Web {version} disponível",
            )
            dialog.add_button("Abrir download", Gtk.ResponseType.OK)
            response = dialog.run()
            dialog.destroy()
            if response == Gtk.ResponseType.OK:
                try:
                    Gio.AppInfo.launch_default_for_uri(url, None)
                except GLib.Error:
                    self.inform("Download", url)
        elif result:
            self.inform(
                "Verificar atualização",
                f"Versão instalada: {DISPLAY_VERSION}. Última versão publicada para Linux: {result[0]}.",
            )
        else:
            self.inform(
                "Verificar atualização",
                "Não foi possível consultar as versões. Tente novamente mais tarde.",
            )
        self.message.set_text(f"Idle Web {DISPLAY_VERSION}")
        return False

    def rebuild_rows(self):
        self.syncing = True
        existing = sorted(
            {a["group"] for a in self.settings["accounts"] if a["group"]},
            key=str.casefold,
        )
        self.group_combo.remove_all()
        self.group_combo.append("all", "Todas as contas")
        for group in existing:
            self.group_combo.append("group:" + group, group)
        self.group_combo.set_active_id(
            "group:" + self.settings["active_group"]
            if self.settings["active_group"]
            else "all"
        )
        self.syncing = False
        for container in (self.account_list, self.rail_accounts):
            for child in container.get_children():
                container.remove(child)
                child.destroy()
        self.rows = {}
        for account in self.workspace.members():
            key = account["id"]
            button = Gtk.Button()
            row = Gtk.Box(spacing=6)
            image = Mascot(account["theme"], 32)
            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            name = Gtk.Label(label=account["name"], xalign=0)
            name.set_ellipsize(3)
            name.set_max_width_chars(16)
            status = self.label("", "muted")
            labels.add(name)
            labels.add(status)
            row.pack_start(image, False, False, 0)
            row.pack_start(labels, True, True, 0)
            button.add(row)
            button.connect("clicked", lambda _b, k=key: self.select(k))
            self.account_list.add(button)
            rail = Gtk.Button()
            rail.add(Mascot(account["theme"], 26))
            rail.set_tooltip_text(account["name"])
            rail.connect("clicked", lambda _b, k=key: self.select(k))
            self.rail_accounts.add(rail)
            self.rows[key] = (button, name, status, image, rail)
        self.account_list.show_all()
        self.rail_accounts.show_all()

    def ensure_page(self, key):
        if key in self.pages:
            return self.pages[key]
        account = self.workspace.find(key)
        context = account_context(
            Path(GLib.get_user_data_dir()) / "sigma-browser",
            Path(GLib.get_user_cache_dir()) / "sigma-browser",
            account["profile"],
        )
        context.set_tls_errors_policy(WebKit2.TLSErrorsPolicy.FAIL)
        context.connect("download-started", lambda _c, d: d.cancel())
        page = AccountPage(self, account, context, self.test_origin)
        self.pages[key] = page
        page.view.set_zoom_level(account["zoom"])
        return page

    def initial_uri(self, account):
        return (
            self.test_origin + account["id"] + "/"
            if self.test_origin
            else account["url"]
        )

    def sync_workspace(self):
        visible = list(self.settings["visible_ids"])
        detached_id = self.workspace.detached_id
        desired = [key for key in visible if key != detached_id]
        if detached_id:
            page = self.ensure_page(detached_id)
            if page.get_parent() != self.detached_box:
                if page.get_parent():
                    page.get_parent().remove(page)
                self.detached_box.pack_start(page, True, True, 0)
                page.show_all()
        if desired != self.rendered_ids:
            for page in list(self.grid.get_children()):
                self.grid.remove(page)
                self.parking.add(page)
            for index, key in enumerate(desired):
                page = self.ensure_page(key)
                if page.get_parent():
                    page.get_parent().remove(page)
                (self.grid.pack1 if index == 0 else self.grid.pack2)(page, True, False)
                page.show_all()
            self.rendered_ids = desired
            self.last_split_width = 0
            self.schedule_balance()
        self.content.set_visible_child_name("games" if desired else "empty")
        self.parking.hide()
        for key, page in self.pages.items():
            account = self.workspace.find(key)
            page.background = key not in visible
            page.view.set_is_muted(page.background or account["muted"])
            if page.background:
                page.mascot.pause()
            if not page.started:
                page.started = True
                page.view.load_uri(self.initial_uri(account))
        self.apply_chrome_visibility()
        self.refresh()

    def select(self, key):
        if not self.workspace.find(key):
            return
        account = self.workspace.find(key)
        if (
            self.settings["active_group"]
            and account["group"] != self.settings["active_group"]
        ):
            self.return_detached(layout=False)
            self.workspace.activate_group(account["group"])
            self.rebuild_rows()
        self.workspace.select(key)
        self.sync_workspace()
        self.save_preferences()
        self.pages[key].view.grab_focus()

    def page_focused(self, key):
        if key in self.settings["visible_ids"]:
            self.settings["selected_id"] = key
            self.workspace.touch(key)
            self.refresh()
        return False

    def active_account(self):
        return self.workspace.find(self.settings["selected_id"])

    def active_view(self):
        page = self.pages.get(self.settings["selected_id"])
        return page.view if page else None

    def apply_layout(self, grid, save=True):
        if not grid:
            self.return_detached(layout=False)
        self.workspace.set_grid(grid)
        self.sync_workspace()
        if save:
            self.save_preferences()

    def focus_account(self, key):
        self.return_detached(layout=False)
        self.workspace.toggle_focus(key)
        self.sync_workspace()
        self.save_preferences()

    def add_account(self, name, url=POKESIGMA_URL, theme="treecko", group=""):
        if (
            self.settings["active_group"]
            and clean_group(group) != self.settings["active_group"]
        ):
            self.return_detached(layout=False)
        account = self.workspace.register(name, url, theme, group)
        self.rebuild_rows()
        self.sync_workspace()
        self.save_preferences()
        return account

    def update_account(self, key, values):
        account = self.workspace.find(key)
        if not account:
            return
        from accounts import valid_url

        if not valid_url(values["url"]):
            raise ValueError("Endereço HTTPS inválido")
        changed = account["url"] != values["url"]
        group = clean_group(values.get("group", account["group"]))
        group_changed = group != account["group"]
        account.update(
            group=group,
            name=" ".join(values["name"].split())[:48] or account["name"],
            url=values["url"],
            theme=get_theme(values["theme"])["id"],
        )
        page = self.pages.get(key)
        if page:
            page.root_url = account["url"]
            page.apply_theme(account["theme"])
            if changed:
                page.view.load_uri(self.initial_uri(account))
        if group_changed and self.settings["active_group"]:
            self.return_detached(layout=False)
            self.workspace.activate_group(group)
            self.workspace.select(key)
        self.rebuild_rows()
        self.sync_workspace()
        self.save_preferences()

    def show_account_editor(self, edit=False):
        account = self.active_account() if edit else None
        if edit and not account:
            return
        dialog = AccountDialog(self.window, account, self.settings["active_group"])
        while dialog.run() == Gtk.ResponseType.OK:
            try:
                values = dialog.values()
            except ValueError as error:
                dialog.error.set_text(str(error))
                continue
            if account:
                self.update_account(account["id"], values)
            else:
                self.add_account(**values)
            break
        dialog.destroy()

    def remove_selected(self):
        account = self.active_account()
        if not account:
            return
        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            modal=True,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            message_type=Gtk.MessageType.QUESTION,
            text="Remover " + account["name"] + "?",
        )
        dialog.format_secondary_text(
            "A página será encerrada. Os dados locais de login serão preservados no computador."
        )
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        response = dialog.run()
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return
        self.remove_account(account["id"])

    def remove_account(self, key):
        if key == self.workspace.detached_id:
            self.return_detached(layout=False)
        page = self.pages.pop(key, None)
        if page:
            if page.get_parent():
                page.get_parent().remove(page)
            page.view.stop_loading()
            page.destroy()
        self.workspace.remove(key)
        if self.settings["active_group"] and not self.workspace.members():
            self.workspace.activate_group("")
        self.rendered_ids = []
        self.rebuild_rows()
        self.sync_workspace()
        self.save_preferences()

    def choose_themes(self):
        account = self.active_account()
        if not account:
            return
        if self.theme_dialog:
            self.theme_dialog.present()
            return
        key = account["id"]
        dialog = self.theme_dialog = ThemeDialog(self.window, [account["theme"]])
        if dialog.run() == Gtk.ResponseType.OK:
            self.update_account(
                key,
                dict(name=account["name"], url=account["url"], theme=dialog.draft[0]),
            )
        dialog.destroy()
        self.theme_dialog = None

    def show_credentials(self):
        account = self.active_account()
        if not account:
            return
        if self.credentials_dialog:
            self.credentials_dialog.present()
            return
        try:
            gi.require_version("Secret", "1")
            from gi.repository import Secret
        except (ValueError, ImportError):
            self.inform(
                "Credenciais da conta",
                "Instale o suporte ao cofre do sistema. No Ubuntu ou Debian, o pacote é gir1.2-secret-1.",
            )
            return
        from credentials_dialog import CredentialsDialog

        dialog = self.credentials_dialog = CredentialsDialog(self.window, account, Secret)
        dialog.set_destroy_with_parent(True)
        dialog.connect("destroy", lambda *_: setattr(self, "credentials_dialog", None))
        dialog.show()

    def change_zoom(self, delta, key=None):
        key = key or self.settings["selected_id"]
        account = self.workspace.find(key)
        if not account:
            return
        account["zoom"] = round(max(0.5, min(2, account["zoom"] + delta)), 2)
        if key in self.pages:
            self.pages[key].view.set_zoom_level(account["zoom"])
        self.save_preferences()
        self.refresh()

    def on_account_scroll(self, key, event):
        if not event.state & Gdk.ModifierType.CONTROL_MASK:
            return False
        if event.direction == Gdk.ScrollDirection.UP:
            delta = 0.1
        elif event.direction == Gdk.ScrollDirection.DOWN:
            delta = -0.1
        elif event.direction == Gdk.ScrollDirection.SMOOTH:
            ok, _dx, dy = event.get_scroll_deltas()
            if not ok or dy == 0:
                return True

            page = self.pages[key]
            page.scroll_zoom = getattr(page, "scroll_zoom", 0) - dy
            if abs(page.scroll_zoom) < 1:
                return True
            delta = 0.1 if page.scroll_zoom > 0 else -0.1
            page.scroll_zoom = 0
        else:
            return True
        self.change_zoom(delta, key)
        return True

    def mute_account(self, key):
        account = self.workspace.find(key)
        if not account:
            return
        account["muted"] = not account["muted"]
        if key in self.pages:
            self.pages[key].view.set_is_muted(
                self.pages[key].background or account["muted"]
            )
        self.save_preferences()
        self.refresh()

    def go_home(self):
        account = self.active_account()
        if account:
            self.pages[account["id"]].view.load_uri(self.initial_uri(account))

    def reload(self, key, manual=False):
        if key not in self.pages:
            return
        page = self.pages[key]
        (page.recovery.manual if manual else page.recovery.loading)(time.monotonic())
        page.view.reload()

    def refresh(self):
        if not self.window or not hasattr(self, "message"):
            return
        self.syncing = True
        selected = self.settings["selected_id"]
        visible = self.settings["visible_ids"]
        for key, (button, name, status, image, rail) in self.rows.items():
            account = self.workspace.find(key)
            name.set_text(account["name"])
            status.set_text(
                "Na tela"
                if key in visible
                else (
                    "Em segundo plano · sem som"
                    if key in self.pages
                    else "Clique para abrir"
                )
            )
            for widget in (button, rail):
                style = widget.get_style_context()
                (style.add_class if key == selected else style.remove_class)("selected")
        for key, page in self.pages.items():
            account = self.workspace.find(key)
            if not account:
                continue
            page.name.set_text(account["name"])
            page.state.set_text(f"{account['zoom']:.0%} · {page.recovery.status}")
            focused = not self.settings["grid"] and visible == [key]
            page.focus_button.set_tooltip_text(
                "Voltar às duas contas" if focused else "Ampliar esta conta"
            )
            page.focus_button.set_image(
                Gtk.Image.new_from_icon_name(
                    "view-restore-symbolic" if focused else "view-fullscreen-symbolic",
                    Gtk.IconSize.MENU,
                )
            )
            page.audio_button.set_image(
                Gtk.Image.new_from_icon_name(
                    "audio-volume-muted-symbolic"
                    if account["muted"] or page.background
                    else "audio-volume-high-symbolic",
                    Gtk.IconSize.MENU,
                )
            )
        account = self.active_account()
        for control in self.account_controls:
            control.set_sensitive(account is not None)
        self.selected_account_label.set_text(
            account["name"] if account else "NENHUMA CONTA"
        )
        self.zoom_label.set_text(f"{account['zoom']:.0%}" if account else "—")
        self.audio_toggle.set_active(not account["muted"] if account else False)
        elapsed = int(time.monotonic() - self.started)
        self.summary.set_text(
            f"SESSÃO {elapsed // 3600:02}:{elapsed // 60 % 60:02}:{elapsed % 60:02} · {len(visible)} na tela · {len(self.pages) - len(visible)} em segundo plano"
        )
        self.syncing = False

    def set_option(self, key, value):
        self.settings[key] = value
        if key == "auto_retry":
            for page in self.pages.values():
                page.recovery.enabled = value
                if not value and page.recovery.retry_at is not None:
                    page.recovery.stop("Recuperação pausada")
        if key == "animations":
            self.sync_animation_timer()
        self.save_preferences()

    def toggle_panel(self, key):
        self.settings[key] = not self.settings[key]
        self.apply_chrome_visibility()
        self.save_preferences()

    def apply_chrome_visibility(self):
        self.sidebar.set_visible(self.settings["sidebar_visible"])
        self.restore_bar.set_visible(not self.settings["sidebar_visible"])
        self.parking.hide()
        for key, page in self.pages.items():
            page.header.set_visible(self.settings["header_visible"])
        self.sync_animation_timer()

    def on_grid_size(self, _widget, allocation):
        if allocation.width != self.last_split_width:
            self.schedule_balance()

    def schedule_balance(self):
        if self.split_source is None:
            self.split_source = GLib.idle_add(self.balance)

    def balance(self):
        self.split_source = None
        width = self.grid.get_allocated_width()
        if len(self.rendered_ids) == 2 and width != self.last_split_width:
            self.grid.set_position(width // 2)
        self.last_split_width = width
        return False

    def mascots(self):
        for page in self.pages.values():
            yield page.mascot
        for _button, _name, _status, image, rail in self.rows.values():
            yield image
            yield rail.get_child()

    def visible_mascots(self):
        return [mascot for mascot in self.mascots() if on_screen(mascot)]

    def sync_animation_timer(self):
        mapped = self.window and self.window.get_mapped() and not self.shutting_down
        state = (
            self.window.get_window().get_state()
            if mapped and self.window.get_window()
            else 0
        )
        enabled = (
            mapped
            and not state & Gdk.WindowState.ICONIFIED
            and self.settings["animations"]
            and bool(self.settings["accounts"])
        )
        if enabled and self.animation_timer is None:
            self.animation_timer = GLib.timeout_add(63, self.animate_tick)
        elif not enabled:
            self.stop_animation()

    def stop_animation(self):
        if self.animation_timer is not None:
            GLib.source_remove(self.animation_timer)
            self.animation_timer = None
        for mascot in self.mascots():
            mascot.pause()

    def animate_tick(self):
        now = time.monotonic()
        for mascot in self.mascots():
            if on_screen(mascot):
                mascot.advance(now)
            elif mascot.playing:
                mascot.pause()
        return True

    def tick(self):
        if self.shutting_down:
            return False
        now = time.monotonic()
        for key, page in list(self.pages.items()):
            if page.recovery.due(now):
                self.reload(key)
        self.refresh()
        return True

    def notify(self, key, message):
        account = self.workspace.find(key)
        if (
            not account
            or not self.get_is_registered()
            or not self.settings["notifications"]
        ):
            return
        notification = Gio.Notification.new(account["name"])
        notification.set_body(message)
        notification.set_default_action("app.show")
        self.send_notification("conta-" + key, notification)

    def install_actions(self):
        callbacks = {
            "reload": (
                lambda: self.reload(self.settings["selected_id"], True),
                ["<Primary>r", "F5"],
            ),
            "add": (self.show_account_editor, ["<Primary>n"]),
            "fullscreen": (self.toggle_fullscreen, ["F11"]),
            "zoom-in": (
                lambda: self.change_zoom(0.1),
                ["<Primary>plus", "<Primary>equal"],
            ),
            "zoom-out": (lambda: self.change_zoom(-0.1), ["<Primary>minus"]),
            "toggle-sidebar": (
                lambda: self.toggle_panel("sidebar_visible"),
                ["<Primary>comma", "<Primary><Shift>l"],
            ),
            "toggle-header": (
                lambda: self.toggle_panel("header_visible"),
                ["<Primary><Shift>h"],
            ),
            "themes": (self.choose_themes, ["<Primary><Shift>t"]),
            "show": (self.do_activate, []),
            "quit": (self.request_exit, ["<Primary>q"]),
        }
        for index in range(9):
            callbacks["account" + str(index + 1)] = (
                lambda i=index: (
                    self.select(self.settings["accounts"][i]["id"])
                    if i < len(self.settings["accounts"])
                    else None
                ),
                ["<Primary>" + str(index + 1)],
            )
        for name, (callback, keys) in callbacks.items():
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _a, _p, fn=callback: fn())
            self.add_action(action)
            self.set_accels_for_action("app." + name, keys)

    def toggle_awake(self, button):
        if button.get_active():
            self.inhibitor = self.inhibit(
                self.window,
                Gtk.ApplicationInhibitFlags.SUSPEND | Gtk.ApplicationInhibitFlags.IDLE,
                "Manter as páginas de jogo abertas",
            )
            self.message.set_text(
                "Suspensão automática inibida nesta execução."
                if self.inhibitor
                else "O ambiente não permitiu impedir suspensão automática."
            )
        elif self.inhibitor:
            self.uninhibit(self.inhibitor)
            self.inhibitor = 0

    def setup_tray(self):
        try:
            self.tray = TrayIcon(
                ASSETS / "idleweb-tray.png",
                self.do_activate,
                self.request_exit,
                self.on_tray_lost,
            )
        except GLib.Error:
            self.tray = None

    def on_tray_lost(self):
        if not self.shutting_down and not self.window.get_visible():
            self.do_activate()
            self.message.set_text(
                "A bandeja ficou indisponível; a janela foi restaurada."
            )

    def recollect(self):
        if self.tray and self.tray.is_embedded():
            self.remember_geometry()
            self.save_preferences()
            if self.usage_dialog:
                self.usage_dialog.destroy()
            if self.detached_window:
                self.detached_window.hide()
            self.window.hide()
        else:
            self.message.set_text(
                "Bandeja indisponível neste desktop. A janela continua aberta."
            )

    def save_preferences(self):
        try:
            preferences.save(self.settings_path, self.settings)
            return True
        except OSError:
            if hasattr(self, "message"):
                self.message.set_text(
                    "Não foi possível salvar preferências. Confira espaço e permissões."
                )
            return False

    def on_close(self, _window, _event):
        if self.tray and self.tray.is_embedded():
            self.recollect()
        else:
            self.request_exit()
        return True

    def request_exit(self):
        if self.closing_dialog:
            self.closing_dialog.present()
            return
        self.closing_dialog = Gtk.MessageDialog(
            transient_for=self.window,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text="Encerrar todas as contas?",
        )
        self.closing_dialog.format_secondary_text(
            "Os dados das sessões serão preservados."
        )
        self.closing_dialog.set_default_response(Gtk.ResponseType.CANCEL)
        response = self.closing_dialog.run()
        self.closing_dialog.destroy()
        self.closing_dialog = None
        if response == Gtk.ResponseType.OK:
            self.remember_geometry()
            if self.save_preferences():
                self.quit()

    def toggle_fullscreen(self):
        if not self.is_fullscreen and not self.settings["window"]["maximized"]:
            self.remember_geometry()
        self.fullscreen_transition = True
        if self.is_fullscreen:
            self.window.unfullscreen()
        else:
            self.window.fullscreen()

    def on_configure(self, _window, event):
        if self.geometry_timer:
            GLib.source_remove(self.geometry_timer)
        self.geometry_timer = GLib.timeout_add(250, self.geometry_timeout)
        return False

    def fit_workarea(self, monitor, width, height):
        area = monitor.get_workarea() if monitor else None
        if area and area.width > 0 and area.height > 0:
            self.window.set_size_request(min(900, area.width), min(560, area.height))
            return min(width, area.width), min(height, area.height)
        self.window.set_size_request(900, 560)
        return width, height

    def on_monitor_removed(self, display, monitor):
        if self.detached_monitor == monitor:
            self.return_detached()

        def fit_remaining_display():
            if self.shutting_down:
                return False
            surface = self.window.get_window()
            current = display.get_monitor_at_window(surface) if surface else None
            remaining = current or display.get_primary_monitor() or display.get_monitor(0)
            width, height = self.fit_workarea(remaining, *self.window.get_size())
            if not self.is_fullscreen and not self.window.is_maximized():
                self.window.resize(width, height)
            return False

        GLib.idle_add(fit_remaining_display)

    def geometry_timeout(self):
        self.geometry_timer = None
        return self.remember_geometry()

    def remember_geometry(self):
        state = self.window.get_window().get_state()
        if not self.fullscreen_transition and not state & (
            Gdk.WindowState.MAXIMIZED
            | Gdk.WindowState.FULLSCREEN
            | Gdk.WindowState.ICONIFIED
        ):
            width, height = self.window.get_size()
            self.settings["window"]["width"] = width
            self.settings["window"]["height"] = height
        return False

    def on_window_state(self, _window, event):
        self.is_fullscreen = bool(event.new_window_state & Gdk.WindowState.FULLSCREEN)
        if not self.is_fullscreen:
            self.settings["window"]["maximized"] = bool(
                event.new_window_state & Gdk.WindowState.MAXIMIZED
            )
        if self.fullscreen_transition:
            GLib.timeout_add(250, self.finish_fullscreen_transition)
        self.sync_animation_timer()
        return False

    def finish_fullscreen_transition(self):
        self.fullscreen_transition = False
        return False

    def do_shutdown(self):
        self.shutting_down = True
        if self.monitor_signal:
            self.window.get_display().disconnect(self.monitor_signal)
        self.return_detached(layout=False)
        self.stop_animation()
        for source in (self.timer, self.geometry_timer, self.split_source):
            if source:
                GLib.source_remove(source)
        if self.inhibitor:
            self.uninhibit(self.inhibitor)
            self.inhibitor = 0
        if self.tray:
            self.tray.close()
        Gtk.Application.do_shutdown(self)


def main():
    parser = argparse.ArgumentParser(description="Idle Web · navegador de idles")
    parser.add_argument("--check", action="store_true", help="Verificar dependências")
    args = parser.parse_args()
    if args.check:
        print(
            f"GTK {Gtk.get_major_version()}.{Gtk.get_minor_version()} · WebKit {WebKit2.get_major_version()}.{WebKit2.get_minor_version()}"
        )
        return 0
    os.umask(0o077)
    if not Gtk.init_check()[0]:
        print("Abra o Idle Web em uma sessão gráfica Linux.", file=sys.stderr)
        return 1
    return SigmaDeck().run([sys.argv[0]])


if __name__ == "__main__":
    raise SystemExit(main())
