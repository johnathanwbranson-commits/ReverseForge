#define AppName "ReverseForge"
#ifndef AppVersion
#error Supply AppVersion through scripts/build_release.py
#endif
#ifndef ProjectRoot
#error Supply ProjectRoot through scripts/build_release.py
#endif
[Setup]
SourceDir={#ProjectRoot}
AppId={{D3944EBC-A17D-4E97-A61B-8457798B6722}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=ReverseForge contributors
AppPublisherURL=https://github.com/johnathanwbranson-commits/ReverseForge
DefaultDirName={localappdata}\Programs\ReverseForge
DefaultGroupName=ReverseForge
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir={#ProjectRoot}\release
OutputBaseFilename=ReverseForge-Setup-{#AppVersion}-x64
SetupIconFile={#ProjectRoot}\src\reverseforge_app\resources\reverseforge.ico
UninstallDisplayIcon={app}\ReverseForge.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
#ifdef ReverseForgeSign
SignTool=ReverseForgeRelease
SignedUninstaller=yes
#endif
LicenseFile=LICENSE
CloseApplications=yes
RestartApplications=no
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"
[Files]
Source: "dist\ReverseForge\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "dist\DependencySetup\*"; DestDir: "{app}\DependencySetup"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "USER_MANUAL.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "WEB_ANALYSIS.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "INSTALL.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "docs\investigation-projects.md"; DestDir: "{app}"; DestName: "INVESTIGATION_PROJECTS.md"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "third-party-notices\*"; DestDir: "{app}\third-party-notices"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\ReverseForge"; Filename: "{app}\ReverseForge.exe"; AppUserModelID: "ReverseForge.ReverseForge"
Name: "{group}\Dependency Setup"; Filename: "{app}\DependencySetup\DependencySetup.exe"
Name: "{group}\User Manual"; Filename: "{app}\USER_MANUAL.md"
Name: "{autodesktop}\ReverseForge"; Filename: "{app}\ReverseForge.exe"; Tasks: desktopicon; AppUserModelID: "ReverseForge.ReverseForge"
[Run]
Filename: "{app}\DependencySetup\DependencySetup.exe"; Description: "Configure analysis engines (recommended, internet required)"; Flags: postinstall nowait skipifsilent
Filename: "{app}\ReverseForge.exe"; Description: "Launch ReverseForge"; Flags: postinstall nowait skipifsilent unchecked
