#!/usr/bin/env python3


import os
from pathlib import Path
import shutil
import subprocess


def exec_argument(value):
    if "\n" in value or "\r" in value:
        raise ValueError("Caminho não pode conter quebra de linha")

    escaped = str(value).replace("%", "%%")
    for char in ("\\", '"', "`", "$"):
        escaped = escaped.replace(char, "\\" + char)
    return '"' + escaped.replace("\\", "\\\\") + '"'


def install(data_home=None, project=None):
    project = Path(project or Path(__file__).resolve().parent).resolve()
    data_home = Path(
        data_home or os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")
    )
    launcher = project / "iniciar.sh"
    if not launcher.is_file():
        raise FileNotFoundError(launcher)
    applications = data_home / "applications"
    applications.mkdir(parents=True, exist_ok=True)
    desktop = applications / "online.sigmaproject.SigmaBrowser.desktop"
    desktop.write_text(
        "[Desktop Entry]\nType=Application\nVersion=1.0\nName=IdleDock\n"
        "Comment=Contas de jogos idle em uma janela\n"
        f"Exec=/usr/bin/python3 {exec_argument(str(project / 'sigma_deck.py'))}\n"
        f"Icon={str(project / 'assets/idledock.png').replace(chr(92), chr(92) * 2)}\nTerminal=false\nCategories=Game;\n"
        "StartupNotify=true\nStartupWMClass=Sigma-deck\n",
        encoding="utf-8",
    )
    desktop.chmod(0o644)
    updater = shutil.which("update-desktop-database")
    if updater:
        subprocess.run([updater, str(applications)], check=False, capture_output=True)
    return desktop


if __name__ == "__main__":
    print(f"Atalho instalado: {install()}")
