"""Installateur graphique (installateur/Installateur.cs) : compilé avec le csc.exe du .NET Framework.

Le vrai moteur Inno est remplacé par tests/faux_moteur.cs, qui note la ligne de commande reçue.
"""
import glob
import os
import subprocess
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "installateur"))

if sys.platform != "win32":
    pytest.skip("installateur Windows uniquement", allow_module_level=True)

import compiler  # noqa: E402

try:
    compiler.trouver_csc()
except RuntimeError:
    pytest.skip("csc.exe (.NET Framework) introuvable", allow_module_level=True)


@pytest.fixture(scope="module")
def binaires(tmp_path_factory):
    d = tmp_path_factory.mktemp("installateur")
    faux = str(d / "faux_moteur.exe")
    compiler.compiler_source(os.path.join(RACINE, "tests", "faux_moteur.cs"), faux, cible="exe")
    # Nom contenant « Setup » : sans manifeste asInvoker, Windows exigerait l'élévation (erreur 740)
    hors_ligne = compiler.compiler(str(d / "Setup_Suite_TICE_v9.9.exe"), charge=faux)
    return {"dossier": d, "faux": faux, "hors_ligne": hors_ligne}


def lancer(exe, args, dossier, code=None, env_sup=None):
    """Lance l'installateur avec un %TEMP% neuf ; renvoie (code, ligne reçue par le faux moteur ou None, temp)."""
    temp = dossier / f"temp_{len(os.listdir(dossier))}"
    temp.mkdir()
    sortie = temp / "recu.txt"
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), FAUX_MOTEUR_SORTIE=str(sortie))
    if code is not None:
        env["FAUX_MOTEUR_CODE"] = str(code)
    env.update(env_sup or {})
    p = subprocess.run([exe] + args, env=env, timeout=120)
    recu = sortie.read_text(encoding="utf-8") if sortie.exists() else None
    return p.returncode, recu, temp


ARGS_MAJ = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/CURRENTUSER"]


def test_hors_ligne_silencieux_transmet_les_parametres(binaires):
    args = ARGS_MAJ + ['/DOSSIER=\\\\serveur\\partage TICE\\"x"', "/PORTAIL=https://p.fr/a b"]
    code, recu, _ = lancer(binaires["hors_ligne"], args, binaires["dossier"])
    assert code == 0
    assert recu is not None, "le moteur n'a pas été lancé"
    # Les paramètres arrivent à l'identique, caractère pour caractère, après le nom du moteur
    assert recu.endswith(" " + subprocess.list2cmdline(args))


def test_code_de_sortie_transmis(binaires):
    code, recu, _ = lancer(binaires["hors_ligne"], ["/VERYSILENT"], binaires["dossier"], code=5)
    assert recu is not None and code == 5


def test_pas_d_elevation(binaires):
    with open(binaires["hors_ligne"], "rb") as f:
        assert b'level="asInvoker"' in f.read()
    code, _, _ = lancer(binaires["hors_ligne"], ["/SILENT"], binaires["dossier"])   # OSError 740 sinon
    assert code != 740


def test_dossier_temporaire_nettoye(binaires):
    _, recu, temp = lancer(binaires["hors_ligne"], ["/VERYSILENT"], binaires["dossier"])
    assert recu is not None
    assert [p for p in glob.glob(str(temp / "SuiteTICE_*")) if os.path.isdir(p)] == []


# ---------------------------------------------------------------- net-install (faux GitHub local)
import hashlib  # noqa: E402
import http.server  # noqa: E402
import json  # noqa: E402
import threading  # noqa: E402


@pytest.fixture(scope="module")
def faux_github(binaires):
    """Serveur local : /latest (JSON de l'API GitHub) et /fichier (l'installateur hors ligne)."""
    with open(binaires["hors_ligne"], "rb") as f:
        contenu = f.read()
    etat = {"digest": "sha256:" + hashlib.sha256(contenu).hexdigest(), "statut": 200, "tronque": False}

    class Gestionnaire(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if etat["statut"] != 200:
                self.send_error(etat["statut"])
                return
            if self.path == "/latest":
                corps = json.dumps({"tag_name": "v9.9", "assets": [
                    {"name": "Installer_Suite_TICE.exe", "size": 1, "digest": "sha256:00",
                     "browser_download_url": f"http://127.0.0.1:{port}/autre"},
                    {"name": "Setup_Suite_TICE_v9.9.exe", "size": len(contenu), "digest": etat["digest"],
                     "browser_download_url": f"http://127.0.0.1:{port}/fichier"},
                ]}).encode()
            else:
                corps = contenu
            self.send_response(200)
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            try:
                self.wfile.write(corps[:len(corps) // 2] if etat["tronque"] and self.path == "/fichier" else corps)
            except OSError:
                pass

    serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
    port = serveur.server_address[1]
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    net = compiler.compiler(str(binaires["dossier"] / "Installer_Suite_TICE.exe"))
    yield {"net": net, "etat": etat, "env": {"SUITE_TICE_API": f"http://127.0.0.1:{port}/latest"},
           "digest": etat["digest"]}
    serveur.shutdown()


@pytest.fixture
def github(faux_github):
    yield faux_github
    faux_github["etat"].update(digest=faux_github["digest"], statut=200, tronque=False)


def journal(temp):
    chemin = temp / "SuiteTICE_installateur.log"
    return chemin.read_text(encoding="utf-8") if chemin.exists() else ""


def test_net_install_silencieux_installe(binaires, github):
    args = ARGS_MAJ + ["/DOSSIER=C:\\a b"]
    code, recu, temp = lancer(github["net"], args, binaires["dossier"], env_sup=github["env"])
    assert recu is not None, journal(temp)
    assert code == 0 and recu.endswith(" " + subprocess.list2cmdline(args))
    assert os.path.getsize(github["net"]) < 1024 * 1024


def test_empreinte_fausse_refusee(binaires, github):
    github["etat"]["digest"] = "sha256:" + "0" * 64
    code, recu, temp = lancer(github["net"], ["/VERYSILENT"], binaires["dossier"], env_sup=github["env"])
    assert code != 0 and recu is None
    assert "empreinte" in journal(temp)


def test_erreur_http_lisible(binaires, github):
    github["etat"]["statut"] = 403
    code, recu, temp = lancer(github["net"], ["/VERYSILENT"], binaires["dossier"], env_sup=github["env"])
    assert code != 0 and recu is None
    assert "accès refusé" in journal(temp)


def test_telechargement_tronque_refuse(binaires, github):
    github["etat"]["tronque"] = True
    code, recu, temp = lancer(github["net"], ["/VERYSILENT"], binaires["dossier"], env_sup=github["env"])
    assert code != 0 and recu is None
    assert "Téléchargement in" in journal(temp)          # incomplet ou interrompu, jamais une trace .NET
