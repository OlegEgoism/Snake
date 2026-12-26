; Установщик для Windows: iscc /DVersion=1.0.0 packaging\windows.iss
[Setup]
AppId={{6B0E4C5E-6B0C-4D0F-9E57-2B7C6E1D9A41}
AppName=Змейка
AppVersion={#Version}
AppPublisher=OlegEgoism
AppPublisherURL=https://github.com/OlegEgoism/Snake
DefaultDirName={autopf}\Zmeika
DisableProgramGroupPage=yes
; Ставится для одного пользователя, права администратора не нужны
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SourceDir=..
OutputDir=dist
OutputBaseFilename=zmeika-{#Version}-windows-setup
SetupIconFile=packaging\icon.ico
UninstallDisplayIcon={app}\zmeika.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
; При обновлении старые файлы игры не должны смешаться с новыми
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\zmeika\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autoprograms}\Змейка"; Filename: "{app}\zmeika.exe"
Name: "{autodesktop}\Змейка"; Filename: "{app}\zmeika.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\zmeika.exe"; Description: "{cm:LaunchProgram,Змейка}"; Flags: nowait postinstall skipifsilent
; Игра обновляет себя сама: ставит новую версию без вопросов и просит запустить её
Filename: "{app}\zmeika.exe"; Flags: nowait skipifnotsilent; Check: Relaunch

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:relaunch|0}') = '1';
end;
