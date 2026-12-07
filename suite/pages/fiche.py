"""Fiche utilisateur (ancien Explorateur TICE)."""
import os

from PyQt5.QtCore import Qt, QStringListModel
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
                             QStackedWidget, QCompleter)

from .. import core, theme as T, icons
from ..widgets import (Carte, EnTetePage, Segments, ChampRecherche, bouton, configurer_table, EtatVide, Avatar,
                       Badge, Identifiant, toast)
from .acl import AffichagePleinEcran


class PageFiche(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.service = fenetre.service
        self.compte = None
        self.setObjectName("Page")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 30, 36, 28)
        lay.setSpacing(18)

        entete = EnTetePage("Fiche utilisateur", "Identifiants, documents, interventions et prêts d'une personne", "fiche", "fiche")
        lay.addWidget(entete)

        self.recherche = ChampRecherche("Rechercher un élève ou un membre du personnel")
        self.recherche.setMinimumHeight(40)
        self.modele = QStringListModel(self)
        self.completer = QCompleter(self.modele, self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.completer.setMaxVisibleItems(10)
        self.completer.popup().setStyleSheet(
            f"QListView {{ background: {T.SURFACE_HAUTE}; border: 1px solid {T.BORDURE}; border-radius: 8px; padding: 4px; font-size: 10pt; }}"
            f"QListView::item {{ padding: 6px 8px; border-radius: 6px; }}"
            f"QListView::item:selected {{ background: {T.BLEU_DOUX}; color: {T.TEXTE}; }}")
        self.recherche.setCompleter(self.completer)
        self.completer.activated.connect(self.charger)
        self.recherche.returnPressed.connect(self.rechercher_saisie)
        lay.addWidget(self.recherche)

        self.pile = QStackedWidget()
        self.vide = EtatVide("recherche", "Aucune fiche ouverte",
                             "Tapez quelques lettres d'un nom ci-dessus, puis choisissez la personne dans la liste.")
        self.pile.addWidget(self.vide)
        self.pile.addWidget(self._contenu())
        lay.addWidget(self.pile, 1)

        self.service.comptes_changes.connect(self.maj_noms)
        self.maj_noms()

    def _contenu(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        profil = Carte(marges=(24, 20, 20, 20))
        h = QHBoxLayout()
        h.setSpacing(18)
        self.avatar = Avatar(64)
        h.addWidget(self.avatar, 0, Qt.AlignTop)
        infos = QVBoxLayout()
        infos.setSpacing(6)
        self.lbl_nom = QLabel()
        self.lbl_nom.setStyleSheet("font-size: 17pt; font-weight: 700;")
        self.lbl_nom.setTextInteractionFlags(Qt.TextSelectableByMouse)
        infos.addWidget(self.lbl_nom)
        badges = QHBoxLayout()
        badges.setSpacing(6)
        self.b_type = Badge()
        self.b_classe = Badge()
        self.b_alerte = QWidget()
        ab = QHBoxLayout(self.b_alerte)
        ab.setContentsMargins(10, 3, 10, 3)
        ab.setSpacing(6)
        self.b_alerte.setStyleSheet(f"background: {T.ROUGE_DOUX}; border-radius: 10px;")
        ic = QLabel()
        ic.setPixmap(icons.pixmap("alerte", T.ROUGE, 14))
        ab.addWidget(ic)
        self.lbl_alerte = QLabel()
        self.lbl_alerte.setStyleSheet(f"color: {T.ROUGE}; font-size: 8.5pt; font-weight: 600;")
        ab.addWidget(self.lbl_alerte)
        for b in (self.b_type, self.b_classe, self.b_alerte):
            badges.addWidget(b)
        badges.addStretch()
        infos.addLayout(badges)
        infos.addSpacing(6)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        b_pe = bouton("Plein écran", "plein_ecran", "secondaire")
        b_pe.clicked.connect(lambda: self.compte and (core.journaliser("Affichage plein écran", [self.compte]),
                                                      AffichagePleinEcran(self, self.compte).exec_()))
        b_at = bouton("Attestation de réinitialisation", "attestation", "doux")
        b_at.clicked.connect(lambda: self.compte and self.fenetre.ouvrir_attestation(self.compte, "Perte ou oubli du mot de passe"))
        b_pr = bouton("Nouveau prêt", "pret", "secondaire")
        b_pr.clicked.connect(self.nouveau_pret)
        actions.addWidget(b_pe)
        actions.addWidget(b_at)
        actions.addWidget(b_pr)
        actions.addStretch()
        infos.addLayout(actions)
        h.addLayout(infos, 1)
        idents = QVBoxLayout()
        idents.setSpacing(8)
        self.id_login = Identifiant("Login ACL", T.BLEU, T.BLEU_DOUX)
        self.id_mdp = Identifiant("Mot de passe", T.ROUGE, T.ROUGE_DOUX)
        for x in (self.id_login, self.id_mdp):
            x.setMinimumWidth(270)
            idents.addWidget(x)
        idents.addStretch()
        h.addLayout(idents)
        profil.corps.addLayout(h)
        v.addWidget(profil)

        self.onglets = Segments(["Documents", "Interventions", "Prêts"])
        self.onglets.change.connect(lambda i: self.pile_onglets.setCurrentIndex(i))
        v.addWidget(self.onglets, 0, Qt.AlignLeft)

        self.pile_onglets = QStackedWidget()
        self.t_docs = configurer_table(QTableWidget(), ["Document", "Type", "Date", ""], etirer=(0,), hauteur=50)
        self.t_interv = configurer_table(QTableWidget(), ["Date", "Intervention", "Commentaire"], etirer=(2,))
        self.t_prets = configurer_table(QTableWidget(), ["Date", "Matériel", "Statut", "Retour"], etirer=(1,))
        self.vides = []
        for table, (ic, titre, txt) in ((self.t_docs, ("pdf", "Aucun document", "Les fiches CMIL et attestations de cette personne apparaîtront ici.")),
                                        (self.t_interv, ("outil", "Aucune intervention", "Chaque attestation générée est enregistrée ici.")),
                                        (self.t_prets, ("pret", "Aucun prêt", "Cette personne n'a jamais emprunté de matériel."))):
            p = QStackedWidget()
            p.addWidget(table)
            vide = EtatVide(ic, titre, txt)
            p.addWidget(vide)
            self.pile_onglets.addWidget(p)
            self.vides.append(p)
        v.addWidget(self.pile_onglets, 1)
        return w

    def focus_recherche(self):
        self.recherche.setFocus()
        self.recherche.selectAll()

    def nouveau(self):
        self.nouveau_pret()

    def nouveau_pret(self):
        if self.compte:
            self.fenetre.aller("prets")
            self.fenetre.p_prets.preparer(self.compte["nom"])

    # ------------------------------------------------------------------
    def maj_noms(self):
        self.modele.setStringList(self.service.noms())
        if self.compte:
            frais = self.service.trouver(self.compte["nom"])
            if frais:
                self.compte = frais
            else:
                self.compte = None
                self.pile.setCurrentIndex(0)

    def actualiser(self):
        if self.compte:
            self.charger(self.compte["nom"], garder_onglet=True)
        else:
            self.recherche.setFocus()

    def rechercher_saisie(self):
        saisie = core.normaliser_nom(self.recherche.text())
        if not saisie:
            return
        noms = self.service.noms()
        exact = [n for n in noms if core.normaliser_nom(n) == saisie]
        partiel = [n for n in noms if saisie in core.normaliser_nom(n)]
        if exact or partiel:
            self.charger((exact or partiel)[0])
        else:
            toast(self, "Aucune personne ne correspond à cette recherche", "info")

    def charger(self, nom, garder_onglet=False):
        compte = self.service.trouver(nom)
        if not compte:
            toast(self, f"« {nom} » n'est pas dans la base", "info")
            return
        self.compte = compte
        self.recherche.clear()
        self.pile.setCurrentIndex(1)
        self.avatar.definir(compte["nom"])
        self.lbl_nom.setText(compte["nom"])
        genre = {"Élève": "bleu", "Enseignant": "violet", "Personnel": "orange"}.get(compte.get("type"), "gris")
        self.b_type.definir(compte.get("type", ""), genre)
        classe = compte.get("classe", "")
        self.b_classe.definir(f"Classe {classe}", "gris")
        self.b_classe.setVisible(classe not in ("", "-"))
        self.id_login.definir(compte.get("login", ""))
        self.id_mdp.definir(compte.get("mdp", ""))
        if not compte.get("mdp"):
            self.id_mdp.valeur.setText("personnalisé")
        if not garder_onglet:
            core.journaliser("Fiche consultée", [compte])

        n_docs = self._docs()
        n_interv = self._interventions()
        n_prets, non_rendus = self._prets()
        self.onglets.renommer(0, f"Documents  {n_docs}")
        self.onglets.renommer(1, f"Interventions  {n_interv}")
        self.onglets.renommer(2, f"Prêts  {n_prets}")
        self.lbl_alerte.setText(core.nb(non_rendus, "matériel non rendu", "matériels non rendus"))
        self.b_alerte.setVisible(non_rendus > 0)
        if not garder_onglet:
            self.onglets.selectionner(2 if non_rendus else 0)

    def _remplir(self, idx, n):
        self.vides[idx].setCurrentIndex(0 if n else 1)

    def _docs(self):
        t = self.t_docs
        t.setRowCount(0)
        docs = []
        c = self.compte
        if c.get("archive"):
            chemin = os.path.join(core.P.archives, c["archive"])
            if os.path.exists(chemin):
                from datetime import datetime
                docs.append((c["archive"], "Fiche CMIL d'origine", datetime.fromtimestamp(os.path.getmtime(chemin)), chemin))
        for a in core.attestations(c["nom"]):
            docs.append((a["nom"], "Attestation de réinitialisation", a["date"], a["chemin"]))
        for nom, genre, date, chemin in docs:
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, QTableWidgetItem(icons.icone("pdf", T.ROUGE), nom))
            t.setItem(r, 1, QTableWidgetItem(genre))
            t.setItem(r, 2, QTableWidgetItem(f"{date:%d/%m/%Y}"))
            cell = QWidget()
            hl = QHBoxLayout(cell)
            hl.setContentsMargins(6, 0, 10, 0)
            hl.setSpacing(6)
            bo = bouton("Ouvrir", "oeil", "doux")
            bo.clicked.connect(lambda _c, p=chemin: core.ouvrir_fichier(p))
            bd = bouton("", "dossier", "icone", tooltip="Afficher dans le dossier")
            bd.clicked.connect(lambda _c, p=chemin: core.montrer_dans_explorateur(p))
            hl.addWidget(bo)
            hl.addWidget(bd)
            t.setCellWidget(r, 3, cell)
        t.setColumnWidth(3, 150)
        self._remplir(0, len(docs))
        return len(docs)

    def _interventions(self):
        t = self.t_interv
        t.setRowCount(0)
        cible = core.normaliser_nom(self.compte["nom"])
        lignes = [i for i in core.interventions() if core.normaliser_nom(i["utilisateur"]) == cible]
        for i in reversed(lignes):
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, QTableWidgetItem(i["date"]))
            t.setItem(r, 1, QTableWidgetItem(i["type"]))
            t.setItem(r, 2, QTableWidgetItem(i["commentaire"]))
        self._remplir(1, len(lignes))
        return len(lignes)

    def _prets(self):
        t = self.t_prets
        t.setRowCount(0)
        cible = core.normaliser_nom(self.compte["nom"])
        lignes = [p for p in core.prets() if core.normaliser_nom(p["emprunteur"]) == cible]
        non_rendus = 0
        gras = QFont(T.POLICE, 10)
        gras.setBold(True)
        for p in reversed(lignes):
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, QTableWidgetItem(p["date"]))
            t.setItem(r, 1, QTableWidgetItem(p["materiel"]))
            en_cours = p["statut"] == "En cours"
            st = QTableWidgetItem("En cours" if en_cours else "Rendu")
            st.setForeground(QColor(T.ROUGE if en_cours else T.VERT))
            st.setFont(gras)
            t.setItem(r, 2, st)
            t.setItem(r, 3, QTableWidgetItem(p["retour"]))
            non_rendus += en_cours
        self._remplir(2, len(lignes))
        return len(lignes), non_rendus
