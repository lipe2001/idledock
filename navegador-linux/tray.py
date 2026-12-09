import os
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gio, GLib, GdkPixbuf

WATCHER = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
MENU = "com.canonical.dbusmenu"
ITEM_XML = """<node><interface name="org.kde.StatusNotifierItem">
<property name="Category" type="s" access="read"/>
<property name="Id" type="s" access="read"/>
<property name="Title" type="s" access="read"/>
<property name="Status" type="s" access="read"/>
<property name="WindowId" type="u" access="read"/>
<property name="IconName" type="s" access="read"/>
<property name="IconThemePath" type="s" access="read"/>
<property name="IconPixmap" type="a(iiay)" access="read"/>
<property name="OverlayIconName" type="s" access="read"/>
<property name="OverlayIconPixmap" type="a(iiay)" access="read"/>
<property name="AttentionIconName" type="s" access="read"/>
<property name="AttentionIconPixmap" type="a(iiay)" access="read"/>
<property name="AttentionMovieName" type="s" access="read"/>
<property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
<property name="ItemIsMenu" type="b" access="read"/>
<property name="Menu" type="o" access="read"/>
<method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
<signal name="NewIcon"/><signal name="NewTitle"/><signal name="NewToolTip"/>
<signal name="NewStatus"><arg type="s"/></signal>
</interface></node>"""
MENU_XML = """<node><interface name="com.canonical.dbusmenu">
<property name="Version" type="u" access="read"/>
<property name="TextDirection" type="s" access="read"/>
<property name="Status" type="s" access="read"/>
<property name="IconThemePath" type="as" access="read"/>
<method name="GetLayout"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/><arg type="u" direction="out"/><arg type="(ia{sv}av)" direction="out"/></method>
<method name="GetGroupProperties"><arg type="ai" direction="in"/><arg type="as" direction="in"/><arg type="a(ia{sv})" direction="out"/></method>
<method name="GetProperty"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/></method>
<method name="Event"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/><arg type="u" direction="in"/></method>
<method name="EventGroup"><arg type="a(isvu)" direction="in"/><arg type="ai" direction="out"/></method>
<method name="AboutToShow"><arg type="i" direction="in"/><arg type="b" direction="out"/></method>
<method name="AboutToShowGroup"><arg type="ai" direction="in"/><arg type="ai" direction="out"/><arg type="ai" direction="out"/></method>
<signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal>
<signal name="ItemsPropertiesUpdated"><arg type="a(ia{sv})"/><arg type="a(ias)"/></signal>
</interface></node>"""


class TrayIcon:
    def __init__(self, icon, show, exit_app, lost):
        self.show, self.exit_app, self.lost = show, exit_app, lost
        self.closed = self.ready = self.owned = False
        self.watcher_owner = None
        self.registered_owner = None
        self.name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        icon = Path(icon).resolve()
        pixmaps = []
        for size in (32, 64):
            image = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(icon), size, size, True)
            pixels, stride, channels = (
                image.get_pixels(),
                image.get_rowstride(),
                image.get_n_channels(),
            )
            argb = bytearray()
            for y in range(image.get_height()):
                for x in range(image.get_width()):
                    i = y * stride + x * channels
                    argb.extend(
                        (
                            pixels[i + 3] if channels == 4 else 255,
                            pixels[i],
                            pixels[i + 1],
                            pixels[i + 2],
                        )
                    )
            pixmaps.append((image.get_width(), image.get_height(), bytes(argb)))
        self.properties = {
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Id": GLib.Variant("s", "idledock"),
            "Title": GLib.Variant("s", "IdleDock"),
            "Status": GLib.Variant("s", "Active"),
            "WindowId": GLib.Variant("u", 0),
            "IconName": GLib.Variant("s", str(icon)),
            "IconThemePath": GLib.Variant("s", str(icon.parent)),
            "IconPixmap": GLib.Variant("a(iiay)", pixmaps),
            "OverlayIconName": GLib.Variant("s", ""),
            "OverlayIconPixmap": GLib.Variant("a(iiay)", []),
            "AttentionIconName": GLib.Variant("s", ""),
            "AttentionIconPixmap": GLib.Variant("a(iiay)", []),
            "AttentionMovieName": GLib.Variant("s", ""),
            "ToolTip": GLib.Variant(
                "(sa(iiay)ss)", ("", [], "IdleDock", "As contas continuam abertas")
            ),
            "ItemIsMenu": GLib.Variant("b", False),
            "Menu": GLib.Variant("o", "/Menu"),
        }
        self.menu_properties = {
            "Version": GLib.Variant("u", 3),
            "TextDirection": GLib.Variant("s", "ltr"),
            "Status": GLib.Variant("s", "normal"),
            "IconThemePath": GLib.Variant("as", [str(icon.parent)]),
        }
        self.nodes = {0: {"children-display": GLib.Variant("s", "submenu")}}
        for key, label in ((1, "Abrir IdleDock"), (2, "Sair e encerrar contas")):
            self.nodes[key] = {
                "label": GLib.Variant("s", label),
                "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True),
            }
        self.registrations = []
        for path, xml, callback, properties in (
            ("/StatusNotifierItem", ITEM_XML, self.item_method, self.properties),
            ("/Menu", MENU_XML, self.menu_method, self.menu_properties),
        ):
            info = Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0]
            self.registrations.append(
                self.bus.register_object(
                    path,
                    info,
                    callback,
                    lambda _c, _s, _p, _i, name, props=properties: props.get(name),
                    None,
                )
            )
        self.owner_id = Gio.bus_own_name_on_connection(
            self.bus,
            self.name,
            Gio.BusNameOwnerFlags.NONE,
            self.name_acquired,
            self.name_lost,
        )
        self.watch_id = Gio.bus_watch_name_on_connection(
            self.bus,
            WATCHER,
            Gio.BusNameWatcherFlags.NONE,
            self.watcher_appeared,
            self.watcher_lost,
        )
        self.properties_signal_id = self.bus.signal_subscribe(
            WATCHER,
            "org.freedesktop.DBus.Properties",
            "PropertiesChanged",
            WATCHER_PATH,
            WATCHER,
            Gio.DBusSignalFlags.NONE,
            self.watcher_properties_changed,
        )
        self.host_signals = [
            self.bus.signal_subscribe(
                WATCHER, WATCHER, signal, WATCHER_PATH, None,
                Gio.DBusSignalFlags.NONE, lambda *_: self.check_host(),
            )
            for signal in ("StatusNotifierHostRegistered", "StatusNotifierHostUnregistered")
        ]

    def is_embedded(self):
        return self.ready and not self.closed

    def set_ready(self, ready):
        was_ready = self.ready
        self.ready = bool(ready) and not self.closed
        if was_ready and not self.ready and not self.closed:
            self.lost()

    def name_acquired(self, *_):
        self.owned = True
        self.register()

    def name_lost(self, *_):
        self.owned = False
        self.registered_owner = None
        self.set_ready(False)

    def watcher_appeared(self, _bus, _name, owner):
        if owner != self.watcher_owner:
            self.registered_owner = None
            self.set_ready(False)
        self.watcher_owner = owner
        self.register()

    def watcher_lost(self, *_):
        self.watcher_owner = self.registered_owner = None
        self.set_ready(False)

    def watcher_properties_changed(
        self, _bus, sender, _path, _interface, _signal, parameters
    ):
        if not self.registered_owner or sender != self.registered_owner:
            return
        _name, changed, invalidated = parameters.unpack()
        if "IsStatusNotifierHostRegistered" in changed:
            self.set_ready(changed["IsStatusNotifierHostRegistered"])
        elif "IsStatusNotifierHostRegistered" in invalidated:
            self.check_host()

    def register(self):
        if self.closed or not self.owned or not self.watcher_owner:
            return
        owner = self.watcher_owner
        self.bus.call(
            WATCHER,
            WATCHER_PATH,
            WATCHER,
            "RegisterStatusNotifierItem",
            GLib.Variant("(s)", (self.name,)),
            None,
            Gio.DBusCallFlags.NONE,
            3000,
            None,
            lambda bus, result: self.registered(bus, result, owner),
        )

    def registered(self, bus, result, owner):
        if self.closed or not self.owned or owner != self.watcher_owner:
            return
        try:
            bus.call_finish(result)
            self.registered_owner = owner
            self.check_host()
        except GLib.Error:
            self.set_ready(False)

    def check_host(self):
        owner = self.registered_owner
        if self.closed or not self.owned or not owner or owner != self.watcher_owner:
            return
        self.bus.call(
            WATCHER,
            WATCHER_PATH,
            "org.freedesktop.DBus.Properties",
            "Get",
            GLib.Variant("(ss)", (WATCHER, "IsStatusNotifierHostRegistered")),
            GLib.VariantType.new("(v)"),
            Gio.DBusCallFlags.NONE,
            3000,
            None,
            lambda bus, result: self.host_checked(bus, result, owner),
        )

    def host_checked(self, bus, result, owner):
        if self.closed or not self.owned or owner != self.registered_owner:
            return
        try:
            self.set_ready(bus.call_finish(result).unpack()[0])
        except GLib.Error:
            self.set_ready(False)

    def schedule(self, callback):
        def run():
            if not self.closed:
                callback()
            return False

        GLib.idle_add(run)

    def item_method(
        self, _bus, _sender, _path, _interface, method, _parameters, invocation
    ):
        invocation.return_value(GLib.Variant("()", ()))
        if method in ("Activate", "SecondaryActivate"):
            self.schedule(self.show)

    def node(self, key, depth, names):
        props = self.nodes[key]
        if names:
            props = {k: v for k, v in props.items() if k in names}
        children = (
            [
                GLib.Variant("(ia{sv}av)", self.node(child, depth - 1, names))
                for child in (1, 2)
            ]
            if key == 0 and depth != 0
            else []
        )
        return key, props, children

    def event(self, key, event):
        if key not in self.nodes:
            return False
        if event == "clicked" and key in (1, 2):
            self.schedule(self.show if key == 1 else self.exit_app)
        return True

    def menu_method(
        self, _bus, _sender, _path, _interface, method, parameters, invocation
    ):
        args = parameters.unpack()
        try:
            if method == "GetLayout":
                result = GLib.Variant("(u(ia{sv}av))", (1, self.node(*args)))
            elif method == "GetGroupProperties":
                keys, names = args
                keys = keys or list(self.nodes)
                result = GLib.Variant(
                    "(a(ia{sv}))",
                    (
                        [
                            (key, self.node(key, 0, names)[1])
                            for key in keys
                            if key in self.nodes
                        ],
                    ),
                )
            elif method == "GetProperty":
                result = GLib.Variant("(v)", (self.nodes[args[0]][args[1]],))
            elif method == "Event":
                self.event(args[0], args[1])
                result = GLib.Variant("()", ())
            elif method == "EventGroup":
                result = GLib.Variant(
                    "(ai)",
                    (
                        [
                            key
                            for key, event, _data, _time in args[0]
                            if not self.event(key, event)
                        ],
                    ),
                )
            elif method == "AboutToShow":
                result = GLib.Variant("(b)", (False,))
            elif method == "AboutToShowGroup":
                result = GLib.Variant(
                    "(aiai)", ([], [key for key in args[0] if key not in self.nodes])
                )
            else:
                invocation.return_dbus_error(
                    "org.freedesktop.DBus.Error.UnknownMethod", method
                )
                return
            invocation.return_value(result)
        except (KeyError, TypeError, ValueError):
            invocation.return_dbus_error(
                "org.freedesktop.DBus.Error.InvalidArgs", "Item de menu inválido"
            )

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.ready = False
        Gio.bus_unwatch_name(self.watch_id)
        for signal in self.host_signals:
            self.bus.signal_unsubscribe(signal)
        self.bus.signal_unsubscribe(self.properties_signal_id)
        Gio.bus_unown_name(self.owner_id)
        for registration in self.registrations:
            self.bus.unregister_object(registration)
