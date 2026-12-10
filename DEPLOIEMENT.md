# Déployer la Suite TICE

Trois fichiers sont joints à chaque version dans les Releases du dépôt GitHub.

| Fichier | Taille | Usage | Mises à jour |
|---|---|---|---|
| `Suite_TICE_Installer.exe` (net-install) | ~200 Ko | Installe toujours la dernière version, téléchargée sur GitHub | Automatiques |
| `Setup_Suite_TICE_v<version>.exe` (hors ligne) | ~100 Mo | Poste sans Internet, ou déploiement par script | Automatiques |
| `Suite_TICE_v<version>_portable.zip` | ~140 Mo | Clé USB, poste sans droits d'installation | Manuelles, depuis la page GitHub |

Le net-install garde le même nom d'une version à l'autre. Lien permanent vers la dernière version :
`https://github.com/mpatin27/Suite_TICE/releases/latest/download/Suite_TICE_Installer.exe`

Les deux installateurs ouvrent la même fenêtre aux couleurs du service (« Installer », barre de progression, « Ouvrir la Suite TICE »). Ils ne demandent jamais de droits administrateur. « Options d'installation » permet de choisir le dossier des données partagé, l'adresse du portail et le raccourci sur le Bureau. Le net-install passe par le proxy de Windows, avec la même identification que le navigateur.

## Installation silencieuse (GPO, WAPT, script de connexion)

L'application s'installe dans le profil de l'utilisateur (`%APPDATA%\Suite_TICE`). Le script doit donc tourner **à l'ouverture de session de l'utilisateur**, pas au démarrage de l'ordinateur : un script de démarrage s'exécute sous le compte système et installerait l'application dans le profil système.

Depuis la 5.4, l'installateur ne demande jamais de droits administrateur (aucune fenêtre d'autorisation Windows) : `/CURRENTUSER` reste accepté mais n'est plus nécessaire.


```powershell
\\serveur\deploiement\Setup_Suite_TICE_v5.2.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER /DOSSIER="\\serveur\partage\Suite_TICE" /PORTAIL="https://portail.exemple.fr"
```

| Paramètre | Effet |
|---|---|
| `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART` | Aucune fenêtre, aucun redémarrage |
| `/CURRENTUSER` | Facultatif depuis la 5.4 : l'installation se fait toujours sans élévation |
| `/DOSSIER="..."` | Dossier des données partagé, écrit dans `config_lobby.json` |
| `/PORTAIL="..."` | Adresse du portail des interventions |
| `/BUREAU=0` | Pas de raccourci sur le Bureau |

Lancé avec `/SILENT` ou `/VERYSILENT`, l'installateur n'affiche aucune fenêtre et transmet ses paramètres tels quels au moteur d'installation (Inno Setup). Les scripts existants restent donc valables. Le net-install accepte les mêmes paramètres ; en cas d'erreur réseau, il la note dans `%TEMP%\SuiteTICE_installateur.log`.

Pour un déploiement par script, utilisez l'installateur hors ligne, déposé sur un partage : GitHub limite les requêtes anonymes à 60 requêtes par heure et par adresse IP, et tous les postes du lycée sortent sur Internet avec la même adresse. Au-delà, le net-install échoue (« accès refusé »).

Avec `/DOSSIER` ou `/PORTAIL`, seules les valeurs fournies remplacent celles de `config_lobby.json`, au prochain démarrage de l'application ; les autres réglages (thème, etc.) sont conservés et l'assistant de premier lancement est désactivé.

Pour ne pas réinstaller à chaque connexion, testez d'abord la présence de l'exécutable :

```powershell
if (-not (Test-Path "$env:APPDATA\Suite_TICE\Suite_TICE.exe")) { & "\\serveur\deploiement\Setup_Suite_TICE_v5.2.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER }
```

Ensuite, chaque poste se met à jour seul depuis GitHub.

### Mises à jour automatiques

Quand l'utilisateur accepte une mise à jour, l'application télécharge l'installateur, vérifie son empreinte, se ferme, s'installe sans aucune fenêtre ni demande d'autorisation, puis se rouvre seule, au bout d'une minute environ. Si l'utilisateur relance l'application pendant ce temps, un message lui indique qu'elle va se rouvrir.

Les raccourcis du Bureau et du menu Démarrer sont réécrits sur place : ils gardent leur position, et l'icône épinglée dans la barre des tâches reste la même. Un raccourci du Bureau supprimé par l'utilisateur n'est pas recréé.

Les postes installés avant la 5.4 l'ont été en mode administrateur : leur entrée dans « Applications installées » et leur raccourci du menu Démarrer sont conservés tels quels, sans doublon (la version affichée dans « Applications installées » reste alors celle de l'installation d'origine). La désinstallation depuis cette entrée demande toujours les droits administrateur.

La recherche et le téléchargement passent par la connexion réseau de Windows, comme le navigateur : proxy des paramètres Windows ou script de configuration automatique, identification automatique au proxy avec la session Windows, certificats de l'établissement. En cas d'échec, le message indique la cause (proxy qui demande une identification, délai dépassé, certificat refusé…).

## Version portable

1. Décompressez `Suite_TICE_v<version>_portable.zip` sur la clé USB ou dans un dossier.
2. Lancez `Suite_TICE.exe`.

Le fichier `portable.txt` présent à côté de l'exe active ce mode : les données vont dans le sous-dossier `Donnees`, les réglages (taille de fenêtre, colonnes) dans `reglages.ini`, et rien n'est écrit dans le registre. Les mises à jour ne s'installent pas seules : l'application ouvre la page GitHub, et il suffit de remplacer les fichiers en gardant `Donnees` et `reglages.ini`.

La session de déverrouillage (8 heures) reste liée au compte Windows du poste : sur un autre ordinateur, le code PIN est redemandé.

## Préversions (canal bêta)

Pour tester une version sur un poste avant de la proposer à tous :

1. Passez `VERSION` à `5.3-beta1` dans `suite/core.py`, puis poussez.
2. Créez l'étiquette et poussez-la :

   ```powershell
   git tag -a v5.3-beta1 -m "Ce qui change dans cette préversion"
   ```

   ```powershell
   git push origin v5.3-beta1
   ```

3. GitHub la publie en tant que préversion. Seuls les postes où « Recevoir aussi les préversions » est coché (Paramètres, À propos) la voient.
4. Une fois validée, publiez `v5.3` : tous les postes la reçoivent, y compris ceux en bêta.

## Notes de version

Le message de l'étiquette annotée devient le texte affiché dans la fenêtre de mise à jour :

```powershell
git tag -a v5.2 -m "Interventions, prêts par douchette, raccourcis clavier"
```

Le texte accepte le Markdown (listes avec `-`, gras avec `**`).

## Signature de l'exécutable (facultatif)

Sans signature, Windows SmartScreen peut afficher « Windows a protégé votre ordinateur » au premier lancement de l'installateur. La publication sait signer l'application et l'installateur avec **Azure Artifact Signing** (ex-Trusted Signing), un service Microsoft payant à l'abonnement mensuel. L'éligibilité dépend du pays et du type de compte (organisation ou particulier) : vérifiez-la sur la page du service avant de souscrire.

Une fois le compte et le profil de certificat créés dans Azure, avec une inscription d'application qui a le rôle « Artifact Signing Certificate Profile Signer » :

1. Dans le dépôt GitHub, Settings, Secrets and variables, Actions, onglet **Secrets** : `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`.
2. Onglet **Variables** :

   | Variable | Valeur |
   |---|---|
   | `SIGNATURE_AZURE` | `oui` |
   | `SIGNATURE_ENDPOINT` | Point de terminaison de la région du compte, par exemple `https://weu.codesigning.azure.net/` |
   | `SIGNATURE_COMPTE` | Nom du compte Artifact Signing |
   | `SIGNATURE_PROFIL` | Nom du profil de certificat |

Tant que `SIGNATURE_AZURE` ne vaut pas `oui`, la publication ne signe rien et fonctionne comme avant.
