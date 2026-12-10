# Installateur aux couleurs du service : plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un installateur graphique C# en une fenêtre (net-install ~200 Ko, hors ligne ~100 Mo) qui pilote l'installateur Inno existant en mode invisible.

**Architecture:** Un seul fichier source C# 5 compilé par le `csc.exe` du .NET Framework 4.8, en deux variantes :
- net-install, sans charge utile : il télécharge le fichier hors ligne sur GitHub ;
- hors ligne : le « moteur » Inno est embarqué comme ressource `charge`.

Avec `/SILENT` ou `/VERYSILENT`, aucune fenêtre ne s'affiche et tous les paramètres sont transmis tels quels au moteur.

**Tech Stack:** C# 5 / WinForms et GDI+, .NET Framework 4.8, `csc.exe` v4.0.30319, Inno Setup 6/7, Python 3 (script de compilation et tests pytest), GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-10-installateur-design.md`

## Global Constraints

- Aucune élévation : manifeste `requestedExecutionLevel level="asInvoker"`, jamais de code de sortie 740.
- Noms de fichiers publiés :
  - `Setup_Suite_TICE_v<version>.exe` (hors ligne, publié en premier) ;
  - `Suite_TICE_Installer.exe` (net-install, nom fixe) ;
  - `Suite_TICE_v<version>_portable.zip`.
- Moteur Inno renommé `Suite_TICE_moteur_v<version>.exe`, jamais publié seul.
- Dépôt : `mpatin27/Suite_TICE` ; API `https://api.github.com/repos/mpatin27/Suite_TICE/releases/latest`. La variable d'environnement `SUITE_TICE_API` remplace cette URL (tests uniquement).
- Réseau : `WebRequest.DefaultWebProxy` avec `UseDefaultCredentials`, TLS 1.2 (`(SecurityProtocolType)3072`), User-Agent `Suite-TICE-installateur`.
- Couleurs : dégradé `#2563d6` → `#18b4c8`, bleu nuit `#14275e`, orange `#f28c28`, texte `#1f2a3c`, police Segoe UI.
- Textes fixés par la spec :
  - « Suite TICE » ;
  - « Service Informatique, Lycée François 1er » ;
  - « S'installe dans votre session, sans droits administrateur. Vos données sont conservées. » ;
  - « Installer » ou « Mettre à jour » ;
  - « Options d'installation » ;
  - « Téléchargement… N % » et « X Mo sur Y Mo » ;
  - « Installation… » ;
  - « C'est installé » ;
  - « Ouvrir la Suite TICE » ;
  - « Fermer ».
- Paramètres transmis au moteur par la fenêtre : `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /CURRENTUSER /SANSRELANCE`, plus `/DOSSIER="…"`, `/PORTAIL="…"` et `/BUREAU=0` selon les options.

## Review Focus

- Un chemin `/DOSSIER` contenant des espaces ou des guillemets doit arriver intact au moteur, en mode silencieux comme depuis la fenêtre (test dans la tâche 2).
- Une empreinte SHA-256 incorrecte ou un téléchargement tronqué ne doit jamais rien lancer : message d'erreur et code de sortie différent de 0 (test dans la tâche 3).
- Un proxy injoignable ou un GitHub qui renvoie une erreur HTTP doit donner un message lisible, pas une trace .NET (test dans la tâche 3).
- Le code de sortie du moteur doit être renvoyé tel quel en mode silencieux, puisque l'application et les scripts s'y fient (test dans la tâche 2).
- Le net-install pris par erreur par un poste en 5.4, puis lancé avec `/VERYSILENT`, doit quand même installer (test dans la tâche 3).

---

### Task 1: Paramètres du moteur Inno

**Files:**
- Modify: `Setup_exe/script_setup.iss`
- Test: `tests/test_core.py` (`test_installateur_sans_droits_admin`)

**Interfaces:**
- Produces: `OutputBaseFilename=Suite_TICE_moteur_v{#AppVersion}`. Le paramètre `/SANSRELANCE` désactive l'entrée [Run] `--apres-maj`, et `/BUREAU=0` empêche le raccourci du Bureau.

- [ ] **Step 1: Write the failing test.** Ajouter dans `test_installateur_sans_droits_admin` :
  ```python
  assert "OutputBaseFilename=Suite_TICE_moteur_v{#AppVersion}" in iss
  assert "SANSRELANCE" in iss and "{param:BUREAU|1}" in iss
  ```
- [ ] **Step 2:** `py -3 -m pytest tests/test_core.py -k installateur -q` : FAIL.
- [ ] **Step 3: Implement.**
  - Renommer `OutputBaseFilename`.
  - Ajouter `function Relancer: Boolean` (vrai si `WizardSilent` et que `/SANSRELANCE` est absent ; `ParamCount`/`ParamStr`, insensible à la casse) et l'utiliser comme `Check:` de l'entrée [Run].
  - `RaccourciBureau` renvoie faux si `ExpandConstant('{param:BUREAU|1}') = '0'`.
- [ ] **Step 4:** Le test passe. Compiler avec `ISCC.exe /Q "/DAppVersion=0.0-test" script_setup.iss` : succès, et `Sortie_Setup\Suite_TICE_moteur_v0.0-test.exe` existe.
- [ ] **Step 5: Commit** « Moteur Inno : /SANSRELANCE, /BUREAU=0, renommage ».

### Task 2: Squelette C#, compilation et mode silencieux hors ligne

**Files:**
- Create: `installateur/Installateur.cs`, `installateur/app.manifest`, `installateur/compiler.py`
- Create: `tests/test_installateur.py`, `tests/faux_moteur.cs`

**Interfaces:**
- Produces:
  - `compiler.py` : `compiler(sortie: str, charge: str | None = None) -> str`.
    - Il trouve `csc.exe` (`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319`, sinon `Framework`).
    - Il compile avec `/target:winexe /win32manifest:app.manifest /win32icon:suite/ressources/icone.ico /resource:<icone-256.png>,logo.png`, et `/resource:<charge>,charge` si `charge` est fourni.
    - Il lève `RuntimeError` avec la sortie de `csc` en cas d'échec.
    - Utilisable en ligne de commande : `py -3 installateur/compiler.py <sortie> [<charge>]`.
  - `Installateur.cs` : `static int Main(string[] args)`. En mode silencieux (`/SILENT` ou `/VERYSILENT`, insensible à la casse) :
    1. il obtient le moteur : la ressource `charge` extraite dans `%TEMP%\SuiteTICE_<guid>\moteur.exe`, ou un téléchargement (tâche 3) ;
    2. il lance le moteur avec les arguments ré-échappés selon les règles Windows (`ArgsVersLigne(string[]) -> string`, guillemets et barres obliques inverses), en attend la fin et renvoie son code ;
    3. il supprime le dossier temporaire.
  - `faux_moteur.cs` : écrit `Environment.CommandLine` dans le fichier désigné par la variable `FAUX_MOTEUR_SORTIE`, puis sort avec le code donné par `FAUX_MOTEUR_CODE` (0 par défaut).

- [ ] **Step 1: Write the failing tests** (module ignoré si `csc.exe` est absent) :
  - `test_hors_ligne_silencieux_transmet_les_parametres` :
    - compiler le faux moteur, puis l'installateur hors ligne qui l'embarque ;
    - lancer `[exe, "/VERYSILENT", "/SUPPRESSMSGBOXES", '/DOSSIER=\\\\serveur\\partage TICE\\"x"', "/PORTAIL=https://p.fr/a b"]` ;
    - vérifier que la ligne reçue par le faux moteur contient les quatre paramètres, et que ceux à espaces ou guillemets sont reconstitués à l'identique (relire la ligne avec `subprocess.list2cmdline` inversé : `shlex` en mode Windows, ou comparaison des `argv` reçus).
  - `test_code_de_sortie_transmis` : avec `FAUX_MOTEUR_CODE=5`, le code de sortie vaut 5.
  - `test_pas_d_elevation` : le code de sortie n'est jamais 740, et le manifeste embarqué contient `asInvoker` (chercher la chaîne dans les octets de l'exe).
  - `test_dossier_temporaire_nettoye` : après la sortie, il ne reste aucun `SuiteTICE_*` neuf dans `%TEMP%`.
- [ ] **Step 2:** `py -3 -m pytest tests/test_installateur.py -q` : FAIL.
- [ ] **Step 3: Implement.** `compiler.py` et le mode silencieux. Sans `/SILENT`, `Main` ouvre la fenêtre (tâche 4) ; d'ici là, un simple formulaire vide suffit.
- [ ] **Step 4:** Les tests passent.
- [ ] **Step 5: Commit** « Installateur : compilation, mode silencieux hors ligne ».

### Task 3: Net-install (téléchargement vérifié)

**Files:**
- Modify: `installateur/Installateur.cs`
- Test: `tests/test_installateur.py`

**Interfaces:**
- Consumes: le mode silencieux de la tâche 2.
- Produces:
  - `static InfoVersion DerniereVersion()` : version (`tag_name` sans `v`), URL et taille du fichier `Setup_Suite_TICE_v*.exe`, empreinte (`digest`, préfixe `sha256:` retiré). La lecture JSON utilise `System.Web.Script.Serialization.JavaScriptSerializer`, avec la référence `System.Web.Extensions.dll` dans `compiler.py`.
  - `static string Telecharger(InfoVersion info, Action<long, long> progression)` : renvoie le chemin du fichier vérifié et lève `ErreurInstallation` (message en français) en cas de problème.
  - `static string MessageReseau(WebException e)` : 407 → « le proxy du réseau demande une identification » ; délai, nom introuvable, échec de connexion, certificat → mêmes phrases que `suite/connexion.py`.
  - Le net-install télécharge le fichier **hors ligne** puis le lance comme moteur : ses paramètres ne changent pas, puisque le hors ligne transmet lui-même à Inno.

- [ ] **Step 1: Write the failing tests.** Un serveur `http.server` local dans un fil, et `SUITE_TICE_API=http://127.0.0.1:<port>/latest` qui renvoie un JSON avec un fichier `Setup_Suite_TICE_v9.9.exe` (le hors ligne de la tâche 2, avec le faux moteur) et son `digest`.
  - `test_net_install_silencieux_installe` : `[net, "/VERYSILENT", "/DOSSIER=C:\\a b"]` → le faux moteur reçoit `/DOSSIER=C:\a b` et le code de sortie vaut 0.
  - `test_empreinte_fausse_refusee` : le serveur annonce un mauvais `digest` → code de sortie différent de 0, faux moteur jamais lancé (fichier de sortie absent), `%TEMP%\SuiteTICE_*.log` contient « empreinte ».
  - `test_erreur_http_lisible` : le serveur renvoie 403 → code différent de 0, et le journal contient « GitHub a répondu 403 » ou « accès refusé ».
  - `test_telechargement_tronque_refuse` : le serveur coupe après la moitié du fichier → code différent de 0, rien n'est lancé.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3: Implement.**
  - Proxy, identifiants et TLS 1.2 comme indiqué dans les contraintes globales.
  - Délai de 15 s pour l'API et de 30 s par lecture.
  - En mode silencieux, les erreurs sont écrites dans `%TEMP%\SuiteTICE_installateur.log` ; il n'y a pas de fenêtre.
- [ ] **Step 4:** Les tests passent.
- [ ] **Step 5: Commit** « Installateur : net-install vérifié ».

### Task 4: Fenêtre graphique

**Files:**
- Modify: `installateur/Installateur.cs`

**Interfaces:**
- Consumes: `DerniereVersion`, `Telecharger`, le lancement du moteur, `ArgsVersLigne`.
- Produces:
  - `static string VersionInstallee()` : `DisplayVersion` de la clé de désinstallation `{E2C05B0C-879D-4292-B33D-9CA59B58BEF5}_is1`, lue dans HKCU puis HKLM (vues 32 et 64 bits). Renvoie `null` si absente.
  - Le chemin de l'exe installé est `%APPDATA%\Suite_TICE\Suite_TICE.exe`.

- [ ] **Step 1: Implement la fenêtre de 460 × 520, sans bordure Windows.**
  - En-tête bleu nuit avec le logo (`logo.png`, 64 px) sur un carré en dégradé, puis les textes fixés par la spec.
  - Bouton principal en dégradé arrondi, lien « Options d'installation », bouton de fermeture × en haut à droite, fenêtre déplaçable par l'en-tête.
  - Étapes : Accueil → En cours (pourcentage, Mo, puis « Installation… » avec une barre animée) → Terminé.
  - Erreur : message et « Réessayer ».
  - Options : panneau dans la même fenêtre avec le dossier des données (champ et « Parcourir… » via `FolderBrowserDialog`), l'adresse du portail, et la case « Créer un raccourci sur le Bureau » cochée.
  - Le hors ligne lit sa version dans `FileVersionInfo` du moteur embarqué une fois extrait ; le net-install la lit dans `DerniereVersion()`.
  - Le travail se fait dans un `Thread`, et l'interface est mise à jour par `BeginInvoke`.
  - « Ouvrir la Suite TICE » lance l'exe installé, puis ferme la fenêtre.
- [ ] **Step 2: Vérifier à l'œil.** Lancer les deux variantes avec le faux moteur et capturer les étapes (accueil, options, téléchargement, terminé, erreur avec `SUITE_TICE_API` invalide). Comparer à la maquette validée.
- [ ] **Step 3:** `py -3 -m pytest tests/test_installateur.py -q` passe toujours, puisque le mode silencieux n'a pas changé.
- [ ] **Step 4: Commit** « Installateur : fenêtre aux couleurs du service ».

### Task 5: Choix du fichier par l'application et publication

**Files:**
- Modify: `suite/mises_a_jour.py` (`VerificationMaj.run`), `build.ps1`, `.github/workflows/release.yml`, `README.md`, `DEPLOIEMENT.md`
- Test: `tests/test_core.py`

**Interfaces:**
- Produces: `mises_a_jour.choisir_installateur(assets: list[dict]) -> dict | None`. Il renvoie le fichier dont le nom commence par `Setup_Suite_TICE_v` et finit par `.exe`, sinon le premier `.exe` (compatibilité avec les anciennes versions publiées).

- [ ] **Step 1: Write the failing test.** `test_choix_de_l_installateur` : avec `[Suite_TICE_Installer.exe, Setup_Suite_TICE_v5.5.exe, zip]` → renvoie `Setup_…` ; avec `[Setup_Suite_TICE_v5.4.exe]` → ce fichier ; avec `[zip]` → `None`.
- [ ] **Step 2:** FAIL. **Step 3:** Implémenter et brancher dans `VerificationMaj.run`. **Step 4:** PASS.
- [ ] **Step 5: `build.ps1`.** Après Inno :
  - `py -3 installateur\compiler.py Setup_exe\Sortie_Setup\Setup_Suite_TICE_v<version>.exe Setup_exe\Sortie_Setup\Suite_TICE_moteur_v<version>.exe` ;
  - puis `py -3 installateur\compiler.py Setup_exe\Sortie_Setup\Suite_TICE_Installer.exe`.
- [ ] **Step 6: `release.yml`.**
  - Ajouter les mêmes compilations après l'étape Inno et avant la signature.
  - Publication en deux étapes `softprops/action-gh-release@v2` : d'abord `Setup_Suite_TICE_v…exe` et le zip, puis `Suite_TICE_Installer.exe`. Ainsi, le hors ligne est le premier `.exe` pour les postes en 5.4.
- [ ] **Step 7: Docs.**
  - `DEPLOIEMENT.md` : tableau des trois fichiers, lien permanent `https://github.com/mpatin27/Suite_TICE/releases/latest/download/Suite_TICE_Installer.exe`, paramètres `/BUREAU=0` et `/SANSRELANCE`, et les scripts existants qui restent valables avec `Setup_Suite_TICE_v….exe`.
  - `README.md` : dossier `installateur/` et compilation.
- [ ] **Step 8: Commit** « Publication : installateur graphique et net-install ».

### Task 6: Vérification de bout en bout sur le poste

- [ ] `.\build.ps1` complet avec `VERSION = "5.5-test1"` : les trois fichiers sont produits, et le net-install fait moins de 1 Mo.
- [ ] Lancer `Setup_Suite_TICE_v5.5-test1.exe` sans paramètre. Vérifier : pas d'UAC, « Mettre à jour » affiché, installation terminée, « Ouvrir la Suite TICE » qui ouvre la 5.5-test1, raccourcis inchangés, application non relancée par Inno.
- [ ] Le lancer avec `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /CURRENTUSER`, comme une mise à jour 5.4 : l'installation se fait, l'application est relancée, et le code de sortie vaut 0.
- [ ] Remettre `VERSION = "5.5"`. Tests : `py -3 -m pytest tests -q`, puis avec `QT_QPA_PLATFORM=windows`.
