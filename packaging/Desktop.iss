[Setup]
AppId=MusicDiscoveryLocal
AppName=Music Discovery
AppVersion=0.2.0
DefaultDirName={localappdata}\Programs\Music Discovery
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\release
OutputBaseFilename=MusicDiscovery-Setup-x64
UninstallDisplayIcon={app}\MusicDiscovery.exe
AppMutex=Local\MusicDiscoveryDesktop
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=yes
; Keep isolated validation out of the machine's app list and Start menu.
CreateUninstallRegKey=not IsIsolated
UsePreviousAppDir=no
UsePreviousLanguage=no
SetupLogging=no

[Files]
Source: "..\data\pkg\*"; DestDir: "{app}"; Excludes: "\runtime\p\torch\include\*,*.lib"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Music Discovery"; Filename: "{app}\MusicDiscovery.exe"; Check: not IsIsolated

[Run]
Filename: "{app}\MusicDiscovery.exe"; Description: "Open Music Discovery"; Flags: nowait postinstall skipifsilent

[Code]
function IsIsolated: Boolean;
begin
  Result := ExpandConstant('{param:ISOLATED|0}') = '1';
end;
