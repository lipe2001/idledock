#!/usr/bin/env python3
import argparse
import hashlib
from pathlib import Path
import sys
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from themes import THEMES
from deck_features import VERSION

PREFIX = f"IdleWeb-{VERSION}-linux"


def package(output):
    names = [
        "sigma_deck.py",
        "deck_features.py",
        "assets/layout-palettes.json",
        "tray.py",
        "accounts.py",
        "account_dialog.py",
        "credentials_dialog.py",
        "preferences.py",
        "policy.py",
        "themes.py",
        "theme_widgets.py",
        "instalar_atalho.py",
        "iniciar.sh",
        "README.md",
        "VALIDACAO.md",
        "assets/idleweb.png",
        "assets/idleweb-tray.png",
        "assets/mascots/sources.json",
        "assets/mascots/animations.json",
    ]
    names += [
        f"assets/mascots/{theme['id']}.{ext}"
        for theme in THEMES
        for ext in ("png", "gif")
    ]
    sources = [(ROOT / name, name) for name in names]
    sources.append((ROOT.parent / "THIRD_PARTY.md", "THIRD_PARTY.md"))
    sources.append((ROOT.parent / "LICENSE", "LICENSE"))
    for source, _ in sources:
        if not source.is_file():
            raise FileNotFoundError(source)
    output.mkdir(parents=True, exist_ok=True)
    archive_path = output / f"idleweb-{VERSION}-linux.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        for source, name in sources:
            info = archive.gettarinfo(str(source), arcname=f"{PREFIX}/{name}")
            info.mode = 0o755 if name == "iniciar.sh" else 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with source.open("rb") as stream:
                archive.addfile(info, stream)
    zip_path = output / f"idleweb-{VERSION}-linux.zip"
    with zipfile.ZipFile(
        zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for source, name in sources:
            info = zipfile.ZipInfo(f"{PREFIX}/{name}")
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o100755 if name == "iniciar.sh" else 0o100644
            info.external_attr = mode << 16
            archive.writestr(info, source.read_bytes())
    with tarfile.open(archive_path) as archive:
        assert len(archive.getmembers()) == len(sources)
        assert archive.getmember(f"{PREFIX}/iniciar.sh").mode == 0o755
    with zipfile.ZipFile(zip_path) as archive:
        assert archive.testzip() is None
        assert archive.getinfo(f"{PREFIX}/iniciar.sh").external_attr >> 16 & 0o111
    paths = [archive_path, zip_path]
    checksums = "".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
        for path in paths
    )
    (output / "SHA256SUMS-linux.txt").write_text(checksums, encoding="ascii")
    for path in paths:
        print(f"{path.name}: {path.stat().st_size / 1024**2:.2f} MiB")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "entregas")
    package(parser.parse_args().output)


if __name__ == "__main__":
    main()
