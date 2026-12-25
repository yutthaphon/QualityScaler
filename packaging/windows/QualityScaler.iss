#ifndef MyAppVersion
  #define MyAppVersion "2026.5"
#endif

#ifndef SourceDir
  #define SourceDir "..\..\dist\QualityScaler"
#endif

#ifndef OutputDir
  #define OutputDir "..\..\release-artifacts"
#endif

[Setup]
AppId={{8E9B3C54-4B7E-4D19-9E2D-7C8A6F5E2026}
AppName=QualityScaler
AppVersion={#MyAppVersion}
AppVerName=QualityScaler {#MyAppVersion}
AppPublisher=QualityScaler Community (Unified Fork)
AppPublisherURL=https://github.com/yutthaphon/QualityScaler
AppSupportURL=https://github.com/yutthaphon/QualityScaler/issues
AppUpdatesURL=https://github.com/yutthaphon/QualityScaler/releases
DefaultDirName={autopf}\QualityScaler
DefaultGroupName=QualityScaler
AllowNoIcons=yes
LicenseFile={#SourceDir}\LICENSE.txt
SetupIconFile={#SourceDir}\Assets\logo.ico
UninstallDisplayIcon={app}\Assets\logo.ico
OutputDir={#OutputDir}
OutputBaseFilename=QualityScaler-{#MyAppVersion}-win64-setup
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
Compression=lzma2/fast
SolidCompression=yes
LZMAUseSeparateProcess=yes
WizardStyle=modern
DisableProgramGroupPage=auto

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\QualityScaler"; Filename: "{app}\QualityScaler.exe"; WorkingDir: "{app}"; IconFilename: "{app}\Assets\logo.ico"
Name: "{group}\Uninstall QualityScaler"; Filename: "{uninstallexe}"
Name: "{autodesktop}\QualityScaler"; Filename: "{app}\QualityScaler.exe"; WorkingDir: "{app}"; IconFilename: "{app}\Assets\logo.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\QualityScaler.exe"; Description: "{cm:LaunchProgram,QualityScaler}"; Flags: nowait postinstall skipifsilent
