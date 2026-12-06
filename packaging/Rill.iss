[Setup]
AppId=RillAI.Desktop
AppName=Rill AI
AppVersion=0.3.0
DefaultDirName={localappdata}\Programs\Rill AI
DefaultGroupName=Rill AI
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableDirPage=no
OutputDir=..\dist
OutputBaseFilename=Rill-AI-Setup
SetupIconFile=rill.ico
UninstallDisplayIcon={app}\Rill-AI.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts"

[Files]
Source: "..\dist\Rill-AI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Rill AI"; Filename: "{app}\Rill-AI.exe"
Name: "{userdesktop}\Rill AI"; Filename: "{app}\Rill-AI.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Rill-AI.exe"; Description: "Open Rill AI and check your local model"; Flags: nowait postinstall skipifsilent
