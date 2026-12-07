"""Recherche globale (Ctrl+K) : comptes, prêts, attestations et actions, depuis n'importe quelle page."""
from PyQt5.QtCore import Qt, QSize, QTimer
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QLabel,
                             QWidget, QFrame)

from . import core, theme as T, icons

MAX_PAR_GROUPE = 6


class LigneResultat(QWidget):
    def __init__(self, icone, couleur, titre, detail):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(12)
        ic = QLabel()
        ic.setPixmap(icons.pixmap(icone, couleur, 18))
        lay.addWidget(ic)
        t = QLabel(core.esc(titre))
        t.setStyleSheet("font-weight: 600; background: transparent;")
        lay.addWidget(t)
        d = QLabel(core.esc(detail))
        d.setStyleSheet(f"color: {T.TEXTE_PALE}; background: transparent;")
        lay.addWidget(d, 1)


class PaletteRecherche(QDialog):
    def __init__(self, fenetre):
        super().__init__(fenetre, Qt.FramelessWindowHint | Qt.Dialog)
        self.fenetre = fenetre
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)
        self.resize(640, 460)
        externe = QVBoxLayout(self)
        externe.setContentsMargins(0, 0, 0, 0)
        cadre = QFrame()
        cadre.setObjectName("Palette")
        cadre.setStyleSheet(f"QFrame#Palette {{ background: {T.SURFACE}; border: 1px solid {T.BORDURE_FORTE}; border-radius: 14px; }}")
        externe.addWidget(cadre)
        lay = QVBoxLayout(cadre)
        lay.setContentsMargins(14, 14, 14, 10)
        lay.setSpacing(8)

        ligne = QHBoxLayout()
        ic = QLabel()
        ic.setPixmap(icons.pixmap("recherche", T.TEXTE_PALE, 20))
        ligne.addWidget(ic)
        self.champ = QLineEdit()
        self.champ.setPlaceholderText("Rechercher une personne, un prêt, une action")
        self.champ.setStyleSheet("border: none; background: transparent; font-size: 12pt; padding: 6px 4px;")
        self.champ.textChanged.connect(lambda: self.minuteur.start())
        ligne.addWidget(self.champ, 1)
        echap = QLabel("Échap")
        echap.setStyleSheet(f"color: {T.TEXTE_PALE}; border: 1px solid {T.BORDURE}; border-radius: 5px; padding: 1px 6px;")
        ligne.addWidget(echap)
        lay.addLayout(ligne)
        sep = QFrame()
        sep.setObjectName("Separateur")
        lay.addWidget(sep)

        self.liste = QListWidget()
        self.liste.setUniformItemSizes(False)
        self.liste.itemActivated.connect(self._executer)
        self.liste.itemClicked.connect(self._executer)
        lay.addWidget(self.liste, 1)
        self.aide = QLabel()
        self.aide.setStyleSheet(f"color: {T.TEXTE_PALE}; font-size: 8.5pt;")
        lay.addWidget(self.aide)

        self.minuteur = QTimer(self)
        self.minuteur.setSingleShot(True)
        self.minuteur.setInterval(90)
        self.minuteur.timeout.connect(self.remplir)
        self.champ.installEventFilter(self)
        self._prets = core.prets()
        self._attest = core.attestations()[:200]
        try:
            self._tickets = [t for t in core.tickets() if t["statut"] != "Résolu"]
        except OSError:
            self._tickets = []
        self.remplir()

    # ------------------------------------------------------------------
    def eventFilter(self, obj, ev):
        if obj is self.champ and ev.type() == ev.KeyPress:
            if ev.key() in (Qt.Key_Down, Qt.Key_Up):
                self._deplacer(1 if ev.key() == Qt.Key_Down else -1)
                return True
            if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
                it = self.liste.currentItem()
                if it:
                    self._executer(it)
                return True
        return super().eventFilter(obj, ev)

    def _deplacer(self, sens):
        n = self.liste.count()
        i = self.liste.currentRow()
        for _ in range(n):
            i = (i + sens) % n
            if self.liste.item(i).flags() & Qt.ItemIsSelectable:
                self.liste.setCurrentRow(i)
                return

    def _titre(self, texte):
        it = QListWidgetItem(texte)
        it.setFlags(Qt.NoItemFlags)
        it.setForeground(Qt.gray)
        f = it.font()
        f.setPointSizeF(8.5)
        f.setBold(True)
        it.setFont(f)
        it.setSizeHint(QSize(0, 26))
        self.liste.addItem(it)

    def _ajouter(self, icone, couleur, titre, detail, action):
        it = QListWidgetItem()
        it.setData(Qt.UserRole, action)
        it.setSizeHint(QSize(0, 40))
        self.liste.addItem(it)
        self.liste.setItemWidget(it, LigneResultat(icone, couleur, titre, detail))

    def _actions(self):
        f = self.fenetre
        mod = T.MODULES
        res = [
            ("accueil", mod["acl"]["couleur"], "Accueil", "Tableau de bord", lambda: f.aller("accueil")),
            ("base", mod["acl"]["couleur"], "Base ACL", "Comptes réseau", lambda: f.aller("acl")),
            ("importer", mod["acl"]["couleur"], "Importer un PDF CMIL", "Base ACL", lambda: (f.aller("acl"), f.p_acl.importer_pdf())),
            ("attestation", mod["attestations"]["couleur"], "Nouvelle attestation", "Attestations", lambda: f.aller("attestations")),
            ("pret", mod["prets"]["couleur"], "Nouveau prêt", "Prêts de matériel",
             lambda: (f.aller("prets"), f.p_prets.emprunteur.setFocus())),
            ("pret", mod["prets"]["couleur"], "Inventaire du matériel", "Prêts de matériel",
             lambda: (f.aller("prets"), f.p_prets.onglets.selectionner(2), f.p_prets._changer_onglet(2))),
            ("code_barres", mod["prets"]["couleur"], "Imprimer les étiquettes", "Code-barres de l'inventaire",
             lambda: (f.aller("prets"), f.p_prets.etiquettes(None))),
            ("outil", mod["interventions"]["couleur"], "Nouvelle intervention", "Interventions",
             lambda: (f.aller("interventions"), f.p_interventions.nouveau())),
            ("diagnostic", mod["diagnostic"]["couleur"], "Diagnostic PC", "Matériel et réseau du poste", lambda: f.aller("diagnostic")),
            ("activite", mod["acl"]["couleur"], "Statistiques", "Bilan de l'activité", lambda: f.aller("statistiques")),
            ("portail", mod["portail"]["couleur"], "Portail interventions", "Ouvre le navigateur", f.ouvrir_portail),
            ("clavier", T.TEXTE_DOUX, "Raccourcis clavier", "Aide (F1)", f.aide_raccourcis),
            ("parametres", T.TEXTE_DOUX, "Paramètres", "Données, portail, sécurité, apparence", lambda: f.aller("parametres")),
        ]
        if f.service.est_deverrouillee():
            res.append(("cadenas", T.TEXTE_DOUX, "Verrouiller la base", "Ferme la session", f.service.verrouiller))
        return [r for r in res if r[-1] is not None and (r[2] != "Statistiques" or "statistiques" in f.pages)]

    def remplir(self):
        self.liste.clear()
        q = core.normaliser_nom(self.champ.text())
        f = self.fenetre

        # Comptes
        if q and f.service.est_deverrouillee():
            comptes = [c for c in f.service.comptes
                       if q in core.normaliser_nom(f"{c.get('nom', '')} {c.get('login', '')} {c.get('classe', '')}")]
            if comptes:
                self._titre("Comptes")
                for c in comptes[:MAX_PAR_GROUPE]:
                    detail = f"{c.get('type', '')}  {c.get('classe', '') if c.get('classe') != '-' else ''}  {c.get('login', '')}"
                    self._ajouter("utilisateur", T.MODULES["fiche"]["couleur"], c.get("nom", ""), detail,
                                  lambda n=c.get("nom", ""): f.ouvrir_fiche(n))
        # Prêts en cours
        if q:
            prets = [p for p in self._prets if p["statut"] == "En cours"
                     and q in core.normaliser_nom(f"{p['emprunteur']} {p['materiel']} {p.get('exemplaire', '')}")]
            if prets:
                self._titre("Prêts en cours")
                for p in prets[:MAX_PAR_GROUPE]:
                    mat = p["materiel"] + (f" ({p['exemplaire']})" if p.get("exemplaire") else "")
                    self._ajouter("pret", T.MODULES["prets"]["couleur"], p["emprunteur"], f"{mat}, depuis le {p['date']}",
                                  lambda t=p["emprunteur"]: (f.aller("prets"), f.p_prets.onglets.selectionner(0),
                                                             f.p_prets._changer_onglet(0), f.p_prets.recherche.setText(t)))
            tickets = [t for t in self._tickets if q in core.normaliser_nom(f"{t['lieu']} {t['demandeur']} {t['probleme']}")]
            if tickets:
                self._titre("Interventions ouvertes")
                for t in tickets[:4]:
                    self._ajouter("outil", T.MODULES["interventions"]["couleur"], t["lieu"] or t["demandeur"] or "Intervention",
                                  t["probleme"].replace("\n", " ")[:70],
                                  lambda x=t: (f.aller("interventions"), f.p_interventions.editer(x)))
            attest = [a for a in self._attest if q.replace(" ", "_") in core.normaliser_nom(a["nom"]).replace(" ", "_")]
            if attest:
                self._titre("Attestations")
                for a in attest[:4]:
                    self._ajouter("pdf", T.MODULES["attestations"]["couleur"], a["nom"], f"{a['date']:%d/%m/%Y}",
                                  lambda c=a["chemin"]: core.ouvrir_fichier(c))
        # Actions
        actions = [a for a in self._actions() if not q or q in core.normaliser_nom(f"{a[2]} {a[3]}")]
        if actions:
            self._titre("Aller à" if not q else "Actions")
            for ic, coul, titre, detail, action in actions:
                self._ajouter(ic, coul, titre, detail, action)
        if not self.liste.count():
            self._titre("Aucun résultat")
        self._deplacer(1)
        verrou = "" if f.service.est_deverrouillee() else "  Déverrouillez la base pour chercher aussi dans les comptes."
        self.aide.setText("Flèches pour choisir, Entrée pour ouvrir." + verrou)

    def _executer(self, item):
        action = item.data(Qt.UserRole)
        if not action:
            return
        self.accept()
        QTimer.singleShot(0, action)

    def showEvent(self, e):
        super().showEvent(e)
        geo = self.fenetre.geometry()
        self.move(geo.x() + (geo.width() - self.width()) // 2, geo.y() + 90)
        self.champ.setFocus()
