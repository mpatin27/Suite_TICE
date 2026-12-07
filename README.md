# Suite TICE — Lycée François 1er

Outils Windows du service informatique (Python 3 / PyQt5), réunis dans une seule application : `Suite_TICE.exe`.

| Page | Rôle |
|---|---|
| Accueil | Tableau de bord : comptes, prêts en cours, prêts à relancer, activité récente |
| Base ACL | Base chiffrée des comptes : import des PDF CMIL avec aperçu, impressions, exports, nettoyage de fin d'année |
| Fiche utilisateur | Identifiants, documents, interventions et prêts d'une personne |
| Attestations | Attestations de réinitialisation de mot de passe |
| Prêts de matériel | Prêts avec date de retour facultative, bons de prêt, inventaire du matériel prêtable |
| Diagnostic PC | Matériel du poste, tests réseau, rapport PDF |
| Statistiques | Bilan par année scolaire : attestations et prêts par mois, classes, matériel |
| Paramètres | Dossier des données, portail, code PIN, journal des accès, apparence, mises à jour |

`Ctrl+K` ouvre la recherche globale (comptes, prêts, attestations, actions) depuis n'importe quelle page.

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
  reseau.py        tests réseau du diagnostic
  mises_a_jour.py  vérification et téléchargement des nouvelles versions (GitHub Releases)
  barre_titre.py   barre de titre Windows aux couleurs de l'application (Windows 11)
  pages/           une page par outil
  ressources/      modèles HTML des attestations, icône
tests/             tests sans interface, lancés par GitHub Actions
```

## Développement

```powershell
py -3 -m pip install -r requirements.txt pytest
py -3 suite\main.py
py -3 -m pytest tests
```

En développement, les données sont écrites dans `donnees_dev\` (ignoré par git).

## Publier une nouvelle version

1. Modifier `VERSION` dans `suite\core.py` (par exemple `5.2`) et pousser sur `main`.
2. Créer l'étiquette correspondante et la pousser :

   ```powershell
   git tag v5.2
   git push origin v5.2
   ```

3. GitHub Actions (`.github/workflows/release.yml`) lance les tests, compile l'application, génère l'installateur et le publie dans les Releases. L'étiquette doit correspondre à `VERSION`, sinon la publication s'arrête.
4. Au démarrage suivant, chaque poste voit « Version 5.2 disponible » dans la barre latérale. L'installateur est téléchargé, son empreinte SHA-256 est comparée à celle publiée par GitHub, puis il s'exécute en mode silencieux et relance l'application.

Le dépôt doit être **public** pour que les postes consultent les versions sans jeton d'accès. Un autre dépôt peut être indiqué avec la clé `depot_github` de `config_lobby.json`.

## Compilation locale

```powershell
.\build.ps1
```

Compile `Suite_TICE.spec` dans `Setup_exe\dist\Suite_TICE\`, puis génère `Setup_exe\Sortie_Setup\Setup_Suite_TICE_v<version>.exe` avec Inno Setup 6 ou plus récent. `.\build.ps1 -SansSetup` ne compile que l'application.

L'installateur met à jour une installation v4 sur place : il supprime les six anciens exécutables et conserve les données ainsi que `config_lobby.json`.

## Données

Par défaut, les données sont stockées dans le dossier d'installation (`%APPDATA%\Suite_TICE`) :

- `base_identifiants.enc` : la base chiffrée, et `Sauvegardes_Base\` : ses 30 dernières versions ;
- `Archives_CMIL\`, `Attestations_Reset\`, `Bons_de_Pret\`, `Rapports_Diagnostic\` ;
- `historique_imports.csv`, `historique_interventions.csv`, `prets_materiel.csv`, `inventaire_materiel.csv`, `journal_acces.csv`.

**Base partagée par toute l'équipe** : dans Paramètres, choisissez un dossier réseau commun (clé `dossier_donnees` de `config_lobby.json`).

## Sécurité

- La clé de chiffrement est dérivée du PIN par **PBKDF2-HMAC-SHA256** (600 000 itérations, sel aléatoire). Une base à l'ancien format est convertie automatiquement à la première ouverture.
- **Le PIN n'est jamais enregistré.** Après déverrouillage, seule la clé dérivée est gardée 8 h, chiffrée par Windows (DPAPI) dans `%LOCALAPPDATA%\Suite_TICE\session.bin`.
- Le journal des accès trace les affichages, copies, impressions, exports et suppressions d'identifiants (Paramètres, Sécurité).
- Les PDF d'impression temporaires sont purgés au bout de 12 h ; le presse-papier est vidé 60 s après une copie.
- **Attention** : les fiches CMIL archivées et les exports CSV contiennent les mots de passe en clair. Protégez le dossier des données (droits NTFS) et utilisez « Nettoyer la base » en début d'année pour supprimer les archives devenues inutiles.
