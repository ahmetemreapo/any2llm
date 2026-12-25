; Windows installer. Build with: iscc /DVersion=1.2.3 desktop\installer.iss
[Setup]
AppId={{6A0F6C0B-5C1E-4C57-9E7B-0F3D5B1E2A77}
AppName=any2llm
AppVersion={#Version}
AppPublisher=any2llm
AppPublisherURL=https://github.com/ahmetemreapo/any2llm
DefaultDirName={autopf}\any2llm
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=any2llm-{#Version}-windows-x64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\any2llm.exe

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\any2llm\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\any2llm"; Filename: "{app}\any2llm.exe"
Name: "{autodesktop}\any2llm"; Filename: "{app}\any2llm.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\any2llm.exe"; Description: "{cm:LaunchProgram,any2llm}"; Flags: nowait postinstall skipifsilent
