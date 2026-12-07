"""Aide : liste des raccourcis clavier (F1)."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QGridLayout, QLabel, QHBoxLayout

from . import theme as T
from .widgets import DialogueBase, bouton, libelle

GENERAUX = [
    ("Ctrl + 1 … 8", "Aller à une page (ordre de la barre latérale)"),
    ("Ctrl + K", "Recherche globale : comptes, prêts, attestations, actions"),
    ("Ctrl + N", "Nouveau : prêt, intervention, attestation, import CMIL selon la page"),
    ("Ctrl + F", "Rechercher dans la page"),
    ("Ctrl + P", "Imprimer : sélection, attestation ou rapport selon la page"),
    ("F5", "Actualiser la page"),
    ("Ctrl + L", "Verrouiller la base (ou aller au déverrouillage)"),
    ("Ctrl + ,", "Paramètres"),
    ("F1", "Cette aide"),
    ("Échap", "Fermer une fenêtre"),
]

BASE_ACL = [
    ("Ctrl + I", "Importer un PDF CMIL (ou glisser le PDF sur la fenêtre)"),
    ("Ctrl + C", "Copier les identifiants sélectionnés"),
    ("Ctrl + E", "Exporter la sélection en PDF"),
    ("Ctrl + Maj + E", "Ouvrir la sélection en CSV temporaire"),
    ("Ctrl + D", "Ouvrir la fiche utilisateur"),
    ("Entrée", "Afficher en plein écran"),
    ("Suppr", "Supprimer (annulable quelques secondes)"),
]

AUTRES = [
    ("Ctrl + G", "Attestations : générer l'attestation"),
    ("Douchette", "Scanner une étiquette : prêt ou retour de l'exemplaire"),
]


def touche(texte):
    k = QLabel(texte)
    k.setAlignment(Qt.AlignCenter)
    k.setStyleSheet(f"background: {T.FOND}; border: 1px solid {T.BORDURE_FORTE}; border-bottom-width: 2px; "
                    f"border-radius: 6px; padding: 3px 10px; font-family: '{T.POLICE_MONO}'; font-size: 9pt;")
    return k


class DialogueRaccourcis(DialogueBase):
    def __init__(self, parent):
        super().__init__(parent, "Raccourcis clavier", "clavier", T.BLEU, 860)
        colonnes = QHBoxLayout()
        colonnes.setSpacing(28)
        for groupes in ((("Partout", GENERAUX),), (("Base ACL", BASE_ACL), ("Autres pages", AUTRES))):
            grille = QGridLayout()
            grille.setHorizontalSpacing(14)
            grille.setVerticalSpacing(7)
            ligne = 0
            for titre, liste in groupes:
                if ligne:
                    grille.setRowMinimumHeight(ligne, 10)
                    ligne += 1
                grille.addWidget(libelle(titre, "TitreCarte"), ligne, 0, 1, 2)
                ligne += 1
                for k, action in liste:
                    grille.addWidget(touche(k), ligne, 0)
                    t = QLabel(action)
                    t.setWordWrap(True)
                    grille.addWidget(t, ligne, 1)
                    ligne += 1
            grille.setColumnStretch(1, 1)
            grille.setRowStretch(ligne, 1)
            colonnes.addLayout(grille, 1)
        self.zone.addLayout(colonnes)
        ok = bouton("Fermer", variant="secondaire")
        ok.clicked.connect(self.accept)
        self.boutons.addWidget(ok)
