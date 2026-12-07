"""Tests réseau du Diagnostic PC, exécutés dans un fil séparé pour ne pas figer l'interface."""
import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request

from PyQt5.QtCore import QThread, pyqtSignal

from . import core

SANS_FENETRE = 0x08000000  # CREATE_NO_WINDOW : pas de console qui clignote
URL_INTERNET = "http://www.msftconnecttest.com/connecttest.txt"   # sonde utilisée par Windows lui-même
HOTE_DNS = "www.education.gouv.fr"


def ping(hote, delai_ms=1500):
    """Latence en ms, ou None si l'hôte ne répond pas."""
    try:
        r = subprocess.run(["ping", "-n", "1", "-w", str(delai_ms), hote], capture_output=True,
                           timeout=delai_ms / 1000 + 3, creationflags=SANS_FENETRE)
    except (OSError, subprocess.TimeoutExpired):
        return None
    sortie = r.stdout.decode("cp850", errors="replace")
    if r.returncode != 0 or "TTL=" not in sortie.upper():
        return None
    m = re.search(r"[=<]\s*(\d+)\s*ms", sortie)
    return int(m.group(1)) if m else 0


def _http(url, delai=6):
    debut = time.perf_counter()
    req = urllib.request.Request(url, headers={"User-Agent": "Suite-TICE-diagnostic"})
    with urllib.request.urlopen(req, timeout=delai) as rep:
        corps = rep.read(256)
        return rep.status, corps, int((time.perf_counter() - debut) * 1000)


class TestsReseau(QThread):
    """Émet resultat(cle, ok, detail) pour chaque test, puis termine."""
    resultat = pyqtSignal(str, object, str)

    TESTS = [
        ("ip", "Connexion au réseau"),
        ("passerelle", "Passerelle (routeur)"),
        ("dns", "Résolution des noms (DNS)"),
        ("internet", "Accès à Internet"),
        ("portail", "Portail interventions"),
        ("donnees", "Dossier des données"),
    ]

    def __init__(self, passerelle=None, url_portail="", parent=None):
        super().__init__(parent)
        self.passerelle = passerelle
        self.url_portail = url_portail

    def run(self):
        for cle, _titre in self.TESTS:
            try:
                ok, detail = getattr(self, f"_t_{cle}")()
            except Exception as e:  # un test qui plante ne doit pas bloquer les suivants
                ok, detail = False, str(e)
            self.resultat.emit(cle, ok, detail)

    def _t_ip(self):
        from .pages.diagnostic import ip_locale
        ip = ip_locale()
        if not ip or ip.startswith("169.254."):
            return False, "Aucune adresse IP valide : câble, Wi-Fi ou DHCP à vérifier"
        return True, f"Adresse {ip}"

    def _t_passerelle(self):
        if not self.passerelle:
            return None, "Passerelle inconnue"
        ms = ping(self.passerelle)
        if ms is None:
            return False, f"{self.passerelle} ne répond pas au ping"
        return True, f"{self.passerelle} répond en {ms} ms"

    def _t_dns(self):
        debut = time.perf_counter()
        try:
            ip = socket.getaddrinfo(HOTE_DNS, 443, proto=socket.IPPROTO_TCP)[0][4][0]
        except socket.gaierror:
            return False, f"Impossible de résoudre {HOTE_DNS}"
        return True, f"{HOTE_DNS} → {ip} ({int((time.perf_counter() - debut) * 1000)} ms)"

    def _t_internet(self):
        try:
            statut, corps, ms = _http(URL_INTERNET)
        except Exception as e:
            return False, f"Pas de réponse ({e.__class__.__name__}) : proxy ou pare-feu à vérifier"
        if statut == 200 and b"Microsoft Connect Test" in corps:
            return True, f"Connecté ({ms} ms)"
        return False, "Réponse inattendue : portail captif ou proxy à authentification"

    def _t_portail(self):
        if not self.url_portail:
            return None, "Adresse non renseignée dans les paramètres"
        try:
            statut, _c, ms = _http(self.url_portail)
        except urllib.error.HTTPError as e:
            return False, f"Erreur HTTP {e.code}"
        except Exception as e:
            return False, f"Injoignable ({e.__class__.__name__})"
        return statut < 400, f"Répond en {ms} ms"

    def _t_donnees(self):
        racine = core.P.racine
        if not os.path.isdir(racine):
            return False, f"{racine} est introuvable"
        essai = os.path.join(racine, f".test_ecriture_{os.getpid()}")
        try:
            with open(essai, "w") as f:
                f.write("ok")
            os.remove(essai)
        except OSError:
            return False, f"{racine} : lecture seule"
        return True, racine
