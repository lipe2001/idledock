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


def backup_url_key(value):
    uri = urlsplit(value)
    host = uri.hostname
    if ":" in host:
        host = f"[{host}]"
    if uri.port not in (None, 443):
        host += f":{uri.port}"
    suffix = value[8 + len(uri.netloc):]
    return "https://" + host + (suffix if suffix.startswith("/") else "/" + suffix)


def clean_group(value):
    return " ".join(value.split())[:40] if isinstance(value, str) else ""


class Workspace:
    def __init__(self, settings):
        self.settings = settings
        self.clock = 0
        self.recent = {}
        self.detached_id = None
        for key in settings["visible_ids"]:
            self.touch(key)

    def find(self, key):
        return next((a for a in self.settings["accounts"] if a["id"] == key), None)

    def touch(self, key):
        self.clock += 1
        self.recent[key] = self.clock

    def register(
        self, name, url=POKESIGMA_URL, theme="treecko", group="", activate=True
    ):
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
            group=clean_group(group),
            zoom=1.0,
            muted=False,
        )
        self.settings["accounts"].append(account)
        if activate:
            if self.settings["active_group"]:
                self.activate_group(account["group"])
            self.select(key)
        return account

    def select(self, key):
        account = self.find(key)
        if not account:
            return
        if (
            self.settings["active_group"]
            and account["group"] != self.settings["active_group"]
        ):
            self.activate_group(account["group"])
        visible = self.settings["visible_ids"]
        if not self.settings["grid"]:
            visible[:] = [key]
        elif key not in visible:
            if len(visible) < 2:
                visible.append(key)
            else:
                victim = min(
                    (i for i in range(len(visible)) if visible[i] != self.detached_id),
                    key=lambda i: self.recent.get(visible[i], -1),
                )
                visible[victim] = key
        self.settings["selected_id"] = key
        self.touch(key)

    def members(self):
        group = self.settings["active_group"]
        return [
            a for a in self.settings["accounts"] if not group or a["group"] == group
        ]

    def activate_group(self, group):
        if group == self.settings["active_group"]:
            return
        self.settings["group_views"][self.settings["active_group"]] = list(
            self.settings["visible_ids"]
        )
        self.settings["active_group"] = group
        ids = [a["id"] for a in self.members()]
        previous = self.settings["group_views"].get(group, [])
        desired = [key for key in previous if key in ids]
        for key in ids:
            if len(desired) >= 2:
                break
            if key not in desired:
                desired.append(key)
        self.settings["visible_ids"] = desired[: 2 if self.settings["grid"] else 1]
        self.settings["selected_id"] = (
            self.settings["visible_ids"][0] if desired else None
        )

    def set_grid(self, enabled):
        self.settings["grid"] = enabled
        selected = self.settings["selected_id"]
        if not selected and self.members():
            selected = self.members()[0]["id"]
        if not selected:
            self.settings["visible_ids"] = []
            return
        if not enabled:
            self.settings["visible_ids"] = [selected]
        else:
            others = sorted(
                (a["id"] for a in self.members() if a["id"] != selected),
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
            members = {account["id"] for account in self.members()}
            restore = [k for k in self.settings["focus_restore_ids"] if k in members]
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
                else (self.members()[0]["id"] if self.members() else None)
            )
        self.set_grid(self.settings["grid"])
