"""Tests sans interface (exécutés aussi par GitHub Actions) : chiffrement, import CMIL, prêts, inventaire."""
import base64
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta

import pytest
from cryptography.fernet import Fernet, InvalidToken

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from suite import core  # noqa: E402
from suite.mises_a_jour import choisir_installateur, plus_recente, version_tuple  # noqa: E402

COMPTES = [
    {"nom": "DUPONT Jean", "type": "Élève", "classe": "1G1", "login": "jdupont", "mdp": "Abc<&>12", "archive": "20250901_a.pdf"},
    {"nom": "DUPONT Jeanne", "type": "Élève", "classe": "1G1", "login": "jdupont2", "mdp": "Zz9\\1", "archive": "20250901_a.pdf"},
    {"nom": "MARTIN Anne", "type": "Élève", "classe": "2nde 3", "login": "amartin", "mdp": "x"},
    {"nom": "PETIT Paul", "type": "Enseignant", "classe": "-", "login": "ppetit", "mdp": ""},
]


@pytest.fixture(autouse=True)
def donnees(tmp_path):
    core.P.recharger(str(tmp_path))
    core.P.session = str(tmp_path / "local" / "session.bin")
    core.P.ancienne_session = str(tmp_path / "tice_session.dat")
    core.P.local = str(tmp_path / "local")
    core.P.essais_pin = str(tmp_path / "local" / "essais_pin.json")
    yield tmp_path


def test_chiffrement_v2_et_mauvais_pin():
    core.Coffre.nouveau("123456").ecrire(COMPTES)
    with open(core.P.db, "rb") as f:
        assert f.read().startswith(b"TICE2\n")
    assert core.Coffre.depuis_pin("123456").lire() == COMPTES
    with pytest.raises(InvalidToken):
        core.Coffre.depuis_pin("000000")


def test_lecture_ancien_format_v1():
    cle = base64.urlsafe_b64encode(hashlib.sha256(b"1234").digest())
    with open(core.P.db, "wb") as f:
        f.write(Fernet(cle).encrypt(json.dumps(COMPTES).encode()))
    c = core.Coffre.depuis_pin("1234")
    assert c.version == 1 and c.lire() == COMPTES


def test_comparer_import_ne_propose_que_les_absents_des_groupes_du_pdf():
    nouveaux = [dict(COMPTES[0], mdp="Nouveau1"), {"nom": "NOUVEL Eleve", "type": "Élève", "classe": "1G1",
                                                    "login": "neleve", "mdp": "p"}]
    d = core.comparer_import(COMPTES, nouveaux)
    assert [c["login"] for c in d["ajouts"]] == ["neleve"]
    assert [m[0]["login"] for m in d["modifs"]] == ["jdupont"] and d["modifs"][0][2] == ["mdp"]
    # jdupont2 (même classe, absent du PDF) est proposé ; la 2nde 3 et l'enseignant ne le sont pas
    assert [c["login"] for c in d["absents"]] == ["jdupont2"]


def test_fusion_note_la_date_de_passage():
    existants = [dict(c) for c in COMPTES]
    core.fusionner_comptes(existants, [dict(COMPTES[2])])
    assert core.date_vu(existants[2]).date() == datetime.now().date()
    assert core.date_vu(existants[0]) == datetime(2025, 9, 1)   # repli sur la date de l'archive
    assert core.date_vu(existants[3]) is None


def test_etat_pret():
    now = datetime(2026, 12, 10)
    assert core.etat_pret({"date": "01/12/2026", "prevu": ""}, now) == (9, "long")
    assert core.etat_pret({"date": "08/12/2026", "prevu": ""}, now) == (2, "")
    assert core.etat_pret({"date": "01/12/2026", "prevu": "20/12/2026"}, now) == (9, "")
    assert core.etat_pret({"date": "08/12/2026", "prevu": "09/12/2026"}, now) == (2, "depasse")


def test_prets_et_inventaire():
    id1 = core.ajouter_pret("DUPONT Jean", "Clé USB", "", "")
    core.ajouter_pret("MARTIN Anne", "clé usb", "", (datetime.now() + timedelta(days=1)).strftime("%d/%m/%Y"))
    core.enregistrer_inventaire([{"id": "1", "materiel": "Clé USB", "quantite": 3, "note": ""}])
    assert core.disponibilites()["cle usb"][1:] == (2, 1)
    core.marquer_rendu(id1)
    assert core.disponibilites()["cle usb"][1:] == (1, 2)
    assert next(p for p in core.prets() if p["id"] == id1)["statut"] == "Rendu"


def test_journal():
    core.journaliser("Copie des identifiants", COMPTES + COMPTES[:2])
    l = core.journal()[-1]
    assert l[3] == "Copie des identifiants" and "et 1 autre" in l[4]


def test_accords_et_versions():
    assert core.nb(1, "prêt") == "1 prêt" and core.nb(3, "prêt") == "3 prêts"
    assert core.nb(2, "mise à jour", "mises à jour") == "2 mises à jour"
    assert version_tuple("v5.10.1")[:3] == (5, 10, 1)
    assert plus_recente("v5.10", "5.9") and not plus_recente("5.1", "5.1")
    assert plus_recente("v5.1.1", "5.1") and plus_recente("5.2", "5.2-beta3")
    assert plus_recente("5.2-beta3", "5.2-beta2") and plus_recente("5.2-beta1", "5.1.1")
    assert not plus_recente("5.2-beta1", "5.2")


def test_delai_pin():
    assert core.attente_pin() == 0
    for _ in range(core.ESSAIS_PIN_LIBRES - 1):
        core.echec_pin()
    assert core.attente_pin() == 0
    core.echec_pin()
    assert 25 <= core.attente_pin() <= 30
    core.echec_pin()
    assert 55 <= core.attente_pin() <= 60
    assert core.delai_pin(50) == core.DELAI_PIN_MAX
    core.reussite_pin()
    assert core.attente_pin() == 0


def test_codes_exemplaires():
    assert core.proposer_code("Chargeur PC") == "CPC"
    assert core.proposer_code("Souris") == "SOU"
    assert core.proposer_code("Câble HDMI") == "CHD"
    assert core.proposer_code("Chargeur PC", pris={"CPC"}) == "CPC2"
    core.enregistrer_inventaire([{"id": "1", "materiel": "Chargeur PC", "quantite": 3, "note": ""},
                                 {"id": "2", "materiel": "Clé USB", "quantite": 2, "note": "", "code": "USB"}])
    arts = core.inventaire()
    assert [a["code"] for a in arts] == ["CPC", "USB"]
    assert core.exemplaires(arts[0]) == ["CPC-01", "CPC-02", "CPC-03"]
    art, code = core.trouver_exemplaire(" cpc-2 ", arts)
    assert art["id"] == "1" and code == "CPC-02"
    assert core.trouver_exemplaire("CPC-04", arts) is None and core.trouver_exemplaire("XYZ-01", arts) is None
    core.ajouter_pret("DUPONT Jean", "Chargeur PC", "", exemplaire="CPC-02", email="j.dupont@exemple.fr")
    p = core.pret_de_l_exemplaire("CPC-02")
    assert p and p["email"] == "j.dupont@exemple.fr"
    core.marquer_rendu(p["id"])
    assert core.pret_de_l_exemplaire("CPC-02") is None
    core.annuler_rendu(p["id"])
    assert core.pret_de_l_exemplaire("CPC-02")["statut"] == "En cours"
    lien = core.mail_relance(p)
    assert lien.startswith("mailto:j.dupont@exemple.fr?subject=") and "CPC-02" in lien


def test_code128():
    from suite import code128
    assert code128.valeurs("CPC-03")[-1] == (104 + sum(i * v for i, v in enumerate(code128.valeurs("CPC-03")[1:-1], 1))) % 103
    assert sum(code128.largeurs("CPC-03")) == 11 * 8 + 13
    with pytest.raises(ValueError):
        code128.valeurs("é")


def test_interventions():
    t = core.nouveau_ticket("Salle 102", "MARTIN Anne", "Vidéoprojecteur ; ne s'allume pas")
    core.enregistrer_tickets([t])
    lus = core.tickets()
    assert lus[0]["probleme"] == "Vidéoprojecteur ; ne s'allume pas" and lus[0]["statut"] == "À faire"


def test_tous_les_modules_se_chargent():
    """Chaque module de l'application s'importe (une erreur de syntaxe dans une page rarement ouverte est détectée)."""
    import importlib
    import pkgutil
    import suite
    import suite.pages
    for paquet in (suite, suite.pages):
        for m in pkgutil.iter_modules(paquet.__path__):
            if m.name != "main":  # main charge QtWebEngine et choisit le thème au chargement
                importlib.import_module(f"{paquet.__name__}.{m.name}")


def test_verrou_entre_postes(monkeypatch):
    chemin = core.P.prets
    with core.verrou(chemin):
        assert os.path.exists(chemin + ".verrou")
        with core.verrou(chemin):          # le même poste reprend son verrou sans attendre
            core.ajouter_pret("A", "Souris", "")
        assert os.path.exists(chemin + ".verrou")
    assert not os.path.exists(chemin + ".verrou")
    with open(chemin + ".verrou", "w", encoding="utf-8") as f:
        f.write("SALLE-B12;eleve;01/01/2026 08:00:00")
    with pytest.raises(core.FichierOccupe, match="SALLE-B12"):
        with core.verrou(chemin, attente=0.2):
            pass
    vieux = time.time() - core.VERROU_PERIME - 5
    os.utime(chemin + ".verrou", (vieux, vieux))
    with core.verrou(chemin, attente=0.2):    # verrou abandonné par un poste éteint : repris
        pass
    assert not os.path.exists(chemin + ".verrou")


def test_modifier_csv_relit_sous_verrou():
    id1 = core.ajouter_pret("A", "Souris", "")
    id2 = core.ajouter_pret("B", "Clavier", "")
    assert core.marquer_rendu(id1) is True
    assert core.marquer_rendu("inexistant") is False
    etats = {p["id"]: p["statut"] for p in core.prets()}
    assert etats == {id1: "Rendu", id2: "En cours"}


def test_prets_en_retard_et_relances_groupees():
    hier = (datetime.now() - timedelta(days=1)).strftime("%d/%m/%Y")
    demain = (datetime.now() + timedelta(days=1)).strftime("%d/%m/%Y")
    core.ajouter_pret("PETIT Paul", "Câble HDMI", "", prevu=hier, email="p.petit@exemple.fr")
    core.ajouter_pret("PETIT Paul", "Souris", "", prevu=hier, exemplaire="SOU-02", email="P.PETIT@exemple.fr ")
    core.ajouter_pret("MARTIN Anne", "Clé USB", "", prevu=hier, email="a.martin@exemple.fr")
    core.ajouter_pret("SANS Adresse", "Clavier", "", prevu=hier)
    core.ajouter_pret("A L'HEURE", "Clavier", "", prevu=demain, email="x@exemple.fr")
    retards = core.prets_en_retard()
    assert len(retards) == 4
    messages, sans = core.relances_groupees(retards)
    assert [p["emprunteur"] for p in sans] == ["SANS Adresse"]
    par_adresse = {m[0].lower(): m for m in messages}
    assert set(par_adresse) == {"p.petit@exemple.fr", "a.martin@exemple.fr"}
    assert par_adresse["p.petit@exemple.fr"][2] == 2
    from urllib.parse import unquote
    corps = unquote(par_adresse["p.petit@exemple.fr"][1])
    assert "Câble HDMI" in corps and "exemplaire SOU-02" in corps


def test_inventaire_modifie_sous_verrou():
    core.enregistrer_inventaire([{"id": "1", "materiel": "Souris", "quantite": 2, "note": ""}])
    assert core.modifier_inventaire(lambda a: False) is False       # annulé : rien d'écrit
    core.modifier_inventaire(lambda a: a.append({"id": "2", "materiel": "Clavier", "quantite": 1, "note": "", "code": ""}))
    assert [a["code"] for a in core.inventaire()] == ["SOU", "CLA"]


def test_journal_des_erreurs():
    from suite import erreurs
    assert erreurs.dernieres() == []
    try:
        raise ValueError("panne simulée")
    except ValueError:
        erreurs._gerer(*sys.exc_info())       # sans QApplication : écrit seulement le journal
    erreurs.ecrire("deuxième erreur")
    dernieres = erreurs.dernieres()
    assert len(dernieres) == 2 and "panne simulée" in dernieres[0] and "deuxième erreur" in dernieres[1]
    texte = erreurs.diagnostic()
    assert core.VERSION in texte and "panne simulée" in texte


def test_code_source_sans_emoji():
    import re
    emoji = re.compile("[\U0001F300-\U0001FAFF☀-➿⬀-⯿️]")
    racine = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "suite")
    fautes = []
    for d, _s, fichiers in os.walk(racine):
        for f in fichiers:
            if f.endswith((".py", ".html")):
                if emoji.search(open(os.path.join(d, f), encoding="utf-8").read()):
                    fautes.append(f)
    assert not fautes


def test_messages_de_connexion_lisibles():
    import socket
    import ssl
    import urllib.error
    from suite import connexion, mises_a_jour
    m = connexion.message_urllib
    assert "identification" in m(urllib.error.URLError(OSError("Tunnel connection failed: 407 Proxy Authentication Required")))
    assert "identification" in m(urllib.error.HTTPError("u", 407, "Proxy", {}, None))
    assert "délai" in m(urllib.error.URLError(TimeoutError("timed out")))
    assert "certificat" in m(urllib.error.URLError(ssl.SSLCertVerificationError("CERTIFICATE_VERIFY_FAILED")))
    assert "introuvable" in m(urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed")))
    assert connexion.message_http(500) == "GitHub a répondu 500"
    assert mises_a_jour.installation_en_cours() is False
    assert mises_a_jour.attendre_fin_installation(0.1) is True


def test_installateur_sans_droits_admin():
    with open(os.path.join(os.path.dirname(__file__), "..", "Setup_exe", "script_setup.iss"), encoding="utf-8-sig") as f:
        iss = f.read()
    assert "PrivilegesRequired=lowest" in iss
    assert "SetupMutex=SuiteTICE_Installation" in iss and "--apres-maj" in iss
    assert 'Type: files; Name: "{userdesktop}' not in iss          # raccourci du Bureau jamais supprimé
    # Aucun identifiant de barre des tâches imposé à l'exe ni à ses raccourcis : sinon la fenêtre ouverte
    # apparaît à côté de l'icône épinglée au lieu de s'y ranger
    assert "AppUserModelID:" not in iss
    assert "OutputBaseFilename=Suite_TICE_moteur_v{#AppVersion}" in iss
    assert "SANSRELANCE" in iss and "{param:BUREAU|1}" in iss
    with open(os.path.join(os.path.dirname(__file__), "..", "suite", "main.py"), encoding="utf-8") as f:
        source = f.read()
    assert re.search(r"if not core\.est_compile\(\):\s+try:\s+ctypes\.windll\.shell32\.SetCurrentProcessExplicit", source)


def test_choix_de_l_installateur():
    net = {"name": "Suite_TICE_Installer.exe"}
    hors_ligne = {"name": "Setup_Suite_TICE_v5.5.exe"}
    zip_ = {"name": "Suite_TICE_v5.5_portable.zip"}
    assert choisir_installateur([net, hors_ligne, zip_]) is hors_ligne     # jamais le net-install
    assert choisir_installateur([{"name": "Setup_Suite_TICE_v5.4.exe"}])["name"] == "Setup_Suite_TICE_v5.4.exe"
    assert choisir_installateur([zip_]) is None


def _release_yml():
    with open(os.path.join(os.path.dirname(__file__), "..", ".github", "workflows", "release.yml"), encoding="utf-8") as f:
        return f.read()


def test_hors_ligne_premier_exe_pour_les_anciennes_versions():
    # Les 5.4.x prennent le premier .exe de la liste de l'API GitHub, triée par nom (sans tenir compte
    # de la casse) et non par ordre d'envoi : ce doit être l'installateur hors ligne, jamais le net-install.
    noms = [n.replace("${{ env.VERSION }}", "5.5")
            for n in re.findall(r"^\s+(?:files: )?Setup_exe/Sortie_Setup/(\S.*\.exe)\s*$", _release_yml(), re.M)]
    assert len(noms) == 2
    premier = sorted(noms, key=str.lower)[0]
    assert premier == "Setup_Suite_TICE_v5.5.exe"
    assert choisir_installateur([{"name": n} for n in sorted(noms, key=str.lower)])["name"] == premier


def test_moteur_signe_avant_d_etre_embarque():
    yml = _release_yml()
    inno = yml.index("name: Installateur (Inno Setup)")
    graphique = yml.index("name: Installateur graphique")
    assert "uses: ./.github/actions/signature" in yml[inno:graphique]


def test_deploiement_limite_github_documentee():
    with open(os.path.join(os.path.dirname(__file__), "..", "DEPLOIEMENT.md"), encoding="utf-8") as f:
        assert "60 requêtes" in f.read()


def test_config_deploiement_fusionnee(tmp_path, monkeypatch):
    # L'installateur (/DOSSIER, /PORTAIL ou options de la fenêtre) n'écrit que les réglages fournis ;
    # l'application les fusionne au démarrage sans perdre les autres.
    monkeypatch.setattr(core, "get_install_dir", lambda: str(tmp_path))
    (tmp_path / "config_lobby.json").write_text(json.dumps({"dossier_donnees": "\\\\srv\\tice", "theme": "sombre"}), encoding="utf-8")
    (tmp_path / "config_deploiement.json").write_text(json.dumps({"url_portail": "https://p.fr", "assistant_fait": True}), encoding="utf-8")
    cfg = core.charger_config()
    assert cfg == {"dossier_donnees": "\\\\srv\\tice", "theme": "sombre", "url_portail": "https://p.fr", "assistant_fait": True}
    assert not (tmp_path / "config_deploiement.json").exists()
    assert core.charger_config() == cfg
    with open(os.path.join(os.path.dirname(__file__), "..", "Setup_exe", "script_setup.iss"), encoding="utf-8-sig") as f:
        iss = f.read()
    assert "config_deploiement.json" in iss and "{app}\\config_lobby.json" not in iss


def test_sortie_et_entree_d_exemplaires(tmp_path, monkeypatch):
    monkeypatch.setattr(core.P, "inventaire", str(tmp_path / "inv.csv"))
    monkeypatch.setattr(core.P, "mouvements", str(tmp_path / "mvt.csv"))
    monkeypatch.setattr(core.P, "prets", str(tmp_path / "prets.csv"))
    core.enregistrer_inventaire([{"id": "1", "materiel": "Câble HDMI", "quantite": 6, "note": "", "code": "CH"}])
    # Sortie de CH-03 : les autres gardent leur numéro, la quantité baisse
    assert core.sortir_exemplaire("1", 3, "Cassé : connecteur arraché") is True
    a = core.inventaire()[0]
    assert a["quantite"] == 5 and a["retires"] == [3]
    assert core.exemplaires(a) == ["CH-01", "CH-02", "CH-04", "CH-05", "CH-06"]
    assert core.trouver_exemplaire("ch-3") is None and core.trouver_exemplaire("CH-06")[1] == "CH-06"
    assert core.sortir_exemplaire("1", 3, "") == "deja"
    assert core.sortir_exemplaire("9", 1, "") is False                     # article supprimé ailleurs
    # Entrée : le nouveau numéro ne réutilise jamais un numéro sorti
    assert core.ajouter_exemplaires("1", 2, "Achat") == ["CH-07", "CH-08"]
    a = core.inventaire()[0]
    assert a["quantite"] == 7 and core.exemplaires(a)[-2:] == ["CH-07", "CH-08"]
    # Journal des mouvements, le plus récent en premier ; la sortie de CH-03 est retrouvée au scan
    m = core.mouvements()
    assert [x["mouvement"] for x in m] == ["Entrée", "Sortie"]
    assert m[1]["code"] == "CH-03" and m[1]["motif"] == "Cassé : connecteur arraché"
    assert core.sortie_de_l_exemplaire("CH-03")["date"]
    # Annulation d'une sortie : l'exemplaire revient
    assert core.remettre_exemplaire("1", 3) is True
    assert core.inventaire()[0]["retires"] == [] and core.trouver_exemplaire("CH-03")
    # Un exemplaire prêté ne peut pas être sorti
    core.ajouter_pret("DUPONT Jean", "Câble HDMI", "", "", "CH-02", "")
    assert core.sortir_exemplaire("1", 2, "Perdu") == "prete"
    # Quantité baissée à la main sous un numéro sorti : les codes annoncés restent ceux des étiquettes
    core.enregistrer_inventaire([{"id": "2", "materiel": "Souris", "quantite": 1, "note": "", "code": "SOU", "retires": [3]}])
    assert core.ajouter_exemplaires("2", 2, "") == ["SOU-02", "SOU-04"]
    assert core.exemplaires(core.inventaire()[0]) == ["SOU-01", "SOU-02", "SOU-04"]


def test_demarrage_avec_config_deploiement(tmp_path):
    """Premier démarrage d'une installation avec /DOSSIER ou /PORTAIL : la fusion se fait au chargement du module."""
    import subprocess
    (tmp_path / "config_deploiement.json").write_text(json.dumps({"url_portail": "https://p.fr"}), encoding="utf-8")
    script = (
        "import sys, os\n"
        f"sys.path.insert(0, {os.getcwd()!r})\n"
        "sys.frozen = True\n"
        f"sys.executable = {str(tmp_path / 'Suite_TICE.exe')!r}\n"
        "from suite import core\n"
        "print(core.charger_config().get('url_portail'))\n")
    r = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    assert r.stdout.strip().endswith("https://p.fr")
    assert not (tmp_path / "config_deploiement.json").exists()


def test_surveillance_des_fichiers_partages(tmp_path, monkeypatch):
    for attr in ("prets", "inventaire", "mouvements", "tickets", "db", "hist_interventions", "hist_imports",
                 "signature", "tampon"):
        monkeypatch.setattr(core.P, attr, str(tmp_path / f"{attr}.dat"))
    avant = core.etat_fichiers()
    # Écriture faite par ce poste : changement repéré, mais pas « externe »
    core.ajouter_pret("DUPONT Jean", "Clé USB", "")
    apres = core.etat_fichiers()
    assert core.changements(avant, apres) == ({"prets"}, False)
    # Écriture d'un autre poste (sans passer par la Suite TICE de ce poste)
    with open(core.P.tickets, "w", encoding="utf-8") as f:
        f.write("ID;Date\n1;01/01/2026\n")
    plus_tard = core.etat_fichiers()
    assert core.changements(apres, plus_tard) == ({"interventions"}, True)
    assert core.changements(plus_tard, core.etat_fichiers()) == (set(), False)
    # Suppression par ce poste (signature retirée dans Paramètres)
    core.ecrire_atomique(core.P.signature, b"png")
    a = core.etat_fichiers()
    core.supprimer_fichier(core.P.signature)
    assert core.changements(a, core.etat_fichiers()) == ({"documents"}, False)
    # Changement de dossier des données : nouvelle référence, rien à signaler
    monkeypatch.setattr(core.P, "prets", str(tmp_path / "autre.dat"))
    assert core.changements(plus_tard, core.etat_fichiers()) == (set(), False)
