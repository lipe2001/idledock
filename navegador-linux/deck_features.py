import json
import os
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen

from accounts import clean_group, valid_url
from themes import BY_ID

VERSION = "1.0.0"
DISPLAY_VERSION = VERSION + " beta"
PALETTES = {
    item["id"]: item
    for item in json.loads(
        (Path(__file__).parent / "assets/layout-palettes.json").read_text(
            encoding="utf-8"
        )
    )
}
RELEASES = "https://api.github.com/repos/lipe2001/idle-web/releases?per_page=100"
RELEASE_URL = "https://github.com/lipe2001/idle-web/releases/tag/"
BACKUP_KIND = "idleweb-settings"
LEGACY_BACKUP_KIND = "idledock-settings"
MAX_FILE_SIZE = 2_000_000


def export_settings(settings):
    accounts = [
        {
            field: account[field]
            for field in ("name", "url", "theme", "group", "zoom", "muted")
        }
        for account in settings["accounts"]
    ]
    return dict(
        format=BACKUP_KIND, version=1, palette=settings["palette"], accounts=accounts
    )


def read_backup(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_FILE_SIZE + 1)
    if len(data) > MAX_FILE_SIZE:
        raise ValueError("O arquivo de configurações é grande demais.")
    backup = json.loads(data)
    if (
        not isinstance(backup, dict)
        or backup.get("format") not in (BACKUP_KIND, LEGACY_BACKUP_KIND)
        or backup.get("version") != 1
        or not isinstance(backup.get("accounts"), list)
    ):
        raise ValueError("Escolha um arquivo de configurações exportado pelo Idle Web.")
    accounts = []
    for source in backup["accounts"]:
        if not isinstance(source, dict) or not valid_url(source.get("url")):
            raise ValueError("O arquivo contém uma conta com endereço HTTPS inválido.")
        name, theme, zoom = source.get("name"), source.get("theme"), source.get("zoom")
        accounts.append(
            dict(
                name=(" ".join(name.split())[:48] if isinstance(name, str) else "")
                or "Conta importada",
                url=source["url"],
                theme=theme if isinstance(theme, str) and theme in BY_ID else "treecko",
                group=clean_group(source.get("group")),
                zoom=max(0.5, min(2, zoom))
                if type(zoom) in (int, float) and 0.5 <= zoom <= 2
                else 1,
                muted=source.get("muted") is True,
            )
        )
    palette = backup.get("palette")
    return accounts, palette if isinstance(
        palette, str
    ) and palette in PALETTES else None


def latest_release(releases, platform="linux"):
    candidates = []
    if not isinstance(releases, list):
        return None
    for release in releases:
        if (
            not isinstance(release, dict)
            or release.get("draft")
            or (release.get("prerelease") and "-beta." not in str(release.get("tag_name", "")))
        ):
            continue
        tag = release.get("tag_name")
        if not isinstance(tag, str):
            continue
        match = re.fullmatch(rf"{platform}-v(\d+)\.(\d+)\.(\d+)(?:-beta\.\d+)?", tag)
        if match:
            candidates.append((tuple(map(int, match.groups())), tag))
    if not candidates:
        return None
    version, tag = max(candidates)
    return (
        ".".join(map(str, version)),
        RELEASE_URL + tag,
        version > tuple(map(int, VERSION.split("."))),
    )


def check_updates():
    request = Request(
        RELEASES,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "Idle Web"},
    )
    with urlopen(request, timeout=8) as response:
        response_bytes = response.read(MAX_FILE_SIZE + 1)
    if len(response_bytes) > MAX_FILE_SIZE:
        raise ValueError("Resposta de atualização maior que o esperado.")
    return latest_release(json.loads(response_bytes))


class ProcessUsage:
    def __init__(self):
        self.previous = {}
        self.timestamp = None
        self.ticks = os.sysconf("SC_CLK_TCK")

    @staticmethod
    def read_pss(path):
        try:
            with path.open() as stats:
                for line in stats:
                    if line.startswith("Pss:"):
                        return int(line.split()[1])
        except (OSError, ValueError, IndexError):
            pass
        return None

    def sample(self):
        processes = {}
        for path in Path("/proc").iterdir():
            if not path.name.isdigit():
                continue
            try:
                fields = (path / "stat").read_text().rsplit(")", 1)[1].split()
                parent, cpu, start = (
                    int(fields[1]),
                    int(fields[11]) + int(fields[12]),
                    int(fields[19]),
                )
            except (OSError, ValueError, IndexError):
                continue
            processes.setdefault(parent, []).append(
                (int(path.name), start, cpu)
            )
        pending = [os.getpid()]
        owned = {os.getpid()}
        for pid in pending:
            for child, *_ in processes.get(pid, ()):
                if child not in owned:
                    pending.append(child)
                    owned.add(child)
        current = {
            (pid, start): cpu
            for children in processes.values()
            for pid, start, cpu in children
            if pid in owned
        }
        now = time.monotonic()
        pss = [self.read_pss(Path(f"/proc/{pid}/smaps_rollup")) for pid, _ in current]
        measured = [value for value in pss if value is not None]
        delta = sum(
            max(0, cpu - self.previous[key])
            for key, cpu in current.items()
            if key in self.previous
        )
        cpu = (
            None
            if self.timestamp is None
            else 100
            * delta
            / (
                self.ticks
                * max(0.01, now - self.timestamp)
                * max(1, os.cpu_count() or 1)
            )
        )
        self.timestamp, self.previous = now, current
        return cpu, sum(measured) / 1024, len(current), len(measured)
