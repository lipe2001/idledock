from urllib.parse import urlsplit
from uuid import uuid4
from themes import get_theme

POKESIGMA_URL = "https://poke.sigmaproject.online/"


def valid_url(value):
    if not isinstance(value, str):
        return False
    try:
        if any(c.isspace() or ord(c) < 32 for c in value):
            return False
        uri = urlsplit(value)
        return bool(
            uri.scheme == "https"
            and uri.hostname
            and uri.username is None
            and uri.password is None
            and (uri.port is None or 1 <= uri.port <= 65535)
        )
    except ValueError:
        return False


class Workspace:
    def __init__(self, settings):
        self.settings = settings
        self.clock = 0
        self.recent = {}
        for key in settings["visible_ids"]:
            self.touch(key)

    def find(self, key):
        return next((a for a in self.settings["accounts"] if a["id"] == key), None)

    def touch(self, key):
        self.clock += 1
        self.recent[key] = self.clock

    def register(self, name, url=POKESIGMA_URL, theme="treecko"):
        url = url.strip()
        if not valid_url(url):
            raise ValueError(
                "Informe um endereço HTTPS válido, sem usuário ou senha na URL."
            )
        key = uuid4().hex
        name = " ".join(name.split())[:48] or "Conta " + str(
            len(self.settings["accounts"]) + 1
        )
        account = dict(
            id=key,
            profile="conta-" + key,
            name=name,
            url=url,
            theme=get_theme(theme)["id"],
            zoom=1.0,
            muted=False,
        )
        self.settings["accounts"].append(account)
        self.select(key)
        return account

    def select(self, key):
        if not self.find(key):
            return
        visible = self.settings["visible_ids"]
        if not self.settings["grid"]:
            visible[:] = [key]
        elif key not in visible:
            if len(visible) < 2:
                visible.append(key)
            else:
                victim = min(
                    range(len(visible)), key=lambda i: self.recent.get(visible[i], -1)
                )
                visible[victim] = key
        self.settings["selected_id"] = key
        self.touch(key)

    def set_grid(self, enabled):
        self.settings["grid"] = enabled
        selected = self.settings["selected_id"]
        if not selected and self.settings["accounts"]:
            selected = self.settings["accounts"][0]["id"]
        if not selected:
            self.settings["visible_ids"] = []
            return
        if not enabled:
            self.settings["visible_ids"] = [selected]
        else:
            others = sorted(
                (a["id"] for a in self.settings["accounts"] if a["id"] != selected),
                key=lambda k: self.recent.get(k, -1),
                reverse=True,
            )
            if selected not in self.settings["visible_ids"]:
                self.settings["visible_ids"] = [selected]
            for key in others:
                if len(self.settings["visible_ids"]) >= 2:
                    break
                if key not in self.settings["visible_ids"]:
                    self.settings["visible_ids"].append(key)
        self.settings["selected_id"] = selected

    def toggle_focus(self, key):
        if not self.find(key):
            return
        if not self.settings["grid"] and self.settings["visible_ids"] == [key]:
            restore = [
                k for k in self.settings.get("focus_restore_ids", []) if self.find(k)
            ]
            self.set_grid(True)
            if key in restore and len(restore) == 2:
                self.settings["visible_ids"] = restore
        else:
            self.select(key)
            self.settings["focus_restore_ids"] = list(self.settings["visible_ids"])
            self.set_grid(False)
        self.settings["selected_id"] = key
        self.touch(key)

    def remove(self, key):
        self.settings["accounts"][:] = [
            a for a in self.settings["accounts"] if a["id"] != key
        ]
        self.settings["visible_ids"][:] = [
            k for k in self.settings["visible_ids"] if k != key
        ]
        self.recent.pop(key, None)
        self.settings["focus_restore_ids"] = [
            k for k in self.settings.get("focus_restore_ids", []) if k != key
        ]
        if self.settings["selected_id"] == key:
            self.settings["selected_id"] = (
                self.settings["visible_ids"][0]
                if self.settings["visible_ids"]
                else (
                    self.settings["accounts"][0]["id"]
                    if self.settings["accounts"]
                    else None
                )
            )
        self.set_grid(self.settings["grid"])
