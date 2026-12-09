#!/usr/bin/env python3


import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
from xml.etree import ElementTree
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "windows/SigmaBrowser.csproj"
WEBVIEW2 = "1.0.4314.35"


def package(flavor, version, nuget_root, dist, output_dir):
    source = dist / f"windows-{flavor}"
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
    output = output_dir / f"idledock-{version}-windows-x64-{flavor}.zip"
    output.parent.mkdir(parents=True, exist_ok=True)
    prefix = f"IdleDock-{version}-{flavor}"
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


def build_installer(portable, args):
    output = args.output.resolve() / f"idledock-{args.version}-windows-x64-setup.exe"
    with tempfile.TemporaryDirectory(prefix="idledock-installer-") as directory:
        with zipfile.ZipFile(portable) as archive:
            archive.extractall(directory)
        payload = Path(directory) / f"IdleDock-{args.version}-portable"
        for name in ("Instalar-atalho.cmd", "Instalar-atalho.ps1"):
            (payload / name).unlink()
        subprocess.run(
            [
                args.iscc,
                f"/DAppVersion={args.version}",
                f"/DPayloadPath={payload.resolve()}",
                f"/DOutputPath={output.parent}",
                f"/DBootstrapperPath={args.webview2_bootstrapper.resolve()}",
                str(ROOT / "installer/IdleDock.iss"),
            ],
            check=True,
        )
    if not output.is_file():
        raise FileNotFoundError(output)
    print(f"{output.name}: {output.stat().st_size / 1024**2:.2f} MiB")
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package-only", action="store_true")
    parser.add_argument("--dotnet", default="dotnet")
    parser.add_argument("--version", default=ElementTree.parse(PROJECT).findtext("./PropertyGroup/Version"))
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--output", type=Path, default=ROOT / "entregas")
    parser.add_argument("--iscc", help="Caminho do compilador Inno Setup")
    parser.add_argument("--webview2-bootstrapper", type=Path)
    parser.add_argument(
        "--nuget-root",
        type=Path,
        default=Path(os.environ.get("NUGET_PACKAGES", Path.home() / ".nuget/packages")),
    )
    args = parser.parse_args()
    if not args.version or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", args.version):
        parser.error("Informe uma versão no formato X.Y.Z.")
    if bool(args.iscc) != bool(args.webview2_bootstrapper):
        parser.error("Informe --iscc e --webview2-bootstrapper para gerar o instalador.")
    if args.webview2_bootstrapper and not args.webview2_bootstrapper.is_file():
        parser.error("O executável do WebView2 Runtime Bootstrapper não foi encontrado.")
    outputs = []
    for flavor, self_contained in (("leve", "false"), ("portable", "true")):
        if not args.package_only:
            subprocess.run(
                [
                    args.dotnet,
                    "publish",
                    str(PROJECT),
                    "-c",
                    "Release",
                    "-r",
                    "win-x64",
                    "--self-contained",
                    self_contained,
                    f"-p:Version={args.version}",
                    "-o",
                    str(args.dist / f"windows-{flavor}"),
                ],
                check=True,
                env=dict(os.environ, NUGET_PACKAGES=str(args.nuget_root)),
            )
        outputs.append(package(flavor, args.version, args.nuget_root, args.dist, args.output))
    if args.iscc:
        outputs.append(build_installer(outputs[-1], args))
    hashes = "".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
        for path in outputs
    )
    (args.output / "SHA256SUMS-windows.txt").write_text(hashes, encoding="ascii")


if __name__ == "__main__":
    main()
