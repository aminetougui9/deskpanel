; Builds DeskPanel-Setup.exe with Inno Setup. The GitHub workflow runs this for you.
#ifndef AppVersion
  #define AppVersion "0.0"
#endif

[Setup]
AppId={{6B1D7F0E-52C4-4B0B-9C39-3F0C5E7A1D24}
AppName=DeskPanel
AppVersion={#AppVersion}
AppPublisherURL=https://github.com/aminetougui9/deskpanel
DefaultDirName={autopf}\DeskPanel
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=yes
OutputDir=..\dist
OutputBaseFilename=DeskPanel-Setup
SetupIconFile=..\pc\DeskPanel.ico
UninstallDisplayIcon={app}\DeskPanel.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[CustomMessages]
en.AutoStart=Start DeskPanel when I sign in to Windows
fr.AutoStart=Démarrer DeskPanel à l'ouverture de session Windows

[Tasks]
Name: "autostart"; Description: "{cm:AutoStart}"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\DeskPanel\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\DeskPanel"; Filename: "{app}\DeskPanel.exe"
Name: "{autodesktop}\DeskPanel"; Filename: "{app}\DeskPanel.exe"; Tasks: desktopicon
Name: "{userstartup}\DeskPanel"; Filename: "{app}\DeskPanel.exe"; Parameters: "--background"; Tasks: autostart

[Run]
Filename: "{app}\DeskPanel.exe"; Description: "{cm:LaunchProgram,DeskPanel}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM DeskPanel.exe"; Flags: runhidden; RunOnceId: "StopDeskPanel"

[Code]
{ DeskPanel runs in the background, so stop it before replacing its files. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM DeskPanel.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Sleep(500);
  Result := '';
end;
