"""Suite TICE — application unique (point d'entrée)."""
import os
import sys
import time
import ctypes
import ctypes.wintypes
import threading
import webbrowser
from datetime import datetime

if __package__ in (None, ""):
    # Lancement direct (python suite/main.py) ou exécutable PyInstaller
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "suite"

from PyQt5.QtCore import Qt, QTimer, QSize, QCoreApplication, QObject, QEvent, pyqtSignal
from PyQt5.QtGui import QIcon, QFont, QKeySequence
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QHBoxLayout, QVBoxLayout, QLabel,
                             QStackedWidget, QButtonGroup, QShortcut, QAbstractScrollArea)

# QtWebEngine (attestations) doit être chargé avant la création de QApplication
QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
from PyQt5 import QtWebEngineWidgets  # noqa: F401,E402  (chargement anticipé obligatoire)

from suite import core, theme as T, icons  # noqa: E402
# Le thème doit être choisi avant l'import des composants (leurs couleurs par défaut en dépendent)
T.appliquer(core.charger_config().get("theme", "clair"))
from suite.widgets import bouton, LogoApplication, EcranVerrou, toast  # noqa: E402
from suite.service import ServiceBase  # noqa: E402
from suite.reglages import reglages  # noqa: E402

WM_WTSSESSION_CHANGE = 0x02B1
WTS_SESSION_LOCK = 0x7


class SurveillanceDonnees(QObject):
    """Regarde toutes les 5 secondes, et au retour sur la fenêtre, si un fichier partagé a changé.
    Seules la date et la taille sont lues, hors de l'interface : un partage réseau lent ne la fige jamais."""
    change = pyqtSignal(object, bool)          # groupes modifiés, au moins un par un autre poste
    INTERVALLE = 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self._etat = None
        self._verrou = threading.Lock()
        self._reveil = threading.Event()
        self._arret = threading.Event()

    def demarrer(self):
        threading.Thread(target=self._boucle, name="surveillance-donnees", daemon=True).start()

    def arreter(self):
        self._arret.set()
        self._reveil.set()

    def maintenant(self):
        self._reveil.set()

    def _boucle(self):
        while not self._arret.is_set():
            self.verifier()
            self._reveil.wait(self.INTERVALLE)
            self._reveil.clear()

    def verifier(self):
        with self._verrou:
            try:
                apres = core.etat_fichiers()
            except Exception:
                return
            avant, self._etat = self._etat, apres
        if avant is None:
            return
        groupes, externe = core.changements(avant, apres)
        if groupes:
            self.change.emit(groupes, externe)


class PageProtegee(QStackedWidget):
    """Affiche l'écran de verrouillage tant que la base n'est pas ouverte."""

    def __init__(self, service, page, module, texte):
        super().__init__()
        self.service = service
        self.page = page
        self.verrou = EcranVerrou(service, module, texte)
        self.addWidget(self.verrou)
        self.addWidget(page)
        service.etat_change.connect(self._maj)
        self._maj(service.est_deverrouillee())

    def _maj(self, ouverte):
        if ouverte:
            self.setCurrentWidget(self.page)
        else:
            self.verrou.actualiser()
            self.setCurrentWidget(self.verrou)

    def actualiser(self):
        if self.service.est_deverrouillee() and hasattr(self.page, "actualiser"):
            self.page.actualiser()
        elif not self.service.est_deverrouillee():
            self.verrou.actualiser()


class FenetrePrincipale(QMainWindow):
    NAV = [
        # clé, libellé, icône, raccourci
        ("accueil", "Accueil", "accueil"),
        ("acl", "Base ACL", "base"),
        ("fiche", "Fiche utilisateur", "fiche"),
        ("attestations", "Attestations", "attestation"),
        ("prets", "Prêts de matériel", "pret"),
        ("diagnostic", "Diagnostic PC", "diagnostic"),
        ("interventions", "Interventions", "outil"),
        ("statistiques", "Statistiques", "activite"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Suite TICE")
        self.setMinimumSize(1180, 720)
        self.resize(1360, 840)
        # Taille, position et état (agrandie ou non) de la dernière fermeture, propres à ce poste
        self.reglages = reglages()
        geometrie = self.reglages.value("fenetre/geometrie")
        if geometrie is not None:
            self.restoreGeometry(geometrie)
        ico = core.ressource("icone.ico")
        if os.path.exists(ico):
            self.setWindowIcon(QIcon(ico))
        self.setAcceptDrops(True)
        self._notif_session = False

        self.service = ServiceBase()
        core.purger_impressions()

        racine = QWidget()
        racine.setObjectName("Racine")
        self.setCentralWidget(racine)
        lay = QHBoxLayout(racine)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._construire_sidebar())

        self.pile = QStackedWidget()
        self.pile.setObjectName("Pages")
        lay.addWidget(self.pile, 1)

        from suite.pages.accueil import PageAccueil
        from suite.pages.acl import PageACL
        from suite.pages.fiche import PageFiche
        from suite.pages.attestations import PageAttestations
        from suite.pages.prets import PagePrets
        from suite.pages.diagnostic import PageDiagnostic
        from suite.pages.parametres import PageParametres
        from suite.pages.statistiques import PageStatistiques
        from suite.pages.interventions import PageInterventions

        self.p_accueil = PageAccueil(self)
        self.p_acl = PageACL(self)
        self.p_fiche = PageFiche(self)
        self.p_attestations = PageAttestations(self)
        self.p_prets = PagePrets(self)
        self.p_diagnostic = PageDiagnostic(self)
        self.p_parametres = PageParametres(self)
        self.p_statistiques = PageStatistiques(self)
        self.p_interventions = PageInterventions(self)

        self.pages = {
            "accueil": self.p_accueil,
            "acl": PageProtegee(self.service, self.p_acl, "acl",
                                "Saisissez le code PIN pour afficher les comptes réseau."),
            "fiche": PageProtegee(self.service, self.p_fiche, "fiche",
                                  "La fiche utilisateur a besoin de la base pour retrouver les comptes."),
            "attestations": self.p_attestations,
            "prets": self.p_prets,
            "diagnostic": self.p_diagnostic,
            "parametres": self.p_parametres,
            "statistiques": self.p_statistiques,
            "interventions": self.p_interventions,
        }
        for p in self.pages.values():
            self.pile.addWidget(p)

        self.service.etat_change.connect(self._maj_session)
        self.service.essayer_session()
        self._maj_session(self.service.est_deverrouillee())

        self._a_actualiser, self._externe = set(), False
        self._minuteur_changements = QTimer(self)
        self._minuteur_changements.setSingleShot(True)
        self._minuteur_changements.timeout.connect(self._appliquer_changements)
        self.surveillance = SurveillanceDonnees(self)
        self.surveillance.change.connect(self._donnees_changees)

        self.minuteur = QTimer(self)
        self.minuteur.timeout.connect(self._verifier_expiration)
        self.minuteur.start(30_000)

        for i, (cle, _l, _i) in enumerate(self.NAV):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self).activated.connect(lambda c=cle: self.aller(c))
        for touches, action in (("Ctrl+K", self.rechercher), ("Ctrl+L", self._action_session),
                                ("Ctrl+N", lambda: self._vers_page("nouveau")),
                                ("Ctrl+F", lambda: self._vers_page("focus_recherche")),
                                ("Ctrl+P", lambda: self._vers_page("imprimer")),
                                ("F5", self.actualiser_page), ("F1", self.aide_raccourcis),
                                ("Ctrl+,", lambda: self.aller("parametres"))):
            QShortcut(QKeySequence(touches), self).activated.connect(action)
        derniere = str(self.reglages.value("fenetre/page") or "accueil")
        self.aller(derniere if derniere in self.pages else "accueil")
        if core.est_compile():
            QTimer.singleShot(5000, self.verifier_maj)

    def verifier_maj(self, manuel=False):
        from suite.mises_a_jour import VerificationMaj
        if getattr(self, "_fil_maj", None) and self._fil_maj.isRunning():
            return
        self._fil_maj = VerificationMaj(self)
        self._fil_maj.trouvee.connect(self._maj_trouvee)
        if manuel:
            self._fil_maj.trouvee.connect(lambda _i: self.afficher_maj())
            self._fil_maj.aucune.connect(lambda raison: toast(self, raison, "info"))
        self._fil_maj.start()

    def _maj_trouvee(self, info):
        self.info_maj = info
        self.btn_maj.setText(f"  Version {info['version']} disponible")
        self.btn_maj.show()

    def afficher_maj(self):
        if self.info_maj:
            from suite.dialogue_maj import DialogueMaj
            DialogueMaj(self, self.info_maj).exec_()

    def rechercher(self):
        from suite.recherche import PaletteRecherche
        PaletteRecherche(self).exec_()

    def aide_raccourcis(self):
        from suite.aide import DialogueRaccourcis
        DialogueRaccourcis(self).exec_()

    # ---- page affichée ----
    def page_active(self):
        """Page réellement affichée (None si c'est l'écran de verrouillage)."""
        w = self.pile.currentWidget()
        if isinstance(w, PageProtegee):
            return w.page if self.service.est_deverrouillee() else None
        return w

    def _vers_page(self, methode):
        p = self.page_active()
        if p is not None and hasattr(p, methode):
            getattr(p, methode)()

    def actualiser_page(self):
        w = self.pile.currentWidget()
        methode = getattr(w, "actualiser_tout", None) or getattr(w, "actualiser", None)
        if methode:
            methode()
            toast(self, "Page actualisée", "info")

    # ---- douchette ----
    def code_scanne(self, code):
        self.aller("prets")
        self.p_prets.scanner(code)

    # ---- glisser-déposer d'un PDF CMIL n'importe où dans la fenêtre ----
    def dragEnterEvent(self, e):
        from suite.pages.acl import PageACL
        if PageACL.pdf_glisse(e):
            e.acceptProposedAction()

    def dropEvent(self, e):
        from suite.pages.acl import PageACL
        fichier = PageACL.pdf_glisse(e)
        if fichier:
            e.acceptProposedAction()
            self.aller("acl")
            QTimer.singleShot(0, lambda: self.p_acl.importer_pdf(fichier))

    # ---- verrouillage de la session Windows (Win+L) ----
    def showEvent(self, e):
        super().showEvent(e)
        if not self._notif_session:
            try:
                self._notif_session = bool(ctypes.windll.wtsapi32.WTSRegisterSessionNotification(int(self.winId()), 0))
            except (AttributeError, OSError):
                pass

    def nativeEvent(self, type_evenement, message):
        if type_evenement == b"windows_generic_MSG":
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == WM_WTSSESSION_CHANGE and msg.wParam == WTS_SESSION_LOCK:
                QTimer.singleShot(0, self._session_windows_verrouillee)
        return super().nativeEvent(type_evenement, message)

    def _session_windows_verrouillee(self):
        if self.service.est_deverrouillee() and core.charger_config().get("verrou_windows", True):
            self.service.verrouiller()
            core.journaliser("Base verrouillée (session Windows verrouillée)")

    def eventFilter(self, obj, ev):
        if obj is getattr(self, "btn_recherche", None) and ev.type() == ev.Resize:
            l = self._lbl_raccourci
            l.adjustSize()
            l.move(obj.width() - l.width() - 10, (obj.height() - l.height()) // 2)
        return super().eventFilter(obj, ev)

    # ------------------------------------------------------------------
    def _construire_sidebar(self):
        bar = QFrame()
        bar.setObjectName("Sidebar")
        bar.setFixedWidth(248)
        lay = QVBoxLayout(bar)
        lay.setContentsMargins(14, 20, 14, 16)
        lay.setSpacing(4)

        marque = QHBoxLayout()
        marque.setSpacing(11)
        marque.setContentsMargins(6, 0, 0, 0)
        marque.addWidget(LogoApplication(38))
        txt = QVBoxLayout()
        txt.setSpacing(0)
        t = QLabel("Suite TICE")
        t.setObjectName("SidebarTitre")
        s = QLabel("Lycée François 1er")
        s.setObjectName("SidebarSousTitre")
        txt.addWidget(t)
        txt.addWidget(s)
        marque.addLayout(txt, 1)
        lay.addLayout(marque)
        lay.addSpacing(14)
        self.btn_recherche = bouton("Rechercher", "recherche", "nav", couleur_icone="#8d9aa5")
        self.btn_recherche.setObjectName("BoutonRecherche")
        self.btn_recherche.setIconSize(QSize(16, 16))
        self.btn_recherche.setToolTip("Recherche globale  (Ctrl+K)")
        self.btn_recherche.clicked.connect(self.rechercher)
        self._lbl_raccourci = QLabel("Ctrl K", self.btn_recherche)
        self._lbl_raccourci.setObjectName("RaccourciRecherche")
        self._lbl_raccourci.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.btn_recherche.installEventFilter(self)
        lay.addWidget(self.btn_recherche)
        lay.addSpacing(10)

        self.groupe_nav = QButtonGroup(self)
        self.groupe_nav.setExclusive(True)
        self.boutons_nav = {}
        for i, (cle, libelle_nav, icone) in enumerate(self.NAV):
            b = self._bouton_nav(cle, libelle_nav, icone, f"Ctrl+{i + 1}")
            lay.addWidget(b)
            if cle == "accueil":
                lay.addSpacing(8)
                sec = QLabel("Outils")
                sec.setObjectName("SidebarSection")
                lay.addWidget(sec)
                lay.addSpacing(4)

        lay.addSpacing(8)
        self.btn_portail = bouton("  Portail interventions", "lien_externe", "nav", couleur_icone="#8d9aa5")
        self.btn_portail.setIconSize(QSize(18, 18))
        self.btn_portail.setToolTip("Ouvre le registre web des interventions dans le navigateur")
        self.btn_portail.clicked.connect(self.ouvrir_portail)
        lay.addWidget(self.btn_portail)

        lay.addStretch()

        # Mise à jour disponible (masqué tant que GitHub n'a rien de plus récent)
        self.btn_maj = bouton("  Mise à jour disponible", "rafraichir", "nav", couleur_icone="#55efc4")
        self.btn_maj.setIconSize(QSize(18, 18))
        self.btn_maj.setStyleSheet("QPushButton { color: #55efc4; }")
        self.btn_maj.clicked.connect(self.afficher_maj)
        self.btn_maj.hide()
        self.info_maj = None
        lay.addWidget(self.btn_maj)
        lay.addSpacing(6)

        # Session
        self.boite_session = QFrame()
        self.boite_session.setObjectName("SessionBox")
        bs = QHBoxLayout(self.boite_session)
        bs.setContentsMargins(12, 10, 8, 10)
        bs.setSpacing(10)
        self.ic_session = QLabel()
        bs.addWidget(self.ic_session)
        v = QVBoxLayout()
        v.setSpacing(0)
        self.lbl_session = QLabel()
        self.lbl_session.setStyleSheet("color: white; font-weight: 600; font-size: 9.5pt;")
        self.lbl_session_detail = QLabel()
        self.lbl_session_detail.setStyleSheet("color: #8d9aa5; font-size: 8.5pt;")
        v.addWidget(self.lbl_session)
        v.addWidget(self.lbl_session_detail)
        bs.addLayout(v, 1)
        self.btn_session = bouton("", "cadenas", "icone", couleur_icone="#b2bec3")
        self.btn_session.setStyleSheet("QPushButton:hover { background: #3a4852; }")
        self.btn_session.clicked.connect(self._action_session)
        bs.addWidget(self.btn_session)
        lay.addWidget(self.boite_session)
        lay.addSpacing(6)
        lay.addWidget(self._bouton_nav("parametres", "Paramètres", "parametres", None))
        return bar

    def _bouton_nav(self, cle, texte, icone, raccourci):
        couleur = T.MODULES[cle]["couleur"] if cle in T.MODULES else T.BLEU
        b = bouton(f"  {texte}", None, "nav")
        b.setIcon(icons.icone(icone, "#8d9aa5", couleur_actif=couleur if cle != "parametres" else "#ffffff"))
        b.setIconSize(QSize(18, 18))
        b.setCheckable(True)
        if raccourci:
            b.setToolTip(f"{texte}  ({raccourci})")
        b.clicked.connect(lambda: self.aller(cle))
        self.groupe_nav.addButton(b)
        self.boutons_nav[cle] = b
        return b

    # ------------------------------------------------------------------
    def aller(self, cle):
        page = self.pages[cle]
        self.boutons_nav[cle].setChecked(True)
        self.pile.setCurrentWidget(page)
        self.reglages.setValue("fenetre/page", cle)
        if hasattr(page, "actualiser"):
            page.actualiser()

    def ouvrir_fiche(self, nom):
        self.aller("fiche")
        if self.service.est_deverrouillee():
            self.p_fiche.charger(nom)

    def ouvrir_attestation(self, compte=None, motif=""):
        self.aller("attestations")
        if compte:
            self.p_attestations.preremplir(compte, motif)

    def ouvrir_portail(self):
        url = (core.charger_config().get("url_portail") or "").strip()
        if not url:
            self.aller("parametres")
            self.p_parametres.focus_portail()
            toast(self, "Renseignez d'abord l'adresse du portail", "info")
            return
        webbrowser.open(url)

    # ------------------------------------------------------------------
    def _maj_session(self, ouverte):
        if ouverte:
            self.ic_session.setPixmap(icons.pixmap("cadenas_ouvert", "#55efc4", 18))
            self.lbl_session.setText("Déverrouillée")
            fin = datetime.fromtimestamp(self.service.expiration).strftime("%H:%M") if self.service.expiration else ""
            self.lbl_session_detail.setText(f"jusqu'à {fin}" if fin else "Session ouverte")
            self.btn_session.setIcon(icons.icone("cadenas", "#b2bec3"))
            self.btn_session.setToolTip("Verrouiller la base maintenant")
        else:
            self.ic_session.setPixmap(icons.pixmap("cadenas", "#8d9aa5", 18))
            self.lbl_session.setText("Verrouillée")
            self.lbl_session_detail.setText("Code PIN requis")
            self.btn_session.setIcon(icons.icone("cadenas_ouvert", "#b2bec3"))
            self.btn_session.setToolTip("Déverrouiller la base")

    def _action_session(self):
        if self.service.est_deverrouillee():
            self.service.verrouiller()
            toast(self, "Base verrouillée", "info")
        else:
            self.aller("acl")

    # ---- données enregistrées depuis un autre poste ----
    PAGES_CONCERNEES = {
        "accueil": {"base", "prets", "interventions", "historique"},
        "acl": {"base"},
        "fiche": {"base", "historique"},
        "attestations": {"base", "historique"},
        "prets": {"base", "prets"},
        "statistiques": {"prets", "interventions", "historique"},
        "interventions": {"base", "interventions"},
    }

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.ActivationChange and self.isActiveWindow():
            self.surveillance.maintenant()          # retour sur la fenêtre : vérification immédiate

    def _donnees_changees(self, groupes, externe):
        self._a_actualiser |= set(groupes)
        self._externe = self._externe or externe
        self._appliquer_changements()

    def _appliquer_changements(self):
        if not self._a_actualiser:
            return
        if QApplication.activeModalWidget() is not None:      # une fenêtre est ouverte : on attend sa fermeture
            self._minuteur_changements.start(1000)
            return
        groupes, externe = self._a_actualiser, self._externe
        self._a_actualiser, self._externe = set(), False
        if "base" in groupes and self.service.est_deverrouillee():
            try:
                self.service.recharger()
            except Exception:                                   # base en cours de copie : nouvel essai
                self._a_actualiser.add("base")
                self._minuteur_changements.start(3000)
        cle = next((k for k, p in self.pages.items() if p is self.pile.currentWidget()), "")
        if cle == "parametres" and "documents" in groupes:
            self.p_parametres._actualiser_signature()
        elif groupes & self.PAGES_CONCERNEES.get(cle, set()):
            page = self.pages[cle]
            if isinstance(page, PageProtegee):
                page = page.page if self.service.est_deverrouillee() else None
            if page is not None:
                tables = page.findChildren(QAbstractScrollArea)
                positions = [t.verticalScrollBar().value() for t in tables]
                page.actualiser()
                for t, v in zip(tables, positions):
                    t.verticalScrollBar().setValue(v)
        if externe:
            toast(self, "Données mises à jour depuis un autre poste", "info")

    def closeEvent(self, event):
        self.surveillance.arreter()
        self.reglages.setValue("fenetre/geometrie", self.saveGeometry())
        if self._notif_session:
            try:
                ctypes.windll.wtsapi32.WTSUnRegisterSessionNotification(int(self.winId()))
            except (AttributeError, OSError):
                pass
        super().closeEvent(event)

    def _verifier_expiration(self):
        self._tours = getattr(self, "_tours", 0) + 1
        if self._tours % 120 == 0:  # toutes les heures : CSV et PDF temporaires de plus de 12 h
            core.purger_impressions()
        if self.service.est_deverrouillee() and self.service.expiration and time.time() > self.service.expiration:
            self.service.verrouiller()
            toast(self, "Session expirée : base verrouillée", "info")


def main():
    # Identifiant de barre des tâches imposé seulement depuis les sources (sinon la fenêtre se rangerait
    # sous l'icône de Python). L'exe compilé garde l'identifiant que Windows déduit de son chemin : c'est
    # celui de tous ses raccourcis (Bureau, menu Démarrer, épinglés), même anciens, donc la fenêtre ouverte
    # se range sous l'icône épinglée au lieu d'en créer une seconde.
    if not core.est_compile():
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("lycee.admin_tice.suite.5")
        except (AttributeError, OSError):
            pass
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    if hasattr(QApplication, "setHighDpiScaleFactorRoundingPolicy"):
        QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    from suite import erreurs
    erreurs.installer()
    from suite import mises_a_jour
    if "--apres-maj" in sys.argv:
        mises_a_jour.attendre_fin_installation()
    elif mises_a_jour.installation_en_cours():
        # Ouverte à la main pendant une mise à jour : l'installateur la relancera lui-même
        ctypes.windll.user32.MessageBoxW(None, "La Suite TICE est en cours de mise à jour.\n\n"
                                         "Elle se rouvrira toute seule d'ici une minute environ.",
                                         "Suite TICE", 0x40)      # MB_ICONINFORMATION
        return
    app = QApplication([a for a in sys.argv if a != "--apres-maj"])
    app.setApplicationName("Suite TICE")
    app.setFont(QFont(T.POLICE, 10))
    app.setStyleSheet(T.QSS)
    from suite.barre_titre import FiltreBarresTitre
    filtre = FiltreBarresTitre(app)
    app.installEventFilter(filtre)
    from suite.douchette import LecteurCodes
    lecteur = LecteurCodes(app)
    app.installEventFilter(lecteur)
    fen = FenetrePrincipale()
    lecteur.code.connect(fen.code_scanne)
    fen.show()
    fen.surveillance.demarrer()
    from suite.assistant import lancer_si_besoin
    QTimer.singleShot(300, lambda: lancer_si_besoin(fen))
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
