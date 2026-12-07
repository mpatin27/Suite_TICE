; Suite TICE - script Inno Setup
; Le dossier dist\Suite_TICE est produit par ..\build.ps1
; La CI (GitHub Actions) passe /DAppVersion=x.y depuis l'étiquette de version
#ifndef AppVersion
  #define AppVersion "5.2.1"
#endif

[Setup]
AppId={{E2C05B0C-879D-4292-B33D-9CA59B58BEF5}
AppName=Suite TICE - Lycée François 1er
AppVersion={#AppVersion}
AppPublisher=Matheo PATIN
DefaultDirName={userappdata}\Suite_TICE
DisableDirPage=yes
DefaultGroupName=Suite TICE
DisableProgramGroupPage=yes
OutputDir=.\Sortie_Setup
OutputBaseFilename=Setup_Suite_TICE_v{#AppVersion}
SetupIconFile=icone.ico
UninstallDisplayIcon={app}\Suite_TICE.exe
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
; Installation dans le profil (%APPDATA%) comme en v4 : on garde le mode admin pour retrouver
; l'entrée de désinstallation existante, et on coupe l'avertissement correspondant.
UsedUserAreasWarning=no
; Déploiement sans droits administrateur : Setup.exe /CURRENTUSER (voir DEPLOIEMENT.md)
PrivilegesRequiredOverridesAllowed=commandline
; Les données (base, archives, historiques) créées après l'installation ne sont jamais supprimées
; par la désinstallation : seuls les fichiers installés ci-dessous le sont.

[InstallDelete]
; Mise à jour depuis la v4 : les six applications séparées sont remplacées par Suite_TICE.exe.
; Les données et config_lobby.json sont conservés.
Type: files; Name: "{app}\Lobby_TICE.exe"
Type: files; Name: "{app}\Base_ACL.exe"
Type: files; Name: "{app}\Reset_ACL.exe"
Type: files; Name: "{app}\Diag_PC.exe"
Type: files; Name: "{app}\Explorateur_TICE.exe"
Type: files; Name: "{app}\Prets_TICE.exe"
Type: files; Name: "{app}\icone_lobby.ico"
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{userdesktop}\Suite TICE.lnk"

[Files]
Source: "dist\Suite_TICE\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "icone.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "config_lobby.json"; DestDir: "{app}"; Flags: ignoreversion onlyifdoesntexist

[Icons]
Name: "{userdesktop}\Suite TICE"; Filename: "{app}\Suite_TICE.exe"; IconFilename: "{app}\Suite_TICE.exe"
Name: "{group}\Suite TICE"; Filename: "{app}\Suite_TICE.exe"; IconFilename: "{app}\Suite_TICE.exe"
Name: "{group}\Désinstaller la Suite TICE"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\Suite_TICE.exe"; Description: "Ouvrir la Suite TICE"; Flags: nowait postinstall skipifsilent
; Mise à jour lancée depuis l'application (/SILENT) : on la rouvre automatiquement
Filename: "{app}\Suite_TICE.exe"; Flags: nowait; Check: WizardSilent

[Code]
// Déploiement par script (GPO, WAPT) : Setup.exe /VERYSILENT /DOSSIER="\\serveur\partage" /PORTAIL="https://..."
// écrit config_lobby.json avec ces valeurs et désactive l'assistant de premier lancement.
function EchapperJson(Texte: String): String;
begin
  Result := Texte;
  StringChangeEx(Result, '\', '\\', True);
  StringChangeEx(Result, '"', '\"', True);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Dossier, Portail: String;
  Lignes: TArrayOfString;
begin
  if CurStep <> ssPostInstall then
    exit;
  Dossier := ExpandConstant('{param:DOSSIER|}');
  Portail := ExpandConstant('{param:PORTAIL|}');
  if (Dossier = '') and (Portail = '') then
    exit;
  SetArrayLength(Lignes, 5);
  Lignes[0] := '{';
  Lignes[1] := '  "dossier_donnees": "' + EchapperJson(Dossier) + '",';
  Lignes[2] := '  "url_portail": "' + EchapperJson(Portail) + '",';
  Lignes[3] := '  "assistant_fait": true';
  Lignes[4] := '}';
  SaveStringsToUTF8File(ExpandConstant('{app}\config_lobby.json'), Lignes, False);
end;
