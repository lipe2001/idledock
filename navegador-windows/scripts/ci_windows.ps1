$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Set-Location -LiteralPath $root
$project = Join-Path $root 'navegador-windows/windows/SigmaBrowser.csproj'
$output = Join-Path $root 'navegador-windows/entregas/ci'
$tools = Join-Path $env:RUNNER_TEMP 'idleweb-build-tools'
New-Item -ItemType Directory -Force -Path $tools | Out-Null

$iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    "$env:ProgramFiles\Inno Setup 7\ISCC.exe"
) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $iscc) {
    throw 'O runner precisa do compilador Inno Setup.'
}

$bootstrapper = Join-Path $tools 'MicrosoftEdgeWebview2Setup.exe'
$downloadUrl = 'https://go.microsoft.com/fwlink/p/?LinkId=2124703'
Invoke-WebRequest -Uri $downloadUrl -OutFile $bootstrapper
$signature = Get-AuthenticodeSignature -LiteralPath $bootstrapper
if ($signature.Status -ne 'Valid' -or
    $signature.SignerCertificate.Subject -notmatch '(^|,\s*)O=Microsoft Corporation(,|$)') {
    throw 'O bootstrapper do WebView2 não tem uma assinatura válida da Microsoft.'
}

dotnet run --project navegador-windows/tests/RecoveryTests.csproj --configuration Release
python navegador-windows/scripts/build_windows.py --iscc $iscc --webview2-bootstrapper $bootstrapper --output $output

[xml]$definition = Get-Content -LiteralPath $project -Raw
$version = [string]$definition.Project.PropertyGroup.Version
$expected = @(
    "idleweb-$version-windows-x64-setup.exe"
    "idleweb-$version-windows-x64-portable.zip"
    "idleweb-$version-windows-x64-leve.zip"
)
$manifest = @{}
foreach ($line in Get-Content -LiteralPath (Join-Path $output 'SHA256SUMS-windows.txt')) {
    if ($line -notmatch '^([a-f0-9]{64})  (.+)$') {
        throw 'Linha inválida no arquivo de checksums.'
    }
    $manifest[$Matches[2]] = $Matches[1]
}
if ($manifest.Count -ne $expected.Count) {
    throw 'A quantidade de pacotes não corresponde ao manifesto.'
}
foreach ($name in $expected) {
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $output $name)).Hash.ToLowerInvariant()
    if ($manifest[$name] -ne $hash) {
        throw "Checksum divergente em $name."
    }
}

$assets = Get-Content -LiteralPath 'navegador-windows/windows/obj/project.assets.json' -Raw |
    ConvertFrom-Json -AsHashtable
$metadata = [ordered]@{
    repository = $env:GITHUB_REPOSITORY
    commit = $env:GITHUB_SHA
    ref = $env:GITHUB_REF
    run_url = "$env:GITHUB_SERVER_URL/$env:GITHUB_REPOSITORY/actions/runs/$env:GITHUB_RUN_ID"
    run_attempt = $env:GITHUB_RUN_ATTEMPT
    version = $version
    dotnet_sdk = (dotnet --version).Trim()
    python = (python --version).Trim()
    runner_image = $env:ImageOS
    runner_image_version = $env:ImageVersion
    inno_setup = (Get-Item -LiteralPath $iscc).VersionInfo.FileVersion
    webview2_bootstrapper = @{
        source = $downloadUrl
        sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $bootstrapper).Hash.ToLowerInvariant()
        version = (Get-Item -LiteralPath $bootstrapper).VersionInfo.FileVersion
        signer = $signature.SignerCertificate.Subject
        signer_thumbprint = $signature.SignerCertificate.Thumbprint
    }
    dependencies = $assets.libraries
    packages = $manifest
}
$metadata | ConvertTo-Json -Depth 20 |
    Set-Content -LiteralPath (Join-Path $output 'BUILD-METADATA.json') -Encoding utf8NoBOM
