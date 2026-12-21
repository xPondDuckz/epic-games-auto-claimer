; Inno Setup script for Epic Games Auto-Claimer (Per-User, Zero-UAC)
#ifndef AppVersion
  #define AppVersion "1.3.0"
#endif

[Setup]
AppId={{8D6B4F3E-4A92-4C8E-9C3A-2F5E1B8A7C10}
AppName=Epic Games Auto-Claimer
AppVersion={#AppVersion}
AppVerName=Epic Games Auto-Claimer {#AppVersion}
AppPublisher=xPondDuckz
AppPublisherURL=https://github.com/xPondDuckz/epic-games-auto-claimer
AppSupportURL=https://github.com/xPondDuckz/epic-games-auto-claimer/issues
AppUpdatesURL=https://github.com/xPondDuckz/epic-games-auto-claimer/releases
DefaultDirName={localappdata}\Programs\EpicAutoClaim
DefaultGroupName=Epic Games Auto-Claimer
DisableWelcomePage=no
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=EpicAutoClaim-Setup
SetupIconFile=..\assets\app_icon.ico
WizardImageFile=wizard_sidebar.bmp
WizardSmallImageFile=wizard_small.bmp
WizardImageStretch=yes
WizardResizable=no
UninstallDisplayIcon={app}\EpicAutoClaim-GUI.exe
UninstallDisplayName=Epic Games Auto-Claimer
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=force
RestartApplications=no
AppMutex=Local\EpicGamesAutoClaimerTray,Local\EpicGamesAutoClaimerSettings

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
SetupWindowTitle=Epic Games Auto-Claimer Setup
WelcomeLabel1=Epic Games Auto-Claimer
WelcomeLabel2=Never miss a weekly free game on the Epic Games Store.%n%n• 100% local & open source — zero password storage%n• Safe Mode (ToS-safe) or optional Auto-Claim%n• 1-click SHA-256 verified updates%n%nInstalls cleanly to your user folder (no Admin required). Click Next to continue.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\EpicAutoClaim-GUI-Portable\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Epic Games Auto-Claimer\Epic Games Auto-Claimer"; Filename: "{app}\EpicAutoClaim-GUI.exe"; WorkingDir: "{app}"
Name: "{autoprograms}\Epic Games Auto-Claimer\Settings"; Filename: "{app}\EpicAutoClaim-GUI.exe"; Parameters: "--settings"; WorkingDir: "{app}"
Name: "{autoprograms}\Epic Games Auto-Claimer\Uninstall Epic Games Auto-Claimer"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Epic Games Auto-Claimer"; Filename: "{app}\EpicAutoClaim-GUI.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\EpicAutoClaim-GUI.exe"; Description: "{cm:LaunchProgram,Epic Games Auto-Claimer}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\EpicAutoClaim-GUI.exe"; Parameters: "--tray"; Flags: nowait runhidden skipifnotsilent
Filename: "{app}\EpicAutoClaim-GUI.exe"; Parameters: "--settings"; Flags: nowait runhidden skipifnotsilent

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Exec('taskkill.exe', '/F /IM EpicAutoClaim-GUI.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(600);
  Result := '';
end;
