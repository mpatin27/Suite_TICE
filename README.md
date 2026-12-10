# Suite TICE — Lycée François 1er

Outils Windows du service informatique (Python 3 / PyQt5), réunis dans une seule application : `Suite_TICE.exe`.

| Page | Rôle |
|---|---|
| Accueil | Tableau de bord : comptes, prêts en cours, prêts à relancer, activité récente |
| Base ACL | Base chiffrée des comptes : import des PDF CMIL avec aperçu, impressions, exports, nettoyage de fin d'année |
| Fiche utilisateur | Identifiants, documents, interventions et prêts d'une personne |
| Attestations | Attestations de réinitialisation de mot de passe |
| Prêts de matériel | Prêts avec date de retour facultative, bons de prêt, relance par mail (un message par emprunteur en retard), inventaire, étiquettes à code-barres et douchette |
| Diagnostic PC | Matériel du poste, tests réseau, rapport PDF (lancé par un bouton) |
| Interventions | Suivi des demandes de dépannage : à faire, en cours, résolues, avec notes |
| Statistiques | Bilan par année scolaire : attestations, prêts et interventions par mois, classes, matériel, lieux, délai de résolution |
| Paramètres | Dossier des données, signature du Service Informatique, portail, code PIN, journal des accès, apparence, mises à jour |

`Ctrl+K` ouvre la recherche globale (comptes, prêts, interventions, attestations, actions) depuis n'importe quelle page, `F1` la liste des raccourcis clavier. Un PDF CMIL glissé sur la fenêtre est importé directement.

Les suppressions (comptes, retours de prêt, articles, interventions) se font sans confirmation et restent annulables quelques secondes depuis la notification. La fenêtre rouvre la dernière page consultée, à la même taille, et chaque tableau garde ses largeurs de colonnes et son tri.

### Prêts par douchette

Dans l'onglet Inventaire, chaque article reçoit un code court (par exemple `CPC` pour « Chargeur PC »). « Étiquettes » imprime une planche A4 de 3 × 8 étiquettes de 70 × 37 mm, une par exemplaire : `CPC-01`, `CPC-02`… Scanner une étiquette avec une douchette USB, depuis n'importe quelle page, prépare le prêt de cet exemplaire, ou enregistre son retour s'il est sorti.

Le bouton outil d'un article sort un exemplaire précis (câble cassé, perdu…) ou en ajoute de nouveaux, avec un justificatif facultatif. Un exemplaire sorti garde son numéro vide : les étiquettes déjà collées restent valables, et les nouveaux exemplaires reçoivent des numéros jamais utilisés. Le bouton horloge de l'en-tête affiche l'historique des entrées et sorties. Avant d'imprimer, on peut indiquer les cases déjà utilisées d'une planche entamée.

## Organisation du code

```
suite/
  main.py          fenêtre principale, barre latérale, navigation (point d'entrée)
  core.py          chemins, chiffrement, session, import CMIL, prêts, inventaire, journal (sans interface)
  service.py       état partagé de la base (verrouillée ou ouverte)
  theme.py         couleurs (modes clair et sombre), polices, feuille de style Qt
  icons.py         icônes vectorielles (SVG au trait)
  widgets.py       composants communs (cartes, boutons, dialogues, écran de verrouillage)
  pdf.py           impressions, attestations, rapport de diagnostic
  recherche.py     recherche globale (Ctrl+K)
  aide.py          liste des raccourcis clavier (F1)
  assistant.py     assistant de premier lancement
  douchette.py     lecture des étiquettes à code-barres
  code128.py       génération des codes-barres Code 128
  reglages.py      réglages propres au poste (fenêtre, colonnes)
  erreurs.py       journal des erreurs inattendues et diagnostic à copier
  reseau.py        tests réseau du diagnostic
  mises_a_jour.py  vérification et téléchargement des nouvelles versions (GitHub Releases)
  connexion.py     accès HTTPS par la pile réseau de Windows (proxy, identification, certificats)
  barre_titre.py   barre de titre Windows aux couleurs de l'application (Windows 11)
  pages/           une page par outil
  ressources/      modèles HTML des attestations, icône
installateur/      installateur graphique (C#, .NET Framework) : net-install et hors ligne, pilote le moteur Inno
tests/             tests du cœur et de l'interface (hors écran), lancés par GitHub Actions
```

## Développement

```powershell
py -3 -m pip install -r requirements.txt pytest
py -3 suite\main.py
py -3 -m pytest tests
```

Les tests de l'interface tournent hors écran (`QT_QPA_PLATFORM=offscreen`), sauf la génération d'attestation par QtWebEngine, qui a besoin d'un vrai écran : `$env:QT_QPA_PLATFORM="windows"; py -3 -m pytest tests` la teste aussi.

En développement, les données sont écrites dans `donnees_dev\` (ignoré par git).

## Publier une nouvelle version

1. Modifier `VERSION` dans `suite\core.py` (par exemple `5.3`) et pousser sur `main`.
2. Créer l'étiquette correspondante, avec les notes de version en message, et la pousser :

   ```powershell
   git tag -a v5.3 -m "Ce qui change dans cette version"
   ```

   ```powershell
   git push origin v5.3
   ```

3. GitHub Actions (`.github/workflows/release.yml`) lance les tests, compile l'application, génère l'installateur et la version portable, puis les publie dans les Releases. L'étiquette doit correspondre à `VERSION`, sinon la publication s'arrête. Une étiquette avec un tiret (`v5.3-beta1`) est publiée en préversion.
4. Au démarrage suivant, chaque poste voit « Version 5.3 disponible » dans la barre latérale. L'installateur est téléchargé par la connexion réseau de Windows (proxy de l'établissement compris), son empreinte SHA-256 est comparée à celle publiée par GitHub, puis il s'installe sans fenêtre ni demande d'autorisation et relance l'application.

Le dépôt doit être **public** pour que les postes consultent les versions sans jeton d'accès. Un autre dépôt peut être indiqué avec la clé `depot_github` de `config_lobby.json`.

Installation silencieuse sur plusieurs postes, version portable, préversions et signature de l'exécutable : voir [DEPLOIEMENT.md](DEPLOIEMENT.md).

## Compilation locale

```powershell
.\build.ps1
```

Compile `Suite_TICE.spec` dans `Setup_exe\dist\Suite_TICE\`, puis génère dans `Setup_exe\Sortie_Setup\` le moteur Inno (`Suite_TICE_moteur_v<version>.exe`, Inno Setup 6 ou plus récent) et les deux installateurs graphiques : `Setup_Suite_TICE_v<version>.exe` (hors ligne, moteur embarqué) et `Suite_TICE_Installer.exe` (net-install). Ces derniers sont compilés par `installateur\compiler.py` avec le `csc.exe` du .NET Framework présent dans Windows. `.\build.ps1 -SansSetup` ne compile que l'application.

L'installateur met à jour une installation v4 sur place : il supprime les six anciens exécutables et conserve les données ainsi que `config_lobby.json`.

## Données

Par défaut, les données sont stockées dans le dossier d'installation (`%APPDATA%\Suite_TICE`) :

- `base_identifiants.enc` : la base chiffrée, et `Sauvegardes_Base\` : ses 30 dernières versions ;
- `Archives_CMIL\`, `Attestations_Reset\`, `Bons_de_Pret\`, `Rapports_Diagnostic\` ;
- `historique_imports.csv`, `historique_interventions.csv` (attestations), `suivi_interventions.csv` (page Interventions), `prets_materiel.csv`, `inventaire_materiel.csv`, `mouvements_inventaire.csv`, `journal_acces.csv`, `tampon_service.png` ;
- `signature_service.png` : la signature du Service Informatique apposée automatiquement sur les attestations et les bons de prêt (Paramètres, Signature des documents).

**Base partagée par toute l'équipe** : dans Paramètres, choisissez un dossier réseau commun (clé `dossier_donnees` de `config_lobby.json`). Chaque enregistrement relit le fichier puis l'écrit sous verrou (fichier `.verrou` créé à côté le temps de l'écriture) : deux postes qui enregistrent en même temps n'écrasent jamais la modification de l'autre. Un verrou abandonné par un poste éteint en pleine écriture est repris au bout d'une minute.

**Erreurs** : une erreur inattendue n'arrête pas l'application. Elle est notée dans `%LOCALAPPDATA%\Suite_TICE\erreurs.log` et une fenêtre propose « Copier le diagnostic » (aussi dans Paramètres, À propos).

## Sécurité

- La clé de chiffrement est dérivée du PIN par **PBKDF2-HMAC-SHA256** (600 000 itérations, sel aléatoire). Une base à l'ancien format est convertie automatiquement à la première ouverture.
- **Le PIN n'est jamais enregistré.** Après déverrouillage, seule la clé dérivée est gardée 8 h, chiffrée par Windows (DPAPI) dans `%LOCALAPPDATA%\Suite_TICE\session.bin`.
- La base se verrouille quand la session Windows est verrouillée (Win+L). L'option se désactive dans Paramètres, Sécurité.
- Après 3 erreurs de code PIN, un délai s'impose avant chaque nouvel essai : 30 s, puis 1 min, 2 min… jusqu'à 15 min. Le compteur est gardé sur le poste, même si l'application est relancée.
- Le journal des accès trace les affichages, copies, impressions, exports et suppressions d'identifiants, ainsi que les erreurs de PIN (Paramètres, Sécurité).
- Les exports CSV s'ouvrent depuis un dossier temporaire, comme les PDF d'impression : ils sont purgés au bout de 12 h. « Enregistrer une copie » reste possible, avec un avertissement. Le presse-papier est vidé 60 s après une copie.
- **Attention** : les fiches CMIL archivées et les exports CSV contiennent les mots de passe en clair. Protégez le dossier des données (droits NTFS) et utilisez « Nettoyer la base » en début d'année pour supprimer les archives devenues inutiles.
