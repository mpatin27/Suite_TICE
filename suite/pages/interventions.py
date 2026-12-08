"""Interventions : suivi des demandes de dépannage (à faire, en cours, résolues)."""
from datetime import datetime

from PyQt5.QtCore import Qt, QStringListModel
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPlainTextEdit, QTableWidget,
                             QTableWidgetItem, QStackedWidget, QHeaderView, QCompleter)

from .. import core, theme as T
from ..widgets import (Carte, EnTetePage, Segments, ChampRecherche, DialogueBase, bouton, libelle, configurer_table,
                       EtatVide, toast, toast_annulable, erreur)

FILTRES = ["À faire", "En cours", "Résolues", "Toutes"]
COULEUR_STATUT = {"À faire": "ORANGE", "En cours": "BLEU", "Résolu": "VERT"}


def _completer(parent):
    modele = QStringListModel([], parent)
    c = QCompleter(modele, parent)
    c.setCaseSensitivity(Qt.CaseInsensitive)
    c.setFilterMode(Qt.MatchContains)
    c.popup().setStyleSheet(f"QListView {{ background: {T.SURFACE}; border: 1px solid {T.BORDURE}; padding: 4px; }}"
                            f"QListView::item {{ padding: 6px; }} QListView::item:selected {{ background: {T.BLEU_DOUX}; color: {T.TEXTE}; }}")
    return c, modele


def _texte_long(texte_indicatif, hauteur=74):
    t = QPlainTextEdit()
    t.setPlaceholderText(texte_indicatif)
    t.setTabChangesFocus(True)
    t.setFixedHeight(hauteur)
    return t


class DialogueIntervention(DialogueBase):
    def __init__(self, parent, ticket, lieux, noms):
        super().__init__(parent, "Intervention", "outil", T.MODULES["interventions"]["couleur"], 520)
        self.zone.addWidget(libelle(f"Signalée le {ticket['date']}", "Discret"))
        ligne = QHBoxLayout()
        ligne.setSpacing(12)
        for attr, titre, valeur, mots in (("lieu", "Lieu ou poste", ticket["lieu"], lieux),
                                          ("demandeur", "Demandeur", ticket["demandeur"], noms)):
            v = QVBoxLayout()
            v.setSpacing(4)
            v.addWidget(libelle(titre))
            champ = QLineEdit(valeur)
            c, m = _completer(self)
            m.setStringList(mots)
            champ.setCompleter(c)
            setattr(self, attr, champ)
            v.addWidget(champ)
            ligne.addLayout(v, 1)
        self.zone.addLayout(ligne)
        self.zone.addWidget(libelle("Problème"))
        self.probleme = _texte_long("Description du problème")
        self.probleme.setPlainText(ticket["probleme"])
        self.zone.addWidget(self.probleme)
        self.zone.addWidget(libelle("Notes d'intervention"))
        self.notes = _texte_long("Ce qui a été fait, pièces changées, à prévoir", 96)
        self.notes.setPlainText(ticket.get("notes", ""))
        self.zone.addWidget(self.notes)
        self.zone.addWidget(libelle("Statut"))
        self.statut = Segments(core.STATUTS_TICKET, core.STATUTS_TICKET.index(ticket["statut"]))
        self.zone.addWidget(self.statut, 0, Qt.AlignLeft)
        annuler = bouton("Annuler", variant="fantome")
        annuler.clicked.connect(self.reject)
        ok = bouton("Enregistrer", "valider", "primaire")
        ok.setDefault(True)
        ok.clicked.connect(self._valider)
        self.boutons.addWidget(annuler)
        self.boutons.addWidget(ok)

    def _valider(self):
        if not self.probleme.toPlainText().strip():
            self.probleme.setFocus()
            return
        self.accept()

    def valeurs(self):
        return {"lieu": self.lieu.text().strip(), "demandeur": self.demandeur.text().strip(),
                "probleme": self.probleme.toPlainText().strip(), "notes": self.notes.toPlainText().strip(),
                "statut": core.STATUTS_TICKET[self.statut.index()]}


class PageInterventions(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.service = fenetre.service
        self.setObjectName("Page")
        couleur = T.MODULES["interventions"]["couleur"]
        self.liste = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 30, 36, 28)
        lay.setSpacing(18)
        self.entete = EnTetePage("Interventions", "", "outil", "interventions")
        lay.addWidget(self.entete)

        corps = QHBoxLayout()
        corps.setSpacing(22)
        gauche = QVBoxLayout()
        gauche.setSpacing(14)
        barre = QHBoxLayout()
        barre.setSpacing(12)
        self.filtre = Segments(FILTRES)
        self.filtre.change.connect(lambda _i: self.actualiser())
        barre.addWidget(self.filtre)
        self.recherche = ChampRecherche("Lieu, demandeur, problème")
        self.recherche.textChanged.connect(self.actualiser)
        barre.addWidget(self.recherche, 1)
        gauche.addLayout(barre)

        self.pile = QStackedWidget()
        self.table = configurer_table(QTableWidget(), ["Signalée le", "Lieu", "Demandeur", "Problème", "Statut", ""],
                                      etirer=(3,), hauteur=48, cle="interventions")
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(5, 96)
        self.table.doubleClicked.connect(lambda i: self.editer(self.table.item(i.row(), 0).data(Qt.UserRole)))
        self.pile.addWidget(self.table)
        self.vide = EtatVide("outil", "Aucune intervention", "")
        self.pile.addWidget(self.vide)
        gauche.addWidget(self.pile, 1)
        self.aide = libelle("Double-clic sur une ligne pour la modifier et ajouter des notes.", "Discret")
        gauche.addWidget(self.aide)
        corps.addLayout(gauche, 1)

        form = Carte("Nouvelle intervention", "Ctrl+N depuis cette page", "plus", couleur, espacement=8)
        form.setFixedWidth(340)
        form.corps.addWidget(libelle("Lieu ou poste"))
        self.lieu = QLineEdit()
        self.lieu.setPlaceholderText("Salle, bureau ou nom du PC")
        self.comp_lieux, self.modele_lieux = _completer(self)
        self.lieu.setCompleter(self.comp_lieux)
        self.lieu.returnPressed.connect(lambda: self.demandeur.setFocus())
        form.corps.addWidget(self.lieu)
        form.corps.addSpacing(4)
        form.corps.addWidget(libelle("Demandeur"))
        self.demandeur = QLineEdit()
        self.demandeur.setPlaceholderText("Nom Prénom (facultatif)")
        self.comp_noms, self.modele_noms = _completer(self)
        self.demandeur.setCompleter(self.comp_noms)
        self.demandeur.returnPressed.connect(lambda: self.probleme.setFocus())
        form.corps.addWidget(self.demandeur)
        form.corps.addSpacing(4)
        form.corps.addWidget(libelle("Problème"))
        self.probleme = _texte_long("Vidéoprojecteur qui ne s'allume plus, session bloquée…", 96)
        form.corps.addWidget(self.probleme)
        form.corps.addSpacing(8)
        b = bouton("Enregistrer l'intervention", "valider", "primaire")
        b.setMinimumHeight(40)
        b.clicked.connect(self.ajouter)
        form.corps.addWidget(b)
        form.corps.addStretch()
        corps.addWidget(form)
        lay.addLayout(corps, 1)

    # ---- raccourcis communs ----
    def nouveau(self):
        self.lieu.setFocus()
        self.lieu.selectAll()

    def focus_recherche(self):
        self.recherche.setFocus()
        self.recherche.selectAll()

    # ------------------------------------------------------------------
    def actualiser(self):
        try:
            self.liste = core.tickets()
        except OSError as e:
            erreur(self, "Lecture impossible", f"Le fichier des interventions n'a pas pu être lu : {e}")
            self.liste = []
        lieux = sorted({t["lieu"] for t in self.liste if t["lieu"]}, key=core.normaliser_nom)
        self.modele_lieux.setStringList(lieux)
        self.modele_noms.setStringList(sorted(set(self.service.noms()) | {t["demandeur"] for t in self.liste if t["demandeur"]},
                                              key=core.normaliser_nom))
        compte = {s: sum(1 for t in self.liste if t["statut"] == s) for s in core.STATUTS_TICKET}
        self.filtre.renommer(0, f"À faire  {compte['À faire']}")
        self.filtre.renommer(1, f"En cours  {compte['En cours']}")
        self.filtre.renommer(2, f"Résolues  {compte['Résolu']}")
        self.filtre.renommer(3, f"Toutes  {len(self.liste)}")
        ouvertes = compte["À faire"] + compte["En cours"]
        self.entete.sous_titre.setText(core.nb(ouvertes, "intervention ouverte", "interventions ouvertes")
                                       if ouvertes else "Aucune intervention en attente")

        voulu = FILTRES[max(self.filtre.index(), 0)]
        statut = {"Résolues": "Résolu", "Toutes": None}.get(voulu, voulu)
        termes = core.normaliser_nom(self.recherche.text())
        lignes = [t for t in self.liste if (statut is None or t["statut"] == statut) and
                  (not termes or termes in core.normaliser_nom(f"{t['lieu']} {t['demandeur']} {t['probleme']} {t['notes']}"))]

        gras = QFont(T.POLICE, 10)
        gras.setBold(True)
        t = self.table
        t.setRowCount(0)
        for tk in reversed(lignes):
            r = t.rowCount()
            t.insertRow(r)
            it = QTableWidgetItem(tk["date"].split(" ")[0])
            it.setToolTip(tk["date"])
            it.setData(Qt.UserRole, tk)
            t.setItem(r, 0, it)
            it_l = QTableWidgetItem(tk["lieu"] or "–")
            it_l.setFont(gras)
            t.setItem(r, 1, it_l)
            t.setItem(r, 2, QTableWidgetItem(tk["demandeur"] or "–"))
            it_p = QTableWidgetItem(tk["probleme"].replace("\n", " "))
            it_p.setToolTip(tk["probleme"] + (f"\n\nNotes : {tk['notes']}" if tk["notes"] else ""))
            t.setItem(r, 3, it_p)
            texte_statut = tk["statut"] + (f" le {tk['resolu']}" if tk["statut"] == "Résolu" and tk["resolu"] else "")
            it_s = QTableWidgetItem(texte_statut)
            it_s.setForeground(QColor(getattr(T, COULEUR_STATUT[tk["statut"]])))
            it_s.setFont(gras)
            t.setItem(r, 4, it_s)
            cell = QWidget()
            hl = QHBoxLayout(cell)
            hl.setContentsMargins(4, 0, 8, 0)
            hl.setSpacing(4)
            if tk["statut"] == "À faire":
                b = bouton("", "outil", "icone", couleur_icone=T.BLEU, tooltip="Commencer : passer en cours")
                b.clicked.connect(lambda _c, x=tk: self.changer_statut(x, "En cours"))
                hl.addWidget(b)
            if tk["statut"] != "Résolu":
                b = bouton("", "valider", "icone", couleur_icone=T.VERT, tooltip="Marquer comme résolue")
                b.clicked.connect(lambda _c, x=tk: self.changer_statut(x, "Résolu"))
                hl.addWidget(b)
            b = bouton("", "corbeille", "icone", couleur_icone=T.ROUGE, tooltip="Supprimer")
            b.clicked.connect(lambda _c, x=tk: self.supprimer(x))
            hl.addWidget(b)
            t.setCellWidget(r, 5, cell)
        if not lignes:
            vide_tout = not self.liste
            self.vide.texte.setText("Saisissez la première demande dans le formulaire à droite." if vide_tout
                                    else "Rien dans cette catégorie.")
        self.pile.setCurrentIndex(0 if lignes else 1)
        self.aide.setVisible(bool(lignes))

    # ------------------------------------------------------------------
    def _enregistrer(self, operation):
        """Modification relue et écrite sous verrou. Renvoie le résultat de l'opération, None en cas d'échec."""
        try:
            return core.modifier_tickets(operation)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return None

    def ajouter(self):
        probleme = self.probleme.toPlainText().strip()
        if not probleme:
            self.probleme.setFocus()
            toast(self, "Décrivez le problème", "erreur")
            return
        ticket = core.nouveau_ticket(self.lieu.text().strip(), self.demandeur.text().strip(), probleme)
        if self._enregistrer(lambda liste: liste.append(ticket) or True) is None:
            return
        for w in (self.lieu, self.demandeur, self.probleme):
            w.clear()
        self.filtre.selectionner(0)
        self.lieu.setFocus()
        toast(self, "Intervention enregistrée")

    def _modifier(self, id_ticket, **valeurs):
        def op(liste):
            t = next((t for t in liste if t["id"] == id_ticket), None)
            if t is None:
                return False
            if "statut" in valeurs and valeurs["statut"] != t["statut"]:
                t["resolu"] = datetime.now().strftime("%d/%m/%Y") if valeurs["statut"] == "Résolu" else ""
            t.update(valeurs)
            return True
        resultat = self._enregistrer(op)
        if resultat is False:
            toast(self, "Cette intervention a été supprimée depuis un autre poste", "erreur")
        self.actualiser()
        return bool(resultat)

    def changer_statut(self, ticket, statut):
        ancien = ticket["statut"]
        if self._modifier(ticket["id"], statut=statut):
            texte = "Intervention résolue" if statut == "Résolu" else "Intervention en cours"
            toast_annulable(self, texte, lambda: self._modifier(ticket["id"], statut=ancien))

    def editer(self, ticket):
        if not ticket:
            return
        lieux = sorted({t["lieu"] for t in self.liste if t["lieu"]}, key=core.normaliser_nom)
        d = DialogueIntervention(self, ticket, lieux, self.service.noms())
        if d.exec_() and self._modifier(ticket["id"], **d.valeurs()):
            toast(self, "Intervention modifiée")

    def supprimer(self, ticket):
        def op(liste):
            position = next((i for i, t in enumerate(liste) if t["id"] == ticket["id"]), None)
            if position is None:
                return False
            del liste[position]
            return position
        position = self._enregistrer(op)
        self.actualiser()
        if position is None or position is False:
            return

        def annuler():
            def remettre(liste):
                if any(t["id"] == ticket["id"] for t in liste):
                    return False
                liste.insert(min(position, len(liste)), ticket)
            self._enregistrer(remettre)
            self.actualiser()
        toast_annulable(self, "Intervention supprimée", annuler)
