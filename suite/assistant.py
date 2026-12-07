"""Assistant de premier lancement : dossier des données, portail, code PIN."""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QStackedWidget, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QRadioButton, QFileDialog, QLabel

from . import core, theme as T
from .widgets import DialogueBase, bouton, libelle, toast


def lancer_si_besoin(fenetre):
    """Au premier lancement (aucune base et assistant jamais terminé) ; une installation existante est marquée faite."""
    cfg = core.charger_config()
    if cfg.get("assistant_fait"):
        return
    if fenetre.service.existe():
        _marquer_fait()
        return
    Assistant(fenetre).exec_()


def _marquer_fait():
    cfg = core.charger_config()
    cfg["assistant_fait"] = True
    try:
        core.sauvegarder_config(cfg)
    except OSError:
        pass


def _page(titre, texte):
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(10)
    t = libelle(titre, "TitreCarte")
    v.addWidget(t)
    if texte:
        d = QLabel(texte)
        d.setWordWrap(True)
        d.setObjectName("SousTitrePage")
        v.addWidget(d)
    v.addSpacing(4)
    return w, v


class Assistant(DialogueBase):
    def __init__(self, fenetre):
        super().__init__(fenetre, "Bienvenue dans la Suite TICE", "bouclier", T.BLEU, 600)
        self.fenetre = fenetre
        self.service = fenetre.service
        self.etape = libelle("", "Discret")
        self.zone.addWidget(self.etape)
        self.pile = QStackedWidget()
        self.zone.addWidget(self.pile)

        # 1. Dossier des données
        w, v = _page("Où ranger les données ?",
                     "La base chiffrée des identifiants, les archives CMIL, les attestations et les prêts sont "
                     "enregistrés dans ce dossier.")
        self.r_local = QRadioButton("Sur ce poste uniquement")
        self.r_reseau = QRadioButton("Dans un dossier partagé, pour retrouver les mêmes données sur plusieurs postes")
        self.r_local.setChecked(True)
        v.addWidget(self.r_local)
        v.addWidget(self.r_reseau)
        ligne = QHBoxLayout()
        self.dossier = QLineEdit()
        self.dossier.setPlaceholderText(r"\\serveur\partage\Suite_TICE")
        ligne.addWidget(self.dossier, 1)
        b = bouton("Parcourir", "dossier", "secondaire")
        b.clicked.connect(self._parcourir)
        ligne.addWidget(b)
        v.addLayout(ligne)
        self.dossier.textEdited.connect(lambda _t: self.r_reseau.setChecked(True))
        self.msg_dossier = libelle("", "Discret")
        self.msg_dossier.setWordWrap(True)
        v.addWidget(self.msg_dossier)
        v.addStretch()
        self.pile.addWidget(w)

        # 2. Portail
        w, v = _page("Portail des interventions",
                     "Adresse du registre web ouvert par le bouton « Portail interventions ». Facultatif, "
                     "modifiable plus tard dans les paramètres.")
        self.url = QLineEdit(core.charger_config().get("url_portail", ""))
        self.url.setPlaceholderText("https://")
        v.addWidget(self.url)
        v.addStretch()
        self.pile.addWidget(w)

        # 3. Code PIN
        w, v = _page("Code PIN de la base", "")
        self.texte_pin = v.itemAt(0).widget()
        self.aide_pin = QLabel()
        self.aide_pin.setWordWrap(True)
        self.aide_pin.setObjectName("SousTitrePage")
        v.insertWidget(1, self.aide_pin)
        self.pin = QLineEdit()
        self.pin.setEchoMode(QLineEdit.Password)
        self.pin2 = QLineEdit()
        self.pin2.setEchoMode(QLineEdit.Password)
        self.pin2.setPlaceholderText("Confirmer le code PIN")
        v.addWidget(self.pin)
        v.addWidget(self.pin2)
        self.msg_pin = QLabel("")
        self.msg_pin.setStyleSheet(f"color: {T.ROUGE}; font-weight: 600;")
        v.addWidget(self.msg_pin)
        v.addStretch()
        self.pile.addWidget(w)

        # 4. Fin
        w, v = _page("C'est prêt", "")
        fin = QLabel("Quelques raccourcis utiles :<br><br>"
                     "<b>Ctrl+K</b> : rechercher une personne, un prêt ou une action, depuis n'importe où<br>"
                     "<b>Ctrl+N</b> : nouveau prêt, intervention ou attestation selon la page<br>"
                     "<b>F1</b> : tous les raccourcis clavier<br><br>"
                     "Pour remplir la base, glissez un PDF CMIL sur la fenêtre.")
        fin.setWordWrap(True)
        fin.setTextFormat(Qt.RichText)
        v.addWidget(fin)
        v.addStretch()
        self.pile.addWidget(w)

        self.b_passer = bouton("Plus tard", variant="fantome")
        self.b_passer.setToolTip("Fermer l'assistant : il ne sera plus proposé")
        self.b_passer.clicked.connect(self.terminer)
        self.b_prec = bouton("Précédent", variant="secondaire")
        self.b_prec.clicked.connect(lambda: self.aller(self.pile.currentIndex() - 1))
        self.b_suiv = bouton("Suivant", "chevron_droite", "primaire")
        self.b_suiv.setDefault(True)
        self.b_suiv.clicked.connect(self.suivant)
        self.boutons.insertWidget(0, self.b_passer)
        self.boutons.addWidget(self.b_prec)
        self.boutons.addWidget(self.b_suiv)
        self.setMinimumHeight(420)
        self.aller(0)

    def _parcourir(self):
        d = QFileDialog.getExistingDirectory(self, "Dossier des données", self.dossier.text() or core.P.racine)
        if d:
            self.dossier.setText(os.path.normpath(d))
            self.r_reseau.setChecked(True)

    def aller(self, i):
        i = max(0, min(i, self.pile.count() - 1))
        self.pile.setCurrentIndex(i)
        self.etape.setText(f"Étape {i + 1} sur {self.pile.count()}")
        self.b_prec.setVisible(i > 0)
        self.b_passer.setVisible(i < self.pile.count() - 1)
        self.b_suiv.setText("Terminer" if i == self.pile.count() - 1 else "Suivant")
        if i == 2:
            existe = self.service.existe()
            self.texte_pin.setText("Déverrouiller la base" if existe else "Code PIN de la base")
            self.aide_pin.setText(
                "Ce dossier contient déjà une base : saisissez son code PIN pour l'ouvrir, ou passez cette étape." if existe else
                f"Le code PIN chiffre les identifiants. Il n'est enregistré nulle part : notez-le en lieu sûr. "
                f"{core.LONGUEUR_MIN_PIN} caractères minimum.")
            self.pin.setPlaceholderText("Code PIN" if existe else "Nouveau code PIN")
            self.pin2.setVisible(not existe)
            self.msg_pin.setText("")
            self.pin.setFocus()

    def suivant(self):
        i = self.pile.currentIndex()
        if i == 0 and not self._appliquer_dossier():
            return
        if i == 1:
            self._appliquer_portail()
        if i == 2 and not self._appliquer_pin():
            return
        if i == self.pile.count() - 1:
            self.terminer()
            return
        self.aller(i + 1)

    def _appliquer_dossier(self):
        if self.r_local.isChecked():
            valeur = ""
        else:
            valeur = self.dossier.text().strip()
            if not valeur or not os.path.isdir(os.path.expandvars(valeur)):
                self.msg_dossier.setText("Ce dossier est introuvable. Vérifiez le chemin ou l'accès au partage.")
                self.msg_dossier.setStyleSheet(f"color: {T.ROUGE};")
                return False
        if (core.charger_config().get("dossier_donnees") or "") != valeur:
            self.fenetre.p_parametres._appliquer_dossier(valeur)
        return True

    def _appliquer_portail(self):
        url = self.url.text().strip()
        if url and not url.lower().startswith(("http://", "https://")):
            url = "https://" + url
        cfg = core.charger_config()
        cfg["url_portail"] = url
        try:
            core.sauvegarder_config(cfg)
        except OSError:
            pass

    def _appliquer_pin(self):
        pin = self.pin.text()
        if self.service.est_deverrouillee():
            return True
        if self.service.existe():
            if not pin:
                return True  # étape passée : le PIN sera demandé dans la Base ACL
            reste = core.attente_pin()
            if reste:
                self.msg_pin.setText(f"Trop d'erreurs. Réessayez dans {reste} s.")
                return False
            try:
                self.service.deverrouiller(pin)
                return True
            except core.InvalidToken:
                self.msg_pin.setText("Code PIN incorrect.")
                return False
        if not pin:
            return True
        if len(pin) < core.LONGUEUR_MIN_PIN:
            self.msg_pin.setText(f"Le PIN doit contenir au moins {core.LONGUEUR_MIN_PIN} caractères.")
            return False
        if pin != self.pin2.text():
            self.msg_pin.setText("Les deux saisies sont différentes.")
            return False
        try:
            self.service.creer(pin)
        except OSError as e:
            self.msg_pin.setText(f"Création impossible : {e}")
            return False
        return True

    def terminer(self):
        _marquer_fait()
        self.accept()
        if self.service.est_deverrouillee():
            toast(self.fenetre, "Base prête : glissez un PDF CMIL pour la remplir")
