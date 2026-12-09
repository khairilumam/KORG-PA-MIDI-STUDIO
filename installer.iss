[Setup]
AppId={{B87D75B0-7D5B-4C6A-92A6-7E4C2A4A1F10}
AppName=KORG PA MIDI Studio
AppVersion=1.0.0
AppPublisher=KORG PA MIDI Studio
DefaultDirName={autopf}\KORG PA MIDI Studio
DefaultGroupName=KORG PA MIDI Studio
OutputDir=installer_output
OutputBaseFilename=KORG_PA_MIDI_Studio_Setup
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64
PrivilegesRequired=admin
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\KORG_PA_MIDI_Studio.exe

[Files]
Source: "dist\KORG_PA_MIDI_Studio.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "CHANGELOG.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\KORG PA MIDI Studio"; Filename: "{app}\KORG_PA_MIDI_Studio.exe"
Name: "{autodesktop}\KORG PA MIDI Studio"; Filename: "{app}\KORG_PA_MIDI_Studio.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Buat ikon di Desktop"; GroupDescription: "Opsi tambahan:"; Flags: unchecked

[Run]
Filename: "{app}\KORG_PA_MIDI_Studio.exe"; Description: "Jalankan KORG PA MIDI Studio"; Flags: postinstall nowait skipifsilent
