"""Mises à jour : dernière version publiée sur GitHub (Releases), téléchargement vérifié puis installation."""
import hashlib
import json
import os
import re
import subprocess
import tempfile

from PyQt5.QtCore import QThread, pyqtSignal

from . import core
from .connexion import ErreurConnexion, lire_tout, ouvrir

DEPOT_DEFAUT = "mpatin27/Suite_TICE"
ENTETES = {"User-Agent": "Suite-TICE-maj", "Accept": "application/vnd.github+json"}


def depot():
    return (core.charger_config().get("depot_github") or DEPOT_DEFAUT).strip().strip("/")


def version_tuple(texte):
    """
    'v5.10.1' -> (5, 10, 1, 1, 0) ; 'v5.2-beta2' -> (5, 2, 0, 0, 2).
    Comparaison numérique, et une préversion passe avant la version finale du même numéro.
    """
    texte = (texte or "").strip().lstrip("vV")
    principal, _sep, pre = texte.partition("-")
    nums = [int(n) for n in re.findall(r"\d+", principal)[:3]]
    nums += [0] * (3 - len(nums))
    pre_num = re.findall(r"\d+", pre)
    return tuple(nums) + ((0, int(pre_num[0]) if pre_num else 0) if pre else (1, 0))


def canal_beta():
    return core.charger_config().get("canal") == "beta"


def plus_recente(distante, locale=core.VERSION):
    return version_tuple(distante) > version_tuple(locale)


class VerificationMaj(QThread):
    """Émet trouvee(info) si une version plus récente existe, sinon aucune(raison)."""
    trouvee = pyqtSignal(dict)
    aucune = pyqtSignal(str)

    def run(self):
        # Canal stable : dernière version finale. Canal bêta : la plus récente, préversions comprises.
        beta = canal_beta()
        url = f"https://api.github.com/repos/{depot()}/releases" + ("?per_page=15" if beta else "/latest")
        try:
            rel = json.loads(lire_tout(url, ENTETES, delai=10).decode("utf-8"))
        except ErreurConnexion as e:
            self.aucune.emit("Aucune version publiée" if e.code == 404 else f"GitHub injoignable : {e}")
            return
        except ValueError:
            self.aucune.emit("GitHub injoignable : réponse illisible (page de filtrage du réseau ?)")
            return
        if beta:
            publiees = [x for x in rel if not x.get("draft")]
            if not publiees:
                self.aucune.emit("Aucune version publiée")
                return
            rel = max(publiees, key=lambda x: version_tuple(x.get("tag_name", "")))
        tag = rel.get("tag_name", "")
        if not plus_recente(tag):
            self.aucune.emit(f"Version {core.VERSION} à jour")
            return
        actif = choisir_installateur(rel.get("assets", []))
        if not actif:
            self.aucune.emit(f"La version {tag} n'a pas d'installateur joint")
            return
        self.trouvee.emit({
            "version": tag.lstrip("vV"), "notes": rel.get("body") or "", "page": rel.get("html_url", ""),
            "preversion": bool(rel.get("prerelease")),
            "url": actif["browser_download_url"], "nom": actif["name"], "taille": actif.get("size", 0),
            "sha256": (actif.get("digest") or "").replace("sha256:", "").lower(),
        })


def choisir_installateur(assets):
    """Installateur hors ligne (Setup_Suite_TICE_v<version>.exe), jamais le net-install ;
    sinon le premier .exe (anciennes versions publiées)."""
    exe = [a for a in assets if a.get("name", "").lower().endswith(".exe")]
    return next((a for a in exe if a["name"].lower().startswith("setup_suite_tice_v")), exe[0] if exe else None)


class TelechargementMaj(QThread):
    progression = pyqtSignal(int)          # pourcentage
    termine = pyqtSignal(str, str)         # chemin, erreur ("" si ok)

    def __init__(self, info, parent=None):
        super().__init__(parent)
        self.info = info

    def run(self):
        dossier = tempfile.mkdtemp(prefix="suite_tice_maj_")
        chemin = os.path.join(dossier, core.nom_fichier_sur(os.path.splitext(self.info["nom"])[0]) + ".exe")
        h = hashlib.sha256()
        try:
            with ouvrir(self.info["url"], delai=30) as r, open(chemin, "wb") as f:
                total = r.taille or int(self.info.get("taille") or 0)
                lu = 0
                while True:
                    bloc = r.lire(256 * 1024)
                    if not bloc:
                        break
                    f.write(bloc)
                    h.update(bloc)
                    lu += len(bloc)
                    if total:
                        self.progression.emit(int(lu * 100 / total))
        except (ErreurConnexion, OSError) as e:
            self.termine.emit("", f"Téléchargement interrompu : {e}")
            return
        attendu = self.info.get("sha256")
        if attendu and h.hexdigest() != attendu:
            os.remove(chemin)
            self.termine.emit("", "Le fichier téléchargé ne correspond pas à l'empreinte publiée : installation annulée.")
            return
        self.termine.emit(chemin, "")


MUTEX_INSTALLATION = "SuiteTICE_Installation"     # SetupMutex de script_setup.iss


def lancer_installateur(chemin):
    """
    Installation sans aucune fenêtre ni demande d'autorisation (installation dans le profil, /CURRENTUSER) :
    l'installateur ferme la Suite TICE, la met à jour puis la relance.
    """
    subprocess.Popen([chemin, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/CURRENTUSER"],
                     close_fds=True, creationflags=0x00000008)  # DETACHED_PROCESS


def installation_en_cours():
    """Vrai tant que l'installateur de la Suite TICE tourne sur cette session."""
    import ctypes
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenMutexW.restype = ctypes.c_void_p
        h = k32.OpenMutexW(0x00100000, False, MUTEX_INSTALLATION)     # SYNCHRONIZE
    except (AttributeError, OSError):
        return False
    if h:
        k32.CloseHandle(ctypes.c_void_p(h))
        return True
    return False


def attendre_fin_installation(delai=90):
    """Attend que l'installateur ait fini (relance automatique après une mise à jour). Vrai s'il a fini."""
    import time
    fin = time.time() + delai
    while installation_en_cours():
        if time.time() > fin:
            return False
        time.sleep(0.25)
    return True
