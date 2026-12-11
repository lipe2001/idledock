$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'IdleWeb.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw 'Extraia o ZIP inteiro antes de instalar o atalho.' }
$programs = [Environment]::GetFolderPath('Programs')
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $programs 'Idle Web.lnk'))
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'Contas de jogos idle em uma janela'
$shortcut.IconLocation = "$exe,0"
$shortcut.Save()
Write-Host 'Atalho criado no menu Iniciar. Mantenha esta pasta no mesmo local.'
