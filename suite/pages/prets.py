"""Prêts de matériel et inventaire du matériel prêtable."""
import os
import re
import webbrowser
from datetime import datetime, timedelta

from PyQt5.QtCore import Qt, QStringListModel
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QTableWidget, QTableWidgetItem,
                             QCompleter, QStackedWidget, QHeaderView, QGridLayout, QSpinBox, QScrollArea, QFrame,
                             QPushButton, QComboBox, QCheckBox)

from .. import core, theme as T, pdf
from ..reglages import reglages
from ..widgets import (Carte, EnTetePage, Segments, ChampRecherche, ChampDate, DialogueBase, bouton, libelle,
                       configurer_table, EtatVide, toast, toast_annulable, confirmer, erreur)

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


class DialogueEtiquettes(DialogueBase):
    """Planche d'étiquettes entamée : on décoche les cases déjà utilisées, seules les autres sont imprimées.
    La planche restante est mémorisée sur ce poste pour la prochaine impression."""

    CLE = "etiquettes/occupees"

    def __init__(self, parent, nb):
        super().__init__(parent, "Imprimer les étiquettes", "code_barres", T.BLEU, 460)
        self.nb = nb
        valeur = str(reglages().value(self.CLE, "") or "")
        self.occupees = {int(c) for c in valeur.split(",") if c.strip().isdigit() and int(c) < pdf.CASES_PLANCHE}
        aide = libelle("Planche de 3 × 8 étiquettes (70 × 37 mm). Cliquez sur les cases déjà utilisées "
                       "pour qu'aucune étiquette n'y soit imprimée.", "Discret")
        aide.setWordWrap(True)
        self.zone.addWidget(aide)
        planche = QFrame()
        planche.setStyleSheet(f"QFrame {{ background: {T.SURFACE_ALT}; border: 1px solid {T.BORDURE}; border-radius: 8px; }}")
        grille = QGridLayout(planche)
        grille.setContentsMargins(14, 12, 14, 12)
        grille.setSpacing(6)
        self.cases = []
        for i in range(pdf.CASES_PLANCHE):
            b = QPushButton()
            b.setFixedSize(112, 40)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c, n=i: self.basculer(n))
            grille.addWidget(b, i // 3, i % 3)
            self.cases.append(b)
        h = QHBoxLayout()
        h.addStretch()
        h.addWidget(planche)
        h.addStretch()
        self.zone.addLayout(h)
        self.resume = libelle("", "Discret")
        self.resume.setWordWrap(True)
        self.zone.addWidget(self.resume)
        b_neuve = bouton("Planche neuve", "rafraichir", "fantome")
        b_neuve.clicked.connect(self.planche_neuve)
        self.boutons.insertWidget(0, b_neuve)
        b_annuler = bouton("Annuler", variant="secondaire")
        b_annuler.clicked.connect(self.reject)
        b_imprimer = bouton("Imprimer", "imprimer", "primaire")
        b_imprimer.clicked.connect(self.accept)
        self.boutons.addWidget(b_annuler)
        self.boutons.addWidget(b_imprimer)
        self.actualiser()

    def libres(self):
        return [i for i in range(pdf.CASES_PLANCHE) if i not in self.occupees]

    def basculer(self, n):
        self.occupees ^= {n}
        self.actualiser()

    def planche_neuve(self):
        self.occupees = set()
        self.actualiser()

    def actualiser(self):
        positions = pdf.positions_etiquettes(self.nb, self.libres())
        ici = {c: rang for rang, (pl, c) in enumerate(positions, 1) if pl == 0}
        for i, b in enumerate(self.cases):
            if i in self.occupees:
                b.setText("Utilisée")
                b.setToolTip("Case déjà utilisée : cliquez si elle est encore sur la planche")
                style = f"background: {T.FOND}; color: {T.TEXTE_PALE}; border: 1px dashed {T.BORDURE_FORTE};"
            elif i in ici:
                b.setText(str(ici[i]))
                b.setToolTip("Recevra une étiquette")
                style = f"background: {T.BLEU_DOUX}; color: {T.BLEU}; border: 1px solid {T.BLEU}; font-weight: 600;"
            else:
                b.setText("")
                b.setToolTip("Case libre")
                style = f"background: {T.SURFACE}; color: {T.TEXTE_DOUX}; border: 1px solid {T.BORDURE_FORTE};"
            b.setStyleSheet(f"QPushButton {{ {style} border-radius: 5px; }}")
        sur_planche = len(ici)
        reste = self.nb - sur_planche
        neuves = -(-reste // pdf.CASES_PLANCHE)
        texte = core.nb(self.nb, "étiquette", "étiquettes") + f" : {sur_planche} sur cette planche"
        if reste:
            texte += f", {reste} sur " + ("une planche neuve" if neuves == 1 else f"{neuves} planches neuves")
        self.resume.setText(texte + ".")

    def memoriser(self, positions):
        reste = pdf.cases_occupees_apres(self.occupees, positions)
        reglages().setValue(self.CLE, ",".join(str(c) for c in sorted(reste)))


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
        self.zone.addWidget(libelle("Code des étiquettes"))
        self.code = QLineEdit(article.get("code", "") if article else "")
        self.code.setPlaceholderText("Proposé automatiquement (ex. CPC)")
        self.code.setMaxLength(8)
        self.code.textEdited.connect(lambda t: self.code.setText(re.sub(r"[^A-Z0-9]", "", t.upper())))
        self.code.setToolTip("2 à 8 lettres ou chiffres. L'exemplaire n° 3 sera étiqueté CODE-03.")
        self.zone.addWidget(self.code)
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
        if self.code.text() and len(self.code.text()) < 2:
            self.code.setFocus()
            return
        self.accept()


class DialogueMouvement(DialogueBase):
    """Sortie d'un exemplaire précis (cassé, perdu, remplacé) ou entrée de nouveaux exemplaires,
    avec un justificatif facultatif. Les autres exemplaires gardent leur numéro et leur étiquette."""

    def __init__(self, parent, article, onglet=0):
        super().__init__(parent, article["materiel"], "pret", T.MODULES["prets"]["couleur"], 440)
        self.article = article
        self.segments = Segments(["Sortir un exemplaire", "Ajouter des exemplaires"], onglet)
        self.zone.addWidget(self.segments)
        self.pile = QStackedWidget()

        sortie = QWidget()
        v = QVBoxLayout(sortie)
        v.setContentsMargins(0, 4, 0, 0)
        v.setSpacing(8)
        v.addWidget(libelle("Exemplaire à sortir"))
        self.exemplaire = QComboBox()
        prets_en_cours = core.prets()
        for code in core.exemplaires(article):
            pret = core.pret_de_l_exemplaire(code, prets_en_cours)
            self.exemplaire.addItem(code, code)
            if pret:
                i = self.exemplaire.count() - 1
                self.exemplaire.setItemText(i, f"{code} (prêté à {pret['emprunteur']})")
                self.exemplaire.model().item(i).setEnabled(False)
        libres = [i for i in range(self.exemplaire.count()) if self.exemplaire.model().item(i).isEnabled()]
        if libres:
            self.exemplaire.setCurrentIndex(libres[0])
        v.addWidget(self.exemplaire)
        aide = libelle("Son numéro ne sera pas réattribué : les étiquettes des autres exemplaires restent valables.",
                       "Discret")
        aide.setWordWrap(True)
        v.addWidget(aide)
        v.addStretch()
        self.pile.addWidget(sortie)

        entree = QWidget()
        v = QVBoxLayout(entree)
        v.setContentsMargins(0, 4, 0, 0)
        v.setSpacing(8)
        v.addWidget(libelle("Nombre d'exemplaires à ajouter"))
        self.nombre = QSpinBox()
        self.nombre.setRange(1, 99)
        v.addWidget(self.nombre)
        self.apercu = libelle("", "Discret")
        v.addWidget(self.apercu)
        self.imprimer = QCheckBox("Imprimer leurs étiquettes")
        self.imprimer.setChecked(True)
        v.addWidget(self.imprimer)
        v.addStretch()
        self.pile.addWidget(entree)
        self.zone.addWidget(self.pile)

        self.zone.addWidget(libelle("Justificatif (facultatif)"))
        self.motif = QLineEdit()
        self.motif.setMaxLength(200)
        self.zone.addWidget(self.motif)

        annuler = bouton("Annuler", variant="fantome")
        annuler.clicked.connect(self.reject)
        self.ok = bouton("", "valider", "primaire")
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._valider)
        self.boutons.addWidget(annuler)
        self.boutons.addWidget(self.ok)
        self.segments.change.connect(self._onglet)
        self.nombre.valueChanged.connect(self._apercu)
        self._onglet(onglet)

    def onglet(self):
        return self.segments.index()

    def _onglet(self, i):
        self.pile.setCurrentIndex(i)
        if i == 0:
            self.ok.setText("Sortir de l'inventaire")
            self.motif.setPlaceholderText("Cassé, perdu, remplacé, mis au rebut…")
            self.ok.setEnabled(any(self.exemplaire.model().item(n).isEnabled() for n in range(self.exemplaire.count())))
        else:
            self.ok.setText("Ajouter")
            self.motif.setPlaceholderText("Achat, don, n° de bon de commande…")
            self.ok.setEnabled(True)
            self._apercu()

    def _apercu(self):
        essai = dict(self.article, quantite=self.article["quantite"] + self.nombre.value())
        avant = set(core.numeros(self.article))
        nouveaux = [core.code_exemplaire(essai, n) for n in core.numeros(essai) if n not in avant]
        texte = nouveaux[0] if len(nouveaux) == 1 else f"{nouveaux[0]} à {nouveaux[-1]}"
        self.apercu.setText(f"Nouvelles étiquettes : {texte}")

    def _valider(self):
        if self.onglet() == 0 and not self.exemplaire.model().item(self.exemplaire.currentIndex()).isEnabled():
            return
        self.accept()


class DialogueMouvements(DialogueBase):
    """Historique des entrées et sorties d'exemplaires."""

    def __init__(self, parent):
        super().__init__(parent, "Entrées et sorties de matériel", "horloge", T.MODULES["prets"]["couleur"], 900)
        self.resize(960, 520)
        lignes = core.mouvements()
        self.table = configurer_table(QTableWidget(), ["Date", "Mouvement", "Matériel", "Exemplaires", "Justificatif", "Poste"],
                                      etirer=(4,), hauteur=38)
        for m in lignes:
            r = self.table.rowCount()
            self.table.insertRow(r)
            for col, val in enumerate((m["date"], m["mouvement"], m["article"], m["code"], m["motif"], m["poste"])):
                it = QTableWidgetItem(val)
                it.setToolTip(val)
                if col == 1:
                    it.setForeground(QColor(T.ROUGE if val == "Sortie" else T.VERT))
                self.table.setItem(r, col, it)
        if lignes:
            self.zone.addWidget(self.table)
        else:
            self.zone.addWidget(EtatVide("horloge", "Aucun mouvement pour l'instant",
                                         "Les sorties et entrées d'exemplaires sont notées ici avec leur justificatif."))
        fermer = bouton("Fermer", variant="secondaire")
        fermer.clicked.connect(self.accept)
        self.boutons.addWidget(fermer)


def _libelle_materiel(p):
    return f"{p['materiel']} ({p['exemplaire']})" if p.get("exemplaire") else p["materiel"]


class PagePrets(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.service = fenetre.service
        self.setObjectName("Page")
        couleur = T.MODULES["prets"]["couleur"]
        self.dispo = {}
        self.articles = []
        self.liste_prets = []
        self.exemplaire = ""

        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 30, 36, 28)
        lay.setSpacing(18)
        self.entete = EnTetePage("Prêts de matériel", "", "pret", "prets")
        self.b_dossier = bouton("Bons de prêt", "dossier", "secondaire")
        self.b_dossier.setToolTip("Ouvrir le dossier des bons de prêt PDF")
        self.b_dossier.clicked.connect(lambda: core.ouvrir_fichier(core.assurer_dossier(core.P.bons)))
        self.entete.ajouter(self.b_dossier)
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
        self.f_retard = bouton("En retard", "horloge", "puce", couleur_icone=T.ORANGE,
                               tooltip=f"Seulement les prêts dont la date prévue est dépassée, ou sortis depuis plus de "
                                       f"{core.SEUIL_RELANCE_JOURS} jours sans date prévue")
        self.f_retard.setCheckable(True)
        self.f_retard.toggled.connect(lambda _c: self.actualiser())
        self.f_retard.hide()
        self.b_relancer = bouton("Relancer les retards", "mail", "secondaire",
                                 tooltip="Préparer un mail de relance par emprunteur en retard")
        self.b_relancer.clicked.connect(self.relancer_retards)
        self.b_relancer.setMinimumWidth(self.b_relancer.sizeHint().width())
        self.b_relancer.hide()
        self.entete.actions.insertWidget(0, self.b_relancer)
        self.entete.actions.insertWidget(0, self.f_retard)
        # Actions de l'inventaire : dans l'en-tête, visibles seulement sur l'onglet Inventaire
        self.b_etiquettes = bouton("Étiquettes", "code_barres", "secondaire",
                                   tooltip="Imprimer les étiquettes à code-barres de tout l'inventaire (Ctrl+P)")
        self.b_etiquettes.clicked.connect(lambda: self.etiquettes(None))
        self.b_etiquettes.hide()
        self.entete.actions.insertWidget(0, self.b_etiquettes)
        self.b_mouvements = bouton("", "horloge", "secondaire",
                                   tooltip="Entrées et sorties : historique des exemplaires sortis et ajoutés, avec leur justificatif")
        self.b_mouvements.clicked.connect(lambda: DialogueMouvements(self).exec_())
        self.b_mouvements.hide()
        self.entete.actions.insertWidget(0, self.b_mouvements)
        self.b_article = bouton("Ajouter du matériel", "plus", "primaire", tooltip="Ajouter du matériel à l'inventaire (Ctrl+N)")
        self.b_article.clicked.connect(lambda: self.editer_article(None))
        self.b_article.hide()
        self.entete.ajouter(self.b_article)
        gauche.addLayout(barre)

        self.pile = QStackedWidget()
        self.t_cours = configurer_table(QTableWidget(), ["Date", "Emprunteur", "Matériel", "Note", "Suivi", ""],
                                        etirer=(3,), hauteur=52, cle="prets_cours")
        self.t_cours.horizontalHeader().setSectionResizeMode(5, QHeaderView.Fixed)
        self.t_cours.setColumnWidth(5, 128)
        self.t_rendus = configurer_table(QTableWidget(), ["Emprunté le", "Emprunteur", "Matériel", "Commentaire", "Rendu le"],
                                         etirer=(3,), cle="prets_rendus")
        self.t_inv = configurer_table(QTableWidget(), ["Matériel", "Code", "Total", "Sortis", "Disponibles", "Note", ""],
                                      etirer=(5,), hauteur=48, cle="inventaire")
        self.t_inv.horizontalHeader().setSectionResizeMode(6, QHeaderView.Fixed)
        self.t_inv.setColumnWidth(6, 166)
        self.p_cours = QStackedWidget()
        self.p_cours.addWidget(self.t_cours)
        self.p_cours.addWidget(EtatVide("valider", "Aucun prêt en cours", "Tout le matériel est rentré."))
        self.p_rendus = QStackedWidget()
        self.p_rendus.addWidget(self.t_rendus)
        self.p_rendus.addWidget(EtatVide("horloge", "Aucun retour", "Les prêts rendus sont archivés ici."))
        self.p_inv = QStackedWidget()
        self.p_inv.addWidget(self.t_inv)
        self.p_inv.addWidget(EtatVide("pret", "Inventaire vide",
                                      "Ajoutez le matériel prêtable et sa quantité pour voir ce qui reste disponible "
                                      "et imprimer les étiquettes à code-barres."))
        for w in (self.p_cours, self.p_rendus, self.p_inv):
            self.pile.addWidget(w)
        gauche.addWidget(self.pile, 1)
        corps.addLayout(gauche, 1)

        # ---- Nouvel emprunt ----
        form = Carte("Nouvel emprunt", "Saisie au clavier ou à la douchette", "plus", couleur, espacement=8)
        form.setFixedWidth(336)
        form.corps.addWidget(libelle("Emprunteur"))
        self.emprunteur = QLineEdit()
        self.emprunteur.setPlaceholderText("Nom Prénom")
        self.comp_noms, self.modele_noms = _completer(self, [])
        self.emprunteur.setCompleter(self.comp_noms)
        self.emprunteur.returnPressed.connect(lambda: self._entree(self.emprunteur, self.materiel))
        form.corps.addWidget(self.emprunteur)
        form.corps.addSpacing(4)
        form.corps.addWidget(libelle("Matériel prêté"))
        self.materiel = QLineEdit()
        self.materiel.setPlaceholderText("Saisir ou choisir ci-dessous")
        self.comp_mat, self.modele_mat = _completer(self, MATERIEL)
        self.materiel.setCompleter(self.comp_mat)
        self.materiel.returnPressed.connect(lambda: self._entree(self.materiel, self.email))
        self.materiel.textChanged.connect(self._maj_aide_dispo)
        self.materiel.textEdited.connect(lambda _t: self._definir_exemplaire(""))
        form.corps.addWidget(self.materiel)
        self.lbl_exemplaire = QWidget()
        le = QHBoxLayout(self.lbl_exemplaire)
        le.setContentsMargins(0, 0, 0, 0)
        le.setSpacing(6)
        self.txt_exemplaire = libelle("", "Discret")
        le.addWidget(self.txt_exemplaire, 1)
        b_x = bouton("", "fermer", "icone", tooltip="Retirer l'exemplaire scanné")
        b_x.clicked.connect(lambda: self._definir_exemplaire(""))
        le.addWidget(b_x)
        self.lbl_exemplaire.hide()
        form.corps.addWidget(self.lbl_exemplaire)
        self.aide_dispo = libelle("", "Discret")
        self.aide_dispo.hide()
        form.corps.addWidget(self.aide_dispo)
        self.puces = QGridLayout()
        self.puces.setSpacing(6)
        form.corps.addLayout(self.puces)
        form.corps.addSpacing(4)
        form.corps.addWidget(libelle("Adresse mail (facultatif, pour les relances)"))
        self.email = QLineEdit()
        self.email.setPlaceholderText("prenom.nom@exemple.fr")
        self.email.returnPressed.connect(lambda: self.prevu.setFocus())
        form.corps.addWidget(self.email)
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
        # Défilement si la fenêtre est petite : le formulaire n'est jamais écrasé
        defil = QScrollArea()
        defil.setWidgetResizable(True)
        defil.setFrameShape(QFrame.NoFrame)
        defil.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        defil.setFixedWidth(350)
        defil.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        defil.setStyleSheet("QScrollArea { background: transparent; } QScrollArea > QWidget > QWidget { background: transparent; }")
        defil.setWidget(form)
        corps.addWidget(defil)
        lay.addLayout(corps, 1)

        self.service.comptes_changes.connect(lambda: self.modele_noms.setStringList(self.service.noms()))
        self.modele_noms.setStringList(self.service.noms())

    # ------------------------------------------------------------------
    def _changer_onglet(self, i):
        self.pile.setCurrentIndex(i)
        self.b_article.setVisible(i == 2)
        self.b_etiquettes.setVisible(i == 2)
        self.b_mouvements.setVisible(i == 2)
        self.b_dossier.setVisible(i != 2)            # place libre pour les actions de l'inventaire
        self.f_retard.setVisible(i == 0 and bool(getattr(self, "retards", None)))
        self.b_relancer.setVisible(i == 0 and bool(getattr(self, "retards", None)))
        self.recherche.setPlaceholderText("Rechercher")

    # ---- raccourcis communs ----
    def nouveau(self):
        if self.onglets.index() == 2:
            self.editer_article(None)
            return
        self.emprunteur.setFocus()
        self.emprunteur.selectAll()

    def focus_recherche(self):
        self.recherche.setFocus()
        self.recherche.selectAll()

    def imprimer(self):
        """Ctrl+P : étiquettes dans l'inventaire, bon de prêt du prêt sélectionné dans « En cours »."""
        if self.onglets.index() == 2:
            self.etiquettes(None)
        elif self.onglets.index() == 0:
            lignes = sorted({i.row() for i in self.t_cours.selectedItems()})
            if lignes:
                p = self.t_cours.item(lignes[0], 0).data(Qt.UserRole)
                if p:
                    self.bon(p)

    # ---- douchette ----
    def _entree(self, champ, suivant):
        """Entrée dans un champ : un code d'exemplaire scanné est traité, sinon on passe au champ suivant."""
        if core.MOTIF_CODE.match(champ.text().upper()):
            code = champ.text().strip().upper()
            champ.clear()
            self.scanner(code)
        else:
            suivant.setFocus()

    def _definir_exemplaire(self, code):
        self.exemplaire = code
        self.txt_exemplaire.setText(f"Exemplaire {code}")
        self.lbl_exemplaire.setVisible(bool(code))

    def scanner(self, code):
        """Étiquette scannée : retour si l'exemplaire est sorti, sinon préparation du prêt."""
        articles = core.inventaire()
        trouve = core.trouver_exemplaire(code, articles)
        if not trouve:
            sortie = core.sortie_de_l_exemplaire(core.normaliser_code(code))
            if sortie:
                motif = f" ({sortie['motif']})" if sortie["motif"] else ""
                toast(self, f"{sortie['code']} est sorti de l'inventaire le {sortie['date'][:10]}{motif}", "erreur")
            else:
                toast(self, f"Étiquette {code} inconnue : vérifiez l'inventaire", "erreur")
            return
        article, code = trouve
        pret = core.pret_de_l_exemplaire(code)
        if pret:
            self.onglets.selectionner(0)
            self.rendre(pret)
            return
        self.materiel.setText(article["materiel"])
        self._definir_exemplaire(code)
        self.onglets.selectionner(0)
        (self.prevu if self.emprunteur.text().strip() else self.emprunteur).setFocus()
        toast(self, f"{article['materiel']} ({code}) : indiquez l'emprunteur", "info")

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
            b.clicked.connect(lambda _c, t=m: (self.materiel.setText(t), self._definir_exemplaire(""), self.prevu.setFocus()))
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
        self.articles, self.liste_prets = articles, prets
        self.dispo = core.disponibilites(articles, prets)
        self.modele_mat.setStringList(sorted({a["materiel"] for a in articles} | set(MATERIEL)))
        self._maj_puces(articles)
        self._maj_aide_dispo()

        termes = core.normaliser_nom(self.recherche.text())
        filtres = [p for p in prets if not termes or termes in core.normaliser_nom(
            f"{p['emprunteur']} {p['materiel']} {p['commentaire']} {p.get('exemplaire', '')} {p.get('email', '')}")]
        self.retards = core.prets_en_retard(prets)
        ids_retard = {p["id"] for p in self.retards}
        en_cours = [p for p in filtres if p["statut"] == "En cours" and (not self.f_retard.isChecked() or p["id"] in ids_retard)]
        rendus = [p for p in filtres if p["statut"] == "Rendu"]
        total_cours = sum(1 for p in prets if p["statut"] == "En cours")
        sous_titre = core.nb(total_cours, "prêt en cours", "prêts en cours") if total_cours else "Aucun matériel sorti"
        if self.retards:
            sous_titre += f", dont {len(self.retards)} en retard"
        self.entete.sous_titre.setText(sous_titre)
        self.f_retard.setText(f"En retard  {len(self.retards)}" if self.retards else "En retard")
        self.f_retard.setMinimumWidth(self.f_retard.sizeHint().width())
        self.b_relancer.setVisible(self.onglets.index() == 0 and bool(self.retards))
        self.f_retard.setVisible(self.onglets.index() == 0 and (bool(self.retards) or self.f_retard.isChecked()))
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
            it_d = QTableWidgetItem(p["date"])
            it_d.setData(Qt.UserRole, p)
            t.setItem(r, 0, it_d)
            it_e = QTableWidgetItem(p["emprunteur"])
            it_e.setFont(gras)
            if p.get("email"):
                it_e.setToolTip(p["email"])
            t.setItem(r, 1, it_e)
            t.setItem(r, 2, QTableWidgetItem(_libelle_materiel(p)))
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
            b_mail = bouton("", "mail", "icone", couleur_icone=T.ORANGE if retard else T.TEXTE_DOUX,
                            tooltip=f"Relancer par mail ({p['email']})" if p.get("email") else "Relancer par mail (adresse à saisir)")
            b_mail.clicked.connect(lambda _c, x=p: self.relancer(x))
            b_rendu = bouton("", "valider", "icone", couleur_icone=T.VERT, tooltip="Marquer le matériel comme rendu")
            b_rendu.clicked.connect(lambda _c, x=p: self.rendre(x))
            t.setCellWidget(r, 5, _cellule_actions(b_bon, b_mail, b_rendu))
        self.p_cours.setCurrentIndex(0 if en_cours else 1)
        vide_cours = self.p_cours.widget(1)
        if self.f_retard.isChecked():
            vide_cours.texte.setText("Aucun prêt en retard.")
        else:
            vide_cours.texte.setText("Tout le matériel est rentré.")

        t = self.t_rendus
        t.setRowCount(0)
        for p in reversed(rendus):
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, QTableWidgetItem(p["date"]))
            t.setItem(r, 1, QTableWidgetItem(p["emprunteur"]))
            t.setItem(r, 2, QTableWidgetItem(_libelle_materiel(p)))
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
            if termes and termes not in core.normaliser_nom(f"{a['materiel']} {a['note']} {a['code']}"):
                continue
            _a, sortis, dispo = self.dispo[core.normaliser_nom(a["materiel"])]
            r = t.rowCount()
            t.insertRow(r)
            it_m = QTableWidgetItem(a["materiel"])
            it_m.setFont(gras)
            t.setItem(r, 0, it_m)
            it_code = QTableWidgetItem(a["code"])
            it_code.setFont(QFont(T.POLICE_MONO, 10))
            it_code.setForeground(QColor(T.TEXTE_DOUX))
            codes = core.exemplaires(a)
            it_code.setToolTip(f"Étiquettes {codes[0]} à {codes[-1]}" if codes else "Aucun exemplaire")
            t.setItem(r, 1, it_code)
            t.setItem(r, 2, QTableWidgetItem(str(a["quantite"])))
            t.setItem(r, 3, QTableWidgetItem(str(sortis)))
            it_d = QTableWidgetItem(str(dispo))
            it_d.setFont(gras)
            it_d.setForeground(QColor(T.ROUGE if dispo == 0 else T.VERT))
            t.setItem(r, 4, it_d)
            it_n = QTableWidgetItem(a["note"])
            it_n.setForeground(QColor(T.TEXTE_PALE))
            t.setItem(r, 5, it_n)
            b_eti = bouton("", "code_barres", "icone", tooltip=f"Étiquettes de cet article ({a['quantite']})")
            b_eti.clicked.connect(lambda _c, x=a: self.etiquettes([x]))
            b_eti.setEnabled(a["quantite"] > 0)
            b_mvt = bouton("", "outil", "icone", tooltip="Sortir un exemplaire ou en ajouter (câble cassé, achat…)")
            b_mvt.clicked.connect(lambda _c, x=a: self.mouvement_article(x, 0 if x["quantite"] else 1))
            b_mod = bouton("", "crayon", "icone", tooltip="Modifier")
            b_mod.clicked.connect(lambda _c, x=a: self.editer_article(x))
            b_sup = bouton("", "corbeille", "icone", couleur_icone=T.ROUGE, tooltip="Retirer de l'inventaire")
            b_sup.clicked.connect(lambda _c, x=a: self.supprimer_article(x))
            t.setCellWidget(r, 6, _cellule_actions(b_eti, b_mvt, b_mod, b_sup))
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
        email = self.email.text().strip()
        if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            self.email.setFocus()
            toast(self, "L'adresse mail n'est pas valide", "erreur")
            return
        exemplaire = self.exemplaire
        if exemplaire:
            deja = core.pret_de_l_exemplaire(exemplaire)
            if deja:
                erreur(self, "Exemplaire déjà sorti", f"{exemplaire} est déjà prêté à {deja['emprunteur']} "
                                                      f"depuis le {deja['date']}. Enregistrez d'abord son retour.")
                return
        info = self.dispo.get(core.normaliser_nom(materiel))
        if info and info[2] == 0 and not confirmer(
                self, "Plus de stock", f"D'après l'inventaire, plus aucun « {core.esc(materiel)} » n'est disponible. "
                                       "Enregistrer le prêt quand même ?", "Enregistrer"):
            return
        try:
            id_pret = core.ajouter_pret(emprunteur, materiel, commentaire, prevu, exemplaire, email)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        for w in (self.emprunteur, self.materiel, self.commentaire, self.prevu, self.email):
            w.clear()
        self._definir_exemplaire("")
        self.onglets.selectionner(0)
        self._changer_onglet(0)
        self.actualiser()
        self.emprunteur.setFocus()
        toast(self, f"Prêt enregistré : {materiel}{f' ({exemplaire})' if exemplaire else ''} pour {emprunteur}")
        if bon:
            self.bon({"id": id_pret, "date": datetime.now().strftime("%d/%m/%Y"), "emprunteur": emprunteur,
                      "materiel": materiel, "commentaire": commentaire, "prevu": prevu, "exemplaire": exemplaire})

    def rendre(self, p):
        try:
            trouve = core.marquer_rendu(p["id"])
        except OSError as e:
            erreur(self, "Mise à jour impossible", str(e))
            return
        self.actualiser()
        if not trouve:
            toast(self, "Ce prêt a été modifié depuis un autre poste : liste rechargée", "erreur")
            return

        def annuler():
            try:
                core.annuler_rendu(p["id"])
            except OSError as e:
                erreur(self, "Mise à jour impossible", str(e))
                return
            self.actualiser()
        toast_annulable(self, f"{_libelle_materiel(p)} rendu par {p['emprunteur']}", annuler)

    def relancer(self, p):
        webbrowser.open(core.mail_relance(p))

    def relancer_retards(self):
        """Un mail par emprunteur en retard (adresse connue), ouvert dans la messagerie du poste."""
        messages, sans = core.relances_groupees(core.prets_en_retard())
        if not messages and not sans:
            toast(self, "Aucun prêt en retard", "info")
            return
        noms_sans = sorted({p["emprunteur"] for p in sans}, key=core.normaliser_nom)
        detail_sans = ""
        if noms_sans:
            liste = ", ".join(noms_sans[:6]) + (f" et {core.nb(len(noms_sans) - 6, 'autre')}" if len(noms_sans) > 6 else "")
            detail_sans = f"<br><br>Sans adresse mail, à relancer autrement : {core.esc(liste)}."
        if not messages:
            erreur(self, "Aucune adresse mail", "Aucun des prêts en retard n'a d'adresse mail." + detail_sans)
            return
        texte = (f"La messagerie va ouvrir {core.nb(len(messages), 'message', 'messages')} prêt"
                 f"{'s' if len(messages) > 1 else ''} à envoyer, un par emprunteur.{detail_sans}")
        if not confirmer(self, "Relancer les retards", texte, "Ouvrir les messages"):
            return
        for _email, lien, _n in messages:
            webbrowser.open(lien)
        toast(self, f"{core.nb(len(messages), 'message préparé', 'messages préparés')} dans la messagerie")

    def bon(self, p):
        core.assurer_dossier(core.P.bons)
        chemin = os.path.join(core.P.bons, f"BonPret_{core.nom_fichier_sur(p['emprunteur'])}_{p['id']}.pdf")
        try:
            pdf.bon_de_pret(p["id"], p["date"], p["emprunteur"], _libelle_materiel(p), p.get("commentaire", ""), chemin,
                            p.get("prevu", ""))
            core.ouvrir_fichier(chemin)
        except Exception as e:
            erreur(self, "Bon de prêt impossible", str(e))

    # ---- Inventaire ----
    def mouvement_article(self, article, onglet=0):
        d = DialogueMouvement(self, article, onglet)
        if d.exec_() != d.Accepted:
            return
        motif = d.motif.text().strip()
        try:
            if d.onglet() == 0:
                code = d.exemplaire.currentData()
                numero = int(code.rsplit("-", 1)[1])
                r = core.sortir_exemplaire(article["id"], numero, motif)
            else:
                r = core.ajouter_exemplaires(article["id"], d.nombre.value(), motif)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        self.actualiser()
        if r is False or r is None:
            erreur(self, "Article introuvable", "Cet article a été retiré de l'inventaire depuis un autre poste.")
        elif r == "prete":
            erreur(self, "Exemplaire prêté", f"{code} est en cours de prêt : enregistrez d'abord son retour.")
        elif r == "deja":
            erreur(self, "Exemplaire déjà sorti", f"{code} a déjà été sorti de l'inventaire depuis un autre poste.")
        elif d.onglet() == 0:
            def annuler():
                try:
                    core.remettre_exemplaire(article["id"], numero)
                except OSError as e:
                    erreur(self, "Enregistrement impossible", str(e))
                    return
                self.actualiser()
            toast_annulable(self, f"{code} sorti de l'inventaire", annuler)
        else:
            toast(self, core.nb(len(r), "exemplaire ajouté", "exemplaires ajoutés") + f" : {r[0]}" +
                  (f" à {r[-1]}" if len(r) > 1 else ""))
            if d.imprimer.isChecked():
                self.etiquettes([a for a in core.inventaire() if a["id"] == article["id"]], set(r))

    def editer_article(self, article):
        d = DialogueArticle(self, article)
        if not d.exec_():
            return
        nom = d.materiel.text().strip()
        code = d.code.text().strip().upper()
        probleme = []

        def op(articles):
            autres = [a for a in articles if article is None or a["id"] != article["id"]]
            if any(core.normaliser_nom(a["materiel"]) == core.normaliser_nom(nom) for a in autres):
                probleme[:] = ["Article déjà présent", f"« {nom} » est déjà dans l'inventaire : modifiez sa quantité."]
                return False
            if code and any(a.get("code") == code for a in autres):
                probleme[:] = ["Code déjà utilisé", f"Le code {code} est déjà celui d'un autre article."]
                return False
            valeurs = dict(materiel=nom, quantite=d.quantite.value(), note=d.note.text().strip(), code=code)
            if article:
                cible = next((a for a in articles if a["id"] == article["id"]), None)
                if cible is None:
                    probleme[:] = ["Article introuvable", "Cet article a été retiré de l'inventaire depuis un autre poste."]
                    return False
                cible.update(valeurs)
            else:
                articles.append({"id": datetime.now().strftime("%Y%m%d%H%M%S%f"), **valeurs})
            return True
        try:
            ok = core.modifier_inventaire(op)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        self.actualiser()
        if not ok:
            erreur(self, *probleme)
            return
        toast(self, "Inventaire mis à jour")

    def supprimer_article(self, article):
        def retirer(articles):
            position = next((i for i, a in enumerate(articles) if a["id"] == article["id"]), None)
            if position is None:
                return False
            del articles[position]
            return position
        try:
            position = core.modifier_inventaire(retirer)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        self.actualiser()
        if position is False:
            return

        def annuler():
            def remettre(articles):
                if any(a["id"] == article["id"] for a in articles):
                    return False
                articles.insert(min(position, len(articles)), article)
            try:
                core.modifier_inventaire(remettre)
            except OSError as e:
                erreur(self, "Enregistrement impossible", str(e))
                return
            self.actualiser()
        toast_annulable(self, f"{article['materiel']} retiré de l'inventaire", annuler)

    def etiquettes(self, articles, codes=None):
        """Planche PDF d'étiquettes à code-barres (un exemplaire = une étiquette ; codes : seulement ceux-là)."""
        articles = [a for a in (core.inventaire() if articles is None else articles) if a["quantite"] > 0]
        liste = [(core.code_exemplaire(a, n), f"{a['materiel']} n° {n}") for a in articles for n in core.numeros(a)]
        if codes is not None:
            liste = [e for e in liste if e[0] in codes]
        if not liste:
            toast(self, "Ajoutez du matériel avec une quantité pour imprimer des étiquettes", "info")
            return
        dlg = DialogueEtiquettes(self, len(liste))
        if dlg.exec_() != dlg.Accepted:
            return
        libres = dlg.libres()
        chemin = core.fichier_impression(f"Etiquettes_{len(liste)}.pdf")
        try:
            pdf.etiquettes(liste, chemin, libres)
        except Exception as e:
            erreur(self, "Étiquettes impossibles", str(e))
            return
        dlg.memoriser(pdf.positions_etiquettes(len(liste), libres))
        core.ouvrir_fichier(chemin)
        toast(self, core.nb(len(liste), "étiquette", "étiquettes") + " : planche de 3 × 8 étiquettes de 70 × 37 mm", "info")
