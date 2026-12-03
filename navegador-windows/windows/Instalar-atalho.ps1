$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'IdleDock.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw 'Extraia o ZIP inteiro antes de instalar o atalho.' }
$programs = [Environment]::GetFolderPath('Programs')
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $programs 'IdleDock.lnk'))
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'Duas contas PokeSigma em uma janela'
$shortcut.IconLocation = "$exe,0"
$shortcut.Save()
Write-Host 'Atalho criado no menu Iniciar. Mantenha esta pasta no mesmo local.'
