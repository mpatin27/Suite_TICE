"""
Cœur de la Suite TICE (sans interface) :
chemins, configuration, chiffrement de la base, session, fichiers CSV et données métier.
"""
import os
import sys
import io
import re
import csv
import json
import time
import html
import base64
import ctypes
import shutil
import hashlib
import secrets
import tempfile
import unicodedata
from contextlib import contextmanager
from datetime import datetime

from cryptography.fernet import Fernet, InvalidToken

VERSION = "5.6.1-beta1"
APP_NAME = "Suite_TICE"

__all__ = ["InvalidToken"]


# ---------------------------------------------------------------------------
# Chemins et configuration
# ---------------------------------------------------------------------------

def est_compile():
    return getattr(sys, "frozen", False)


def get_projet_dir():
    """Racine du projet en développement (parent du dossier suite/)."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_install_dir():
    if est_compile():
        return os.path.dirname(sys.executable)
    return get_projet_dir()


def ressource(nom):
    """Fichier embarqué (modèles HTML, icône)."""
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, "ressources", nom)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ressources", nom)


def fichier_config():
    return os.path.join(get_install_dir(), "config_lobby.json")


def charger_config():
    appliquer_config_deploiement()
    try:
        with open(fichier_config(), "r", encoding="utf-8-sig") as f:
            cfg = json.load(f)
            if isinstance(cfg, dict):
                return cfg
    except (OSError, ValueError):
        pass
    return {}


def appliquer_config_deploiement():
    """Réglages laissés par l'installateur (/DOSSIER, /PORTAIL, options de la fenêtre d'installation) :
    seules les valeurs fournies remplacent celles de config_lobby.json, les autres réglages sont conservés."""
    chemin = os.path.join(get_install_dir(), "config_deploiement.json")
    if not os.path.exists(chemin):
        return
    try:
        with open(chemin, "r", encoding="utf-8-sig") as f:
            fournis = json.load(f)
        cfg = {}
        try:
            with open(fichier_config(), "r", encoding="utf-8-sig") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            pass
        if isinstance(fournis, dict) and isinstance(cfg, dict):
            cfg.update(fournis)
            sauvegarder_config(cfg)
        os.remove(chemin)
    except (OSError, ValueError):
        pass


def sauvegarder_config(config):
    ecrire_atomique(fichier_config(), json.dumps(config, ensure_ascii=False, indent=2).encode("utf-8"))


def est_portable():
    """Version portable (zip) : un fichier portable.txt à côté de l'exe ; tout reste dans ce dossier."""
    return est_compile() and os.path.exists(os.path.join(get_install_dir(), "portable.txt"))


def dossier_donnees_defaut():
    if est_portable():
        return os.path.join(get_install_dir(), "Donnees")
    if est_compile():
        return get_install_dir()
    return os.path.join(get_projet_dir(), "donnees_dev")


class Chemins:
    """
    Emplacements des données. Recalculés par recharger() quand le dossier
    des données change dans les paramètres.
    """

    def __init__(self):
        local = os.path.join(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(), APP_NAME)
        self.local = local
        self.session = os.path.join(local, "session.bin")
        self.impressions = os.path.join(local, "impressions")
        self.ancienne_session = os.path.join(tempfile.gettempdir(), "tice_session.dat")
        self.essais_pin = os.path.join(local, "essais_pin.json")
        self.recharger()

    def recharger(self, racine=None):
        if racine is None:
            perso = (charger_config().get("dossier_donnees") or "").strip()
            perso = os.path.expandvars(os.path.expanduser(perso)) if perso else ""
            racine = perso if perso and os.path.isdir(perso) else dossier_donnees_defaut()
        os.makedirs(racine, exist_ok=True)
        self.racine = racine
        self.db = os.path.join(racine, "base_identifiants.enc")
        self.sauvegardes = os.path.join(racine, "Sauvegardes_Base")
        self.archives = os.path.join(racine, "Archives_CMIL")
        self.attestations = os.path.join(racine, "Attestations_Reset")
        self.bons = os.path.join(racine, "Bons_de_Pret")
        self.hist_imports = os.path.join(racine, "historique_imports.csv")
        self.hist_interventions = os.path.join(racine, "historique_interventions.csv")
        self.prets = os.path.join(racine, "prets_materiel.csv")
        self.inventaire = os.path.join(racine, "inventaire_materiel.csv")
        self.mouvements = os.path.join(racine, "mouvements_inventaire.csv")
        self.journal = os.path.join(racine, "journal_acces.csv")
        self.rapports = os.path.join(racine, "Rapports_Diagnostic")
        self.tickets = os.path.join(racine, "suivi_interventions.csv")
        self.signature = os.path.join(racine, "signature_service.png")   # apposée sur les documents
        self.tampon = os.path.join(racine, "tampon_service.png")         # apposé par-dessus la signature


P = None          # créé en fin de module, quand toutes les fonctions (dont ecrire_atomique) sont définies

DUREE_SESSION_HEURES = 8
LONGUEUR_MIN_PIN = 6
ESSAIS_PIN_LIBRES = 3          # erreurs tolérées avant d'imposer un délai
DELAI_PIN_MAX = 15 * 60        # secondes


# ---- Erreurs de PIN : délai croissant, mémorisé sur le poste (survit à un redémarrage) ----

def _lire_essais():
    try:
        with open(P.essais_pin, "r", encoding="utf-8") as f:
            d = json.load(f)
        return int(d.get("echecs", 0)), float(d.get("dernier", 0))
    except (OSError, ValueError, TypeError, AttributeError):
        return 0, 0.0


def delai_pin(echecs):
    """Délai imposé après `echecs` erreurs : 30 s, 1 min, 2 min… jusqu'à 15 min."""
    if echecs < ESSAIS_PIN_LIBRES:
        return 0
    return min(30 * 2 ** (echecs - ESSAIS_PIN_LIBRES), DELAI_PIN_MAX)


def attente_pin(maintenant=None):
    """Secondes à attendre avant le prochain essai (0 si libre)."""
    echecs, dernier = _lire_essais()
    reste = dernier + delai_pin(echecs) - (maintenant or time.time())
    return max(0, int(reste + 0.999))


def echec_pin():
    echecs, _d = _lire_essais()
    try:
        assurer_dossier(P.local)
        ecrire_atomique(P.essais_pin, json.dumps({"echecs": echecs + 1, "dernier": time.time()}).encode())
    except OSError:
        pass
    return echecs + 1


def reussite_pin():
    try:
        os.remove(P.essais_pin)
    except OSError:
        pass


def assurer_dossier(chemin):
    os.makedirs(chemin, exist_ok=True)
    return chemin


# ---------------------------------------------------------------------------
# Fichiers
# ---------------------------------------------------------------------------

class FichierOccupe(OSError):
    """Un autre poste enregistre le même fichier et n'a pas rendu la main à temps."""


ATTENTE_VERROU = 8.0       # secondes d'attente maximale d'un verrou tenu par un autre poste
VERROU_PERIME = 60.0       # un verrou plus vieux vient d'un poste arrêté en cours d'écriture
_verrous_tenus = {}        # chemin -> profondeur (le même processus peut reprendre son verrou)


@contextmanager
def verrou(chemin, attente=ATTENTE_VERROU, perime=VERROU_PERIME):
    """
    Accès exclusif à un fichier partagé entre plusieurs postes : un fichier « .verrou » est créé
    à côté (création exclusive, sûre aussi sur un partage réseau) le temps de lire, modifier et réécrire.
    """
    cle = os.path.normcase(os.path.abspath(chemin))
    if _verrous_tenus.get(cle):
        _verrous_tenus[cle] += 1
        try:
            yield
        finally:
            _verrous_tenus[cle] -= 1
        return
    fichier = chemin + ".verrou"
    os.makedirs(os.path.dirname(os.path.abspath(fichier)), exist_ok=True)
    limite = time.monotonic() + attente
    while True:
        try:
            fd = os.open(fichier, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(fichier) > perime:
                    os.remove(fichier)
                    continue
            except OSError:
                pass
            if time.monotonic() > limite:
                raise FichierOccupe(f"« {os.path.basename(chemin)} » est en cours d'enregistrement par {_proprietaire(fichier)}. "
                                    "Réessayez dans quelques secondes.")
            time.sleep(0.1)
    try:
        os.write(fd, f"{os.environ.get('COMPUTERNAME', '')};{os.environ.get('USERNAME', '')};{datetime.now():%d/%m/%Y %H:%M:%S}"
                 .encode("utf-8"))
    finally:
        os.close(fd)
    _verrous_tenus[cle] = 1
    try:
        yield
    finally:
        _verrous_tenus.pop(cle, None)
        try:
            os.remove(fichier)
        except OSError:
            pass


def _proprietaire(fichier):
    try:
        with open(fichier, "r", encoding="utf-8") as f:
            poste, utilisateur = (f.read().split(";") + ["", ""])[:2]
        return f"le poste {poste}" + (f" ({utilisateur})" if utilisateur else "") if poste else "un autre poste"
    except OSError:
        return "un autre poste"


# ---- Surveillance des fichiers partagés : voir ce qu'un autre poste vient d'enregistrer ----

FICHIERS_SURVEILLES = {
    "base": ("db",),
    "prets": ("prets", "inventaire", "mouvements"),
    "interventions": ("tickets",),
    "historique": ("hist_interventions", "hist_imports"),
    "documents": ("signature", "tampon"),
}
_ecrits_ici = {}          # chemin -> état laissé par la dernière écriture de ce poste


def _cle_fichier(chemin):
    return os.path.normcase(os.path.abspath(chemin))


def _etat_fichier(chemin):
    try:
        st = os.stat(chemin)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _noter_ecriture(chemin):
    _ecrits_ici[_cle_fichier(chemin)] = _etat_fichier(chemin)


def supprimer_fichier(chemin):
    """Supprime un fichier partagé en notant que la suppression vient de ce poste."""
    try:
        os.remove(chemin)
    finally:
        _noter_ecriture(chemin)


def etat_fichiers():
    """{chemin: (groupe, état)} des fichiers partagés : seule la date et la taille sont lues."""
    res = {}
    for groupe, attributs in FICHIERS_SURVEILLES.items():
        for attr in attributs:
            chemin = getattr(P, attr)
            res[_cle_fichier(chemin)] = (groupe, _etat_fichier(chemin))
    return res


def changements(avant, apres):
    """(groupes modifiés, au moins un par un autre poste). Rien si les chemins ont changé (autre dossier)."""
    if set(avant) != set(apres):
        return set(), False
    groupes, externe = set(), False
    for chemin, (groupe, etat) in apres.items():
        if avant[chemin][1] != etat:
            groupes.add(groupe)
            if _ecrits_ici.get(chemin, "?") != etat:
                externe = True
    return groupes, externe


def ecrire_atomique(chemin, donnees: bytes):
    """Écrit dans un fichier temporaire puis remplace : jamais de fichier à moitié écrit."""
    dossier = os.path.dirname(os.path.abspath(chemin))
    os.makedirs(dossier, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=dossier)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(donnees)
            f.flush()
            os.fsync(f.fileno())
        # Un autre poste peut être en train de lire le fichier : Windows refuse alors le remplacement un instant
        for essai in range(20):
            try:
                os.replace(tmp, chemin)
                _noter_ecriture(chemin)
                break
            except PermissionError:
                if essai == 19:
                    raise
                time.sleep(0.1)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def fichier_impression(nom):
    """PDF temporaire d'impression (contient des mots de passe : purgé automatiquement)."""
    assurer_dossier(P.impressions)
    return os.path.join(P.impressions, f"{datetime.now():%Y%m%d_%H%M%S}_{nom}")


def purger_impressions(age_max_heures=12):
    if not os.path.isdir(P.impressions):
        return
    limite = time.time() - age_max_heures * 3600
    for f in os.listdir(P.impressions):
        chemin = os.path.join(P.impressions, f)
        try:
            if os.path.isfile(chemin) and os.path.getmtime(chemin) < limite:
                os.remove(chemin)
        except OSError:
            pass  # encore ouvert dans le lecteur PDF


def ouvrir_fichier(chemin):
    if hasattr(os, "startfile"):
        os.startfile(chemin)


def montrer_dans_explorateur(chemin):
    import subprocess
    subprocess.Popen(["explorer", "/select,", os.path.normpath(chemin)])


def lire_csv(chemin):
    """Lignes d'un CSV « ; » sans l'en-tête. Liste vide si absent."""
    if not os.path.exists(chemin):
        return []
    with open(chemin, "r", encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.reader(f, delimiter=";"))
    return [l for l in lignes[1:] if l]


def ajouter_ligne_csv(chemin, entete, ligne):
    with verrou(chemin):
        nouveau = not os.path.exists(chemin)
        with open(chemin, "a", newline="", encoding="utf-8-sig" if nouveau else "utf-8") as f:
            w = csv.writer(f, delimiter=";")
            if nouveau:
                w.writerow(entete)
            w.writerow(ligne)
        _noter_ecriture(chemin)


def ecrire_csv(chemin, entete, lignes):
    tampon = io.StringIO(newline="")
    w = csv.writer(tampon, delimiter=";")
    w.writerow(entete)
    w.writerows(lignes)
    with verrou(chemin):
        ecrire_atomique(chemin, tampon.getvalue().encode("utf-8-sig"))


def modifier_csv(chemin, entete, operation):
    """Relit, modifie et réécrit un CSV sous verrou : la modification d'un autre poste n'est jamais écrasée."""
    with verrou(chemin):
        lignes = lire_csv(chemin)
        resultat = operation(lignes)
        ecrire_csv(chemin, entete, lignes)
    return resultat


# ---------------------------------------------------------------------------
# Texte
# ---------------------------------------------------------------------------

def esc(texte):
    return html.escape(str(texte if texte is not None else ""), quote=True)


def sans_accents(texte):
    return "".join(c for c in unicodedata.normalize("NFD", texte or "") if unicodedata.category(c) != "Mn")


def nb(n, singulier, pluriel=None):
    """« 1 compte », « 3 comptes » : accorde le libellé au nombre."""
    return f"{n} {singulier if n <= 1 else (pluriel or singulier + 's')}"


def nom_fichier_sur(texte):
    return re.sub(r"[^a-zA-Z0-9]", "_", sans_accents(texte))


def normaliser_nom(texte):
    return " ".join(sans_accents(texte).split()).casefold()


def initiales(nom):
    mots = [m for m in re.split(r"[\s\-]+", nom or "") if m]
    if not mots:
        return "?"
    if len(mots) == 1:
        return mots[0][:2].upper()
    return (mots[0][0] + mots[-1][0]).upper()


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def date_longue(d=None):
    d = d or datetime.now()
    return f"{JOURS[d.weekday()].capitalize()} {d.day} {MOIS[d.month - 1]} {d.year}"


def parse_date(texte):
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(texte.strip(), fmt)
        except (ValueError, AttributeError):
            continue
    return None


# ---------------------------------------------------------------------------
# Chiffrement de la base
# ---------------------------------------------------------------------------
# v2 : b"TICE2\n" + sel(base64) + b"\n" + jeton Fernet ; clé = PBKDF2-HMAC-SHA256(PIN, sel, 600 000)
# v1 (ancien) : jeton Fernet seul ; clé = SHA-256(PIN) sans sel

MAGIC_V2 = b"TICE2\n"
ITERATIONS_PBKDF2 = 600_000


def _cle_v1(pin):
    return base64.urlsafe_b64encode(hashlib.sha256(pin.encode()).digest())


def _cle_v2(pin, sel):
    return base64.urlsafe_b64encode(hashlib.pbkdf2_hmac("sha256", pin.encode(), sel, ITERATIONS_PBKDF2, dklen=32))


def _lire_fichier_base():
    with open(P.db, "rb") as f:
        contenu = f.read()
    if contenu.startswith(MAGIC_V2):
        sel_b64, _, jeton = contenu[len(MAGIC_V2):].partition(b"\n")
        return 2, base64.b64decode(sel_b64), jeton.strip()
    return 1, None, contenu.strip()


class Coffre:
    """Clé de déchiffrement déverrouillée."""

    def __init__(self, cle, version, sel):
        self.cle = cle
        self.version = version
        self.sel = sel
        self.fernet = Fernet(cle)

    @classmethod
    def depuis_pin(cls, pin):
        """Lève InvalidToken si le PIN est faux."""
        version, sel, jeton = _lire_fichier_base()
        coffre = cls(_cle_v2(pin, sel) if version == 2 else _cle_v1(pin), version, sel)
        coffre.fernet.decrypt(jeton)
        return coffre

    @classmethod
    def nouveau(cls, pin):
        sel = secrets.token_bytes(16)
        return cls(_cle_v2(pin, sel), 2, sel)

    def lire(self):
        version, sel, jeton = _lire_fichier_base()
        if version != self.version or (version == 2 and sel != self.sel):
            raise InvalidToken()
        return json.loads(self.fernet.decrypt(jeton).decode("utf-8"))

    def ecrire(self, comptes):
        if self.version != 2:
            raise RuntimeError("Migrer la base au format v2 avant d'écrire.")
        donnees = json.dumps(comptes, ensure_ascii=False).encode("utf-8")
        with verrou(P.db):
            sauvegarder_copie_base()
            ecrire_atomique(P.db, MAGIC_V2 + base64.b64encode(self.sel) + b"\n" + self.fernet.encrypt(donnees))


def sauvegarder_copie_base(nb_max=30):
    if not os.path.exists(P.db):
        return
    assurer_dossier(P.sauvegardes)
    shutil.copy2(P.db, os.path.join(P.sauvegardes, f"base_identifiants_{datetime.now():%Y%m%d_%H%M%S_%f}.enc"))
    copies = sorted(f for f in os.listdir(P.sauvegardes) if f.endswith(".enc"))
    for ancien in copies[:-nb_max]:
        try:
            os.remove(os.path.join(P.sauvegardes, ancien))
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Session (DPAPI) : la clé dérivée, jamais le PIN, chiffrée par le compte Windows
# ---------------------------------------------------------------------------

class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(donnees):
    tampon = ctypes.create_string_buffer(donnees, len(donnees))
    return _DATA_BLOB(len(donnees), ctypes.cast(tampon, ctypes.POINTER(ctypes.c_char))), tampon


def _dpapi(donnees: bytes, proteger: bool):
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    entree, _t1 = _blob(donnees)
    entropie, _t2 = _blob(b"Suite_TICE/session")
    sortie = _DATA_BLOB()
    if proteger:
        ok = crypt32.CryptProtectData(ctypes.byref(entree), ctypes.c_wchar_p("Suite TICE"), ctypes.byref(entropie),
                                      None, None, 0x01, ctypes.byref(sortie))
    else:
        ok = crypt32.CryptUnprotectData(ctypes.byref(entree), None, ctypes.byref(entropie),
                                        None, None, 0x01, ctypes.byref(sortie))
    if not ok:
        raise OSError("DPAPI a échoué")
    try:
        return ctypes.string_at(sortie.pbData, sortie.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(sortie.pbData, ctypes.c_void_p))


def supprimer_ancienne_session():
    try:
        os.remove(P.ancienne_session)
    except OSError:
        pass


def enregistrer_session(coffre):
    try:
        charge = json.dumps({
            "cle": coffre.cle.decode(),
            "version": coffre.version,
            "sel": base64.b64encode(coffre.sel).decode() if coffre.sel else None,
            "base": os.path.abspath(P.db),
            "expire": time.time() + DUREE_SESSION_HEURES * 3600,
        }).encode()
        ecrire_atomique(P.session, _dpapi(charge, True))
    except Exception:
        pass


def charger_session():
    """(coffre, expiration) ou (None, None)."""
    try:
        with open(P.session, "rb") as f:
            charge = json.loads(_dpapi(f.read(), False).decode())
        if charge.get("expire", 0) < time.time() or charge.get("base") != os.path.abspath(P.db):
            fermer_session()
            return None, None
        sel = base64.b64decode(charge["sel"]) if charge.get("sel") else None
        coffre = Coffre(charge["cle"].encode(), charge["version"], sel)
        coffre.lire()
        return coffre, charge["expire"]
    except Exception:
        return None, None


def fermer_session():
    try:
        os.remove(P.session)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Import des PDF CMIL
# ---------------------------------------------------------------------------

def analyser_pdf_cmil(doc, nom_archive):
    """Extrait les comptes d'un PDF CMIL ouvert avec PyMuPDF."""
    comptes = []
    for num_page, page in enumerate(doc):
        for bloc in page.get_text().split("Compte utilisateur Grand EST"):
            if not bloc.strip():
                continue
            lignes = [l.strip() for l in bloc.split("\n") if l.strip()]
            if "Compte Élève" in bloc:
                type_compte = "Élève"
            elif "Compte Enseignant" in bloc:
                type_compte = "Enseignant"
            else:
                type_compte = "Personnel"
            classe, nom, login, mdp = "-", "Inconnu", "", ""
            m = re.search(r"Classe\s*:\s*(.+)", bloc)
            if m:
                classe = m.group(1).strip()
            m = re.search(r"Login ACL\s*:\s*([^\s]+)", bloc)
            if m:
                login = m.group(1).strip()
            m = re.search(r"Mot de passe\s*:\s*(.*)", bloc)
            if m:
                brut = m.group(1).strip()
                mdp = "" if not brut or brut.startswith("Sert à") else brut
            for i, ligne in enumerate(lignes):
                if type_compte == "Élève" and "Classe" in ligne and i + 1 < len(lignes):
                    nom = lignes[i + 1]
                    break
                if type_compte != "Élève" and ligne in ("Compte Enseignant", "Compte Personnel",
                                                        "Compte Personnel rattaché à une collectivité") and i + 1 < len(lignes):
                    nom = lignes[i + 1]
                    break
            if nom == "Vos identifiants de connexion sont :":
                nom = "Nom introuvable"
            comptes.append({"nom": nom, "type": type_compte, "classe": classe, "login": login,
                            "mdp": mdp, "archive": nom_archive, "page": num_page})
    return comptes


NOMS_INVALIDES = ("Inconnu", "Nom introuvable")


def comparer_import(existants, nouveaux):
    """
    Prépare l'aperçu d'un import CMIL sans rien modifier.
    Retourne un dict : ajouts, modifs [(ancien, nouveau, [champs])], identiques, ignores,
    absents (comptes de la base appartenant à un groupe présent dans le PDF mais absents du PDF).
    Un groupe = (type, classe) : un PDF d'une seule classe ne propose donc que les absents de cette classe.
    """
    index = {c["login"]: c for c in existants if c.get("login")}
    vus, groupes = set(), set()
    res = {"ajouts": [], "modifs": [], "identiques": 0, "ignores": [], "absents": []}
    for cpt in nouveaux:
        if not cpt["login"]:
            if cpt["nom"] not in NOMS_INVALIDES:
                res["ignores"].append(cpt["nom"])
            continue
        if cpt["login"] in vus:
            continue
        vus.add(cpt["login"])
        groupes.add((cpt["type"], cpt["classe"]))
        ancien = index.get(cpt["login"])
        if ancien is None:
            res["ajouts"].append(cpt)
            continue
        champs = [k for k in ("nom", "type", "classe", "mdp")
                  if (k != "nom" or cpt["nom"] not in NOMS_INVALIDES) and ancien.get(k, "") != cpt.get(k, "")]
        if champs:
            res["modifs"].append((ancien, cpt, champs))
        else:
            res["identiques"] += 1
    res["absents"] = [c for c in existants if c.get("login") and c["login"] not in vus
                      and (c.get("type"), c.get("classe")) in groupes]
    return res


def date_vu(compte):
    """Date du dernier import CMIL où le compte figurait (champ « vu », sinon date de son archive)."""
    d = parse_date(compte.get("vu", ""))
    if d:
        return d
    m = re.match(r"^(\d{8})_", compte.get("archive") or "")
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y%m%d")
        except ValueError:
            pass
    return None


def debut_annee_scolaire(aujourdhui=None):
    a = aujourdhui or datetime.now()
    return datetime(a.year if a.month >= 8 else a.year - 1, 8, 15)


def archives_orphelines(comptes):
    """Archives CMIL qui ne sont plus référencées par aucun compte."""
    if not os.path.isdir(P.archives):
        return []
    utilisees = {c.get("archive") for c in comptes if c.get("archive")}
    return [os.path.join(P.archives, f) for f in sorted(os.listdir(P.archives))
            if f.lower().endswith(".pdf") and f not in utilisees]


def fusionner_comptes(existants, nouveaux):
    """Ajoute ou met à jour par login. Retourne (ajouts, mises_a_jour, ignores)."""
    index = {c["login"]: c for c in existants if c.get("login")}
    ajouts = maj = 0
    ignores = []
    for cpt in nouveaux:
        if not cpt["login"]:
            if cpt["nom"] not in NOMS_INVALIDES:
                ignores.append(cpt["nom"])
            continue
        cpt.setdefault("vu", datetime.now().strftime("%d/%m/%Y"))
        if cpt["login"] in index:
            ex = index[cpt["login"]]
            if cpt["nom"] not in NOMS_INVALIDES:
                ex["nom"] = cpt["nom"]
            for k in ("type", "mdp", "classe", "archive", "page", "vu"):
                if k in cpt:
                    ex[k] = cpt[k]
            maj += 1
        else:
            existants.append(cpt)
            index[cpt["login"]] = cpt
            ajouts += 1
    return ajouts, maj, ignores


# ---------------------------------------------------------------------------
# Historiques, attestations, prêts
# ---------------------------------------------------------------------------

ENTETE_INTERVENTIONS = ["Date", "Type d'intervention", "Utilisateur", "Classe", "Commentaire"]
ENTETE_IMPORTS = ["Date d'import", "Fichier d'origine", "Archive générée", "Comptes ajoutés", "Mises à jour"]
ENTETE_PRETS = ["ID", "Date_Pret", "Emprunteur", "Materiel", "Statut", "Date_Retour", "Commentaire", "Retour_Prevu",
                "Exemplaire", "Email"]
ENTETE_INVENTAIRE = ["ID", "Materiel", "Quantite", "Note", "Code", "Retires"]
ENTETE_MOUVEMENTS = ["Date", "Mouvement", "Article", "Code", "Quantite", "Motif", "Poste", "Utilisateur Windows"]
ENTETE_TICKETS = ["ID", "Date", "Lieu", "Demandeur", "Probleme", "Statut", "Notes", "Date_Resolution"]
STATUTS_TICKET = ["À faire", "En cours", "Résolu"]
SEUIL_RELANCE_JOURS = 7
ENTETE_JOURNAL = ["Date", "Poste", "Utilisateur Windows", "Action", "Comptes"]


def journaliser(action, comptes=()):
    """Trace un accès aux identifiants (affichage, copie, impression, export, suppression). Ne bloque jamais."""
    noms = [c.get("nom", "") if isinstance(c, dict) else str(c) for c in comptes]
    detail = ", ".join(noms) if len(noms) <= 5 else f"{', '.join(noms[:5])} et {nb(len(noms) - 5, 'autre')}"
    try:
        ajouter_ligne_csv(P.journal, ENTETE_JOURNAL,
                          [datetime.now().strftime("%d/%m/%Y %H:%M:%S"), os.environ.get("COMPUTERNAME", ""),
                           os.environ.get("USERNAME", ""), action, detail])
    except OSError:
        pass


def journal():
    return [l[:5] for l in lire_csv(P.journal) if len(l) >= 5]


def interventions():
    res = []
    for l in lire_csv(P.hist_interventions):
        if len(l) >= 5:
            res.append({"date": l[0], "type": l[1], "utilisateur": l[2], "classe": l[3], "commentaire": l[4]})
    return res


def enregistrer_intervention(type_doc, nom, classe, motif):
    ajouter_ligne_csv(P.hist_interventions, ENTETE_INTERVENTIONS,
                      [datetime.now().strftime("%d/%m/%Y %H:%M"), type_doc, nom, classe, motif])


def imports():
    return [l[:5] for l in lire_csv(P.hist_imports) if len(l) >= 5]


def enregistrer_import(fichier, archive, ajouts, maj):
    ajouter_ligne_csv(P.hist_imports, ENTETE_IMPORTS,
                      [datetime.now().strftime("%d/%m/%Y %H:%M:%S"), fichier, archive, str(ajouts), str(maj)])


def attestations(nom=None):
    """Attestations PDF, les plus récentes d'abord (filtrées par nom exact si donné)."""
    if not os.path.isdir(P.attestations):
        return []
    motif = None
    if nom:
        motif = re.compile(r"^Reset_" + re.escape(nom_fichier_sur(nom)) + r"_\d{8}_\d{4,6}\.pdf$", re.IGNORECASE)
    fichiers = []
    for f in os.listdir(P.attestations):
        if f.lower().endswith(".pdf") and (motif is None or motif.match(f)):
            chemin = os.path.join(P.attestations, f)
            fichiers.append((os.path.getmtime(chemin), f, chemin))
    return [{"nom": f, "chemin": c, "date": datetime.fromtimestamp(t)} for t, f, c in sorted(fichiers, reverse=True)]


def prets():
    res = []
    for l in lire_csv(P.prets):
        if len(l) < 6:
            continue
        res.append({"id": l[0], "date": l[1], "emprunteur": l[2], "materiel": l[3], "statut": l[4],
                    "retour": l[5], "commentaire": l[6] if len(l) > 6 else "",
                    "prevu": l[7] if len(l) > 7 else "", "exemplaire": l[8] if len(l) > 8 else "",
                    "email": l[9] if len(l) > 9 else ""})
    return res


def ajouter_pret(emprunteur, materiel, commentaire, prevu="", exemplaire="", email=""):
    id_pret = datetime.now().strftime("%Y%m%d%H%M%S%f")
    ajouter_ligne_csv(P.prets, ENTETE_PRETS,
                      [id_pret, datetime.now().strftime("%d/%m/%Y"), emprunteur, materiel, "En cours", "", commentaire,
                       prevu, exemplaire, email])
    return id_pret


def etat_pret(p, maintenant=None):
    """
    (jours_sorti, retard) pour un prêt en cours. retard vaut :
    "depasse" si la date de retour prévue est passée, "long" si aucune date n'est prévue et que le prêt
    dure depuis plus de SEUIL_RELANCE_JOURS, sinon "".
    """
    maintenant = maintenant or datetime.now()
    d = parse_date(p["date"])
    jours = (maintenant - d).days if d else 0
    prevu = parse_date(p.get("prevu", ""))
    if prevu:
        return jours, "depasse" if maintenant.date() > prevu.date() else ""
    return jours, "long" if jours > SEUIL_RELANCE_JOURS else ""


# ---- Inventaire du matériel prêtable (quantités) ----

def inventaire():
    res = _lire_inventaire()
    if assurer_codes(res):
        try:  # relu sous verrou : les codes sont ajoutés sans écraser une modification d'un autre poste
            res = modifier_inventaire(lambda articles: articles)
        except OSError:
            pass
    return res


def _lire_inventaire():
    res = []
    for l in lire_csv(P.inventaire):
        if len(l) >= 3:
            try:
                qte = max(0, int(l[2]))
            except ValueError:
                qte = 0
            retires = sorted({int(n) for n in (l[5] if len(l) > 5 else "").split(",") if n.strip().isdigit()})
            res.append({"id": l[0], "materiel": l[1], "quantite": qte, "note": l[3] if len(l) > 3 else "",
                        "code": l[4].strip().upper() if len(l) > 4 else "", "retires": retires})
    return res


def enregistrer_inventaire(articles):
    assurer_codes(articles)
    ecrire_csv(P.inventaire, ENTETE_INVENTAIRE,
               [[a["id"], a["materiel"], str(a["quantite"]), a.get("note", ""), a.get("code", ""),
                 ",".join(str(n) for n in sorted(a.get("retires") or []))] for a in articles])


def modifier_inventaire(operation):
    """operation(articles) modifie la liste relue sous verrou ; renvoyer False annule l'enregistrement."""
    with verrou(P.inventaire):
        articles = _lire_inventaire()
        resultat = operation(articles)
        if resultat is not False:
            enregistrer_inventaire(articles)
    return resultat


# ---- Codes des exemplaires (étiquettes à code-barres) ----
# Chaque article a un code court (ex. « CPC » pour Chargeur PC) ; l'exemplaire n° 3 porte « CPC-03 ».

MOTIF_CODE = re.compile(r"^\s*([A-Z0-9]{2,8})-(\d{1,3})\s*$")


def proposer_code(nom, pris=()):
    mots = re.findall(r"[A-Z0-9]+", sans_accents(nom).upper())
    if not mots:
        mots = ["MAT"]
    base = "".join(m[0] for m in mots)[:4]
    if len(base) < 3:
        base = (base + mots[-1][1:])[:3]
    base = base.ljust(3, "X")
    pris = {c.upper() for c in pris}
    code, n = base, 2
    while code in pris:
        code = f"{base}{n}"
        n += 1
    return code


def assurer_codes(articles):
    """Donne un code aux articles qui n'en ont pas. Renvoie True si quelque chose a changé."""
    change = False
    pris = {a.get("code") for a in articles if a.get("code")}
    for a in articles:
        if not a.get("code"):
            a["code"] = proposer_code(a["materiel"], pris)
            pris.add(a["code"])
            change = True
    return change


def code_exemplaire(article, numero):
    return f"{article['code']}-{numero:02d}"


def numeros(article):
    """Numéros des exemplaires présents : les numéros sortis restent libres, les autres ne sont jamais renumérotés."""
    retires = set(article.get("retires") or [])
    res, n = [], 0
    while len(res) < article["quantite"]:
        n += 1
        if n not in retires:
            res.append(n)
    return res


def exemplaires(article):
    return [code_exemplaire(article, n) for n in numeros(article)]


def normaliser_code(texte):
    """« ch-2 » -> « CH-02 » (sans vérifier l'inventaire), ou "" si ce n'est pas un code d'étiquette."""
    m = MOTIF_CODE.match((texte or "").upper())
    return f"{m.group(1)}-{int(m.group(2)):02d}" if m else ""


def trouver_exemplaire(texte, articles=None):
    """« cpc-3 » -> (article, code normalisé « CPC-03 ») si l'article existe et que le numéro est dans sa quantité."""
    m = MOTIF_CODE.match((texte or "").upper())
    if not m:
        return None
    articles = inventaire() if articles is None else articles
    for a in articles:
        if a.get("code") == m.group(1):
            n = int(m.group(2))
            if n in numeros(a) or (n == 1 and not a["quantite"] and not a.get("retires")):
                return a, code_exemplaire(a, n)
    return None


def pret_de_l_exemplaire(code, liste_prets=None):
    liste_prets = prets() if liste_prets is None else liste_prets
    return next((p for p in liste_prets if p["statut"] == "En cours" and p.get("exemplaire") == code), None)


# ---- Entrées et sorties d'exemplaires (câble cassé, perte, achat...) ----

def _mouvement(mouvement, article, code, quantite, motif):
    try:
        ajouter_ligne_csv(P.mouvements, ENTETE_MOUVEMENTS,
                          [datetime.now().strftime("%d/%m/%Y %H:%M"), mouvement, article, code, str(quantite),
                           motif, os.environ.get("COMPUTERNAME", ""), os.environ.get("USERNAME", "")])
    except OSError:
        pass


def mouvements():
    """Journal des entrées et sorties, le plus récent en premier."""
    cles = ["date", "mouvement", "article", "code", "quantite", "motif", "poste", "utilisateur"]
    return [dict(zip(cles, l + [""] * (len(cles) - len(l)))) for l in reversed(lire_csv(P.mouvements)) if len(l) >= 4]


def sortie_de_l_exemplaire(code):
    return next((m for m in mouvements() if m["mouvement"] == "Sortie" and m["code"] == code), None)


def sortir_exemplaire(id_article, numero, motif=""):
    """Retire un exemplaire précis (son numéro reste vide). True, ou False (article supprimé ailleurs),
    « deja » (exemplaire absent) ou « prete » (exemplaire en cours de prêt)."""
    infos = {}

    def op(articles):
        a = next((x for x in articles if x["id"] == id_article), None)
        if a is None:
            infos["r"] = False
            return False
        if numero not in numeros(a):
            infos["r"] = "deja"
            return False
        code = code_exemplaire(a, numero)
        if pret_de_l_exemplaire(code):
            infos["r"] = "prete"
            return False
        a["retires"] = sorted(set(a.get("retires") or []) | {numero})
        a["quantite"] -= 1
        infos.update(r=True, nom=a["materiel"], code=code)
    modifier_inventaire(op)
    if infos["r"] is True:
        _mouvement("Sortie", infos["nom"], infos["code"], 1, motif.strip())
    return infos["r"]


def remettre_exemplaire(id_article, numero):
    """Annule la sortie d'un exemplaire. True, ou False si l'article ou la sortie n'existe plus."""
    infos = {}

    def op(articles):
        a = next((x for x in articles if x["id"] == id_article), None)
        if a is None or numero not in (a.get("retires") or []):
            return False
        a["retires"] = [n for n in a["retires"] if n != numero]
        a["quantite"] += 1
        infos.update(nom=a["materiel"], code=code_exemplaire(a, numero))
    if modifier_inventaire(op) is False:
        return False
    _mouvement("Retour en stock", infos["nom"], infos["code"], 1, "Sortie annulée")
    return True


def ajouter_exemplaires(id_article, nombre, motif=""):
    """Ajoute des exemplaires avec de nouveaux numéros (jamais ceux d'exemplaires sortis).
    Renvoie leurs codes, ou None si l'article a été supprimé ailleurs."""
    infos = {}

    def op(articles):
        a = next((x for x in articles if x["id"] == id_article), None)
        if a is None:
            return False
        avant = set(numeros(a))
        a["quantite"] += nombre
        nouveaux = [n for n in numeros(a) if n not in avant]
        infos.update(nom=a["materiel"], codes=[code_exemplaire(a, n) for n in nouveaux])
    if modifier_inventaire(op) is False:
        return None
    codes = infos["codes"]
    plage = codes[0] if len(codes) == 1 else f"{codes[0]} à {codes[-1]}"
    _mouvement("Entrée", infos["nom"], plage, nombre, motif.strip())
    return codes


def disponibilites(articles=None, liste_prets=None):
    """{materiel normalisé: (article, sortis, disponibles)} : sortis = prêts en cours portant ce nom."""
    articles = inventaire() if articles is None else articles
    liste_prets = prets() if liste_prets is None else liste_prets
    sortis = {}
    for p in liste_prets:
        if p["statut"] == "En cours":
            k = normaliser_nom(p["materiel"])
            sortis[k] = sortis.get(k, 0) + 1
    res = {}
    for a in articles:
        k = normaliser_nom(a["materiel"])
        n = sortis.get(k, 0)
        res[k] = (a, n, max(0, a["quantite"] - n))
    return res


def _changer_statut(id_pret, statut, date_retour):
    """Renvoie False si le prêt n'existe plus (supprimé depuis un autre poste)."""
    def op(lignes):
        trouve = False
        for l in lignes:
            if l and l[0] == id_pret:
                while len(l) < len(ENTETE_PRETS):
                    l.append("")
                l[4] = statut
                l[5] = date_retour
                trouve = True
        return trouve
    return modifier_csv(P.prets, ENTETE_PRETS, op)


def marquer_rendu(id_pret):
    return _changer_statut(id_pret, "Rendu", datetime.now().strftime("%d/%m/%Y"))


def annuler_rendu(id_pret):
    return _changer_statut(id_pret, "En cours", "")


def mail_relance(p):
    """Lien mailto: pré-rempli pour relancer un emprunteur."""
    from urllib.parse import quote
    prevu = parse_date(p.get("prevu", ""))
    echeance = f"le {prevu:%d/%m/%Y}" if prevu else "dès que possible"
    sujet = f"Retour du matériel emprunté : {p['materiel']}"
    corps = (f"Bonjour,\n\nVous avez emprunté le {p['date']} le matériel suivant au service informatique : "
             f"{p['materiel']}" + (f" (exemplaire {p['exemplaire']})" if p.get("exemplaire") else "") +
             f".\nMerci de le rapporter {echeance}" + (" : la date de retour prévue est dépassée" if prevu else "") +
             ".\n\nCordialement,\nLe service informatique")
    return f"mailto:{quote(p.get('email', ''), safe='@')}?subject={quote(sujet)}&body={quote(corps)}"


def prets_en_retard(liste_prets=None, maintenant=None):
    """Prêts en cours dont la date prévue est dépassée, ou sortis depuis plus de SEUIL_RELANCE_JOURS sans date."""
    liste_prets = prets() if liste_prets is None else liste_prets
    return [p for p in liste_prets if p["statut"] == "En cours" and etat_pret(p, maintenant)[1]]


def relances_groupees(retards):
    """
    Un message par adresse mail, qui liste tout le matériel en retard de la personne.
    Renvoie ([(email, lien mailto, nombre de prêts)], [prêts sans adresse]).
    """
    from urllib.parse import quote
    par_adresse, sans = {}, []
    for p in retards:
        email = (p.get("email") or "").strip()
        if email:
            par_adresse.setdefault(email.lower(), []).append(p)
        else:
            sans.append(p)
    messages = []
    for groupe in par_adresse.values():
        email = groupe[0]["email"].strip()
        if len(groupe) == 1:
            messages.append((email, mail_relance(groupe[0]), 1))
            continue
        lignes = "\n".join(f"- {p['materiel']}" + (f" (exemplaire {p['exemplaire']})" if p.get("exemplaire") else "")
                           + f", emprunté le {p['date']}" for p in groupe)
        corps = (f"Bonjour,\n\nVous avez emprunté au service informatique le matériel suivant :\n{lignes}\n\n"
                 "Merci de le rapporter dès que possible.\n\nCordialement,\nLe service informatique")
        messages.append((email, f"mailto:{quote(email, safe='@')}?subject={quote('Retour du matériel emprunté')}"
                                f"&body={quote(corps)}", len(groupe)))
    return messages, sans


# ---- Suivi des interventions (tickets) ----

def tickets():
    res = []
    for l in lire_csv(P.tickets):
        if len(l) >= 6:
            l = l + [""] * (len(ENTETE_TICKETS) - len(l))
            res.append({"id": l[0], "date": l[1], "lieu": l[2], "demandeur": l[3], "probleme": l[4],
                        "statut": l[5] if l[5] in STATUTS_TICKET else STATUTS_TICKET[0], "notes": l[6], "resolu": l[7]})
    return res


def enregistrer_tickets(liste):
    ecrire_csv(P.tickets, ENTETE_TICKETS,
               [[t["id"], t["date"], t["lieu"], t["demandeur"], t["probleme"], t["statut"], t.get("notes", ""),
                 t.get("resolu", "")] for t in liste])


def modifier_tickets(operation):
    """operation(liste) modifie la liste relue sous verrou ; renvoyer False annule l'enregistrement."""
    with verrou(P.tickets):
        liste = tickets()
        resultat = operation(liste)
        if resultat is not False:
            enregistrer_tickets(liste)
    return resultat


def nouveau_ticket(lieu, demandeur, probleme, notes=""):
    return {"id": datetime.now().strftime("%Y%m%d%H%M%S%f"), "date": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "lieu": lieu, "demandeur": demandeur, "probleme": probleme, "statut": STATUTS_TICKET[0],
            "notes": notes, "resolu": ""}


# Chemins des données : en dernier, car le premier chargement peut enregistrer des réglages (installateur)
P = Chemins()
