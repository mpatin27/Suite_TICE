"""Attestations de réinitialisation de mot de passe (ancien Reset ACL)."""
import os
import re
from datetime import datetime

from PyQt5.QtCore import Qt, QTimer, QStringListModel
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit, QTextEdit,
                             QCompleter, QShortcut, QScrollArea, QFrame)

from .. import core, theme as T, pdf
from ..widgets import Carte, EnTetePage, Segments, bouton, libelle, EtatVide, PastilleIcone, toast, erreur, ChampDate


class LigneAttestation(QFrame):
    def __init__(self, info, noms=None):
        super().__init__()
        self.setStyleSheet(f"QFrame {{ border-bottom: 1px solid {T.BORDURE}; }} QLabel, QPushButton {{ border: none; }}")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 8)
        lay.setSpacing(12)
        lay.addWidget(PastilleIcone("pdf", T.MODULES["attestations"]["couleur"], 32))
        m = re.match(r"^Reset_(.+)_\d{8}_\d{4,6}\.pdf$", info["nom"], re.IGNORECASE)
        nom = m.group(1).replace("_", " ").strip() if m else info["nom"]
        if m and noms:
            nom = noms.get(m.group(1).lower(), nom)
        v = QVBoxLayout()
        v.setSpacing(0)
        t = QLabel(nom)
        t.setStyleSheet("font-weight: 600;")
        d = libelle(f"{info['date']:%d/%m/%Y à %H:%M}", "Discret")
        v.addWidget(t)
        v.addWidget(d)
        lay.addLayout(v, 1)
        bo = bouton("", "oeil", "icone", tooltip="Ouvrir")
        bo.clicked.connect(lambda: core.ouvrir_fichier(info["chemin"]))
        bd = bouton("", "dossier", "icone", tooltip="Afficher dans le dossier")
        bd.clicked.connect(lambda: core.montrer_dans_explorateur(info["chemin"]))
        lay.addWidget(bo)
        lay.addWidget(bd)


class PageAttestations(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.service = fenetre.service
        self.setObjectName("Page")
        self.generateur = pdf.GenerateurAttestation(self)
        self.generateur.termine.connect(self._fin_generation)
        self._en_cours = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 30, 36, 28)
        lay.setSpacing(20)
        entete = EnTetePage("Attestations", "Réinitialisation des mots de passe ACL et Azure", "attestation", "attestations")
        b_dossier = bouton("Ouvrir le dossier", "dossier", "secondaire")
        b_dossier.clicked.connect(lambda: core.ouvrir_fichier(core.assurer_dossier(core.P.attestations)))
        entete.ajouter(b_dossier)
        lay.addWidget(entete)

        corps = QHBoxLayout()
        corps.setSpacing(22)

        # ---- Formulaire ----
        form = Carte("Nouvelle attestation", "Le PDF est enregistré puis ouvert pour impression", "plus",
                     T.MODULES["attestations"]["couleur"], marges=(24, 20, 24, 22), espacement=10)
        form.setMaximumWidth(620)
        self.type_doc = Segments(["Élève", "Personnel ou enseignant"])
        form.corps.addWidget(libelle("Type de document"))
        form.corps.addWidget(self.type_doc, 0, Qt.AlignLeft)
        form.corps.addSpacing(4)

        form.corps.addWidget(libelle("Nom et prénom"))
        self.nom = QLineEdit()
        self.nom.setPlaceholderText("Nom Prénom")
        self.modele = QStringListModel(self)
        comp = QCompleter(self.modele, self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        comp.popup().setStyleSheet(f"QListView {{ background: {T.SURFACE_HAUTE}; border: 1px solid {T.BORDURE}; padding: 4px; }}"
                                   f"QListView::item {{ padding: 6px; }} QListView::item:selected {{ background: {T.BLEU_DOUX}; color: {T.TEXTE}; }}")
        comp.activated.connect(self._autoremplir)
        self.nom.setCompleter(comp)
        form.corps.addWidget(self.nom)
        self.aide_base = QLabel()
        self.aide_base.setObjectName("Discret")
        form.corps.addWidget(self.aide_base)

        grille = QGridLayout()
        grille.setHorizontalSpacing(14)
        grille.setVerticalSpacing(6)
        self.naissance = ChampDate()
        self.classe = QLineEdit()
        self.classe.setPlaceholderText("Classe")
        self.date_demande = QLineEdit(datetime.now().strftime("%d/%m/%Y"))
        grille.addWidget(libelle("Date de naissance"), 0, 0)
        grille.addWidget(libelle("Classe"), 0, 1)
        grille.addWidget(libelle("Date de la demande"), 0, 2)
        grille.addWidget(self.naissance, 1, 0)
        grille.addWidget(self.classe, 1, 1)
        grille.addWidget(self.date_demande, 1, 2)
        form.corps.addLayout(grille)

        form.corps.addWidget(libelle("Commentaire ou motif"))
        self.motif = QTextEdit()
        self.motif.setPlaceholderText("Raison de la réinitialisation")
        self.motif.setFixedHeight(84)
        self.motif.setTabChangesFocus(True)
        form.corps.addWidget(self.motif)
        form.corps.addSpacing(6)

        boutons = QHBoxLayout()
        b_eff = bouton("Effacer", "fermer", "fantome")
        b_eff.clicked.connect(self.effacer)
        self.b_gen = bouton("Générer l'attestation", "attestation", "primaire", raccourci="Ctrl+G")
        self.b_gen.setMinimumHeight(40)
        self.b_gen.clicked.connect(self.generer)
        boutons.addWidget(b_eff)
        boutons.addStretch()
        boutons.addWidget(self.b_gen)
        form.corps.addLayout(boutons)
        form.corps.addStretch()
        corps.addWidget(form, 3)

        # ---- Récentes ----
        self.recentes = Carte("Attestations récentes", None, "horloge", T.TEXTE_DOUX, espacement=4)
        defil = QScrollArea()
        defil.setWidgetResizable(True)
        defil.setFrameShape(QFrame.NoFrame)
        conteneur = QWidget()
        self.liste = QVBoxLayout(conteneur)
        self.liste.setContentsMargins(0, 0, 6, 0)
        self.liste.setSpacing(0)
        defil.setWidget(conteneur)
        self.recentes.corps.addWidget(defil, 1)
        corps.addWidget(self.recentes, 2)
        lay.addLayout(corps, 1)

        QShortcut(QKeySequence("Ctrl+G"), self).activated.connect(self.generer)
        self.service.comptes_changes.connect(self._maj_noms)
        self._maj_noms()

    # ------------------------------------------------------------------
    def _maj_noms(self):
        self.modele.setStringList(self.service.noms())
        if self.service.est_deverrouillee():
            self.aide_base.setText("Saisie automatique depuis la Base ACL : la classe et le type se remplissent seuls.")
        else:
            self.aide_base.setText("Déverrouillez la Base ACL pour la saisie automatique des noms.")

    def actualiser(self):
        self._maj_noms()
        while self.liste.count():
            it = self.liste.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        attest = core.attestations()[:15]
        if attest:
            # Retrouve le nom accentué d'origine à partir du nom de fichier
            connus = [i["utilisateur"] for i in core.interventions()] + self.service.noms()
            noms = {core.nom_fichier_sur(n).lower(): n for n in connus if n}
            for a in attest:
                self.liste.addWidget(LigneAttestation(a, noms))
        else:
            self.liste.addWidget(EtatVide("attestation", "Aucune attestation", "Les attestations générées apparaîtront ici."))
        self.liste.addStretch()
        if not self.nom.text():
            self.date_demande.setText(datetime.now().strftime("%d/%m/%Y"))

    def _autoremplir(self, nom):
        c = self.service.trouver(nom)
        if c:
            self.classe.setText("" if c.get("classe") == "-" else c.get("classe", ""))
            self.type_doc.selectionner(0 if c.get("type") == "Élève" else 1)

    def preremplir(self, compte, motif=""):
        self.effacer()
        self.nom.setText(compte.get("nom", ""))
        self._autoremplir(compte.get("nom", ""))
        self.motif.setPlainText(motif)
        self.naissance.setFocus()

    def focus_recherche(self):
        self.nom.setFocus()
        self.nom.selectAll()

    def nouveau(self):
        self.effacer()

    def imprimer(self):
        self.generer()

    def effacer(self):
        for w in (self.nom, self.naissance, self.classe):
            w.clear()
        self.motif.clear()
        self.date_demande.setText(datetime.now().strftime("%d/%m/%Y"))
        self.type_doc.selectionner(0)
        self.nom.setFocus()

    def generer(self):
        nom = self.nom.text().strip()
        if not nom:
            self.nom.setFocus()
            toast(self, "Indiquez au minimum le nom et le prénom", "erreur")
            return
        if self._en_cours:
            return
        eleve = self.type_doc.index() == 0
        core.assurer_dossier(core.P.attestations)
        chemin = os.path.join(core.P.attestations, f"Reset_{core.nom_fichier_sur(nom)}_{datetime.now():%Y%m%d_%H%M%S}.pdf")
        self._en_cours = {
            "type": "Réinitialisation MDP - Élève" if eleve else "Réinitialisation MDP - Prof / Personnel",
            "nom": nom, "classe": self.classe.text().strip(), "motif": self.motif.toPlainText().strip(),
        }
        self.b_gen.setEnabled(False)
        self.b_gen.setText("Création du PDF…")
        try:
            self.generateur.generer(eleve, nom, self.naissance.valeur(), self._en_cours["classe"],
                                    self.date_demande.text().strip(), self._en_cours["motif"], chemin)
        except Exception as e:
            self._en_cours = None
            self._reset_bouton()
            erreur(self, "Génération impossible", str(e))

    def _reset_bouton(self):
        self.b_gen.setEnabled(True)
        self.b_gen.setText("Générer l'attestation")

    def _fin_generation(self, chemin, ok):
        info, self._en_cours = self._en_cours, None
        self._reset_bouton()
        if not ok or not os.path.exists(chemin):
            erreur(self, "Génération impossible", "Le PDF de l'attestation n'a pas pu être écrit.")
            return
        try:
            core.enregistrer_intervention(info["type"], info["nom"], info["classe"], info["motif"])
        except OSError as e:
            toast(self, f"PDF créé, mais historique non mis à jour : {e}", "erreur")
        core.ouvrir_fichier(chemin)
        toast(self, f"Attestation générée pour {info['nom']}")
        self.effacer()
        self.actualiser()
