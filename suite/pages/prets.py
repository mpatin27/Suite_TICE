"""Prêts de matériel et inventaire du matériel prêtable."""
import os
from datetime import datetime, timedelta

from PyQt5.QtCore import Qt, QStringListModel
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QTableWidget, QTableWidgetItem,
                             QCompleter, QStackedWidget, QHeaderView, QGridLayout, QSpinBox)

from .. import core, theme as T, pdf
from ..widgets import (Carte, EnTetePage, Segments, ChampRecherche, ChampDate, DialogueBase, bouton, libelle,
                       configurer_table, EtatVide, toast, confirmer, erreur)

MATERIEL = ["Adaptateur HDMI/VGA", "Chargeur PC", "Pointeur laser", "Clavier", "Souris", "Câble RJ45", "Clé USB",
            "Câble HDMI", "Câble VGA", "Adaptateur DisplayPort/HDMI", "Adaptateur DVI", "Câble USB"]
FREQUENTS = ["Chargeur PC", "Câble HDMI", "Clé USB", "Souris"]
NB_PUCES = 6


def _completer(parent, mots):
    modele = QStringListModel(mots, parent)
    c = QCompleter(modele, parent)
    c.setCaseSensitivity(Qt.CaseInsensitive)
    c.setFilterMode(Qt.MatchContains)
    c.popup().setStyleSheet(f"QListView {{ background: {T.SURFACE}; border: 1px solid {T.BORDURE}; padding: 4px; }}"
                            f"QListView::item {{ padding: 6px; }} QListView::item:selected {{ background: {T.BLEU_DOUX}; color: {T.TEXTE}; }}")
    return c, modele


def _cellule_actions(*boutons):
    cell = QWidget()
    hl = QHBoxLayout(cell)
    hl.setContentsMargins(4, 0, 8, 0)
    hl.setSpacing(4)
    for b in boutons:
        hl.addWidget(b)
    return cell


class DialogueArticle(DialogueBase):
    """Ajout ou modification d'un article de l'inventaire."""

    def __init__(self, parent, article=None):
        super().__init__(parent, "Modifier l'article" if article else "Ajouter du matériel", "pret",
                         T.MODULES["prets"]["couleur"], 420)
        self.zone.addWidget(libelle("Matériel"))
        self.materiel = QLineEdit(article["materiel"] if article else "")
        c, _m = _completer(self, MATERIEL)
        self.materiel.setCompleter(c)
        self.zone.addWidget(self.materiel)
        self.zone.addWidget(libelle("Quantité disponible au prêt"))
        self.quantite = QSpinBox()
        self.quantite.setRange(0, 999)
        self.quantite.setValue(article["quantite"] if article else 1)
        self.zone.addWidget(self.quantite)
        self.zone.addWidget(libelle("Note (facultatif)"))
        self.note = QLineEdit(article.get("note", "") if article else "")
        self.note.setPlaceholderText("Emplacement, numéros d'inventaire")
        self.zone.addWidget(self.note)
        annuler = bouton("Annuler", variant="fantome")
        annuler.clicked.connect(self.reject)
        ok = bouton("Enregistrer", "valider", "primaire")
        ok.setDefault(True)
        ok.clicked.connect(self._valider)
        self.boutons.addWidget(annuler)
        self.boutons.addWidget(ok)

    def _valider(self):
        if not self.materiel.text().strip():
            self.materiel.setFocus()
            return
        self.accept()


class PagePrets(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.service = fenetre.service
        self.setObjectName("Page")
        couleur = T.MODULES["prets"]["couleur"]
        self.dispo = {}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 30, 36, 28)
        lay.setSpacing(18)
        self.entete = EnTetePage("Prêts de matériel", "", "pret", "prets")
        b_dossier = bouton("Bons de prêt", "dossier", "secondaire")
        b_dossier.setToolTip("Ouvrir le dossier des bons de prêt PDF")
        b_dossier.clicked.connect(lambda: core.ouvrir_fichier(core.assurer_dossier(core.P.bons)))
        self.entete.ajouter(b_dossier)
        lay.addWidget(self.entete)

        corps = QHBoxLayout()
        corps.setSpacing(22)
        gauche = QVBoxLayout()
        gauche.setSpacing(14)
        barre = QHBoxLayout()
        barre.setSpacing(12)
        self.onglets = Segments(["En cours", "Rendus", "Inventaire"])
        self.onglets.change.connect(self._changer_onglet)
        barre.addWidget(self.onglets)
        self.recherche = ChampRecherche("Rechercher")
        self.recherche.textChanged.connect(self.actualiser)
        barre.addWidget(self.recherche, 1)
        self.b_article = bouton("Ajouter", "plus", "secondaire", tooltip="Ajouter du matériel à l'inventaire")
        self.b_article.clicked.connect(lambda: self.editer_article(None))
        self.b_article.hide()
        barre.addWidget(self.b_article)
        gauche.addLayout(barre)

        self.pile = QStackedWidget()
        self.t_cours = configurer_table(QTableWidget(), ["Date", "Emprunteur", "Matériel", "Note", "Suivi", ""],
                                        etirer=(3,), hauteur=52)
        self.t_cours.horizontalHeader().setSectionResizeMode(5, QHeaderView.Fixed)
        self.t_cours.setColumnWidth(5, 96)
        self.t_cours.horizontalHeader().setMinimumSectionSize(96)
        self.t_rendus = configurer_table(QTableWidget(), ["Emprunté le", "Emprunteur", "Matériel", "Commentaire", "Rendu le"],
                                         etirer=(3,))
        self.t_inv = configurer_table(QTableWidget(), ["Matériel", "Total", "Sortis", "Disponibles", "Note", ""],
                                      etirer=(4,), hauteur=48)
        self.t_inv.horizontalHeader().setSectionResizeMode(5, QHeaderView.Fixed)
        self.t_inv.setColumnWidth(5, 96)
        self.p_cours = QStackedWidget()
        self.p_cours.addWidget(self.t_cours)
        self.p_cours.addWidget(EtatVide("valider", "Aucun prêt en cours", "Tout le matériel est rentré."))
        self.p_rendus = QStackedWidget()
        self.p_rendus.addWidget(self.t_rendus)
        self.p_rendus.addWidget(EtatVide("horloge", "Aucun retour", "Les prêts rendus sont archivés ici."))
        self.p_inv = QStackedWidget()
        self.p_inv.addWidget(self.t_inv)
        self.p_inv.addWidget(EtatVide("pret", "Inventaire vide",
                                      "Ajoutez le matériel prêtable et sa quantité pour voir ce qui reste disponible."))
        for w in (self.p_cours, self.p_rendus, self.p_inv):
            self.pile.addWidget(w)
        gauche.addWidget(self.pile, 1)
        corps.addLayout(gauche, 1)

        # ---- Nouvel emprunt ----
        form = Carte("Nouvel emprunt", "Entrée pour passer au champ suivant", "plus", couleur, espacement=8)
        form.setFixedWidth(340)
        form.corps.addWidget(libelle("Emprunteur"))
        self.emprunteur = QLineEdit()
        self.emprunteur.setPlaceholderText("Nom Prénom")
        self.comp_noms, self.modele_noms = _completer(self, [])
        self.emprunteur.setCompleter(self.comp_noms)
        self.emprunteur.returnPressed.connect(lambda: self.materiel.setFocus())
        form.corps.addWidget(self.emprunteur)
        form.corps.addSpacing(4)
        form.corps.addWidget(libelle("Matériel prêté"))
        self.materiel = QLineEdit()
        self.materiel.setPlaceholderText("Saisir ou choisir ci-dessous")
        self.comp_mat, self.modele_mat = _completer(self, MATERIEL)
        self.materiel.setCompleter(self.comp_mat)
        self.materiel.returnPressed.connect(lambda: self.commentaire.setFocus())
        self.materiel.textChanged.connect(self._maj_aide_dispo)
        form.corps.addWidget(self.materiel)
        self.aide_dispo = libelle("", "Discret")
        self.aide_dispo.hide()
        form.corps.addWidget(self.aide_dispo)
        self.puces = QGridLayout()
        self.puces.setSpacing(6)
        form.corps.addLayout(self.puces)
        form.corps.addSpacing(4)
        form.corps.addWidget(libelle("Retour prévu (facultatif)"))
        ligne = QHBoxLayout()
        ligne.setSpacing(6)
        self.prevu = ChampDate()
        self.prevu.setFixedWidth(120)
        ligne.addWidget(self.prevu)
        for txt, jours in (("Demain", 1), ("1 semaine", 7)):
            b = bouton(txt, variant="puce")
            b.clicked.connect(lambda _c, j=jours: self.prevu.setText((datetime.now() + timedelta(days=j)).strftime("%d/%m/%Y")))
            ligne.addWidget(b)
        ligne.addStretch()
        form.corps.addLayout(ligne)
        form.corps.addSpacing(4)
        form.corps.addWidget(libelle("Commentaire (facultatif)"))
        self.commentaire = QLineEdit()
        self.commentaire.setPlaceholderText("État, accessoires fournis")
        self.commentaire.returnPressed.connect(self.ajouter)
        form.corps.addWidget(self.commentaire)
        form.corps.addSpacing(8)
        self.b_ajouter = bouton("Enregistrer le prêt", "valider", "primaire")
        self.b_ajouter.setMinimumHeight(40)
        self.b_ajouter.clicked.connect(self.ajouter)
        form.corps.addWidget(self.b_ajouter)
        self.b_ajouter_bon = bouton("Enregistrer et éditer le bon", "imprimer", "secondaire")
        self.b_ajouter_bon.clicked.connect(lambda: self.ajouter(bon=True))
        form.corps.addWidget(self.b_ajouter_bon)
        form.corps.addStretch()
        corps.addWidget(form)
        lay.addLayout(corps, 1)

        self.service.comptes_changes.connect(lambda: self.modele_noms.setStringList(self.service.noms()))
        self.modele_noms.setStringList(self.service.noms())

    # ------------------------------------------------------------------
    def _changer_onglet(self, i):
        self.pile.setCurrentIndex(i)
        self.b_article.setVisible(i == 2)
        self.recherche.setPlaceholderText("Rechercher")

    def preparer(self, nom):
        self.emprunteur.setText(nom)
        self.materiel.setFocus()

    def _maj_puces(self, articles):
        while self.puces.count():
            it = self.puces.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if articles:
            choix = [(a["materiel"], self.dispo[core.normaliser_nom(a["materiel"])][2]) for a in articles[:NB_PUCES]]
        else:
            choix = [(m, None) for m in FREQUENTS]
        for i, (m, n) in enumerate(choix):
            b = bouton(m if n is None else f"{m}  {n}", variant="puce")
            if n is not None:
                b.setToolTip(core.nb(n, "disponible", "disponibles"))
                if n == 0:
                    b.setStyleSheet(f"color: {T.TEXTE_PALE};")
            b.clicked.connect(lambda _c, t=m: (self.materiel.setText(t), self.prevu.setFocus()))
            self.puces.addWidget(b, i // 2, i % 2)

    def _maj_aide_dispo(self):
        info = self.dispo.get(core.normaliser_nom(self.materiel.text()))
        if not info:
            self.aide_dispo.hide()
            return
        _a, sortis, dispo = info
        self.aide_dispo.setText(f"{core.nb(dispo, 'disponible', 'disponibles')} sur {info[0]['quantite']}"
                                + (f", {core.nb(sortis, 'déjà sorti', 'déjà sortis')}" if sortis else ""))
        self.aide_dispo.setStyleSheet(f"color: {T.ROUGE if dispo == 0 else T.TEXTE_DOUX};")
        self.aide_dispo.show()

    def actualiser(self):
        try:
            prets = core.prets()
            articles = core.inventaire()
        except OSError as e:
            erreur(self, "Lecture impossible", f"Le fichier des prêts n'a pas pu être lu : {e}")
            prets, articles = [], []
        self.dispo = core.disponibilites(articles, prets)
        self.modele_mat.setStringList(sorted({a["materiel"] for a in articles} | set(MATERIEL)))
        self._maj_puces(articles)
        self._maj_aide_dispo()

        termes = core.normaliser_nom(self.recherche.text())
        filtres = [p for p in prets if not termes or termes in core.normaliser_nom(
            f"{p['emprunteur']} {p['materiel']} {p['commentaire']}")]
        en_cours = [p for p in filtres if p["statut"] == "En cours"]
        rendus = [p for p in filtres if p["statut"] == "Rendu"]
        total_cours = sum(1 for p in prets if p["statut"] == "En cours")
        self.entete.sous_titre.setText(core.nb(total_cours, "prêt en cours", "prêts en cours") if total_cours else "Aucun matériel sorti")
        self.onglets.renommer(0, f"En cours  {len(en_cours)}")
        self.onglets.renommer(1, f"Rendus  {len(rendus)}")
        self.onglets.renommer(2, f"Inventaire  {len(articles)}")

        gras = QFont(T.POLICE, 10)
        gras.setBold(True)
        t = self.t_cours
        t.setRowCount(0)
        for p in reversed(en_cours):
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, QTableWidgetItem(p["date"]))
            it_e = QTableWidgetItem(p["emprunteur"])
            it_e.setFont(gras)
            t.setItem(r, 1, it_e)
            t.setItem(r, 2, QTableWidgetItem(p["materiel"]))
            it_c = QTableWidgetItem(p["commentaire"])
            it_c.setForeground(QColor(T.TEXTE_PALE))
            t.setItem(r, 3, it_c)
            jours, retard = core.etat_pret(p)
            prevu = core.parse_date(p.get("prevu", ""))
            if retard == "depasse":
                it_j = QTableWidgetItem(f"retard ({prevu:%d/%m})")
                it_j.setForeground(QColor(T.ROUGE))
                it_j.setFont(gras)
            elif prevu:
                it_j = QTableWidgetItem(f"le {prevu:%d/%m}")
            else:
                it_j = QTableWidgetItem("aujourd'hui" if jours == 0 else core.nb(jours, "jour"))
                if retard:
                    it_j.setForeground(QColor(T.ORANGE))
                    it_j.setFont(gras)
            t.setItem(r, 4, it_j)
            b_bon = bouton("", "pdf", "icone", tooltip="Éditer le bon de prêt à signer")
            b_bon.clicked.connect(lambda _c, x=p: self.bon(x))
            b_rendu = bouton("", "valider", "icone", couleur_icone=T.VERT, tooltip="Marquer le matériel comme rendu")
            b_rendu.clicked.connect(lambda _c, x=p: self.rendre(x))
            t.setCellWidget(r, 5, _cellule_actions(b_bon, b_rendu))
        self.p_cours.setCurrentIndex(0 if en_cours else 1)

        t = self.t_rendus
        t.setRowCount(0)
        for p in reversed(rendus):
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, QTableWidgetItem(p["date"]))
            t.setItem(r, 1, QTableWidgetItem(p["emprunteur"]))
            t.setItem(r, 2, QTableWidgetItem(p["materiel"]))
            it_c = QTableWidgetItem(p["commentaire"])
            it_c.setForeground(QColor(T.TEXTE_PALE))
            t.setItem(r, 3, it_c)
            it_r = QTableWidgetItem(p["retour"])
            it_r.setForeground(QColor(T.VERT))
            t.setItem(r, 4, it_r)
        self.p_rendus.setCurrentIndex(0 if rendus else 1)

        t = self.t_inv
        t.setRowCount(0)
        for a in sorted(articles, key=lambda a: core.normaliser_nom(a["materiel"])):
            if termes and termes not in core.normaliser_nom(f"{a['materiel']} {a['note']}"):
                continue
            _a, sortis, dispo = self.dispo[core.normaliser_nom(a["materiel"])]
            r = t.rowCount()
            t.insertRow(r)
            it_m = QTableWidgetItem(a["materiel"])
            it_m.setFont(gras)
            t.setItem(r, 0, it_m)
            t.setItem(r, 1, QTableWidgetItem(str(a["quantite"])))
            t.setItem(r, 2, QTableWidgetItem(str(sortis)))
            it_d = QTableWidgetItem(str(dispo))
            it_d.setFont(gras)
            it_d.setForeground(QColor(T.ROUGE if dispo == 0 else T.VERT))
            t.setItem(r, 3, it_d)
            it_n = QTableWidgetItem(a["note"])
            it_n.setForeground(QColor(T.TEXTE_PALE))
            t.setItem(r, 4, it_n)
            b_mod = bouton("", "crayon", "icone", tooltip="Modifier")
            b_mod.clicked.connect(lambda _c, x=a: self.editer_article(x))
            b_sup = bouton("", "corbeille", "icone", couleur_icone=T.ROUGE, tooltip="Retirer de l'inventaire")
            b_sup.clicked.connect(lambda _c, x=a: self.supprimer_article(x))
            t.setCellWidget(r, 5, _cellule_actions(b_mod, b_sup))
        self.p_inv.setCurrentIndex(0 if t.rowCount() else 1)

    # ------------------------------------------------------------------
    def ajouter(self, bon=False):
        emprunteur = self.emprunteur.text().strip()
        materiel = self.materiel.text().strip()
        commentaire = self.commentaire.text().strip()
        if not emprunteur or not materiel:
            (self.emprunteur if not emprunteur else self.materiel).setFocus()
            toast(self, "Indiquez l'emprunteur et le matériel", "erreur")
            return
        prevu = self.prevu.valeur()
        if prevu and not core.parse_date(prevu):
            self.prevu.setFocus()
            toast(self, "La date de retour prévue n'est pas valide", "erreur")
            return
        info = self.dispo.get(core.normaliser_nom(materiel))
        if info and info[2] == 0 and not confirmer(
                self, "Plus de stock", f"D'après l'inventaire, plus aucun « {core.esc(materiel)} » n'est disponible. "
                                       "Enregistrer le prêt quand même ?", "Enregistrer"):
            return
        try:
            id_pret = core.ajouter_pret(emprunteur, materiel, commentaire, prevu)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        for w in (self.emprunteur, self.materiel, self.commentaire, self.prevu):
            w.clear()
        self.onglets.selectionner(0)
        self._changer_onglet(0)
        self.actualiser()
        self.emprunteur.setFocus()
        toast(self, f"Prêt enregistré : {materiel} pour {emprunteur}")
        if bon:
            self.bon({"id": id_pret, "date": datetime.now().strftime("%d/%m/%Y"), "emprunteur": emprunteur,
                      "materiel": materiel, "commentaire": commentaire, "prevu": prevu})

    def rendre(self, p):
        if not confirmer(self, "Retour du matériel", f"Confirmer le retour de « {core.esc(p['materiel'])} » "
                         f"par {core.esc(p['emprunteur'])} ?", "Marquer comme rendu"):
            return
        try:
            core.marquer_rendu(p["id"])
        except OSError as e:
            erreur(self, "Mise à jour impossible", str(e))
            return
        self.actualiser()
        toast(self, f"{p['materiel']} rendu par {p['emprunteur']}")

    def bon(self, p):
        core.assurer_dossier(core.P.bons)
        chemin = os.path.join(core.P.bons, f"BonPret_{core.nom_fichier_sur(p['emprunteur'])}_{p['id']}.pdf")
        try:
            pdf.bon_de_pret(p["id"], p["date"], p["emprunteur"], p["materiel"], p.get("commentaire", ""), chemin,
                            p.get("prevu", ""))
            core.ouvrir_fichier(chemin)
        except Exception as e:
            erreur(self, "Bon de prêt impossible", str(e))

    # ---- Inventaire ----
    def editer_article(self, article):
        d = DialogueArticle(self, article)
        if not d.exec_():
            return
        articles = core.inventaire()
        nom = d.materiel.text().strip()
        doublon = next((a for a in articles if core.normaliser_nom(a["materiel"]) == core.normaliser_nom(nom)
                        and (article is None or a["id"] != article["id"])), None)
        if doublon:
            erreur(self, "Article déjà présent", f"« {nom} » est déjà dans l'inventaire : modifiez sa quantité.")
            return
        if article:
            for a in articles:
                if a["id"] == article["id"]:
                    a.update(materiel=nom, quantite=d.quantite.value(), note=d.note.text().strip())
        else:
            articles.append({"id": datetime.now().strftime("%Y%m%d%H%M%S%f"), "materiel": nom,
                             "quantite": d.quantite.value(), "note": d.note.text().strip()})
        try:
            core.enregistrer_inventaire(articles)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        self.actualiser()
        toast(self, "Inventaire mis à jour")

    def supprimer_article(self, article):
        if not confirmer(self, "Retirer de l'inventaire", f"Retirer « {core.esc(article['materiel'])} » de l'inventaire ? "
                         "Les prêts existants ne sont pas modifiés.", "Retirer", danger=True):
            return
        try:
            core.enregistrer_inventaire([a for a in core.inventaire() if a["id"] != article["id"]])
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        self.actualiser()
