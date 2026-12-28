#define MyAppName "Movie Word Mate"
#define MyAppVersion "2.2.0"
#define MyAppPublisher "Movie Word Mate"
#define MyAppExeName "MovieWordMate.exe"

[Setup]
AppId={{7B6C0D96-61A1-4B49-89B8-6A7C03DE2C71}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Movie Word Mate
DefaultGroupName={#MyAppName}
OutputDir=release
OutputBaseFilename=MovieWordMate-Setup-v2.2
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\{#MyAppExeName}

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: postinstall nowait skipifsilent
