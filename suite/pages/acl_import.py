"""Aperçu avant import CMIL et nettoyage des comptes (Base ACL)."""
import os
from datetime import datetime

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import QTableWidget, QTableWidgetItem, QStackedWidget, QLabel, QHBoxLayout, QCheckBox

from .. import core, theme as T
from ..widgets import DialogueBase, Segments, bouton, libelle, configurer_table, EtatVide, ChampDate

CHAMPS = {"nom": "nom", "type": "type", "classe": "classe", "mdp": "mot de passe"}


def _item(texte, couleur=None, gras=False, italique=False):
    it = QTableWidgetItem(texte)
    if couleur:
        it.setForeground(QColor(couleur))
    if gras or italique:
        f = QFont()
        f.setBold(gras)
        f.setItalic(italique)
        it.setFont(f)
    return it


def _case(coche):
    it = QTableWidgetItem()
    it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
    it.setCheckState(Qt.Checked if coche else Qt.Unchecked)
    return it


def _cochees(table, comptes):
    return [c for r, c in enumerate(comptes) if table.item(r, 0).checkState() == Qt.Checked]


class DialogueImport(DialogueBase):
    """Montre ce que l'import va changer ; rien n'est écrit avant « Importer »."""

    def __init__(self, parent, nom_fichier, diff):
        super().__init__(parent, "Aperçu de l'import", "importer", T.BLEU, 900)
        self.resize(960, 600)
        self.diff = diff
        resume = QLabel(f"<b>{core.esc(nom_fichier)}</b> : {core.nb(len(diff['ajouts']), 'nouveau compte', 'nouveaux comptes')}, "
                        f"{core.nb(len(diff['modifs']), 'modification', 'modifications')}, "
                        f"{core.nb(diff['identiques'], 'compte inchangé', 'comptes inchangés')}.")
        resume.setWordWrap(True)
        self.zone.addWidget(resume)

        onglets = [f"Nouveaux  {len(diff['ajouts'])}", f"Modifiés  {len(diff['modifs'])}",
                   f"Absents du PDF  {len(diff['absents'])}"]
        if diff["ignores"]:
            onglets.append(f"Ignorés  {len(diff['ignores'])}")
        self.segments = Segments(onglets)
        self.zone.addWidget(self.segments, 0, Qt.AlignLeft)
        self.pile = QStackedWidget()
        self.segments.change.connect(self.pile.setCurrentIndex)
        self.zone.addWidget(self.pile, 1)

        # Nouveaux
        t = configurer_table(QTableWidget(), ["Nom Prénom", "Type", "Classe", "Login ACL"], etirer=(0,), hauteur=36)
        for c in diff["ajouts"]:
            r = t.rowCount()
            t.insertRow(r)
            for col, v in enumerate((c["nom"], c["type"], c["classe"], c["login"])):
                t.setItem(r, col, _item(v))
        self.pile.addWidget(t if diff["ajouts"] else EtatVide("utilisateur", "Aucun nouveau compte", ""))

        # Modifiés
        t = configurer_table(QTableWidget(), ["Nom Prénom", "Login ACL", "Changements"], etirer=(2,), hauteur=36)
        for ancien, nouveau, champs in diff["modifs"]:
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, _item(nouveau["nom"] if nouveau["nom"] not in core.NOMS_INVALIDES else ancien["nom"]))
            t.setItem(r, 1, _item(ancien["login"]))
            details = []
            for k in champs:
                if k == "mdp":
                    details.append("nouveau mot de passe" if nouveau["mdp"] else "mot de passe personnalisé")
                else:
                    details.append(f"{CHAMPS[k]} : {ancien.get(k, '') or '–'} → {nouveau.get(k, '') or '–'}")
            t.setItem(r, 2, _item(" ; ".join(details), T.ORANGE if "mdp" in champs else None))
        self.pile.addWidget(t if diff["modifs"] else EtatVide("valider", "Aucune modification", ""))

        # Absents
        self.t_absents = None
        if diff["absents"]:
            from PyQt5.QtWidgets import QWidget, QVBoxLayout
            w = QWidget()
            v = QVBoxLayout(w)
            v.setContentsMargins(0, 0, 0, 0)
            aide = libelle("Ces comptes sont dans la base, dans une classe ou un type présent dans ce PDF, mais n'y figurent plus "
                           "(élève parti, compte désactivé). Cochez ceux à supprimer de la base.", "Discret")
            aide.setWordWrap(True)
            v.addWidget(aide)
            self.t_absents = configurer_table(QTableWidget(), ["", "Nom Prénom", "Type", "Classe", "Login ACL"], etirer=(1,), hauteur=36)
            for c in diff["absents"]:
                r = self.t_absents.rowCount()
                self.t_absents.insertRow(r)
                # Élèves cochés par défaut ; personnels à confirmer un par un
                self.t_absents.setItem(r, 0, _case(c.get("type") == "Élève"))
                for col, val in enumerate((c["nom"], c["type"], c["classe"], c["login"]), 1):
                    self.t_absents.setItem(r, col, _item(val))
            v.addWidget(self.t_absents, 1)
            self.pile.addWidget(w)
        else:
            self.pile.addWidget(EtatVide("valider", "Aucun compte absent", "Tous les comptes des classes concernées sont dans le PDF."))

        if diff["ignores"]:
            t = configurer_table(QTableWidget(), ["Comptes sans login ACL (non importés)"], etirer=(0,), hauteur=34)
            for n in diff["ignores"]:
                r = t.rowCount()
                t.insertRow(r)
                t.setItem(r, 0, _item(n, T.TEXTE_DOUX))
            self.pile.addWidget(t)

        annuler = bouton("Annuler", variant="fantome")
        annuler.clicked.connect(self.reject)
        ok = bouton("Importer", "valider", "primaire")
        ok.clicked.connect(self.accept)
        ok.setDefault(True)
        self.boutons.addWidget(annuler)
        self.boutons.addWidget(ok)

    def a_supprimer(self):
        return _cochees(self.t_absents, self.diff["absents"]) if self.t_absents else []


class DialogueNettoyage(DialogueBase):
    """Comptes non revus dans un import CMIL depuis une date + archives CMIL devenues inutiles."""

    def __init__(self, parent, comptes):
        super().__init__(parent, "Nettoyage de la base", "corbeille", T.ROUGE, 860)
        self.resize(920, 600)
        self.comptes = comptes
        intro = libelle("Chaque import CMIL note la date à laquelle un compte y figurait. Une fois les PDF CMIL de la rentrée "
                        "importés, les comptes absents de tous les imports depuis la date choisie correspondent en général "
                        "à des élèves partis. Vérifiez la liste, puis supprimez.", "SousTitrePage")
        intro.setWordWrap(True)
        self.zone.addWidget(intro)
        ligne = QHBoxLayout()
        ligne.addWidget(libelle("Non vus depuis le"))
        self.date = ChampDate()
        self.date.setText(core.debut_annee_scolaire().strftime("%d/%m/%Y"))
        self.date.setFixedWidth(130)
        self.date.editingFinished.connect(self.remplir)
        ligne.addWidget(self.date)
        self.eleves = QCheckBox("Élèves uniquement")
        self.eleves.setChecked(True)
        self.eleves.toggled.connect(self.remplir)
        ligne.addSpacing(12)
        ligne.addWidget(self.eleves)
        ligne.addStretch()
        self.compteur = libelle("", "Discret")
        ligne.addWidget(self.compteur)
        self.zone.addLayout(ligne)
        self.table = configurer_table(QTableWidget(), ["", "Nom Prénom", "Type", "Classe", "Dernier import"], etirer=(1,), hauteur=36)
        self.table.itemChanged.connect(lambda _i: self._maj_compteur())
        self.zone.addWidget(self.table, 1)
        self.archives = QCheckBox()
        self.archives.setChecked(True)
        self.zone.addWidget(self.archives)

        annuler = bouton("Annuler", variant="fantome")
        annuler.clicked.connect(self.reject)
        self.ok = bouton("Supprimer", "corbeille", "danger")
        self.ok.clicked.connect(self.accept)
        self.boutons.addWidget(annuler)
        self.boutons.addWidget(self.ok)
        self.candidats = []
        self.remplir()

    def remplir(self):
        limite = core.parse_date(self.date.valeur()) or core.debut_annee_scolaire()
        self.candidats = []
        for c in sorted(self.comptes, key=lambda c: (c.get("classe", ""), c.get("nom", ""))):
            if self.eleves.isChecked() and c.get("type") != "Élève":
                continue
            vu = core.date_vu(c)
            if vu is None or vu < limite:
                self.candidats.append((c, vu))
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for c, vu in self.candidats:
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, _case(True))
            self.table.setItem(r, 1, _item(c.get("nom", "")))
            self.table.setItem(r, 2, _item(c.get("type", "")))
            self.table.setItem(r, 3, _item(c.get("classe", "")))
            self.table.setItem(r, 4, _item(f"{vu:%d/%m/%Y}" if vu else "inconnu", T.TEXTE_DOUX, italique=vu is None))
        self.table.blockSignals(False)
        self._maj_compteur()

    def _maj_compteur(self):
        n = len(self.a_supprimer())
        self.compteur.setText(core.nb(n, "compte coché", "comptes cochés"))
        self.ok.setEnabled(n > 0 or self.archives.isChecked())
        restants = [c for c in self.comptes if c not in self.a_supprimer()]
        nb_arch = len(core.archives_orphelines(restants))
        self.archives.setText(f"Supprimer aussi les archives CMIL devenues inutiles ({nb_arch})")
        self.archives.setEnabled(nb_arch > 0)

    def a_supprimer(self):
        return [c for (c, _v), r in zip(self.candidats, range(self.table.rowCount()))
                if self.table.item(r, 0).checkState() == Qt.Checked]
