; Built by tools\build_installer.py, which passes Version and Stage.
#define Name "Fairy AI"

[Setup]
AppId={{6E0B7C54-3C0E-4E0B-9B1E-FA1A7A1F0349}
AppName={#Name}
AppVersion={#Version}
DefaultDirName={autopf}\{#Name}
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputBaseFilename=FairyAI-Setup-{#Version}
SetupIconFile={#Art}\fairy.ico
WizardStyle=modern dark windows11 hidebevels includetitlebar
WizardSizePercent=120
WizardBackColor=#0A0E1D
WizardBackImageFile={#Art}\back.png
WizardImageFile={#Art}\side.png
WizardSmallImageFile={#Art}\small.png
DisableWelcomePage=no
DisableDirPage=no
DisableReadyPage=yes
UninstallDisplayIcon={app}\Fairy.exe
Compression=lzma2/normal
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[Languages]
Name: "th"; MessagesFile: "compiler:Languages\Thai.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Messages]
th.WelcomeLabel1=ยินดีต้อนรับสู่ Fairy
th.WelcomeLabel2=ผู้ช่วย AI ภาษาไทยที่อยู่ในเครื่องของคุณ%n%n•  คุย ถาม และสั่งงานด้วยเสียง%n•  ควบคุม Windows เขียนโค้ด และเล่น Minecraft ด้วยกัน%n•  ข้อมูลของคุณอยู่ในเครื่องนี้%n%nเวอร์ชัน {#Version}
th.ClickNext=กด “ถัดไป” เพื่อเริ่มติดตั้ง
th.SelectDirBrowseLabel=กด “ถัดไป” เพื่อติดตั้งที่นี่ หรือกด “เรียกดู…” เพื่อเลือกที่อื่น ถ้าโฟลเดอร์ที่เลือกมีไฟล์อื่นอยู่ Fairy จะสร้างโฟลเดอร์ “Fairy AI” ไว้ข้างในให้เอง
en.SelectDirBrowseLabel=Press Next to install here, or Browse to pick another place. If the folder holds other files, Fairy makes its own "Fairy AI" folder inside it.
th.WizardInstalling=กำลังปลุก Fairy
th.InstallingLabel=รอสักครู่นะคะ กำลังเตรียมทุกอย่างให้พร้อม
th.FinishedHeadingLabel=Fairy พร้อมแล้ว!
th.FinishedLabel=เปิดขึ้นมาแล้วมองหา Dynamic Island ด้านบนของจอ%n%nหน้าต่างใหญ่เก็บอยู่ที่ไอคอนมุมขวาล่าง กดเรียกได้เลย
th.ClickFinish=
th.ConfirmUninstall=ถอน %1 ออกจากเครื่องใช่ไหม?%n%nโมเดลที่โหลดผ่าน Fairy จะถูกลบไปด้วย%nโมเดลที่มีอยู่ก่อนแล้ว แชต และการตั้งค่าจะเก็บไว้
en.ConfirmUninstall=Remove %1 from this PC?%n%nModels downloaded through Fairy are deleted too.%nModels that were here before, your chats and your settings stay.
en.WelcomeLabel1=Welcome to Fairy
en.WelcomeLabel2=A Thai-first AI helper that lives on your PC.%n%n•  Talk, ask and command by voice%n•  Control Windows, write code and play Minecraft together%n•  Your data stays on this PC%n%nVersion {#Version}
en.ClickNext=Press Next to install.
en.FinishedHeadingLabel=Fairy is ready!
en.FinishedLabel=Look for the Dynamic Island at the top of the screen.%n%nThe big window waits behind the icon near the clock.
en.ClickFinish=

[CustomMessages]
th.FolderInUse=โฟลเดอร์นี้มีไฟล์อื่นอยู่แล้ว เลือกโฟลเดอร์ว่างหรือโฟลเดอร์ใหม่ เพื่อไม่ให้ไฟล์ของคุณปนหรือหาย
en.FolderInUse=This folder already holds other files. Choose an empty or new folder so that your files are not mixed up or lost.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
; Files an older version had and this one does not. The user's own data is elsewhere and is never touched.
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\mcp"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[UninstallRun]
; Closes Fairy and deletes the models it downloaded itself; models that were here before stay.
Filename: "{app}\runtime\python.exe"; Parameters: "-E -s -m fairy.uninstall"; WorkingDir: "{app}"; Flags: runhidden; RunOnceId: "models"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\mcp"

[Icons]
Name: "{autoprograms}\{#Name}"; Filename: "{app}\Fairy.exe"
Name: "{autodesktop}\{#Name}"; Filename: "{app}\Fairy.exe"; Tasks: desktopicon

Name: "{autoprograms}\{cm:UninstallProgram,{#Name}}"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\Fairy.exe"; Description: "{cm:LaunchProgram,{#Name}}"; Flags: nowait postinstall

[Code]
// Installing and uninstalling clear the folders "app" and "runtime", so another program's folder is refused.
function HoldsOtherFiles(Folder: String): Boolean;
var
  Found: TFindRec;
begin
  Result := False;
  if FileExists(AddBackslash(Folder) + 'Fairy.exe') then
    exit;
  if FindFirst(AddBackslash(Folder) + '*', Found) then
  try
    repeat
      if (Found.Name <> '.') and (Found.Name <> '..') then
        Result := True;
    until Result or not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if HoldsOtherFiles(WizardDirValue) then
    Result := CustomMessage('FolderInUse');
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    // A folder that already holds other files (D:\Programs, say) gets its own "Fairy AI" folder inside it.
    if HoldsOtherFiles(WizardDirValue) then
      WizardForm.DirEdit.Text := AddBackslash(WizardDirValue) + '{#Name}';
    if HoldsOtherFiles(WizardDirValue) then
    begin
      MsgBox(CustomMessage('FolderInUse'), mbError, MB_OK);
      Result := False;
    end;
  end;
end;
