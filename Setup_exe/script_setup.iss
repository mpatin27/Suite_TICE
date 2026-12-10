; Suite TICE - script Inno Setup
; Le dossier dist\Suite_TICE est produit par ..\build.ps1
; La CI (GitHub Actions) passe /DAppVersion=x.y depuis l'étiquette de version
#ifndef AppVersion
  #define AppVersion "5.5"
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
; Moteur invisible : embarqué dans Setup_Suite_TICE_v<version>.exe (installateur graphique, dossier installateur/)
OutputBaseFilename=Suite_TICE_moteur_v{#AppVersion}
SetupIconFile=icone.ico
UninstallDisplayIcon={app}\Suite_TICE.exe
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
; L'application s'installe dans le profil (%APPDATA%) : aucun droit administrateur n'est nécessaire,
; donc aucune demande d'autorisation Windows (UAC), ni à l'installation ni aux mises à jour.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=commandline
UsedUserAreasWarning=no
; Installations faites avant la 5.4 en mode administrateur : leur entrée de désinstallation (HKLM)
; et leurs raccourcis du menu Démarrer commun restent valables ; on n'en crée pas de doublons.
Uninstallable=not AncienneInstallAdmin
; Pendant l'installation, l'application refuse de démarrer (elle affiche « mise à jour en cours »)
SetupMutex=SuiteTICE_Installation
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

[Files]
Source: "dist\Suite_TICE\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "icone.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "config_lobby.json"; DestDir: "{app}"; Flags: ignoreversion onlyifdoesntexist

[Icons]
; Raccourcis réécrits sur place (même nom) : ils gardent leur position sur le Bureau.
; Pas d'AppUserModelID : Windows identifie l'application par le chemin de Suite_TICE.exe, comme ses
; anciens raccourcis ; la fenêtre ouverte se range ainsi sous l'icône épinglée (voir main.py).
; Bureau : créé à la première installation, puis seulement mis à jour s'il existe encore.
Name: "{userdesktop}\Suite TICE"; Filename: "{app}\Suite_TICE.exe"; IconFilename: "{app}\Suite_TICE.exe"; Check: RaccourciBureau
Name: "{group}\Suite TICE"; Filename: "{app}\Suite_TICE.exe"; IconFilename: "{app}\Suite_TICE.exe"; Check: not AncienneInstallAdmin
Name: "{group}\Désinstaller la Suite TICE"; Filename: "{uninstallexe}"; Check: not AncienneInstallAdmin

[Run]
Filename: "{app}\Suite_TICE.exe"; Description: "Ouvrir la Suite TICE"; Flags: nowait postinstall skipifsilent
; Mise à jour lancée depuis l'application (/SILENT ou /VERYSILENT) : on la rouvre automatiquement.
; --apres-maj : l'application attend la fin de l'installateur (SetupMutex) avant de démarrer.
Filename: "{app}\Suite_TICE.exe"; Parameters: "--apres-maj"; Flags: nowait; Check: Relancer

[Code]
const
  CLE_DESINSTALLATION = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{E2C05B0C-879D-4292-B33D-9CA59B58BEF5}_is1';

var
  DejaInstallee: Boolean;

function SansBarreFinale(Chemin: String): String;
begin
  Result := RemoveBackslashUnlessRoot(Lowercase(Chemin));
end;

// Installation administrateur antérieure (avant la 5.4) dans ce même dossier ?
function AncienneInstallAdmin: Boolean;
var
  Chemin, Dossier: String;
begin
  Result := False;
  if IsAdminInstallMode then
    exit;
  Dossier := SansBarreFinale(ExpandConstant('{userappdata}\Suite_TICE'));
  if RegQueryStringValue(HKLM32, CLE_DESINSTALLATION, 'InstallLocation', Chemin) and (SansBarreFinale(Chemin) = Dossier) then
    Result := True
  else if IsWin64 and RegQueryStringValue(HKLM64, CLE_DESINSTALLATION, 'InstallLocation', Chemin) and (SansBarreFinale(Chemin) = Dossier) then
    Result := True;
end;

function InitializeSetup: Boolean;
begin
  DejaInstallee := FileExists(ExpandConstant('{userappdata}\Suite_TICE\Suite_TICE.exe'));
  Result := True;
end;

// /SANSRELANCE : l'installateur graphique ouvre lui-même l'application (bouton « Ouvrir la Suite TICE »).
function Relancer: Boolean;
var
  I: Integer;
begin
  Result := WizardSilent;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), '/SANSRELANCE') = 0 then
      Result := False;
end;

// /BUREAU=0 : option « Créer un raccourci sur le Bureau » décochée.
function RaccourciBureau: Boolean;
begin
  if ExpandConstant('{param:BUREAU|1}') = '0' then
    Result := False
  else
    Result := (not DejaInstallee) or FileExists(ExpandConstant('{userdesktop}\Suite TICE.lnk'));
end;

// Déploiement par script (GPO, WAPT) : Setup.exe /VERYSILENT /DOSSIER="\\serveur\partage" /PORTAIL="https://..."
// écrit ces valeurs (et seulement elles) dans config_lobby.json et désactive l'assistant de premier lancement.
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
  CodeRetour: Integer;
begin
  if CurStep <> ssPostInstall then
    exit;
  // Icône de l'exe changée : Windows rafraîchit son cache d'icônes (Bureau, barre des tâches)
  Exec(ExpandConstant('{sys}\ie4uinit.exe'), '-show', '', SW_HIDE, ewNoWait, CodeRetour);
  Dossier := ExpandConstant('{param:DOSSIER|}');
  Portail := ExpandConstant('{param:PORTAIL|}');
  if (Dossier = '') and (Portail = '') then
    exit;
  // Seules les valeurs fournies : l'application les fusionne dans config_lobby.json à son démarrage
  SetArrayLength(Lignes, 1);
  Lignes[0] := '{';
  if Dossier <> '' then
    Lignes[0] := Lignes[0] + '"dossier_donnees": "' + EchapperJson(Dossier) + '", ';
  if Portail <> '' then
    Lignes[0] := Lignes[0] + '"url_portail": "' + EchapperJson(Portail) + '", ';
  Lignes[0] := Lignes[0] + '"assistant_fait": true}';
  SaveStringsToUTF8File(ExpandConstant('{app}\config_deploiement.json'), Lignes, False);
end;
