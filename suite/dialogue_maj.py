"""Fenêtre de mise à jour : notes de version, téléchargement vérifié, installation."""
import webbrowser

from PyQt5.QtWidgets import QTextBrowser, QProgressBar, QApplication

from . import core, theme as T
from .mises_a_jour import TelechargementMaj, lancer_installateur
from .widgets import DialogueBase, bouton, libelle, erreur


class DialogueMaj(DialogueBase):
    def __init__(self, parent, info):
        titre = f"Suite TICE {info['version']} est disponible" + (" (préversion)" if info.get("preversion") else "")
        super().__init__(parent, titre, "rafraichir", T.VERT, 560)
        self.info = info
        self.fil = None
        taille = f" Téléchargement : {info['taille'] / 1024 ** 2:.0f} Mo." if info.get("taille") else ""
        self.zone.addWidget(libelle(f"Version installée : {core.VERSION}.{taille}", "SousTitrePage"))
        notes = QTextBrowser()
        notes.setOpenExternalLinks(True)
        notes.setMarkdown(info["notes"] or "Pas de notes pour cette version.")
        notes.setMinimumHeight(220)
        notes.setStyleSheet(f"QTextBrowser {{ background: {T.SURFACE}; border: 1px solid {T.BORDURE}; border-radius: 8px; padding: 8px; }}")
        self.zone.addWidget(notes)
        self.barre = QProgressBar()
        self.barre.setTextVisible(False)
        self.barre.hide()
        self.zone.addWidget(self.barre)
        self.etat = libelle("La Suite TICE se ferme, se met à jour sans rien demander, puis se rouvre "
                            "toute seule au bout d'une minute environ. La base et les données ne sont pas modifiées.",
                            "Discret")
        self.etat.setWordWrap(True)
        self.zone.addWidget(self.etat)

        if core.est_portable():
            self.etat.setText("Version portable : téléchargez le zip depuis GitHub et remplacez le dossier, "
                              "en gardant le sous-dossier « Donnees » et reglages.ini.")
        if info.get("page") and not core.est_portable():
            b_page = bouton("Voir sur GitHub", "lien_externe", "fantome")
            b_page.clicked.connect(lambda: webbrowser.open(info["page"]))
            self.boutons.insertWidget(0, b_page)
        self.b_plus_tard = bouton("Plus tard", variant="secondaire")
        self.b_plus_tard.clicked.connect(self.reject)
        if core.est_portable():
            self.b_installer = bouton("Ouvrir la page GitHub", "lien_externe", "primaire")
            self.b_installer.clicked.connect(lambda: (webbrowser.open(info.get("page", "")), self.accept()))
        else:
            self.b_installer = bouton("Installer la mise à jour", "importer", "primaire")
            self.b_installer.clicked.connect(self.telecharger)
        self.boutons.addWidget(self.b_plus_tard)
        self.boutons.addWidget(self.b_installer)

    def telecharger(self):
        self.b_installer.setEnabled(False)
        self.b_installer.setText("Téléchargement…")
        self.barre.show()
        self.fil = TelechargementMaj(self.info, self)
        self.fil.progression.connect(self.barre.setValue)
        self.fil.termine.connect(self._fin)
        self.fil.start()

    def _fin(self, chemin, err):
        if err:
            self.b_installer.setEnabled(True)
            self.b_installer.setText("Réessayer")
            self.barre.hide()
            erreur(self, "Mise à jour impossible", err)
            return
        self.etat.setText("Installation… La Suite TICE va se fermer, puis se rouvrir toute seule d'ici une minute environ.")
        try:
            lancer_installateur(chemin)
        except OSError as e:
            erreur(self, "Mise à jour impossible", str(e))
            return
        QApplication.quit()

    def reject(self):
        if self.fil and self.fil.isRunning():
            return
        super().reject()
