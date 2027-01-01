#define Ver "4.4.1"
#define CurrentHash GetSHA256OfFile(SourcePath + "\dist\J20Hub.exe")
#ifdef Sandbox
  #define Id "J20HubSetupQA43"
  #define Display "J20 Setup QA 43"
  #define Output "J20Hub-Setup-QA"
#else
  #define Id "J20Hub"
  #define Display "J20 控制台"
  #define Output "J20Hub-Setup-" + Ver
#endif

[Setup]
AppId={#Id}
AppName={#Display}
AppVersion={#Ver}
AppPublisher=kongyuliuyun
AppPublisherURL=https://github.com/kongyuliuyun/aolion-j20-steam-input
VersionInfoVersion={#Ver}.0
VersionInfoProductName=J20 Hub
VersionInfoDescription=J20 Hub Setup
DefaultDirName={localappdata}\Programs\{#Id}
UsePreviousAppDir=yes
DisableDirPage=auto
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern dynamic
ShowLanguageDialog=no
OutputDir=dist
OutputBaseFilename={#Output}
SetupIconFile=src\j20.ico
UninstallDisplayIcon={app}\J20Hub.exe
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=no
RestartApplications=no
SetupMutex=Local\{#Id}SetupMutex
#ifndef Sandbox
AppMutex=Local\J20MapperOne,Local\J20PaddleBridge
#endif

[Languages]
Name: "zhcn"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Messages]
SetupAppRunningError=检测到 J20 控制台或背键桥接仍在运行。请右击托盘图标并选择“退出程序”，然后重试。%n%n关闭窗口只会收至托盘。
UninstallAppRunningError=请先右击 J20 托盘图标并选择“退出程序”，再卸载。%n%n若不再使用桥接，请先在 Steam 设置页还原原手柄。

[Tasks]
Name: "desktopicon"; Description: "在桌面创建快捷方式"; Flags: unchecked

[Files]
Source: "dist\J20Hub.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "third_party\*"; DestDir: "{app}\third_party"; Flags: ignoreversion recursesubdirs
Source: "docs\SETTINGS.md"; DestDir: "{app}"; DestName: "使用说明.md"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\{#Display}"; Filename: "{app}\J20Hub.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\{#Display}"; Filename: "{app}\J20Hub.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\{#Id}"; ValueType: string; ValueName: "InstallPath"; ValueData: "{app}"; Flags: uninsdeletevalue uninsdeletekeyifempty
Root: HKCU; Subkey: "Software\{#Id}"; ValueType: string; ValueName: "ExecutablePath"; ValueData: "{app}\J20Hub.exe"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\{#Id}"; ValueType: string; ValueName: "Version"; ValueData: "{#Ver}"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#Id}"; ValueData: """{app}\J20Hub.exe"" --tray --autostart"; Check: MigrateStartup

[Run]
Filename: "{app}\J20Hub.exe"; Description: "启动 J20 控制台"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  ProductKey = 'Software\{#Id}';
var
  OldExe: String;

function StartupCommand(Path: String): String;
begin
  Result := '"' + Path + '" --tray --autostart';
end;

function OwnedStartup(Existing, Path: String): Boolean;
begin
  Result := (CompareText(Existing, StartupCommand(Path)) = 0) or
            (CompareText(Existing, '"' + Path + '" --tray') = 0);
end;

function MigrateStartup: Boolean;
var
  Existing: String;
begin
  Result := RegQueryStringValue(HKCU, RunKey, '{#Id}', Existing) and
    (OwnedStartup(Existing, OldExe) or
     OwnedStartup(Existing, ExpandConstant('{app}\J20Hub.exe')));
end;

function NewerVersion(V: String): Boolean;
var
  Existing, Offered: Int64;
begin
  Result := StrToVersion(V, Existing) and StrToVersion('{#Ver}.0', Offered) and
            (ComparePackedVersion(Existing, Offered) > 0);
end;

function InitializeSetup(): Boolean;
var
  Prev: String;
begin
  if not RegQueryStringValue(HKCU, ProductKey, 'ExecutablePath', OldExe) then
    OldExe := ExpandConstant('{localappdata}\Programs\{#Id}\J20Hub.exe');
  Result := not (RegQueryStringValue(HKCU, ProductKey, 'Version', Prev) and NewerVersion(Prev));
  if not Result then
    SuppressibleMsgBox('已安装更新版本，安装已取消。', mbError, MB_OK, IDOK);
end;

function IsDirEmpty(const Path: String): Boolean;
var
  Item: TFindRec;
begin
  Result := True;
  if FindFirst(AddBackslash(Path) + '*', Item) then
  try
    repeat
      if (Item.Name <> '.') and (Item.Name <> '..') then begin
        Result := False;
        Break;
      end;
    until not FindNext(Item);
  finally
    FindClose(Item);
  end;
end;
{ Only recover an unregistered installation if the binary matches a known build. }
function Recoverable(const Exe: String): Boolean;
var
  Hash: String;
begin
  Result := False;
  if RegValueExists(HKCU, ProductKey, 'ExecutablePath') or
     not FileExists(ExpandConstant('{app}\unins000.dat')) or
     not FileExists(ExpandConstant('{app}\unins000.exe')) then Exit;
  Hash := GetSHA256OfFile(Exe);
  Result := (CompareText(Hash, '{#CurrentHash}') = 0) or
            (CompareText(Hash, '4aaaeab2c848db3ca1d5d9e6e48ce38c14a6db65abb5d2de707444e98121fbb2') = 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Exe, Prev, OldPath: String;
begin
  Result := '';
  Exe := ExpandConstant('{app}\J20Hub.exe');
  if RegQueryStringValue(HKCU, ProductKey, 'InstallPath', OldPath) and
      (CompareText(OldPath, ExpandConstant('{app}')) <> 0) then
    Result := '更新请沿用原安装目录。需要迁移时，请先卸载再重新安装。'
  else if Length(StartupCommand(Exe)) >= 260 then
    Result := '请选择更短的安装目录。'
  else if FileExists(Exe) and (((CompareText(Exe, OldExe) <> 0) and not Recoverable(Exe)) or (not GetVersionNumbersString(Exe, Prev)) or NewerVersion(Prev)) then
    Result := '目标位置存在较新版本或未知的同名文件，已停止覆盖。'
  else if (not FileExists(Exe)) and (DirExists(ExpandConstant('{app}'))) and
      (not IsDirEmpty(ExpandConstant('{app}'))) then
    Result := '请选择空目录或专用的 J20Hub 目录，避免与其他软件混用。';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Existing: String;
begin
  if CurUninstallStep = usUninstall then
    if RegQueryStringValue(HKCU, RunKey, '{#Id}', Existing) and
      OwnedStartup(Existing, ExpandConstant('{app}\J20Hub.exe')) then
        RegDeleteValue(HKCU, RunKey, '{#Id}');
end;
