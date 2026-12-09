import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
from accounts import POKESIGMA_URL, valid_url
from themes import THEMES, get_theme
from theme_widgets import ThemeDialog, pixbuf


class AccountDialog(Gtk.Dialog):
    def __init__(self, parent, account=None, group=""):
        super().__init__(
            title="Editar conta" if account else "Adicionar conta",
            transient_for=parent,
            modal=True,
        )
        self.set_default_size(480, 440)
        self.add_buttons(
            "Cancelar",
            Gtk.ResponseType.CANCEL,
            "Salvar" if account else "Adicionar",
            Gtk.ResponseType.OK,
        )
        self.set_default_response(Gtk.ResponseType.OK)
        box = self.get_content_area()
        box.set_border_width(18)
        box.set_spacing(10)
        self.name_entry = Gtk.Entry()
        self.name_entry.set_placeholder_text("Ex.: Principal, Alternativa...")
        self.name_entry.set_max_length(48)
        if account:
            self.name_entry.set_text(account["name"])
        self.group_entry = Gtk.Entry(
            text=account.get("group", "") if account else group
        )
        self.group_entry.set_max_length(40)
        self.group_entry.set_placeholder_text("Opcional · ex.: PokeSigma")
        self.idle_combo = Gtk.ComboBoxText()
        self.idle_combo.append_text("PokeSigma (sugestão)")
        self.idle_combo.append_text("Outro idle · informar link")
        self.idle_combo.set_active(
            0 if not account or account["url"] == POKESIGMA_URL else 1
        )
        self.url_entry = Gtk.Entry()
        self.url_entry.set_text(account["url"] if account else POKESIGMA_URL)
        self.url_entry.set_placeholder_text("https://endereco-do-seu-idle/")
        self.idle_combo.connect("changed", self.on_idle)
        self.theme_combo = Gtk.ComboBoxText()
        for theme in THEMES:
            self.theme_combo.append(theme["id"], theme["name"])
        self.theme_combo.set_active_id(account["theme"] if account else "treecko")
        theme_row = Gtk.Box(spacing=10)
        self.preview = Gtk.Image()
        self.theme_combo.connect("changed", lambda *_: self.update_preview())
        theme_row.pack_start(self.preview, False, False, 0)
        theme_row.pack_start(self.theme_combo, True, True, 0)
        gallery = Gtk.Button(label="Ver mascotes")
        gallery.connect("clicked", self.show_themes)
        theme_row.pack_start(gallery, False, False, 0)
        for label, widget in [
            ("Nome da conta", self.name_entry),
            ("Grupo", self.group_entry),
            ("Idle", self.idle_combo),
            ("Endereço HTTPS", self.url_entry),
            ("Mascote", theme_row),
        ]:
            box.pack_start(Gtk.Label(label=label, xalign=0), False, False, 0)
            box.pack_start(widget, False, False, 0)
        note = Gtk.Label(
            label="O login é feito no próprio jogo. Cookies ficam separados para esta conta.",
            xalign=0,
        )
        note.set_line_wrap(True)
        note.get_style_context().add_class("muted")
        box.pack_start(note, False, False, 0)
        self.error = Gtk.Label(xalign=0)
        self.error.set_line_wrap(True)
        box.pack_start(self.error, False, False, 0)
        self.update_preview()
        box.show_all()

    def on_idle(self, *_):
        self.url_entry.set_text(
            POKESIGMA_URL if self.idle_combo.get_active() == 0 else ""
        )
        if self.idle_combo.get_active() == 1:
            self.url_entry.grab_focus()

    def update_preview(self):
        self.preview.set_from_pixbuf(
            pixbuf(self.theme_combo.get_active_id() or "treecko", 56)
        )

    def show_themes(self, *_):
        dialog = ThemeDialog(self, [self.theme_combo.get_active_id() or "treecko"])
        dialog.set_title("Mascote da conta")
        if dialog.run() == Gtk.ResponseType.OK:
            self.theme_combo.set_active_id(dialog.draft[0])
        dialog.destroy()

    def values(self):
        url = self.url_entry.get_text().strip()
        if not valid_url(url):
            raise ValueError(
                "Informe um link HTTPS válido. Não inclua usuário ou senha no endereço."
            )
        return dict(
            name=self.name_entry.get_text(),
            group=self.group_entry.get_text(),
            url=url,
            theme=self.theme_combo.get_active_id() or "treecko",
        )
