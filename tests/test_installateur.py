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
