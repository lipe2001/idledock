#define AppName "Idle Web"
#define AppId "lipe2001.IdleDock"
#define LegacyName "IdleDock"

[Setup]
AppId={#AppId}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName=Idle Web {#AppVersion} beta
AppPublisher=lipe2001
AppSupportURL=https://github.com/lipe2001/idle-web/issues
AppUpdatesURL=https://github.com/lipe2001/idle-web/releases
DefaultDirName={localappdata}\Programs\IdleWeb
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableWelcomePage=no
UninstallDisplayIcon={app}\IdleWeb.exe
AppMutex=Local\SigmaBrowser
SetupMutex=Local\IdleWeb.Setup
CloseApplications=no
RestartApplications=no
OutputDir={#OutputPath}
OutputBaseFilename=idleweb-{#AppVersion}-windows-x64-setup
SetupIconFile=..\windows\idleweb.ico
#ifdef SignOutput
SignTool=IdleWebAuthenticode
SignedUninstaller=yes
SignedUninstallerDir={#SignedUninstallerPath}
#endif
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar um atalho na área de trabalho"; Flags: unchecked

[Files]
Source: "{#BootstrapperPath}"; DestName: "WebView2Setup.exe"; Flags: dontcopy
Source: "{#PayloadPath}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Idle Web"; Filename: "{app}\IdleWeb.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Idle Web"; Filename: "{app}\IdleWeb.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[InstallDelete]
Type: files; Name: "{app}\{#LegacyName}.exe"
Type: files; Name: "{app}\{#LegacyName}.dll"
Type: files; Name: "{app}\{#LegacyName}.deps.json"
Type: files; Name: "{app}\{#LegacyName}.runtimeconfig.json"
Type: files; Name: "{userprograms}\{#LegacyName}.lnk"
Type: files; Name: "{userdesktop}\{#LegacyName}.lnk"

[Run]
Filename: "{app}\IdleWeb.exe"; WorkingDir: "{app}"; Description: "Abrir Idle Web"; Flags: postinstall nowait skipifsilent
Filename: "{app}\IdleWeb.exe"; WorkingDir: "{app}"; Flags: nowait skipifnotsilent; Check: Updating

[Code]
const
  WebView2Key = 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#AppId}_is1';
  SynchronizeAccess = $00100000;
  WaitSignaled = 0;

function OpenProcess(DesiredAccess: Cardinal; InheritHandle: Boolean; ProcessId: Cardinal): THandle;
  external 'OpenProcess@kernel32.dll stdcall';
function WaitForSingleObject(Handle: THandle; Milliseconds: Cardinal): Cardinal;
  external 'WaitForSingleObject@kernel32.dll stdcall';
function CloseHandle(Handle: THandle): Boolean;
  external 'CloseHandle@kernel32.dll stdcall';

function Updating: Boolean;
begin
  Result := ExpandConstant('{param:IDLEWEBUPDATE|0}') = '1';
end;

function InitializeSetup: Boolean;
var
  ParentId: Integer;
  ParentHandle: THandle;
begin
  Result := True;
  if not Updating then Exit;
  ParentId := StrToIntDef(ExpandConstant('{param:IDLEWEBPID|0}'), 0);
  if ParentId <= 0 then Exit;
  ParentHandle := OpenProcess(SynchronizeAccess, False, ParentId);
  if ParentHandle = 0 then Exit;
  try
    Result := WaitForSingleObject(ParentHandle, 20000) = WaitSignaled;
  finally
    CloseHandle(ParentHandle);
  end;
  if not Result then
    MsgBox('O Idle Web ainda está fechando. Abra o aplicativo e tente atualizar de novo.', mbError, MB_OK);
end;

function RuntimeAt(Root: Integer): Boolean;
var
  VersionText: String;
  VersionNumber: Int64;
begin
  Result := RegQueryStringValue(Root, WebView2Key, 'pv', VersionText) and
    StrToVersion(VersionText, VersionNumber) and (VersionNumber > 0);
end;

function WebView2Installed: Boolean;
begin
  Result := RuntimeAt(HKCU) or RuntimeAt(HKLM32);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  InstalledText: String;
  InstalledVersion, PackageVersion: Int64;
  ExitCode: Integer;
begin
  Result := '';
  if RegQueryStringValue(HKCU, UninstallKey, 'DisplayVersion', InstalledText) and
    StrToVersion(InstalledText, InstalledVersion) and StrToVersion('{#AppVersion}', PackageVersion) and
    (ComparePackedVersion(InstalledVersion, PackageVersion) > 0) then
  begin
    Result := 'Uma versão mais recente do Idle Web já está instalada.';
    Exit;
  end;

  if WebView2Installed then Exit;
  WizardForm.PreparingLabel.Caption := 'Instalando o Microsoft Edge WebView2 Runtime…';
  ExtractTemporaryFile('WebView2Setup.exe');
  if not Exec(ExpandConstant('{tmp}\WebView2Setup.exe'), '/silent /install', '', SW_SHOW, ewWaitUntilTerminated, ExitCode) or
    (ExitCode <> 0) or not WebView2Installed then
    Result := 'O WebView2 Runtime é necessário. Confira a conexão, instale o WebView2 e execute o instalador novamente.';
end;
