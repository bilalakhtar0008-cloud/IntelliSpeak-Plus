[Setup]
AppName=IntelliSpeak+
AppVersion=1.0
DefaultDirName={localappdata}\IntelliSpeak+
DefaultGroupName=IntelliSpeak+
OutputDir=D:\Intellispeak_NEW\FinalInstaller
OutputBaseFilename=IntelliSpeak_Setup
SetupIconFile=D:\Intellispeak_NEW\assets\icons\app_icon.ico
Compression=lzma
SolidCompression=yes
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin

[Files]
; Using absolute path so the compiler never misses the files
Source: "D:\Intellispeak_NEW\dist\main\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\IntelliSpeak+"; Filename: "{app}\main.exe"
Name: "{commondesktop}\IntelliSpeak+"; Filename: "{app}\main.exe"

[Code]
var
  ApiKeyPage: TInputQueryWizardPage;

procedure InitializeWizard;
begin
  // Create a custom page to ask for Gemini API Key
  ApiKeyPage := CreateInputQueryPage(wpSelectDir,
    'API Configuration', 'Setup your Google Gemini API Key',
    'Please enter your Gemini API Key to allow IntelliSpeak+ to function.'#13#10 +
    'You can change this later in the .env file.');
  
  ApiKeyPage.Add('Gemini API Key:', False);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  EnvContent: String;
  EnvFilePath: String;
begin
  // Only create the .env file exactly when files are installed
  if CurStep = ssPostInstall then
  begin
    EnvFilePath := ExpandConstant('{app}\.env');
    EnvContent := 'GEMINI_API_KEY=' + ApiKeyPage.Values[0] + #13#10;
    
    SaveStringToFile(EnvFilePath, EnvContent, False);
  end;
end;

[Run]
Filename: "{app}\main.exe"; Description: "Launch IntelliSpeak+"; Flags: nowait postinstall skipifsilent