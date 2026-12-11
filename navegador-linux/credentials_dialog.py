import json

from gi.repository import Gio, GLib, Gtk


class CredentialsDialog(Gtk.Dialog):
    REMOVE = 1

    def __init__(self, parent, account, secret):
        super().__init__(title="Credenciais da conta", transient_for=parent, modal=True)
        self.secret = secret
        self.schema = secret.Schema.new(
            "io.github.lipe2001.IdleDock.Credentials",
            secret.SchemaFlags.NONE,
            {"profile": secret.SchemaAttributeType.STRING},
        )
        self.attributes = {"profile": account["profile"]}
        self.request = Gio.Cancellable()
        self.saved = False
        self.set_default_size(420, -1)
        self.add_buttons(
            "Apagar credenciais", self.REMOVE,
            "Cancelar", Gtk.ResponseType.CANCEL,
            "Salvar", Gtk.ResponseType.OK,
        )
        self.set_default_response(Gtk.ResponseType.OK)
        content = self.get_content_area()
        content.set_border_width(16)
        content.set_spacing(8)
        content.add(Gtk.Label(label=account["name"], xalign=0))
        self.user = Gtk.Entry(max_length=256, activates_default=True)
        self.password = Gtk.Entry(max_length=640, visibility=False, activates_default=True)
        self.password.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        for title, field in (("Usuário", self.user), ("Senha", self.password)):
            label = Gtk.Label(label=title, xalign=0)
            label.set_mnemonic_widget(field)
            content.add(label)
            content.add(field)
        reveal = Gtk.CheckButton(label="Mostrar senha")
        reveal.connect("toggled", lambda button: self.password.set_visibility(button.get_active()))
        content.add(reveal)
        self.status = Gtk.Label(label="Abrindo o cofre do sistema…", xalign=0, wrap=True)
        content.add(self.status)
        self.set_busy(True)
        self.connect("response", self.on_response)
        self.connect("destroy", lambda *_: self.request.cancel())
        content.show_all()
        secret.password_lookup(self.schema, self.attributes, self.request, self.on_lookup, None)

    def set_busy(self, busy):
        self.user.set_sensitive(not busy)
        self.password.set_sensitive(not busy)
        self.set_response_sensitive(Gtk.ResponseType.OK, not busy)
        self.set_response_sensitive(self.REMOVE, not busy and self.saved)

    def on_lookup(self, _source, result, _data):
        try:
            value = self.secret.password_lookup_finish(result)
            if self.request.is_cancelled():
                return
            if value is not None:
                fields = json.loads(value)
                self.user.set_text(fields["username"])
                self.password.set_text(fields["password"])
                self.saved = True
        except (GLib.Error, ValueError, KeyError, TypeError):
            if not self.request.is_cancelled():
                self.status.set_text("Não foi possível ler o cofre do sistema. Confira se ele está disponível e desbloqueado.")
            return
        self.status.set_text("As credenciais ficam no cofre deste computador. O login é feito no jogo.")
        self.set_busy(False)

    def on_response(self, _dialog, response):
        if response == Gtk.ResponseType.OK:
            username, password = self.user.get_text(), self.password.get_text()
            if not username.strip() or not password:
                self.status.set_text("Preencha o usuário e a senha.")
                return
            payload = json.dumps(dict(username=username, password=password), ensure_ascii=False)
            self.set_busy(True)
            self.secret.password_store(
                self.schema, self.attributes, self.secret.COLLECTION_DEFAULT,
                "Idle Web · credenciais de jogo", payload, self.request,
                self.on_write, self.secret.password_store_finish,
            )
        elif response == self.REMOVE:
            self.set_busy(True)
            self.secret.password_clear(
                self.schema, self.attributes, self.request, self.on_write,
                self.secret.password_clear_finish,
            )
        else:
            self.destroy()

    def on_write(self, _source, result, finish):
        try:
            success = finish(result)
        except GLib.Error:
            success = False
        if self.request.is_cancelled():
            return
        if success:
            self.destroy()
        else:
            self.status.set_text("Não foi possível atualizar o cofre do sistema. Confira se ele está desbloqueado.")
            self.set_busy(False)
