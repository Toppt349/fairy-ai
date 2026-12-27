; Built by tools\build_installer.py, which passes Version, Stage, Art, Fonts and the sizes in MB.
#ifndef Name
  #define Name "Fairy AI"
  #define Id "6E0B7C54-3C0E-4E0B-9B1E-FA1A7A1F0349"
#endif

[Setup]
AppId={{{#Id}}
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
WizardStyle=modern dark windows11 hidebevels
WizardResizable=no
WizardBackColor=#0A1020
WizardSmallImageFile={#Art}\small.png
WizardSmallImageBackColor=#0A1020
DisableWelcomePage=no
DisableDirPage=no
DisableReadyPage=yes
ShowLanguageDialog=auto
LanguageDetectionMethod=locale
UninstallDisplayIcon={app}\Fairy.exe
Compression=lzma2/normal
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[Languages]
Name: "th"; MessagesFile: "compiler:Languages\Thai.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Messages]
th.SetupWindowTitle=ติดตั้ง %1
en.SetupWindowTitle=Install %1
th.ConfirmUninstall=ถอน %1 ออกจากเครื่องใช่ไหม?%n%nแชต การตั้งค่า และโมเดลที่มีอยู่ก่อนแล้วจะเก็บไว้%nถ้ามีโมเดลที่โหลดผ่าน Fairy ขั้นต่อไปจะถามว่าจะลบด้วยไหม
en.ConfirmUninstall=Remove %1 from this PC?%n%nYour chats, your settings and models that were here before stay.%nIf Fairy downloaded models, the next step asks whether to delete them too.

[CustomMessages]
th.FolderInUse=โฟลเดอร์นี้มีไฟล์อื่นอยู่แล้ว เลือกโฟลเดอร์ว่างหรือโฟลเดอร์ใหม่ เพื่อไม่ให้ไฟล์ของคุณปนหรือหาย
en.FolderInUse=This folder already holds other files. Choose an empty or new folder so that your files are not mixed up or lost.
th.NoRoom=ไดรฟ์นี้มีที่ว่างไม่พอ Fairy ต้องใช้ %1 เลือกโฟลเดอร์ในไดรฟ์อื่น
en.NoRoom=There is not enough free space on this drive. Fairy needs %1. Choose a folder on another drive.
th.Browse=เลือกที่ติดตั้ง Fairy ถ้าโฟลเดอร์ที่เลือกมีไฟล์อื่นอยู่ Fairy จะสร้างโฟลเดอร์ของตัวเองไว้ข้างใน
en.Browse=Choose where to install Fairy. In a folder that holds other files it makes a folder of its own.
th.Room=ใช้พื้นที่ %1
en.Room=Needs %1
th.Tag=ผู้ช่วย AI ของคุณ
en.Tag=Your AI helper
th.Waking=กำลังปลุก Fairy
en.Waking=Waking Fairy
th.ThisPc=เครื่องนี้มี
en.ThisPc=This PC has
th.NoCard=ไม่มีการ์ดจอแยก
en.NoCard=no graphics card
th.Ram=แรม %1 GB
en.Ram=%1 GB of memory
th.Free=ว่าง %1
en.Free=%1 free
th.Sum=ดาวน์โหลดรวม
en.Sum=To download
th.Nothing=ไม่มีอะไรต้องดาวน์โหลด
en.Nothing=Nothing to download
th.Program=โปรแกรม Fairy
en.Program=Fairy itself
th.Engine=ตัวเปิดโมเดล
en.Engine=Model engine
th.NoAi=ยังไม่ติดตั้ง AI
en.NoAi=No AI yet
th.SameAi=ใช้ตัวเดียวกับที่คุย
en.SameAi=Same AI as for chat
th.Copying=กำลังวางไฟล์
en.Copying=Copying files
th.Done=เสร็จแล้ว
en.Done=Done
th.Waiting=รอคิว
en.Waiting=Waiting
th.Starting=กำลังเริ่มโหลด
en.Starting=Starting
th.Checking=กำลังตรวจไฟล์
en.Checking=Checking the file
th.Offline=รอเน็ตกลับมา
en.Offline=Waiting for the network
th.Stopping=กำลังหยุดโหลด
en.Stopping=Stopping
th.Minutes=อีกราว %1 นาที
en.Minutes=about %1 min left
th.Hours=อีกราว %1 ชั่วโมง
en.Hours=about %1 h left
th.Resumes=เน็ตหลุดก็ไม่ต้องเริ่มใหม่ จะโหลดต่อจากเดิม
en.Resumes=If the network drops, it goes on from where it was
th.And=และ
en.And=and
th.ReadyAi=%1 พร้อมใช้ในเครื่องนี้
en.ReadyAi=%1 ready to use on this PC
th.ReadyPlain=เลือก AI ที่จะใช้ได้ในหน้าตั้งค่า
en.ReadyPlain=Choose the AI to use in the settings
th.ReadyKept=AI แชต และการตั้งค่าเดิมยังอยู่ครบ
en.ReadyKept=Your AI, chats and settings are still here
th.Closing=กำลังปิด Fairy ตัวที่เปิดอยู่
en.Closing=Closing the Fairy that is open
th.ReadyLater=AI ยังโหลดไม่ครบ เปิด Fairy แล้วจะโหลดต่อจากเดิมให้เอง
en.ReadyLater=The AI is not all here yet. Fairy goes on with it when you open it.
th.Later=ไว้โหลดต่อใน Fairy
en.Later=Finish it in Fairy
th.Picked=เลือกแล้ว
en.Picked=chosen

[InstallDelete]
; Files an older version had and this one does not. The user's own data is elsewhere and is never touched.
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\mcp"

[Files]
; First, so that the window opens without unpacking the program.
Source: "{#Art}\*.png"; Flags: dontcopy noencryption
Source: "{#Fonts}\*.ttf"; Flags: dontcopy noencryption
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[UninstallRun]
; Closes Fairy and deletes the models it downloaded itself; models that were here before stay.
Filename: "{app}\runtime\python.exe"; Parameters: "-E -s -m fairy.uninstall"; WorkingDir: "{app}"; Flags: runhidden; RunOnceId: "models"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\mcp"
Type: files; Name: "{autodesktop}\{#Name}.lnk"

[Icons]
Name: "{autoprograms}\{#Name}"; Filename: "{app}\Fairy.exe"
Name: "{autoprograms}\{cm:UninstallProgram,{#Name}}"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\Fairy.exe"; Description: "{cm:LaunchProgram,{#Name}}"; Flags: nowait postinstall

[Code]
// Fairy's own window lies over the wizard's pages. The wizard still does all the work: its hidden Next button is
// pressed from here, and only its "files are in use" page is shown as it is.
const
  cShell = $20100A;  // Colours are written backwards here: blue, green, red
  cText = $FFF3EE;
  cMuted = $C6AA9D;
  cCyan = $FFE662;
  cLine = $42271B;
  Regular = 'IBM Plex Sans Thai';
  Medium = 'IBM Plex Sans Thai Medium';
  SemiBold = 'IBM Plex Sans Thai SemiBold';
  ENGINE_MB = {#EngineMb};
  SPARE_MB = 500;
  RISE = 676;                     // Thousandths of a line above the letters' foot in IBM Plex Sans Thai

type
  TGdiStart = record
    Version, Debug, NoThread, NoCodecs: Integer;
  end;
  TMemory = record
    Size, Load: Cardinal;
    Total, Free, PageTotal, PageFree, OwnTotal, OwnFree, Extra: Int64;
  end;

var
  K: Integer;                     // The scale the pictures were made for: 100, 125, ...
  Lang, Tmp: String;
  RailSide, PageSide: TPanel;
  Pages: array[0..3] of TPanel;
  LoadHead, Marks, Ring: TBitmapImage;
  Plain: TBitmap;                 // The ring without its bright arcs
  Big, Tag: TLabel;
  At, Drawn: Integer;             // Which page shows, and how much of the ring is drawn
  Turn: Integer;
  Timer, Gdi: Cardinal;
  AiPage: TWizardPage;
  FolderWords, SumWords, SumSize, ReadyWords, Resumes: TLabel;
  PcWords: array[0..3] of TLabel;
  StartButton, PickButton, BackButton, LaterButton, EndButton, FolderButton: TBitmapButton;
  Checks: array[0..1] of TBitmapButton;
  Checked: array[0..1] of Boolean;
  Cards: array[0..5] of TBitmapButton;  // Three to talk with, two for the screen, one that hears
  CardNames: array[0..5] of String;
  CardMade: array[0..5] of String;
  Chat, BestChat: String;
  Eyes, BestEyes, Voice, Strong: Boolean;
  MeasuredFor: String;
  FreeMb: Integer;
  RowPart: array[0..4] of String;
  RowTitle, RowSay: array[0..4] of TLabel;
  RowSign: array[0..4] of TBitmapImage;
  RowLine: array[0..4] of TPanel;
  RowMade: array[0..4] of String;
  RowMb: array[0..4] of Integer;
  Rows, Now: Integer;
  Track, Bar: TBitmapImage;
  Share: Integer;                 // Of everything, in thousandths
  Loading, Stopped, Complete, Kept, Closed: Boolean;

function SetTimer(Wnd, Id, Pause, Call: Cardinal): Cardinal; external 'SetTimer@user32.dll stdcall';
function KillTimer(Wnd, Id: Cardinal): Boolean; external 'KillTimer@user32.dll stdcall';
function GetSystemMetrics(Index: Integer): Integer; external 'GetSystemMetrics@user32.dll stdcall';
function GetDpiForSystem: Integer; external 'GetDpiForSystem@user32.dll stdcall';
function GetWindowLong(Wnd, Index: Integer): Integer; external 'GetWindowLongW@user32.dll stdcall';
function SetWindowLong(Wnd, Index, Value: Integer): Integer; external 'SetWindowLongW@user32.dll stdcall';
function AddFontResourceEx(Name: String; Flags, Reserved: Integer): Integer; external 'AddFontResourceExW@gdi32.dll stdcall';
function GlobalMemoryStatusEx(var Memory: TMemory): Boolean; external 'GlobalMemoryStatusEx@kernel32.dll stdcall';
function RegGetValue(Root: Integer; Key, Name: String; Flags, Kind: Integer; var Data: Int64; var Size: Integer): Integer; external 'RegGetValueW@advapi32.dll stdcall';
function GdiplusStartup(var Token: Cardinal; var Start: TGdiStart; Output: Integer): Integer; external 'GdiplusStartup@gdiplus.dll stdcall';
procedure GdiplusShutdown(Token: Cardinal); external 'GdiplusShutdown@gdiplus.dll stdcall';
function GdipCreateFromHDC(Dc: Integer; var Graphics: Integer): Integer; external 'GdipCreateFromHDC@gdiplus.dll stdcall';
function GdipDeleteGraphics(Graphics: Integer): Integer; external 'GdipDeleteGraphics@gdiplus.dll stdcall';
function GdipSetSmoothingMode(Graphics, Mode: Integer): Integer; external 'GdipSetSmoothingMode@gdiplus.dll stdcall';
function GdipCreatePen1(Color: Integer; Width: Single; Units: Integer; var Pen: Integer): Integer; external 'GdipCreatePen1@gdiplus.dll stdcall';
function GdipSetPenStartCap(Pen, Cap: Integer): Integer; external 'GdipSetPenStartCap@gdiplus.dll stdcall';
function GdipSetPenEndCap(Pen, Cap: Integer): Integer; external 'GdipSetPenEndCap@gdiplus.dll stdcall';
function GdipDeletePen(Pen: Integer): Integer; external 'GdipDeletePen@gdiplus.dll stdcall';
function GdipLoadImageFromFile(Name: String; var Image: Integer): Integer; external 'GdipLoadImageFromFile@gdiplus.dll stdcall';
function GdipDisposeImage(Image: Integer): Integer; external 'GdipDisposeImage@gdiplus.dll stdcall';
function GdipDrawImageRectI(Graphics, Image, X, Y, W, H: Integer): Integer; external 'GdipDrawImageRectI@gdiplus.dll stdcall';
function DwmSetWindowAttribute(Wnd, What: Integer; var Value: Integer; Size: Integer): Integer; external 'DwmSetWindowAttribute@dwmapi.dll stdcall';
function BitBlt(Dc, X, Y, W, H, From, FromX, FromY, How: Integer): Boolean; external 'BitBlt@gdi32.dll stdcall';
function GdipDrawArc(Graphics, Pen: Integer; X, Y, W, H, Start, Sweep: Single): Integer; external 'GdipDrawArc@gdiplus.dll stdcall';

// --- What is on this PC -------------------------------------------------------------------------------------------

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

// Fairy's own folder, in the place it looks for it itself.
function DataFolder: String;
begin
  Result := AddBackslash(GetEnv('LOCALAPPDATA')) + 'Fairy AI';
end;

// Whether Fairy knows a model that is still on this PC: then nothing is offered.
function HasModels: Boolean;
var
  Lines: TArrayOfString;
  I, Start: Integer;
  Path: String;
begin
  Result := False;
  if not LoadStringsFromFile(DataFolder + '\models\installed.json', Lines) then
    exit;
  for I := 0 to GetArrayLength(Lines) - 1 do
  begin
    Start := Pos('"path": "', Lines[I]);
    if Start = 0 then
      continue;
    Path := Copy(Lines[I], Start + 9, Length(Lines[I]));
    Path := Copy(Path, 1, Pos('"', Path) - 1);
    StringChangeEx(Path, '\\', '\', True);
    if FileExists(Path) then
      Result := True;
  end;
end;

function DriveMb(Folder: String): Integer;
var
  Free, Total: Int64;
begin
  Result := 0;
  if GetSpaceOnDisk64(AddBackslash(ExtractFileDrive(Folder)), Free, Total) then
    Result := Free / 1000000;
end;

function SameDrive: Boolean;
begin
  Result := CompareText(ExtractFileDrive(WizardDirValue), ExtractFileDrive(DataFolder)) = 0;
end;

function Memory: Integer;
var
  Found: TMemory;
begin
  Found.Size := 64;
  Result := 0;
  if GlobalMemoryStatusEx(Found) then
    Result := (Found.Total + 1073741823) / 1073741824;  // Windows keeps a little for itself
end;

// The graphics card with the most memory of its own.
function Card(var Name: String): Integer;
var
  Key, Found: String;
  I, Size, Mb: Integer;
  Bytes: Int64;
begin
  Result := 0;
  Name := '';
  for I := 0 to 15 do
  begin
    Key := 'SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\' + Format('%.4d', [I]);
    Size := 8;
    Bytes := 0;
    if RegGetValue($80000002, Key, 'HardwareInformation.qwMemorySize', $FFFF, 0, Bytes, Size) <> 0 then
      continue;
    Mb := Bytes / 1048576;
    if (Mb > Result) and RegQueryStringValue(HKLM, Key, 'DriverDesc', Found) then
    begin
      Result := Mb;
      Name := Found;
    end;
  end;
  StringChangeEx(Name, 'NVIDIA ', '', True);
  StringChangeEx(Name, 'GeForce ', '', True);
  StringChangeEx(Name, ' Laptop GPU', '', True);
  StringChangeEx(Name, '(TM)', '', True);
  StringChangeEx(Name, '(R)', '', True);
end;

// --- Words --------------------------------------------------------------------------------------------------------

function InGb(Mb: Integer): String;
var
  Tenths: Integer;
begin
  Tenths := (Mb + 50) / 100;
  Result := IntToStr(Tenths / 10) + '.' + IntToStr(Tenths mod 10);
end;

function CardMb(Name: String): Integer;
begin
  case Name of
    'e4b': Result := {#E4bMb};
    'e2b': Result := {#E2bMb};
    'holo': Result := {#HoloMb};
    'voice': Result := {#VoiceMb};
  else
    Result := 0;
  end;
end;

function CardTitle(Name: String): String;
begin
  case Name of
    'program': Result := CustomMessage('Program');
    'engine': Result := CustomMessage('Engine');
    'e4b': Result := 'Gemma 4 E4B';
    'e2b': Result := 'Gemma 4 E2B';
    'holo': Result := 'Holo 3.1 4B';
    'voice': Result := 'Whisper turbo';
    'none': Result := CustomMessage('NoAi');
    'same': Result := CustomMessage('SameAi');
  end;
end;

function TotalMb(WithChat: String; WithEyes, WithVoice: Boolean): Integer;
begin
  Result := CardMb(WithChat);
  if WithEyes then
  begin
    Result := Result + CardMb('holo');
    if WithChat = 'none' then
      Result := Result + ENGINE_MB;
  end;
  if WithVoice then
    Result := Result + CardMb('voice');
end;

function Fits(WithChat: String; WithEyes, WithVoice: Boolean): Boolean;
begin
  Result := TotalMb(WithChat, WithEyes, WithVoice) + SPARE_MB <= FreeMb;
end;

// --- Drawing ------------------------------------------------------------------------------------------------------

function S(Size: Integer): Integer;
begin
  Result := (Size * K + 50) / 100;
end;

function Picture(Name: String): String;
begin
  Result := Tmp + IntToStr(K) + '-' + Name + '.png';
end;

function Said(Name: String): String;
begin
  Result := Picture(Lang + '-' + Name);
end;

// Whole windows are painted at once, so that nothing flickers.
procedure Smooth(Panel: TPanel);
begin
  SetWindowLong(Panel.Handle, -20, GetWindowLong(Panel.Handle, -20) or $02000000);
end;

function NewPanel(Parent: TWinControl; X, Y, W, H, Color: Integer): TPanel;
begin
  Result := TPanel.Create(WizardForm);
  Result.Parent := Parent;
  Result.BevelOuter := bvNone;
  Result.StyleElements := [];
  Result.ParentBackground := False;
  Result.Color := Color;
  Result.SetBounds(X, Y, W, H);
end;

function NewPicture(Parent: TWinControl; X, Y: Integer; Name: String): TBitmapImage;
begin
  Result := TBitmapImage.Create(WizardForm);
  Result.Parent := Parent;
  Result.PngImage.LoadFromFile(Name);
  Result.SetBounds(X, Y, Result.PngImage.Width, Result.PngImage.Height);
end;

// Text whose letters stand on the line where the pictures have theirs, for the same middle.
function NewWords(Parent: TWinControl; X, Middle, Size: Integer; Face: String; Color: Integer): TLabel;
begin
  Result := TLabel.Create(WizardForm);
  Result.Parent := Parent;
  Result.StyleElements := [];
  Result.Font.Name := Face;
  Result.Font.Height := -(Size * K + 50) / 100;
  Result.Font.Color := Color;
  Result.Caption := 'Fairy';
  Result.SetBounds(S(X), S(Middle) + (Size * K * 36) / 10000 - (Result.Height * RISE) / 1000, Result.Width, Result.Height);
end;

procedure EndAt(Words: TLabel; Right: Integer);
begin
  Words.Left := S(Right) - Words.Width;
end;

// The picture lies two pixels inside the button, which draws the keyboard's frame around it.
procedure Dress(Button: TBitmapButton; Name: String);
begin
  Button.PngImage.LoadFromFile(Name);
  Button.SetBounds(Button.Left, Button.Top, Button.PngImage.Width + 4, Button.PngImage.Height + 4);
end;

function NewButton(Parent: TWinControl; X, Y: Integer; Name, Caption: String; Click: TNotifyEvent): TBitmapButton;
begin
  Result := TBitmapButton.Create(WizardForm);
  Result.Parent := Parent;
  Result.StyleElements := [];
  Result.BackColor := cShell;
  Result.SetBounds(S(X) - 2, S(Y) - 2, 10, 10);
  Dress(Result, Name);
  StringChangeEx(Caption, '&', '', True);
  Result.Caption := Caption;
  Result.Cursor := crHand;
  Result.TabStop := True;
  Result.OnClick := Click;
end;

procedure PlaceRight(Button: TBitmapButton; Right: Integer);
begin
  Button.Left := Right - Button.Width + 2;
end;

procedure Arc(Graphics, Color, Width: Integer; Start, Sweep: Single);
var
  Pen: Integer;
  Edge, Round: Single;
begin
  Edge := 4.0 * K / 100;          // The ring lies 118 around the middle of a picture of 244
  Round := 236.0 * K / 100;
  if GdipCreatePen1(Color, Width * K / 100.0, 2, Pen) <> 0 then
    exit;
  GdipSetPenStartCap(Pen, 2);
  GdipSetPenEndCap(Pen, 2);
  GdipDrawArc(Graphics, Pen, Edge, Edge, Round, Round, Start, Sweep);
  GdipDeletePen(Pen);
end;

procedure DrawRing;
var
  Graphics: Integer;
begin
  BitBlt(Ring.Bitmap.Canvas.Handle, 0, 0, Ring.Width, Ring.Height, Plain.Canvas.Handle, 0, 0, $CC0020);
  if GdipCreateFromHDC(Ring.Bitmap.Canvas.Handle, Graphics) <> 0 then
    exit;
  GdipSetSmoothingMode(Graphics, 4);
  if At < 2 then
  begin
    Arc(Graphics, StrToInt('$FF62E6FF'), 4, Turn / 10.0, 72.8);
    Arc(Graphics, StrToInt('$FFA68BFA'), 4, Turn / 10.0 + 179.7, 46.6);
  end
  else if Share > 0 then
    Arc(Graphics, StrToInt('$FF62E6FF'), 5, -90, Share * 0.36);
  GdipDeleteGraphics(Graphics);
  Ring.Invalidate;
end;

procedure ShowShare;
var
  Text: String;
begin
  Text := 'Fairy';
  if At = 2 then
    Text := IntToStr(Share / 10) + '%';
  if Big.Caption <> Text then
    Big.Caption := Text;
  Big.Left := (RailSide.Width - Big.Width) / 2;
end;

procedure ShowPage(Page: Integer);
var
  I: Integer;
begin
  At := Page;
  Drawn := -1;
  if Page = 3 then
    Share := 1000;
  for I := 0 to 3 do
    Pages[I].Visible := I = Page;
  Marks.PngImage.LoadFromFile(Picture('x-at-' + IntToStr(Page + 1)));
  if Page = 2 then
    Tag.Caption := CustomMessage('Waking')
  else
    Tag.Caption := CustomMessage('Tag');
  Tag.Left := (RailSide.Width - Tag.Width) / 2;
  ShowShare;
end;

// --- Page 1: where to ---------------------------------------------------------------------------------------------

procedure ShowFolder;
begin
  FolderWords.Caption := MinimizePathName(WizardDirValue, FolderWords.Font, S(480));
end;

// A drive, or a folder with other files (D:\Programs, say), gets its own "Fairy AI" folder inside it.
procedure OwnFolder;
begin
  if (Length(RemoveBackslash(WizardDirValue)) <= 3) or HoldsOtherFiles(WizardDirValue) then
    WizardForm.DirEdit.Text := AddBackslash(WizardDirValue) + '{#Name}';
end;

procedure PickFolder(Sender: TObject);
var
  Folder: String;
begin
  Folder := WizardDirValue;
  if BrowseForFolder(CustomMessage('Browse'), Folder, True) then
  begin
    WizardForm.DirEdit.Text := Folder;
    OwnFolder;
    ShowFolder;
  end;
end;

function FolderIsFine: Boolean;
begin
  Result := False;
  OwnFolder;
  if HoldsOtherFiles(WizardDirValue) then
    MsgBox(CustomMessage('FolderInUse'), mbError, MB_OK)
  else if DriveMb(WizardDirValue) < {#ProgramMb} then
    MsgBox(FmtMessage(CustomMessage('NoRoom'), [InGb({#ProgramMb}) + ' GB']), mbError, MB_OK)
  else
    Result := True;
end;

// --- Page 2: which AI ---------------------------------------------------------------------------------------------

procedure ShowCards;
var
  I, Sum: Integer;
  Name, Kind: String;
  Chosen, Free: Boolean;
begin
  for I := 0 to 5 do
  begin
    Name := CardNames[I];
    Kind := Name;
    Free := True;
    if I < 3 then
    begin
      Chosen := Chat = Name;
      Free := (Name = 'none') or Fits(Name, False, False);
    end
    else if Name = 'holo' then
    begin
      Chosen := Eyes;
      Free := Eyes or Fits(Chat, True, False);
      if not Strong then
        Kind := 'holo-slow';
    end
    else if Name = 'same' then
    begin
      Chosen := not Eyes;
      if Chat = 'none' then
        Kind := 'same-online';
    end
    else begin
      Chosen := Voice;
      Free := Voice or Fits(Chat, Eyes, True);
    end;
    if not Free then
      Kind := Kind + '-no'
    else if Chosen then
      Kind := Kind + '-on'
    else
      Kind := Kind + '-off';
    if (I = 0) or (I = 3) then
      Kind := Kind + '-best';
    if CardMade[I] = Kind then
      continue;
    CardMade[I] := Kind;
    Dress(Cards[I], Said('card-' + Kind));
    Cards[I].Enabled := Free;
    Cards[I].Caption := CardTitle(Name);
    if CardMb(Name) > 0 then
      Cards[I].Caption := Cards[I].Caption + ', ' + InGb(CardMb(Name)) + ' GB';
    if Chosen then
      Cards[I].Caption := Cards[I].Caption + ', ' + CustomMessage('Picked');
  end;
  Sum := TotalMb(Chat, Eyes, Voice);
  SumSize.Visible := Sum > 0;
  if Sum > 0 then
  begin
    SumWords.Caption := CustomMessage('Sum');
    SumSize.Caption := InGb(Sum) + ' GB';
    SumSize.Left := SumWords.Left + SumWords.Width + S(6);
    Dress(PickButton, Said('btn-ai'));
  end
  else begin
    SumWords.Caption := CustomMessage('Nothing');
    Dress(PickButton, Said('btn-install'));
  end;
  PlaceRight(PickButton, S(662));
  PlaceRight(BackButton, PickButton.Left - S(8));
end;

procedure PickCard(Sender: TObject);
var
  I: Integer;
begin
  for I := 0 to 5 do
    if Sender = Cards[I] then
      case CardNames[I] of
        'holo': Eyes := True;
        'same': Eyes := False;
        'voice': Voice := not Voice;
      else
        Chat := CardNames[I];
      end;
  if not Fits(Chat, Eyes, Voice) then
    Voice := False;
  if not Fits(Chat, Eyes, Voice) then
    Eyes := False;
  ShowCards;
end;

// Look at this PC and choose what suits it. Coming back keeps what the user chose.
procedure Measure;
var
  Name: String;
  Gpu, Ram, I: Integer;
begin
  if MeasuredFor = WizardDirValue then
    exit;
  MeasuredFor := WizardDirValue;
  if SameDrive then
    FreeMb := DriveMb(DataFolder) - {#ProgramMb}
  else
    FreeMb := DriveMb(WizardDirValue) - {#ProgramMb};
  Gpu := Card(Name);
  Ram := Memory;
  Strong := (Gpu >= 3500) and (Ram >= 12);
  BestChat := 'none';
  if Strong and Fits('e4b', False, False) then
    BestChat := 'e4b'
  else if (Ram >= 7) and Fits('e2b', False, False) then
    BestChat := 'e2b';
  BestEyes := Strong and Fits(BestChat, True, False);
  Chat := BestChat;
  Eyes := BestEyes;
  Voice := Fits(BestChat, BestEyes, True);  // Without it the microphone button has nothing that hears
  CardNames[0] := BestChat;
  CardNames[1] := 'e4b';
  CardNames[2] := 'none';
  if BestChat <> 'e2b' then
    CardNames[1] := 'e2b';
  if BestChat = 'none' then
  begin
    CardNames[1] := 'e4b';
    CardNames[2] := 'e2b';
  end;
  CardNames[3] := 'same';
  CardNames[4] := 'holo';
  if BestEyes then
  begin
    CardNames[3] := 'holo';
    CardNames[4] := 'same';
  end;
  CardNames[5] := 'voice';
  PcWords[1].Caption := CustomMessage('NoCard');
  if Gpu >= 2000 then
    PcWords[1].Caption := Name + ' ' + IntToStr((Gpu + 512) / 1024) + ' GB';
  PcWords[2].Caption := FmtMessage(CustomMessage('Ram'), [IntToStr(Ram)]);
  // Counted the way Windows shows it
  PcWords[3].Caption := FmtMessage(CustomMessage('Free'), [IntToStr((FreeMb * 100) / 107374) + ' GB']);
  for I := 1 to 3 do
    PcWords[I].Left := PcWords[I - 1].Left + PcWords[I - 1].Width + S(16);
  ShowCards;
end;

// --- Page 3: at work ----------------------------------------------------------------------------------------------

procedure AddRow(Part, Name: String; Mb: Integer);
begin
  RowPart[Rows] := Part;
  RowMb[Rows] := Mb;
  RowTitle[Rows].Caption := CardTitle(Name);
  Rows := Rows + 1;
end;

procedure MakeRows;
begin
  Rows := 0;
  Now := 0;
  AddRow('program', 'program', 0);
  Kept := HasModels;
  if WizardSilent or Kept then
    exit;
  if (Chat <> 'none') or Eyes then
    AddRow('engine', 'engine', ENGINE_MB);
  if Chat <> 'none' then
    AddRow('chat', Chat, CardMb(Chat) - ENGINE_MB);
  if Eyes then
    AddRow('eyes', 'holo', CardMb('holo'));
  if Voice then
    AddRow('voice', 'voice', CardMb('voice'));
end;

procedure SayRow(Row: Integer; Text: String);
begin
  if RowSay[Row].Caption <> Text then
  begin
    RowSay[Row].Caption := Text;
    EndAt(RowSay[Row], 662);
  end;
end;

// Row `Now` is at work: those before it are done, those after it wait.
procedure ShowRows;
var
  I, Y: Integer;
  State: String;
begin
  Y := 112;
  for I := 0 to 4 do
  begin
    RowSign[I].Visible := I < Rows;
    RowTitle[I].Visible := I < Rows;
    RowSay[I].Visible := I < Rows;
    RowLine[I].Visible := I < Rows;
    if I >= Rows then
      continue;
    State := 'wait';
    if I < Now then
      State := 'done'
    else if I = Now then
      State := 'now';
    if RowMade[I] <> State then
    begin
      RowMade[I] := State;
      RowSign[I].PngImage.LoadFromFile(Picture('x-job-' + State));
      RowTitle[I].Font.Color := cText;
      RowTitle[I].Font.Name := SemiBold;
      if State = 'wait' then
      begin
        RowTitle[I].Font.Color := cMuted;
        RowTitle[I].Font.Name := Medium;
        SayRow(I, CustomMessage('Waiting'));
      end
      else if State = 'done' then
        SayRow(I, CustomMessage('Done'));
    end;
    RowSign[I].Top := S(Y + 13);
    RowTitle[I].Top := S(Y + 24) - RowTitle[I].Height / 2;
    RowSay[I].Top := S(Y + 24) - RowSay[I].Height / 2;
    if I = Now then
    begin
      Track.Top := S(Y + 48);
      Bar.Top := Track.Top;
      Y := Y + 18;
    end;
    Y := Y + 48;
    RowLine[I].Top := S(Y) - 1;
  end;
  Track.Visible := Now < Rows;
  Bar.Visible := Now < Rows;
  Resumes.Visible := Rows > 1;
  Resumes.Top := S(Y + 28) - Resumes.Height / 2;
  LoadHead.Visible := (Rows > 1) and (Now > 0);
  LaterButton.Visible := LoadHead.Visible and not Stopped and not Complete;
end;

procedure Fill(Part, Whole: Int64);
begin
  if Whole > 0 then
    Bar.Width := (Part * Track.Width) / Whole;  // Part first: it makes the sum a 64-bit one
end;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
begin
  if (Rows = 0) or (MaxProgress <= 0) then
    exit;
  Share := (Int64(CurProgress) * 1000) / MaxProgress;
  Fill(Share, 1000);
  if Rows > 1 then
    Share := Share * 12 / 100;    // The rest is the download
  ShowShare;
end;

// "<part> <bytes so far> <bytes in all> <bytes a second>", "wait" or "error <code>", from fairy\setup_ai.py.
procedure Hear(const Line: String; const Error, FirstLine: Boolean);
var
  Words: TArrayOfString;
  I, Before, All: Integer;
  Have, Size, Speed, Left: Int64;
  Text: String;
begin
  if Error or Stopped then
    exit;
  Words := StringSplit(Line, [' '], stExcludeEmpty);
  if GetArrayLength(Words) = 0 then
    exit;
  if Words[0] = 'wait' then
    SayRow(Now, CustomMessage('Offline'));
  if GetArrayLength(Words) <> 4 then
    exit;
  Have := StrToInt64Def(Words[1], 0);
  Size := StrToInt64Def(Words[2], 0);
  Speed := StrToInt64Def(Words[3], 0);
  Before := 0;
  All := 0;
  for I := 1 to Rows - 1 do
  begin
    if RowPart[I] = Words[0] then
    begin
      if Now <> I then
      begin
        Now := I;
        ShowRows;
      end;
      Before := All;
    end;
    All := All + RowMb[I];
  end;
  if (Size <= 0) or (All = 0) then
    exit;
  Fill(Have, Size);
  Share := 120 + ((Before + (Have * RowMb[Now]) / Size) * 880) / All;
  ShowShare;
  if Have >= Size then
    Text := CustomMessage('Checking')
  else begin
    Text := InGb(Have / 1000000) + ' / ' + InGb(Size / 1000000) + ' GB';
    if Speed > 0 then
    begin
      Text := Text + ' · ' + InGb(Speed / 1000) + ' MB/s · ';
      Left := (Size - Have) / Speed / 60 + 1;
      if Left < 100 then
        Text := Text + FmtMessage(CustomMessage('Minutes'), [IntToStr(Left)])
      else
        Text := Text + FmtMessage(CustomMessage('Hours'), [IntToStr((Left + 30) / 60)]);
    end;
  end;
  SayRow(Now, Text);
end;

procedure StopLoading(Sender: TObject);
begin
  if not Loading or Stopped then
    exit;
  Stopped := True;
  SaveStringToFile(Tmp + 'stop', '', False);
  SayRow(Now, CustomMessage('Stopping'));
  LaterButton.Visible := False;
end;

procedure LoadAi;
var
  Wanted: String;
  Code: Integer;
begin
  if Rows < 2 then
  begin
    if not WizardSilent and not Kept then  // What an earlier installation left unfinished is not wanted any more
      DeleteFile(DataFolder + '\setup.json');
    exit;
  end;
  Wanted := '-E -s -m fairy.setup_ai --stop "' + Tmp + 'stop"';
  if Chat <> 'none' then
    Wanted := Wanted + ' --chat ' + Chat;
  if Eyes then
    Wanted := Wanted + ' --eyes';
  if Voice then
    Wanted := Wanted + ' --voice';
  if not SameDrive then
    Wanted := Wanted + ' --folder "' + WizardDirValue + '"';
  Now := 1;
  Loading := True;
  ShowRows;
  SayRow(1, CustomMessage('Starting'));
  Fill(0, 1);
  Code := 1;
  try
    if not ExecAndLogOutput(ExpandConstant('{app}\runtime\python.exe'), Wanted, ExpandConstant('{app}'), SW_SHOWNORMAL, ewWaitUntilTerminated, Code, @Hear) then
      Code := 1;
  except
    Log(GetExceptionMessage);
  end;
  Loading := False;
  Complete := Code = 0;
end;

function ReadyText: String;
var
  I: Integer;
begin
  if Kept then
    Result := CustomMessage('ReadyKept')
  else if Rows < 2 then
    Result := CustomMessage('ReadyPlain')
  else if not Complete then
    Result := CustomMessage('ReadyLater')
  else begin
    Result := '';
    for I := 2 to Rows - 1 do
    begin
      if I > 2 then
        if I = Rows - 1 then
          Result := Result + ' ' + CustomMessage('And') + ' '
        else
          Result := Result + ', ';
      Result := Result + RowTitle[I].Caption;
    end;
    if Result = '' then           // Only the model that hears: it has no engine before it
      Result := RowTitle[1].Caption;
    Result := FmtMessage(CustomMessage('ReadyAi'), [Result]);
  end;
end;

// --- Page 4: done -------------------------------------------------------------------------------------------------

procedure ShowCheck(I: Integer);
var
  Name, Text: String;
begin
  Name := 'open';
  Text := ExpandConstant('{cm:LaunchProgram,{#Name}}');
  if I = 1 then
  begin
    Name := 'desk';
    Text := ExpandConstant('{cm:CreateDesktopIcon}');
  end;
  if Checked[I] then
  begin
    Name := Name + '-on';
    Text := Text + ', ' + CustomMessage('Picked');
  end
  else
    Name := Name + '-off';
  Dress(Checks[I], Said('check-' + Name));
  Checks[I].Caption := Text;
end;

procedure FlipCheck(Sender: TObject);
var
  I: Integer;
begin
  for I := 0 to 1 do
    if Sender = Checks[I] then
    begin
      Checked[I] := not Checked[I];
      ShowCheck(I);
    end;
end;

procedure Finish;
var
  Link: String;
begin
  if WizardForm.RunList.Items.Count > 0 then
    WizardForm.RunList.Checked[0] := Checked[0];
  if not Checked[1] then
    exit;
  Link := ExpandConstant('{autodesktop}\{#Name}.lnk');
  try
    CreateShellLink(Link, '', ExpandConstant('{app}\Fairy.exe'), '', ExpandConstant('{app}'), '', 0, SW_SHOWNORMAL);
  except
    Log(GetExceptionMessage);
  end;
end;

// --- The wizard ---------------------------------------------------------------------------------------------------

procedure GoOn(Sender: TObject);
begin
  WizardForm.NextButton.OnClick(WizardForm.NextButton);
end;

procedure GoBack(Sender: TObject);
begin
  WizardForm.BackButton.OnClick(WizardForm.BackButton);
end;

// Whether only the Fairy being replaced holds its files; Windows calls it by the name of its Python.
function OnlyFairyOpen: Boolean;
var
  I: Integer;
begin
  Result := WizardForm.PreparingYesRadio.Visible and WizardForm.PreparingYesRadio.Checked;
  for I := 0 to WizardForm.PreparingMemo.Lines.Count - 1 do
    if (Pos('Python', WizardForm.PreparingMemo.Lines[I]) = 0) and (Pos('Fairy', WizardForm.PreparingMemo.Lines[I]) = 0) then
      Result := False;
end;

procedure Tick(Wnd, Msg, Id, Time: Cardinal);
begin
  // The wizard stops here when files are in use or something is wrong. Fairy itself is closed without asking.
  if (WizardForm.CurPageID = wpPreparing) and WizardForm.PreparingLabel.Visible and not WizardSilent then
    if not Closed and OnlyFairyOpen then
    begin
      Closed := True;
      SayRow(0, CustomMessage('Closing'));
      GoOn(nil);
    end
    else
      PageSide.Visible := False;
  if At < 2 then
    Turn := (Turn + 6) mod 3600
  else if Drawn = Share then
    exit;
  Drawn := Share;
  DrawRing;
end;

// The program is in place while the AI is fetched: closing the window then means "later".
procedure AskClose(Sender: TObject; var CanClose: Boolean);
begin
  CanClose := not Loading;
  StopLoading(nil);
end;

procedure ChooseScale;
var
  Steps: array[0..4] of Integer;
  I, Wanted: Integer;
begin
  Steps[0] := 100;
  Steps[1] := 125;
  Steps[2] := 150;
  Steps[3] := 175;
  Steps[4] := 200;
  Wanted := (GetDpiForSystem * 100) / 96;
  K := 100;
  for I := 1 to 4 do
    if (Steps[I] <= Wanted) and (10 * Steps[I] <= GetSystemMetrics(16)) and (65 * Steps[I] / 10 <= GetSystemMetrics(17)) then
      K := Steps[I];
end;

procedure InitializeWizard;
var
  Start: TGdiStart;
  Rail: TBitmapImage;
  I, X, Y, Whole, Graphics, Tint: Integer;
begin
  ChooseScale;
  Lang := ActiveLanguage;
  Tmp := ExpandConstant('{tmp}\');
  ExtractTemporaryFiles('{tmp}\' + IntToStr(K) + '-x-*.png');
  ExtractTemporaryFiles('{tmp}\' + IntToStr(K) + '-' + Lang + '-*.png');
  ExtractTemporaryFiles('{tmp}\IBMPlexSansThai-*.ttf');
  AddFontResourceEx(Tmp + 'IBMPlexSansThai-Regular.ttf', 16, 0);
  AddFontResourceEx(Tmp + 'IBMPlexSansThai-Medium.ttf', 16, 0);
  AddFontResourceEx(Tmp + 'IBMPlexSansThai-SemiBold.ttf', 16, 0);
  Start.Version := 1;
  GdiplusStartup(Gdi, Start, 0);

  Tint := $1A0D08;                // The title bar; Windows 10 keeps its plain dark one
  DwmSetWindowAttribute(WizardForm.Handle, 35, Tint, 4);
  WizardForm.ClientWidth := S(1000);
  WizardForm.ClientHeight := S(602);
  WizardForm.OuterNotebook.SetBounds(S(304), 0, S(696), WizardForm.OuterNotebook.Height);
  WizardForm.NextButton.TabStop := False;
  WizardForm.BackButton.TabStop := False;
  WizardForm.CancelButton.TabStop := False;
  AiPage := CreateCustomPage(wpSelectDir, '', '');

  RailSide := NewPanel(WizardForm, 0, 0, S(304), S(602), cShell);
  Rail := NewPicture(RailSide, 0, 0, Picture('x-rail'));
  Plain := TBitmap.Create;
  Plain.Width := S(244);
  Plain.Height := S(244);
  if (GdipLoadImageFromFile(Picture('x-rail'), Whole) = 0) and (GdipCreateFromHDC(Plain.Canvas.Handle, Graphics) = 0) then
  begin
    GdipDrawImageRectI(Graphics, Whole, -S(30), -S(50), Rail.Width, Rail.Height);
    GdipDeleteGraphics(Graphics);
    GdipDisposeImage(Whole);
  end;
  Ring := TBitmapImage.Create(WizardForm);
  Ring.Parent := RailSide;
  Ring.SetBounds(S(30), S(50), S(244), S(244));
  Ring.Bitmap.Width := S(244);
  Ring.Bitmap.Height := S(244);
  Big := NewWords(RailSide, 0, 341, 36, SemiBold, cText);
  Tag := NewWords(RailSide, 0, 377, 14, Regular, cCyan);
  Marks := NewPicture(RailSide, S(72), S(572), Picture('x-at-1'));

  PageSide := NewPanel(WizardForm, S(304), 0, S(696), S(602), cShell);
  for I := 0 to 3 do
    Pages[I] := NewPanel(PageSide, 0, 0, S(696), S(602), cShell);

  NewPicture(Pages[0], 0, 0, Said('page-start'));
  FolderWords := NewWords(Pages[0], 34, 364, 14, Regular, cText);
  FolderButton := NewButton(Pages[0], 0, 323, Said('link-folder'), CustomMessage('Browse'), @PickFolder);
  PlaceRight(FolderButton, S(662));
  with NewWords(Pages[0], 0, 364, 14, Regular, cMuted) do
  begin
    Caption := FmtMessage(CustomMessage('Room'), [InGb({#ProgramMb}) + ' GB']);
    Left := S(662) - Width;
  end;
  StartButton := NewButton(Pages[0], 0, 533, Said('btn-next'), SetupMessage(msgButtonNext), @GoOn);
  PlaceRight(StartButton, S(662));

  NewPicture(Pages[1], 0, 0, Said('page-pick'));
  for I := 0 to 3 do
    PcWords[I] := NewWords(Pages[1], 34, 114, 14, Medium, cText);
  PcWords[0].Font.Name := Regular;
  PcWords[0].Font.Color := cMuted;
  PcWords[0].Caption := CustomMessage('ThisPc');
  for I := 0 to 5 do
  begin
    X := 34;
    if I > 2 then
      X := 358;
    case I of
      0, 3: Y := 170;
      1, 4: Y := 264;
      2: Y := 336;
      5: Y := 375;
    end;
    Cards[I] := NewButton(Pages[1], X, Y, Said('card-none-off'), '', @PickCard);
  end;
  SumWords := NewWords(Pages[1], 34, 554, 14, Regular, cMuted);
  SumSize := NewWords(Pages[1], 34, 554, 17, SemiBold, cText);
  BackButton := NewButton(Pages[1], 0, 533, Said('btn-back'), SetupMessage(msgButtonBack), @GoBack);
  PickButton := NewButton(Pages[1], 0, 533, Said('btn-ai'), SetupMessage(msgButtonInstall), @GoOn);

  NewPicture(Pages[2], 0, 0, Said('page-copy'));
  LoadHead := NewPicture(Pages[2], 0, 0, Said('page-load'));
  for I := 0 to 4 do
  begin
    RowSign[I] := NewPicture(Pages[2], S(35), 0, Picture('x-job-wait'));
    RowTitle[I] := NewWords(Pages[2], 70, 0, 15, SemiBold, cText);
    RowSay[I] := NewWords(Pages[2], 0, 0, 14, Regular, cMuted);
    RowLine[I] := NewPanel(Pages[2], S(34), 0, S(628), 1, cLine);
  end;
  Track := NewPicture(Pages[2], S(70), 0, Picture('x-bar-track'));
  Bar := NewPicture(Pages[2], S(70), 0, Picture('x-bar-full'));
  Bar.Width := 0;
  Resumes := NewWords(Pages[2], 34, 0, 14, Regular, cMuted);
  Resumes.Caption := CustomMessage('Resumes');
  LaterButton := NewButton(Pages[2], 0, 533, Said('btn-later'), CustomMessage('Later'), @StopLoading);
  PlaceRight(LaterButton, S(662));

  NewPicture(Pages[3], 0, 0, Said('page-end'));
  ReadyWords := NewWords(Pages[3], 34, 79, 15, Regular, cMuted);
  for I := 0 to 1 do
  begin
    Checked[I] := True;
    Checks[I] := NewButton(Pages[3], 34, 305 + I * 32, Said('check-open-on'), '', @FlipCheck);
    ShowCheck(I);
  end;
  EndButton := NewButton(Pages[3], 0, 533, Said('btn-finish'), SetupMessage(msgButtonFinish), @GoOn);
  PlaceRight(EndButton, S(662));

  WizardForm.OnCloseQuery := @AskClose;
  Smooth(RailSide);
  for I := 0 to 3 do
    Smooth(Pages[I]);
  RailSide.BringToFront;
  PageSide.BringToFront;
  ShowPage(0);
  DrawRing;
  Timer := SetTimer(0, 0, 40, CreateCallback(@Tick));
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if WizardSilent then
    Result := PageID = AiPage.ID
  else if PageID = wpSelectDir then  // Asked on the first page
    Result := True
  else if PageID = AiPage.ID then
    Result := HasModels;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  PageSide.Visible := True;
  case CurPageID of
    wpWelcome:
      begin
        ShowFolder;
        ShowPage(0);
        WizardForm.ActiveControl := StartButton;
      end;
    AiPage.ID:
      begin
        Measure;
        ShowPage(1);
        WizardForm.ActiveControl := PickButton;
      end;
    wpPreparing, wpInstalling:
      if At <> 2 then
      begin
        MakeRows;
        ShowRows;
        SayRow(0, CustomMessage('Copying'));
        Fill(0, 1);
        ShowPage(2);
      end
      else
        SayRow(0, CustomMessage('Copying'));
    wpFinished:
      begin
        ReadyWords.Caption := ReadyText;
        ShowPage(3);
        WizardForm.ActiveControl := EndButton;
      end;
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
  if (CurPageID = wpSelectDir) or ((CurPageID = wpWelcome) and not WizardSilent) then
    Result := FolderIsFine;
  if (CurPageID = wpFinished) and not WizardSilent then
    Finish;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    LoadAi;
end;

procedure DeinitializeSetup;
begin
  if Timer <> 0 then
    KillTimer(0, Timer);
  if Gdi <> 0 then
    GdiplusShutdown(Gdi);
end;
