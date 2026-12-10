# Installateur aux couleurs du Service Informatique (net-install et hors ligne)

## Pourquoi

L'installateur actuel est l'assistant standard d'Inno Setup (« Suivant > Suivant > Terminer »). Le but est une installation qui ressemble à celles d'Office ou de Chrome : une seule fenêtre aux couleurs du service, un bouton, une barre de progression. Le service veut aussi un **net-install**, un petit fichier qui installe toujours la dernière version, tout en gardant un **installateur hors ligne** pour les postes sans Internet.

## Objectifs

- Une fenêtre unique en trois étapes (maquette validée le 10/12/2026) :
  1. **Accueil** : logo, « Suite TICE », « Service Informatique, Lycée François 1er », la version, une phrase (« S'installe dans votre session, sans droits administrateur. Vos données sont conservées. »), le bouton « Installer » (ou « Mettre à jour » si une version est déjà installée), le lien « Options d'installation ».
  2. **En cours** : « Téléchargement… 64 % » avec la barre et « 62 Mo sur 97 Mo » (net-install uniquement), puis « Installation… » avec une barre animée sans pourcentage.
  3. **Terminé** : « C'est installé », « Ouvrir la Suite TICE », « Fermer ».
- Deux fichiers, la même fenêtre :
  - **net-install** (~200 Ko, nom fixe) : télécharge la dernière version sur GitHub ;
  - **hors ligne** (~100 Mo, `Setup_Suite_TICE_v<version>.exe`) : contient la Suite TICE.
- Options d'installation : dossier des données partagé, adresse du portail, raccourci sur le Bureau (coché par défaut).

## Non-objectifs

- Remplacer Inno Setup. Inno reste le moteur, lancé en mode invisible. Restent valables tels quels : la migration des installations administrateur, les raccourcis, l'entrée de désinstallation, `SetupMutex`, la relance `--apres-maj`.
- Une page de désinstallation personnalisée : la désinstallation reste celle d'Inno.
- La signature numérique de l'exécutable.

## Anti-objectifs (échec même si « ça marche »)

- Une demande d'autorisation Windows (UAC) au lancement.
- Une mise à jour automatique (postes en 5.4 / 5.4.1) ou un script de déploiement (`/VERYSILENT /DOSSIER=...`) qui ne fonctionne plus.
- Un net-install bloqué par le proxy du lycée.

## Contraintes

- Les postes en 5.4 et 5.4.1 téléchargent le **premier fichier `.exe`** de la version publiée et le lancent avec `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /CURRENTUSER`, après avoir vérifié son empreinte SHA-256.
- Windows demande automatiquement l'élévation (UAC) pour un exe sans manifeste dont le nom contient « setup » ou « install ». Le manifeste doit déclarer `asInvoker`.
- Aucun outil à installer en plus : il faut compiler sur le poste de développement et sur GitHub Actions (`windows-latest`).

## Approches envisagées

- **A. Habiller l'assistant Inno** (style moderne, images) : rapide, mais reste un assistant à plusieurs pages.
- **B. Petit programme C# (.NET Framework 4.8, présent dans Windows) qui pilote Inno en mode invisible** : retenue. Fenêtre libre, ~200 Ko, démarrage instantané, compatible avec tout l'existant.
- **C. Pages entièrement dessinées dans Inno** : long et fragile, résultat inférieur à B.
- Écarté aussi : un installateur en Python/Qt (~40 Mo, ce qui annule l'intérêt du net-install).

## Conception

### Un seul programme, deux versions

`installateur/Installateur.cs`, compilé avec le `csc.exe` du .NET Framework (C# 5, WinForms dessiné à la main avec GDI+ : dégradé #2563d6 → #18b4c8, bleu nuit #14275e, orange #f28c28, police Segoe UI). Le logo est un PNG embarqué (l'icône de 256 px).

- **net-install** : compilé sans charge utile.
- **hors ligne** : le même code, compilé avec l'installateur Inno embarqué comme ressource (`/resource:`). Le programme sait lequel il est en regardant si la ressource existe.

### Déroulement

1. Au lancement, il lit la version installée (clé de désinstallation `HKCU`, puis `HKLM` 32 et 64 bits) pour afficher « Installer » ou « Mettre à jour ».
2. net-install : il interroge `https://api.github.com/repos/mpatin27/Suite_TICE/releases/latest`, prend le fichier `Setup_Suite_TICE_v*.exe` et son empreinte, le télécharge avec le pourcentage, puis vérifie l'empreinte.
   Réseau : `HttpWebRequest` avec le proxy de Windows (`WebRequest.DefaultWebProxy`), l'identification automatique au proxy (`UseDefaultCredentials`) et TLS 1.2.
   En cas d'échec, il affiche un message en clair, comme dans l'application : proxy, délai, certificat.
3. hors ligne : il extrait l'installateur Inno embarqué dans un dossier temporaire.
4. Il lance Inno avec `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /CURRENTUSER /SANSRELANCE`, plus les options choisies. Il affiche « Installation… » jusqu'à la fin, puis l'étape Terminé. « Ouvrir la Suite TICE » lance l'exe installé.

### Mode silencieux (compatibilité)

Si on lui passe `/SILENT` ou `/VERYSILENT`, le programme n'affiche aucune fenêtre. Il récupère l'installateur Inno (embarqué ou téléchargé), lui transmet **tous** ses paramètres à l'identique, attend, puis renvoie son code de sortie. Mises à jour automatiques et scripts GPO continuent donc de fonctionner. Dans ce cas, la relance automatique reste celle d'Inno.

### Ce qui change dans Inno (`script_setup.iss`)

- `/SANSRELANCE` : quand c'est l'installateur graphique qui lance Inno, Inno ne relance pas l'application, puisque c'est le bouton « Ouvrir » qui s'en charge.
- `/BUREAU=0` : pas de raccourci sur le Bureau (option décochée).
- `/DOSSIER` et `/PORTAIL` existent déjà.

### Publication

- Chaque version contient trois fichiers, envoyés dans cet ordre :
  1. `Setup_Suite_TICE_v<version>.exe` (hors ligne, interface graphique et mode silencieux) ;
  2. `Installer_Suite_TICE.exe` (net-install, nom fixe) ;
  3. le zip portable.
- L'installateur Inno nu n'est plus publié : il est embarqué dans le fichier 1.
- Lien permanent du net-install : `https://github.com/mpatin27/Suite_TICE/releases/latest/download/Installer_Suite_TICE.exe`.
- La recherche de mise à jour de l'application (5.5 et suivantes) choisit le fichier par son nom (`Setup_Suite_TICE_v`) et non plus « le premier `.exe` ».
- `release.yml` compile l'installateur avec le `csc.exe` du runner, après Inno.

## Laissé au constructeur

- Les détails de dessin (rayons, espacements), dans l'esprit de la maquette.
- La gestion des erreurs : un écran d'erreur dans la même fenêtre, avec « Réessayer ».
- Les tests automatiques : compilation de l'installateur, et mode silencieux qui transmet bien ses paramètres (testable avec un faux Inno).
