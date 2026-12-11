#!/usr/bin/env python3


import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlsplit
from xml.etree import ElementTree
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "windows/SigmaBrowser.csproj"
WEBVIEW2 = "1.0.4314.35"


def license_files(nuget_root, self_contained):
    notices = nuget_root / "microsoft.web.webview2" / WEBVIEW2
    for name in ("LICENSE.txt", "NOTICE.txt"):
        if not (notices / name).is_file():
            raise FileNotFoundError(notices / name)
    runtime_notices = []
    if self_contained:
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
    yield from ((notices / name, f"WebView2-{name}") for name in ("LICENSE.txt", "NOTICE.txt"))
    yield from ((path, f"{package_name}-{path.name}") for path, package_name in runtime_notices)


def package(flavor, version, nuget_root, dist, output_dir):
    source = dist / f"windows-{flavor}"
    if not (source / "IdleWeb.exe").is_file():
        raise FileNotFoundError(f"Compile o pacote primeiro: {source}")
    output = output_dir / f"idleweb-{version}-windows-x64-{flavor}.zip"
    output.parent.mkdir(parents=True, exist_ok=True)
    prefix = f"IdleWeb-{version}-{flavor}"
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
        for path, name in license_files(nuget_root, flavor == "portable"):
            archive.write(path, f"{prefix}/licenses/{name}")
        archive.write(ROOT.parent / "THIRD_PARTY.md", f"{prefix}/THIRD_PARTY.md")
        archive.write(ROOT.parent / "LICENSE", f"{prefix}/LICENSE")
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        assert f"{prefix}/IdleWeb.exe" in archive.namelist()
        assert f"{prefix}/WebView2Loader.dll" in archive.namelist()
        assert f"{prefix}/assets/layout-palettes.json" in archive.namelist()
        assert f"{prefix}/assets/mascots/themes.json" in archive.namelist()
        assert sum(name.endswith(".gif") for name in archive.namelist()) == 13
        assert sum(name.endswith(".png") for name in archive.namelist()) == 13
    print(f"{output.name}: {output.stat().st_size / 1024**2:.2f} MiB")
    return output


def build_installer(portable, args):
    output = args.output.resolve() / f"idleweb-{args.version}-windows-x64-setup.exe"
    with tempfile.TemporaryDirectory(prefix="idleweb-installer-") as directory:
        with zipfile.ZipFile(portable) as archive:
            archive.extractall(directory)
        payload = Path(directory) / f"IdleWeb-{args.version}-portable"
        for name in ("Instalar-atalho.cmd", "Instalar-atalho.ps1"):
            (payload / name).unlink()
        command = [
            args.iscc,
            f"/DAppVersion={args.version}",
            f"/DPayloadPath={payload.resolve()}",
            f"/DOutputPath={output.parent}",
            f"/DBootstrapperPath={args.webview2_bootstrapper.resolve()}",
        ]
        if args.signtool:
            signed_uninstaller = Path(directory) / "signed-uninstaller"
            signed_uninstaller.mkdir()
            sign = subprocess.list2cmdline(sign_command(args)).replace("$", "$$").replace('"', "$q")
            command.extend([
                "/DSignOutput=1",
                f"/DSignedUninstallerPath={signed_uninstaller}",
                f"--signtool=IdleWebAuthenticode={sign} $f",
            ])
        subprocess.run([*command, str(ROOT / "installer/IdleWeb.iss")], check=True)
        if args.signtool:
            uninstaller, = signed_uninstaller.glob("*.exe")
            verify_signature(args, uninstaller)
    if not output.is_file():
        raise FileNotFoundError(output)
    if args.signtool:
        verify_signature(args, output)
    print(f"{output.name}: {output.stat().st_size / 1024**2:.2f} MiB")
    return output


def sign_command(args):
    return [
        args.signtool, "sign", "/sha1", args.certificate_thumbprint, "/fd", "SHA256",
        "/tr", args.timestamp_url, "/td", "SHA256",
    ]


def verify_signature(args, path):
    subprocess.run([args.signtool, "verify", "/pa", "/all", "/tw", str(path)], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package-only", action="store_true")
    parser.add_argument("--dotnet", default="dotnet")
    parser.add_argument("--version", default=ElementTree.parse(PROJECT).findtext("./PropertyGroup/Version"))
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--output", type=Path, default=ROOT / "entregas")
    parser.add_argument("--iscc", help="Caminho do compilador Inno Setup")
    parser.add_argument("--webview2-bootstrapper", type=Path)
    parser.add_argument("--signtool", help="SignTool do Windows SDK para o build assinado")
    parser.add_argument("--certificate-thumbprint", help="Impressão digital do certificado no repositório do usuário")
    parser.add_argument("--timestamp-url", help="URL HTTPS RFC 3161 do provedor")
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
    signing_inputs = (args.signtool, args.certificate_thumbprint, args.timestamp_url)
    if any(signing_inputs):
        if not all(signing_inputs) or not args.iscc:
            parser.error("Informe --iscc, --signtool, --certificate-thumbprint e --timestamp-url.")
        if not re.fullmatch(r"[0-9a-fA-F]{40}", args.certificate_thumbprint):
            parser.error("Informe a impressão digital de 40 dígitos hexadecimais.")
        timestamp = urlsplit(args.timestamp_url)
        if timestamp.scheme != "https" or not timestamp.hostname or timestamp.username is not None:
            parser.error("Informe a URL HTTPS pública do serviço de carimbo de tempo.")
    destination = args.output.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="idleweb-release-", dir=destination) as stage:
        args.output = Path(stage)
        outputs = build_release(args)
        for path in outputs:
            path.replace(destination / path.name)


def build_release(args):
    outputs = []
    if args.signtool:
        verify_signature(args, args.webview2_bootstrapper)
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
        if args.signtool:
            for name in ("IdleWeb.exe", "IdleWeb.dll"):
                executable = args.dist / f"windows-{flavor}" / name
                subprocess.run([*sign_command(args), str(executable)], check=True)
                verify_signature(args, executable)
        outputs.append(package(flavor, args.version, args.nuget_root, args.dist, args.output))
    if args.iscc:
        outputs.append(build_installer(outputs[-1], args))
    hashes = "".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
        for path in outputs
    )
    checksums = args.output / "SHA256SUMS-windows.txt"
    checksums.write_text(hashes, encoding="ascii")
    return [*outputs, checksums]


if __name__ == "__main__":
    main()
