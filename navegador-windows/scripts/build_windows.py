#!/usr/bin/env python3


import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.8.0"
WEBVIEW2 = "1.0.4314.35"


def package(flavor, nuget_root):
    source = ROOT / "dist" / f"windows-{flavor}"
    if not (source / "IdleDock.exe").is_file():
        raise FileNotFoundError(f"Compile o pacote primeiro: {source}")
    notices = nuget_root / "microsoft.web.webview2" / WEBVIEW2
    for name in ("LICENSE.txt", "NOTICE.txt"):
        if not (notices / name).is_file():
            raise FileNotFoundError(notices / name)
    runtime_notices = []
    if flavor == "portable":
        for package_name in (
            "microsoft.netcore.app.runtime.win-x64",
            "microsoft.windowsdesktop.app.runtime.win-x64",
        ):
            packages = sorted((nuget_root / package_name).glob("*"))
            if not packages:
                raise FileNotFoundError(nuget_root / package_name)
            runtime_notices.extend(
                (path, package_name)
                for path in packages[-1].iterdir()
                if path.is_file()
                and path.name.upper().startswith(("LICENSE", "THIRD-PARTY"))
            )
    output = ROOT / "entregas" / f"idledock-{VERSION}-windows-x64-{flavor}.zip"
    output.parent.mkdir(exist_ok=True)
    prefix = f"IdleDock-{VERSION}-{flavor}"
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(source.rglob("*")):
            if path.is_file() and path.suffix not in (".pdb", ".xml"):
                archive.write(path, f"{prefix}/{path.relative_to(source).as_posix()}")
        for name in ("LEIA-ME.txt", "Instalar-atalho.cmd", "Instalar-atalho.ps1"):
            text = (ROOT / "windows" / name).read_text(encoding="utf-8")
            encoding = "utf-8-sig" if name.endswith(".ps1") else "utf-8"
            archive.writestr(
                f"{prefix}/{name}",
                text.replace("\r\n", "\n").replace("\n", "\r\n").encode(encoding),
            )
        archive.write(ROOT / "VALIDACAO.md", f"{prefix}/VALIDACAO.md")
        for name in ("LICENSE.txt", "NOTICE.txt"):
            archive.write(notices / name, f"{prefix}/licenses/WebView2-{name}")
        for path, package_name in runtime_notices:
            archive.write(path, f"{prefix}/licenses/{package_name}-{path.name}")
        archive.write(ROOT.parent / "THIRD_PARTY.md", f"{prefix}/THIRD_PARTY.md")
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        assert f"{prefix}/IdleDock.exe" in archive.namelist()
        assert f"{prefix}/WebView2Loader.dll" in archive.namelist()
        assert f"{prefix}/assets/layout-palettes.json" in archive.namelist()
        assert f"{prefix}/assets/mascots/themes.json" in archive.namelist()
        assert sum(name.endswith(".gif") for name in archive.namelist()) == 13
        assert sum(name.endswith(".png") for name in archive.namelist()) == 13
    print(f"{output.name}: {output.stat().st_size / 1024**2:.2f} MiB")
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package-only", action="store_true")
    parser.add_argument("--dotnet", default="dotnet")
    parser.add_argument(
        "--nuget-root",
        type=Path,
        default=Path(os.environ.get("NUGET_PACKAGES", Path.home() / ".nuget/packages")),
    )
    args = parser.parse_args()
    outputs = []
    for flavor, self_contained in (("leve", "false"), ("portable", "true")):
        if not args.package_only:
            subprocess.run(
                [
                    args.dotnet,
                    "publish",
                    str(ROOT / "windows/SigmaBrowser.csproj"),
                    "-c",
                    "Release",
                    "-r",
                    "win-x64",
                    "--self-contained",
                    self_contained,
                    "-o",
                    str(ROOT / "dist" / f"windows-{flavor}"),
                ],
                check=True,
                env=dict(os.environ, NUGET_PACKAGES=str(args.nuget_root)),
            )
        outputs.append(package(flavor, args.nuget_root))
    hashes = "".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
        for path in outputs
    )
    (ROOT / "entregas/SHA256SUMS-windows.txt").write_text(hashes, encoding="ascii")


if __name__ == "__main__":
    main()
