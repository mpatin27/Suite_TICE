"""
Tests de l'interface (fenêtre, pages, raccourcis, douchette) sur un dossier de données temporaire.
Exécutés hors écran (QT_QPA_PLATFORM=offscreen) par GitHub Actions avant chaque publication.
Les tests s'enchaînent dans l'ordre du fichier et partagent la même fenêtre et la même base.
"""
import base64
import hashlib
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from cryptography.fernet import Fernet, InvalidToken  # noqa: E402
from PyQt5.QtCore import Qt, QCoreApplication, QEventLoop, QSettings, QTimer  # noqa: E402

QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
from PyQt5 import QtWebEngineWidgets  # noqa: E402,F401  (avant la création de QApplication)
from PyQt5.QtTest import QTest  # noqa: E402
from PyQt5.QtWidgets import QApplication, QPushButton  # noqa: E402

from suite import core, theme as T  # noqa: E402

COMPTES = [
    {"nom": "DUPONT Jean", "type": "Élève", "classe": "1G A", "login": "jdupont", "mdp": "Abc<&>12"},
    {"nom": "DUPONT Jeanne", "type": "Élève", "classe": "2nde 3", "login": "jdupont2", "mdp": "Zz9\\1"},
    {"nom": "MARTIN DE LA TOUR Anne", "type": "Enseignant", "classe": "-", "login": "amartin", "mdp": ""},
]
E = {}            # état partagé entre les tests : app, service, fenêtre, fichiers ouverts
ERREURS = []      # exceptions levées dans un slot Qt (sinon PyQt5 fermerait le processus)


def attendre(condition, delai=30):
    """Fait tourner la boucle Qt jusqu'à ce que condition() soit vraie (ou le délai écoulé)."""
    debut = time.time()
    while not condition() and time.time() - debut < delai:
        QApplication.processEvents()
        time.sleep(0.02)
    return condition()


@pytest.fixture(scope="module", autouse=True)
def environnement():
    tmp = tempfile.mkdtemp(prefix="tice_interface_")
    sauve = (core.fichier_config, core.ouvrir_fichier, sys.excepthook)
    core.P.recharger(tmp)
    local = os.path.join(tmp, "local")
    core.P.local = local
    core.P.session = os.path.join(local, "session.bin")
    core.P.impressions = os.path.join(local, "impr")
    core.P.ancienne_session = os.path.join(tmp, "tice_session.dat")
    core.P.essais_pin = os.path.join(local, "essais_pin.json")
    core.fichier_config = lambda: os.path.join(tmp, "config_lobby.json")
    core.sauvegarder_config({"assistant_fait": True})
    import suite.reglages
    suite.reglages._instance = QSettings(os.path.join(tmp, "reglages.ini"), QSettings.IniFormat)
    E["ouverts"] = []
    core.ouvrir_fichier = lambda p: E["ouverts"].append(p)
    sys.excepthook = lambda t, v, tb: ERREURS.append((t, v, tb))
    E["tmp"] = tmp
    E["app"] = QApplication.instance() or QApplication([])
    E["app"].setStyleSheet(T.QSS)
    yield
    for f in ("fen",):
        if E.get(f):
            E[f].close()
    core.fichier_config, core.ouvrir_fichier, sys.excepthook = sauve


@pytest.fixture(autouse=True)
def aucune_erreur_qt():
    ERREURS.clear()
    yield
    if ERREURS:
        import traceback
        t, v, tb = ERREURS[0]
        pytest.fail("Erreur dans un slot Qt :\n" + "".join(traceback.format_exception(t, v, tb)))


def cliquer_annuler():
    from suite.widgets import Toast
    for t in reversed(E["fen"].findChildren(Toast)):       # la notification la plus récente
        for b in t.findChildren(QPushButton):
            if b.text() == "Annuler" and b.isEnabled():
                b.click()
                QApplication.processEvents()
                return True
    return False


# ---------------------------------------------------------------------------
# Base chiffrée et session
# ---------------------------------------------------------------------------

def test_migration_base_v1():
    ancienne = base64.urlsafe_b64encode(hashlib.sha256(b"1234").digest())
    with open(core.P.db, "wb") as f:
        f.write(Fernet(ancienne).encrypt(json.dumps(COMPTES).encode()))
    from suite.service import ServiceBase
    svc = E["svc"] = ServiceBase()
    info = svc.deverrouiller("1234")
    assert info.get("migree") and info.get("pin_court")
    with open(core.P.db, "rb") as f:
        assert f.read().startswith(b"TICE2\n")
    assert os.listdir(core.P.sauvegardes)
    assert svc.comptes == COMPTES and svc.est_deverrouillee()
    assert not [f for f in os.listdir(E["tmp"]) if f.startswith(".tmp_") or f.endswith(".verrou")]


def test_session_et_changement_de_pin():
    from suite.service import ServiceBase
    svc = E["svc"]
    brut = open(core.P.session, "rb").read()
    assert b"1234" not in brut and svc.coffre.cle not in brut
    svc2 = ServiceBase()
    assert svc2.essayer_session() and svc2.comptes == COMPTES
    svc.changer_pin("1234", "nouveauPIN")
    assert core.Coffre.depuis_pin("nouveauPIN").lire() == COMPTES
    with pytest.raises(InvalidToken):
        svc.changer_pin("1234", "x")
    svc.verrouiller()
    assert not svc.est_deverrouillee() and not os.path.exists(core.P.session)
    svc.deverrouiller("nouveauPIN")


def test_fusion_et_suppression_par_le_service():
    svc = E["svc"]
    svc.fusionner([{"nom": "NOUVEAU Test", "type": "Élève", "classe": "TG1", "login": "ntest", "mdp": "p"}])
    assert svc.trouver("nouveau test") is not None
    svc.supprimer(["ntest"])
    assert svc.trouver("NOUVEAU Test") is None
    assert not os.path.exists(core.P.db + ".verrou")


def test_base_verrouillee_par_un_autre_poste():
    svc = E["svc"]
    with open(core.P.db + ".verrou", "w", encoding="utf-8") as f:
        f.write("POSTE-CDI;prof;01/01/2026 10:00:00")
    ancien = core.ATTENTE_VERROU
    core.ATTENTE_VERROU = 0.3
    try:
        with pytest.raises(core.FichierOccupe, match="POSTE-CDI"):
            svc.fusionner([{"nom": "AUTRE Poste", "type": "Élève", "classe": "TG1", "login": "autre", "mdp": "p"}])
    finally:
        core.ATTENTE_VERROU = ancien
        os.remove(core.P.db + ".verrou")
    assert svc.trouver("AUTRE Poste") is None


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def test_pdf_tableau_pense_betes_bon():
    from suite import pdf
    for nom, faire in (("tab.pdf", lambda c: pdf.tableau_recapitulatif(COMPTES, c)),
                       ("pb.pdf", lambda c: pdf.pense_betes(COMPTES, c)),
                       ("bon.pdf", lambda c: pdf.bon_de_pret("1", "01/01/2026", "DUPONT Jean", "Clé USB", "<b>", c))):
        chemin = os.path.join(E["tmp"], nom)
        faire(chemin)
        assert os.path.getsize(chemin) > 1000, nom


def test_signature_du_service_sur_les_documents():
    from PyQt5.QtGui import QImage, QPainter, QColor
    from suite import pdf
    scan = os.path.join(E["tmp"], "scan.png")
    img = QImage(600, 300, QImage.Format_RGB32)
    img.fill(QColor("#f8f6f1"))                          # fond blanc cassé d'un scan
    p = QPainter(img)
    p.fillRect(150, 120, 300, 12, QColor("#1b2a6b"))     # le trait
    p.end()
    img.save(scan)
    donnees = pdf.preparer_signature(scan)
    sig = QImage.fromData(donnees)
    assert sig.width() < 330 and sig.height() < 40       # recadrée sur le trait
    assert QColor.fromRgba(sig.pixel(1, 1)).alpha() == 0  # fond transparent
    vide = os.path.join(E["tmp"], "vide.png")
    blanc = QImage(50, 50, QImage.Format_RGB32)
    blanc.fill(QColor("white"))
    blanc.save(vide)
    assert pdf.preparer_signature(vide) is None
    with open(core.P.signature, "wb") as f:
        f.write(donnees)
    try:
        chemin = os.path.join(E["tmp"], "bon_signe.pdf")
        pdf.bon_de_pret("2", "01/01/2026", "DUPONT Jean", "PC portable", "", chemin, "08/01/2026")
        assert os.path.getsize(chemin) > 1000
        # Tampon distinct de la signature : les deux sont apposés (tampon par-dessus), ou le tampon seul
        tampon = QImage(400, 400, QImage.Format_ARGB32)
        tampon.fill(QColor(0, 0, 0, 0))
        p = QPainter(tampon)
        p.setBrush(QColor("#1f4fa3"))
        p.drawEllipse(20, 20, 360, 360)
        p.end()
        tampon.save(core.P.tampon)
        assert pdf.tampon_service() is not None
        pdf.bon_de_pret("3", "01/01/2026", "DUPONT Jean", "PC portable", "", chemin, "08/01/2026")
        assert os.path.getsize(chemin) > 1000
        os.remove(core.P.signature)
        pdf.bon_de_pret("4", "01/01/2026", "DUPONT Jean", "PC portable", "", chemin, "08/01/2026")
        assert os.path.getsize(chemin) > 1000
    finally:
        for f in (core.P.signature, core.P.tampon):
            if os.path.exists(f):
                os.remove(f)


@pytest.mark.skipif(os.environ.get("QT_QPA_PLATFORM") == "offscreen",
                    reason="QtWebEngine ne fonctionne pas hors écran : lancer avec QT_QPA_PLATFORM=windows")
def test_attestation_qtwebengine():
    from suite import pdf
    gen = pdf.GenerateurAttestation()
    fin = {}
    gen.termine.connect(lambda c, o: fin.update(c=c, o=o))
    chemin = os.path.join(E["tmp"], "att.pdf")
    gen.generer(False, "MARTIN DE LA TOUR Anne", "", "-", "01/01/2026", "Motif \\1 <balise>", chemin)
    assert attendre(lambda: fin, 60)
    assert fin.get("o") and os.path.getsize(chemin) > 1000


# ---------------------------------------------------------------------------
# Fenêtre
# ---------------------------------------------------------------------------

def test_navigation_dans_toutes_les_pages():
    from suite.main import FenetrePrincipale
    fen = E["fen"] = FenetrePrincipale()
    fen.show()
    for cle in list(fen.pages):
        fen.aller(cle)
        QApplication.processEvents()
    assert len(fen.pages) == 9
    assert fen.reglages.value("fenetre/page") in fen.pages
    fen.ouvrir_fiche("DUPONT Jean")
    QApplication.processEvents()
    assert fen.p_fiche.isVisible()


def test_verrouillage_session_windows_et_delai_pin():
    fen = E["fen"]
    assert fen.service.est_deverrouillee()
    fen._session_windows_verrouillee()
    QApplication.processEvents()
    assert not fen.service.est_deverrouillee()
    assert any("session Windows" in l[3] for l in core.journal())
    fen.aller("acl")
    QApplication.processEvents()
    assert fen.page_active() is None
    verrou = fen.pages["acl"].verrou
    for _ in range(3):
        verrou.pin.setText("mauvais")
        verrou.valider()
        QApplication.processEvents()
    assert not verrou.pin.isEnabled() and "Réessayez" in verrou.message.text()
    core.reussite_pin()
    verrou._maj_attente()
    assert verrou.pin.isEnabled()
    verrou.pin.setText("nouveauPIN")
    verrou.valider()
    QApplication.processEvents()
    assert fen.service.est_deverrouillee() and not os.path.exists(core.P.essais_pin)


def test_suppression_annulable_et_export_csv():
    fen = E["fen"]
    acl = fen.p_acl
    acl.filtrer()
    QApplication.processEvents()
    n_avant = len(fen.service.comptes)
    acl.table.selectRow(0)
    QApplication.processEvents()
    nom = acl.selection()[0]["nom"]
    acl.supprimer()
    QApplication.processEvents()
    assert len(fen.service.comptes) == n_avant - 1
    assert cliquer_annuler() and fen.service.trouver(nom)
    E["ouverts"].clear()
    acl.exporter_csv(True)
    assert E["ouverts"] and E["ouverts"][-1].startswith(core.P.impressions) and E["ouverts"][-1].endswith(".csv")


def test_raccourcis_communs():
    fen, app = E["fen"], E["app"]
    fen.aller("interventions")
    fen.activateWindow()
    fen._vers_page("nouveau")
    QApplication.processEvents()
    assert app.focusWidget() is fen.p_interventions.lieu or fen.p_interventions.lieu.hasFocus()
    fen.aller("acl")
    fen._vers_page("focus_recherche")
    QApplication.processEvents()
    assert app.focusWidget() is fen.p_acl.recherche


# ---------------------------------------------------------------------------
# Interventions
# ---------------------------------------------------------------------------

def test_interventions_ajout_resolution_suppression():
    fen = E["fen"]
    pi = fen.p_interventions
    fen.aller("interventions")
    pi.lieu.setText("Salle 102")
    pi.demandeur.setText("DUPONT Jean")
    pi.probleme.setPlainText("Vidéoprojecteur muet")
    pi.ajouter()
    QApplication.processEvents()
    tk = core.tickets()[0]
    assert tk["lieu"] == "Salle 102" and pi.table.rowCount() == 1
    pi.changer_statut(tk, "Résolu")
    QApplication.processEvents()
    assert core.tickets()[0]["statut"] == "Résolu" and core.tickets()[0]["resolu"]
    assert cliquer_annuler() and core.tickets()[0]["statut"] == "À faire"
    pi.supprimer(core.tickets()[0])
    QApplication.processEvents()
    assert not core.tickets() and cliquer_annuler() and len(core.tickets()) == 1
    assert not os.path.exists(core.P.tickets + ".verrou")


def test_intervention_ajoutee_par_un_autre_poste_conservee():
    """La page enregistre sur la version du fichier relue sous verrou, jamais sur sa copie en mémoire."""
    fen = E["fen"]
    pi = fen.p_interventions
    pi.actualiser()
    autre = core.nouveau_ticket("CDI", "MARTIN Anne", "Imprimante bloquée")
    core.enregistrer_tickets(core.tickets() + [autre])      # écrit par un autre poste
    tk = next(t for t in pi.liste if t["lieu"] == "Salle 102")
    pi.changer_statut(tk, "En cours")
    QApplication.processEvents()
    lieux = {t["lieu"]: t["statut"] for t in core.tickets()}
    assert lieux == {"Salle 102": "En cours", "CDI": "À faire"}


def test_intervention_supprimee_ailleurs():
    fen = E["fen"]
    pi = fen.p_interventions
    pi.actualiser()
    tk = next(t for t in pi.liste if t["lieu"] == "CDI")
    core.enregistrer_tickets([t for t in core.tickets() if t["id"] != tk["id"]])
    assert pi._modifier(tk["id"], statut="Résolu") is False
    assert all(t["id"] != tk["id"] for t in core.tickets())


# ---------------------------------------------------------------------------
# Prêts, inventaire, douchette
# ---------------------------------------------------------------------------

def test_planche_d_etiquettes_entamee():
    from suite import pdf
    # Cases libres de la planche en cours d'abord, dans l'ordre, puis planches neuves
    assert pdf.positions_etiquettes(5, [10, 3, 4]) == [(0, 3), (0, 4), (0, 10), (1, 0), (1, 1)]
    assert pdf.positions_etiquettes(3, None) == [(0, 0), (0, 1), (0, 2)]
    assert pdf.positions_etiquettes(2, []) == [(0, 0), (0, 1)]                     # planche entièrement utilisée
    assert pdf.positions_etiquettes(30, None)[-1] == (1, 5)
    # Cases encore libres sur la planche qui reste en main après l'impression
    assert pdf.cases_occupees_apres({0, 1}, pdf.positions_etiquettes(2, [2, 3, 7])) == {0, 1, 2, 3}
    assert pdf.cases_occupees_apres({0}, pdf.positions_etiquettes(26, list(range(1, 24)))) == {0, 1, 2}
    assert pdf.cases_occupees_apres(set(), pdf.positions_etiquettes(24, None)) == set()   # planche finie : neuve
    assert pdf.cases_occupees_apres(set(range(20)), pdf.positions_etiquettes(4, list(range(20, 24)))) == set()


def test_choix_des_cases_d_etiquettes(monkeypatch):
    from suite.pages import prets as page_prets
    from suite.reglages import reglages
    reglages().setValue("etiquettes/occupees", "0,1")
    dlg = page_prets.DialogueEtiquettes(E["fen"], 5)
    assert dlg.occupees == {0, 1}                       # la planche entamée est retrouvée
    dlg.cases[2].click()                                # case déjà décollée : exclue
    assert dlg.libres() == list(range(3, 24))
    assert "5 sur cette planche" in dlg.resume.text()
    dlg.planche_neuve()
    assert dlg.libres() == list(range(24))
    dlg.close()

    core.enregistrer_inventaire([{"id": "1", "materiel": "Chargeur PC", "quantite": 3, "note": ""}])
    reglages().setValue("etiquettes/occupees", "0,1,2,3")

    class Accepte(page_prets.DialogueEtiquettes):
        def exec_(self):
            return self.Accepted
    monkeypatch.setattr(page_prets, "DialogueEtiquettes", Accepte)
    E["ouverts"].clear()
    E["fen"].p_prets.etiquettes(None)
    assert E["ouverts"] and os.path.getsize(E["ouverts"][-1]) > 1000
    assert reglages().value("etiquettes/occupees") == "0,1,2,3,4,5,6"      # 3 étiquettes posées après les 4 cases utilisées


def test_actualisation_quand_un_autre_poste_enregistre(monkeypatch):
    from suite import main as module_main
    fen = E["fen"]
    fen.aller("prets")
    pp = fen.p_prets
    pp.onglets.selectionner(0)
    pp.emprunteur.setText("Saisie en cours")             # ce qu'on tape ne doit pas être effacé
    sauvegarde = open(core.P.prets, "rb").read() if os.path.exists(core.P.prets) else None
    core.ajouter_pret("BERNARD Zoé", "Souris", "")      # le fichier des prêts existe, avec son en-tête
    pp.actualiser()
    fen.surveillance.verifier()                           # référence
    QApplication.processEvents()
    textes = []
    monkeypatch.setattr(module_main, "toast", lambda _w, texte, *_a: textes.append(texte))
    # Un autre poste enregistre un prêt : la Suite TICE de ce poste ne l'a pas écrit
    ligne = ["999", "14/12/2026", "MARTIN Paul", "Vidéoprojecteur", "En cours", "", "", "", "", ""]
    with open(core.P.prets, "a", encoding="utf-8", newline="") as f:
        f.write(";".join(ligne[:len(core.ENTETE_PRETS)]) + "\r\n")
    fen.surveillance.verifier()
    QApplication.processEvents()
    noms = [pp.t_cours.item(r, 1).text() for r in range(pp.t_cours.rowCount())]
    assert "MARTIN Paul" in noms
    assert pp.emprunteur.text() == "Saisie en cours"
    assert textes and "autre poste" in textes[-1]
    # Un enregistrement fait ici ne déclenche pas le message
    textes.clear()
    core.ajouter_pret("DURAND Léa", "Clé USB", "")
    fen.surveillance.verifier()
    QApplication.processEvents()
    assert not textes
    # La base des comptes modifiée ailleurs est relue (page ACL affichée)
    if fen.service.est_deverrouillee():
        relues = []
        monkeypatch.setattr(fen.service, "recharger", lambda: relues.append(1))
        fen.aller("acl")
        donnees = open(core.P.db, "rb").read()
        os.utime(core.P.db, None)
        with open(core.P.db, "wb") as f:
            f.write(donnees)
        os.utime(core.P.db, (1, 1))
        fen.surveillance.verifier()
        QApplication.processEvents()
        assert relues
        fen.aller("prets")
    pp.emprunteur.clear()
    if sauvegarde is None:
        os.remove(core.P.prets)
    else:
        core.ecrire_atomique(core.P.prets, sauvegarde)
    fen.surveillance.verifier()
    QApplication.processEvents()


def test_sortie_et_entree_depuis_l_inventaire(monkeypatch):
    from suite.pages import prets as page_prets
    core.enregistrer_inventaire([{"id": "1", "materiel": "Câble HDMI", "quantite": 4, "note": "", "code": "CH"}])
    pp = E["fen"].p_prets
    E["fen"].aller("prets")
    pp.actualiser()
    article = core.inventaire()[0]
    # Sortie de CH-02 avec justificatif, puis annulation par le bandeau
    dlg = page_prets.DialogueMouvement(pp, article, 0)
    assert [dlg.exemplaire.itemText(i) for i in range(dlg.exemplaire.count())] == ["CH-01", "CH-02", "CH-03", "CH-04"]
    dlg.exemplaire.setCurrentIndex(1)
    dlg.motif.setText("Connecteur cassé")
    monkeypatch.setattr(page_prets.DialogueMouvement, "exec_", lambda self: (
        self.exemplaire.setCurrentIndex(1), self.motif.setText("Connecteur cassé"), self.Accepted)[-1])
    pp.mouvement_article(article, 0)
    QApplication.processEvents()
    assert core.exemplaires(core.inventaire()[0]) == ["CH-01", "CH-03", "CH-04"]
    assert core.mouvements()[0]["motif"] == "Connecteur cassé"
    # L'étiquette sortie, scannée, dit pourquoi elle n'est plus là
    textes = []
    monkeypatch.setattr(page_prets, "toast", lambda _w, texte, *_a: textes.append(texte))
    pp.scanner("ch-2")
    assert textes and "sorti de l'inventaire" in textes[-1] and "Connecteur cassé" in textes[-1]
    assert cliquer_annuler() and core.exemplaires(core.inventaire()[0]) == ["CH-01", "CH-02", "CH-03", "CH-04"]
    # Entrée de 2 exemplaires, avec leurs seules étiquettes
    monkeypatch.setattr(page_prets.DialogueMouvement, "exec_", lambda self: (
        self.segments.selectionner(1), self.nombre.setValue(2), self.imprimer.setChecked(True), self.Accepted)[-1])
    monkeypatch.setattr(page_prets.DialogueEtiquettes, "exec_", lambda self: self.Accepted)
    imprimees = []
    monkeypatch.setattr(page_prets.pdf, "etiquettes", lambda liste, chemin, libres=None: imprimees.append(liste) or chemin)
    pp.mouvement_article(core.inventaire()[0], 1)
    assert core.inventaire()[0]["quantite"] == 6
    assert [c for c, _l in imprimees[-1]] == ["CH-05", "CH-06"]
    # Historique des mouvements
    h = page_prets.DialogueMouvements(pp)
    assert h.table.rowCount() == 3 and h.table.item(0, 1).text() == "Entrée"
    h.close()


def test_inventaire_etiquettes_et_douchette(monkeypatch):
    fen = E["fen"]
    core.enregistrer_inventaire([{"id": "1", "materiel": "Chargeur PC", "quantite": 3, "note": ""}])
    pp = fen.p_prets
    fen.aller("prets")
    QApplication.processEvents()
    E["ouverts"].clear()
    from suite.pages import prets as page_prets
    monkeypatch.setattr(page_prets.DialogueEtiquettes, "exec_", lambda self: self.Accepted)
    pp.etiquettes(None)
    assert E["ouverts"] and os.path.getsize(E["ouverts"][-1]) > 1000
    pp.scanner("cpc-02")
    QApplication.processEvents()
    assert pp.materiel.text() == "Chargeur PC" and pp.exemplaire == "CPC-02"
    pp.emprunteur.setText("DUPONT Jean")
    pp.email.setText("j.dupont@exemple.fr")
    pp.ajouter()
    QApplication.processEvents()
    p = core.pret_de_l_exemplaire("CPC-02")
    assert p and p["email"] == "j.dupont@exemple.fr" and pp.exemplaire == ""
    pp.scanner("CPC-02")
    QApplication.processEvents()
    assert core.pret_de_l_exemplaire("CPC-02") is None
    assert cliquer_annuler() and core.pret_de_l_exemplaire("CPC-02")
    pp.emprunteur.setText("CPC-03")
    pp._entree(pp.emprunteur, pp.materiel)
    QApplication.processEvents()
    assert pp.exemplaire == "CPC-03" and pp.emprunteur.text() == ""
    pp.scanner("ZZZ-01")


def test_article_modifie_ailleurs_pendant_l_edition(monkeypatch):
    from suite.pages import prets as page_prets
    fen = E["fen"]
    pp = fen.p_prets
    article = core.inventaire()[0]

    class Dialogue:
        def __init__(self, *_a):
            from PyQt5.QtWidgets import QLineEdit, QSpinBox
            self.materiel, self.code, self.note, self.quantite = QLineEdit("Chargeur PC"), QLineEdit(""), QLineEdit(""), QSpinBox()
            self.quantite.setValue(5)

        def exec_(self):
            # Pendant que la fenêtre est ouverte, un autre poste ajoute un article
            core.modifier_inventaire(lambda a: a.append({"id": "2", "materiel": "Souris", "quantite": 2, "note": "", "code": ""}))
            return True
    monkeypatch.setattr(page_prets, "DialogueArticle", Dialogue)
    pp.editer_article(article)
    QApplication.processEvents()
    inv = {a["materiel"]: a["quantite"] for a in core.inventaire()}
    assert inv == {"Chargeur PC": 5, "Souris": 2}


def test_prets_en_retard_filtre_et_relance(monkeypatch):
    from suite.pages import prets as page_prets
    fen = E["fen"]
    pp = fen.p_prets
    hier = (datetime.now() - timedelta(days=1)).strftime("%d/%m/%Y")
    core.ajouter_pret("PETIT Paul", "Câble HDMI", "", prevu=hier, email="p.petit@exemple.fr")
    core.ajouter_pret("PETIT Paul", "Souris", "", prevu=hier, email="P.Petit@exemple.fr")
    core.ajouter_pret("SANS Adresse", "Clé USB", "", prevu=hier)
    fen.aller("prets")
    pp.onglets.selectionner(0)
    pp._changer_onglet(0)
    QApplication.processEvents()
    assert len(pp.retards) == 3 and pp.b_relancer.isVisible()
    assert "dont 3 en retard" in pp.entete.sous_titre.text()
    pp.f_retard.setChecked(True)
    QApplication.processEvents()
    assert pp.t_cours.rowCount() == 3
    pp.f_retard.setChecked(False)
    QApplication.processEvents()
    assert pp.t_cours.rowCount() == 4
    ouverts, textes = [], []
    monkeypatch.setattr(page_prets.webbrowser, "open", ouverts.append)
    monkeypatch.setattr(page_prets, "confirmer", lambda _p, _t, texte, _b: textes.append(texte) or True)
    pp.relancer_retards()
    assert len(ouverts) == 1 and ouverts[0].startswith("mailto:p.petit@exemple.fr")
    assert "SANS Adresse" in textes[0]


def test_douchette_hors_champ_de_saisie():
    from suite.douchette import LecteurCodes
    fen, app = E["fen"], E["app"]
    recu = []
    lect = LecteurCodes(app)
    app.installEventFilter(lect)
    lect.code.connect(recu.append)
    try:
        fen.aller("interventions")
        cible = fen.boutons_nav["interventions"]     # un bouton : pas un champ de saisie
        QApplication.setActiveWindow(fen)            # hors écran, la fenêtre n'est pas activée d'elle-même
        cible.setFocus()
        QApplication.processEvents()
        assert QApplication.focusWidget() is cible
        QTest.keyClicks(cible, "CPC-01")
        QTest.keyClick(cible, Qt.Key_Return)
        assert recu == ["CPC-01"]
        recu.clear()
        for c in "CPC-01":
            QTest.keyClick(cible, c)
            QTest.qWait(120)
        QTest.keyClick(cible, Qt.Key_Return)
        assert recu == []
    finally:
        app.removeEventFilter(lect)


def test_memoire_des_colonnes():
    fen = E["fen"]
    t = fen.p_prets.t_cours
    fen.aller("prets")
    QApplication.processEvents()
    t.horizontalHeader().resizeSection(1, 260)
    QApplication.processEvents()
    assert dict(fen.reglages.value("tables/prets_cours/largeurs") or {}).get("1") in (260, "260")


# ---------------------------------------------------------------------------
# Statistiques, diagnostic, recherche, aide
# ---------------------------------------------------------------------------

def test_statistiques_interventions():
    fen = E["fen"]
    tk = core.nouveau_ticket("Salle 102", "DUPONT Jean", "Souris HS")
    tk.update(statut="Résolu", resolu=datetime.now().strftime("%d/%m/%Y"))
    core.modifier_tickets(lambda liste: liste.append(tk))
    fen.aller("statistiques")
    QApplication.processEvents()
    ps = fen.p_statistiques
    assert ps.t_tickets.valeur.text() == "2"
    assert ps.t_delai.valeur.text() == "< 1 j"
    assert ps.g_lieux.donnees[0] == ("Salle 102", 2)
    assert sum(v for _l, v in ps.g_tk_mois.donnees) == 2


def test_diagnostic_lance_seulement_sur_demande():
    fen = E["fen"]
    pd = fen.p_diagnostic
    fen.aller("diagnostic")
    QApplication.processEvents()
    assert pd.pile.currentIndex() == 0 and pd.lecture is None and not pd.minuteur.isActive()
    pd.imprimer()                       # Ctrl+P avant le lancement : rien
    assert not os.path.isdir(core.P.rapports) or not os.listdir(core.P.rapports)
    pd.lancer()
    assert pd.pile.currentIndex() == 1 and pd.minuteur.isActive()
    assert attendre(lambda: not pd.lecture.isRunning(), 60)
    QApplication.processEvents()
    assert pd.v_modele.text() != "Lecture…" and pd.v_cpu.text() != "Lecture…"
    fen.aller("accueil")
    QApplication.processEvents()
    assert not pd.minuteur.isActive()
    if pd.fil:
        attendre(lambda: not pd.fil.isRunning(), 60)


def test_recherche_globale():
    from suite.recherche import PaletteRecherche
    pal = PaletteRecherche(E["fen"])
    for q in ("", "salle", "cpc", "dupont", "etiquettes", "raccourcis"):
        pal.champ.setText(q)
        pal.remplir()
        QApplication.processEvents()
    assert pal.liste.count() > 1
    pal.close()


def test_aide_assistant_parametres():
    from suite.aide import DialogueRaccourcis
    from suite.assistant import Assistant
    fen = E["fen"]
    DialogueRaccourcis(fen)
    a = Assistant(fen)
    for i in range(4):
        a.aller(i)
    fen.aller("parametres")
    fen.p_parametres.copier_diagnostic()
    assert "DIAGNOSTIC SUITE TICE" in E["app"].clipboard().text()
    # Signature choisie depuis Paramètres, puis retirée
    from suite.pages import parametres
    pp = fen.p_parametres
    ancien = parametres.QFileDialog.getOpenFileName
    parametres.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (os.path.join(E["tmp"], "scan.png"), ""))
    try:
        pp.choisir_signature()
    finally:
        parametres.QFileDialog.getOpenFileName = ancien
    assert os.path.isfile(core.P.signature) and pp.b_retirer_sig.isVisibleTo(pp)
    pp.retirer_signature()
    assert not os.path.exists(core.P.signature) and not pp.b_retirer_sig.isVisibleTo(pp)
    # Tampon : emplacement à part, indépendant de la signature
    parametres.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (os.path.join(E["tmp"], "scan.png"), ""))
    try:
        pp.choisir_tampon()
    finally:
        parametres.QFileDialog.getOpenFileName = ancien
    assert os.path.isfile(core.P.tampon) and not os.path.exists(core.P.signature)
    assert pp.b_retirer_tampon.isVisibleTo(pp) and not pp.b_retirer_sig.isVisibleTo(pp)
    pp.retirer_tampon()
    assert not os.path.exists(core.P.tampon) and not pp.b_retirer_tampon.isVisibleTo(pp)
