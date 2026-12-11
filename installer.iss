; Instalador do ONZZ Voice (Inno Setup 6)
#define AppName "ONZZ Voice"
#define AppVersion "1.0.0"

[Setup]
AppId={{6E0B7C2A-4F1D-4B8E-9C55-3A7D1E0C5B21}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=ONZZ Labs
DefaultDirName={localappdata}\Programs\ONZZ Voice
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=ONZZVoice-Setup-{#AppVersion}
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\ONZZVoice.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"
Name: "autostart"; Description: "Iniciar junto com o Windows"; Flags: unchecked

[Files]
Source: "dist\ONZZVoice\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\ONZZVoice.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\ONZZVoice.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "ONZZVoice"; ValueData: """{app}\ONZZVoice.exe"" --tray"; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\ONZZVoice.exe"; Description: "Abrir o ONZZ Voice agora"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "taskkill"; Parameters: "/IM ONZZVoice.exe /F"; Flags: runhidden; RunOnceId: "KillApp"
