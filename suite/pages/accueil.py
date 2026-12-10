"""Accueil : remplace l'ancien Launcher."""
from datetime import datetime, timedelta

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QScrollArea, QSizePolicy

from .. import core, theme as T, icons
from ..widgets import Carte, Tuile, PastilleIcone, EnTetePage, EtatVide, libelle

OUTILS = [
    ("acl", "Base ACL", "base", "Comptes réseau chiffrés, import des fiches CMIL, impressions et exports."),
    ("fiche", "Fiche utilisateur", "fiche", "Tout sur une personne : identifiants, documents, interventions, prêts."),
    ("attestations", "Attestations", "attestation", "Attestations de réinitialisation de mot de passe, élèves et personnels."),
    ("prets", "Prêts de matériel", "pret", "Emprunts en cours, retours et bons de prêt à signer."),
    ("diagnostic", "Diagnostic PC", "diagnostic", "Nom du poste, réseau, processeur, mémoire, stockage, batterie."),
    ("portail", "Portail interventions", "portail", "Registre web des interventions sur les postes élèves."),
]


class CarteOutil(QFrame):
    clique = pyqtSignal(str)

    def __init__(self, cle, titre, icone, description):
        super().__init__()
        self.cle = cle
        couleur = T.MODULES[cle]["couleur"]
        self.setObjectName("Carte")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(118)
        self._normal = "QFrame#Carte { background: %s; border: 1px solid %s; border-radius: 12px; }" % (T.SURFACE, T.BORDURE)
        self._survol = "QFrame#Carte { background: %s; border: 1px solid %s; border-radius: 12px; }" % (T.SURFACE, couleur)
        self.setStyleSheet(self._normal)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 16, 14, 16)
        lay.setSpacing(14)
        lay.addWidget(PastilleIcone(icone, couleur, 44), 0, Qt.AlignTop)
        v = QVBoxLayout()
        v.setSpacing(4)
        t = QLabel(titre)
        t.setStyleSheet("font-size: 11.5pt; font-weight: 700;")
        d = QLabel(description)
        d.setWordWrap(True)
        d.setStyleSheet(f"color: {T.TEXTE_DOUX}; font-size: 9.5pt;")
        v.addWidget(t)
        v.addWidget(d)
        v.addStretch()
        lay.addLayout(v, 1)
        fl = QLabel()
        fl.setPixmap(icons.pixmap("lien_externe" if cle == "portail" else "chevron_droite", T.TEXTE_PALE, 18))
        lay.addWidget(fl, 0, Qt.AlignVCenter)

    def enterEvent(self, e):
        self.setStyleSheet(self._survol)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.setStyleSheet(self._normal)
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clique.emit(self.cle)
        super().mousePressEvent(e)


class LigneActivite(QWidget):
    def __init__(self, icone, couleur, texte, detail, quand):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 6)
        lay.setSpacing(12)
        lay.addWidget(PastilleIcone(icone, couleur, 32), 0, Qt.AlignTop)
        v = QVBoxLayout()
        v.setSpacing(1)
        t = QLabel(texte)
        t.setStyleSheet("font-weight: 600;")
        t.setWordWrap(True)
        d = QLabel(detail)
        d.setObjectName("Discret")
        d.setWordWrap(True)
        v.addWidget(t)
        if detail:
            v.addWidget(d)
        lay.addLayout(v, 1)
        q = QLabel(quand)
        q.setObjectName("Discret")
        lay.addWidget(q, 0, Qt.AlignTop)


def quand(d):
    if not d:
        return ""
    jours = (datetime.now().date() - d.date()).days
    if jours == 0:
        return f"Aujourd'hui {d:%H:%M}" if (d.hour or d.minute) else "Aujourd'hui"
    if jours == 1:
        return "Hier"
    if jours < 7:
        return f"Il y a {jours} jours"
    return f"{d:%d/%m/%Y}"


class PageAccueil(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.setObjectName("Page")
        externe = QVBoxLayout(self)
        externe.setContentsMargins(0, 0, 0, 0)
        defil = QScrollArea()
        defil.setWidgetResizable(True)
        defil.setFrameShape(QFrame.NoFrame)
        externe.addWidget(defil)
        contenu = QWidget()
        defil.setWidget(contenu)
        lay = QVBoxLayout(contenu)
        lay.setContentsMargins(36, 30, 36, 30)
        lay.setSpacing(22)

        self.entete = EnTetePage(core.date_longue(), "Service informatique du Lycée François 1er", None)
        lay.addWidget(self.entete)

        # Indicateurs
        tuiles = QHBoxLayout()
        tuiles.setSpacing(16)
        self.t_comptes = Tuile("base", "comptes réseau", T.MODULES["acl"]["couleur"])
        self.t_comptes.clique.connect(lambda: fenetre.aller("acl"))
        self.t_prets = Tuile("pret", "prêts en cours", T.MODULES["prets"]["couleur"])
        self.t_prets.clique.connect(lambda: fenetre.aller("prets"))
        self.t_interv = Tuile("outil", "interventions sur 30 jours", T.MODULES["fiche"]["couleur"])
        self.t_interv.clique.connect(lambda: fenetre.aller("attestations"))
        self.t_attest = Tuile("attestation", "attestations ce mois-ci", T.MODULES["attestations"]["couleur"])
        self.t_attest.clique.connect(lambda: fenetre.aller("attestations"))
        for t in (self.t_comptes, self.t_prets, self.t_interv, self.t_attest):
            tuiles.addWidget(t)
        lay.addLayout(tuiles)

        # Outils + activité
        bas = QHBoxLayout()
        bas.setSpacing(22)
        col_g = QVBoxLayout()
        col_g.setSpacing(12)
        col_g.addWidget(libelle("Outils", "TitreCarte"))
        grille = QGridLayout()
        grille.setSpacing(14)
        for i, (cle, titre, icone, desc) in enumerate(OUTILS):
            c = CarteOutil(cle, titre, icone, desc)
            c.clique.connect(self._ouvrir)
            grille.addWidget(c, i // 2, i % 2)
        col_g.addLayout(grille)
        col_g.addStretch()
        bas.addLayout(col_g, 3)

        col_d = QVBoxLayout()
        col_d.setSpacing(16)
        self.carte_retard = Carte("Prêts à relancer", "Retour prévu dépassé, ou sorti depuis plus de 7 jours", "alerte", T.ORANGE)
        self.zone_retard = QVBoxLayout()
        self.zone_retard.setSpacing(0)
        self.carte_retard.corps.addLayout(self.zone_retard)
        col_d.addWidget(self.carte_retard)
        self.carte_activite = Carte("Activité récente", None, "activite", T.BLEU)
        self.zone_activite = QVBoxLayout()
        self.zone_activite.setSpacing(0)
        self.carte_activite.corps.addLayout(self.zone_activite)
        col_d.addWidget(self.carte_activite)
        col_d.addStretch()
        bas.addLayout(col_d, 2)
        lay.addLayout(bas)

        pied = QHBoxLayout()
        self.pied = libelle("", "Discret")
        self.pied.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # chemin long : coupé, jamais élargi
        pied.addWidget(self.pied, 1)
        self.version = libelle(f"Suite TICE {core.VERSION}{' (portable)' if core.est_portable() else ''}", "Discret")
        self.version.setToolTip("Version installée sur ce poste")
        pied.addWidget(self.version, 0, Qt.AlignRight)
        lay.addLayout(pied)
        fenetre.service.comptes_changes.connect(self.actualiser)

    def _ouvrir(self, cle):
        if cle == "portail":
            self.fenetre.ouvrir_portail()
        else:
            self.fenetre.aller(cle)

    @staticmethod
    def _vider(layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def actualiser(self):
        self.entete.titre.setText(core.date_longue())
        svc = self.fenetre.service
        if svc.est_deverrouillee():
            self.t_comptes.definir(len(svc.comptes), "comptes réseau")
        elif svc.existe():
            self.t_comptes.definir("–", "base verrouillée")
        else:
            self.t_comptes.definir("–", "aucune base créée")

        maintenant = datetime.now()
        try:
            prets = core.prets()
            interv = core.interventions()
            imports = core.imports()
            attest = core.attestations()
        except OSError:
            prets, interv, imports, attest = [], [], [], []
        en_cours = [p for p in prets if p["statut"] == "En cours"]
        self.t_prets.definir(len(en_cours))
        recent = [i for i in interv if (core.parse_date(i["date"]) or datetime.min) > maintenant - timedelta(days=30)]
        self.t_interv.definir(len(recent))
        self.t_attest.definir(sum(1 for a in attest if a["date"].year == maintenant.year and a["date"].month == maintenant.month))

        # Prêts en retard
        self._vider(self.zone_retard)
        retards = []
        for p in en_cours:
            jours, retard = core.etat_pret(p, maintenant)
            if retard:
                retards.append((retard != "depasse", -jours, p, jours, retard))
        retards.sort(key=lambda x: x[:2])
        if retards:
            for _o, _j, p, jours, retard in retards[:4]:
                if retard == "depasse":
                    echeance = f"prévu le {core.parse_date(p['prevu']):%d/%m}"
                    couleur = T.ROUGE
                else:
                    echeance = core.nb(jours, "jour")
                    couleur = T.ORANGE
                self.zone_retard.addWidget(LigneActivite("pret", couleur, p["emprunteur"], p["materiel"], echeance))
            if len(retards) > 4:
                self.zone_retard.addWidget(libelle(f"et {core.nb(len(retards) - 4, 'autre')}", "Discret"))
        self.carte_retard.setVisible(bool(retards))

        # Activité récente
        self._vider(self.zone_activite)
        evts = []
        for i in interv:
            evts.append((core.parse_date(i["date"]), "attestation", T.MODULES["attestations"]["couleur"],
                         i["utilisateur"], i["type"]))
        for p in prets:
            evts.append((core.parse_date(p["date"]), "pret", T.MODULES["prets"]["couleur"],
                         f"{p['emprunteur']} a emprunté", p["materiel"]))
            if p["statut"] == "Rendu" and p["retour"]:
                evts.append((core.parse_date(p["retour"]), "valider", T.VERT, f"{p['emprunteur']} a rendu", p["materiel"]))
        for l in imports:
            evts.append((core.parse_date(l[0]), "importer", T.MODULES["acl"]["couleur"], "Import CMIL",
                         f"{core.nb(int(l[3]) if l[3].isdigit() else 0, 'ajout')}, {core.nb(int(l[4]) if l[4].isdigit() else 0, 'mise à jour', 'mises à jour')}"))
        evts = [e for e in evts if e[0]]
        evts.sort(key=lambda e: e[0], reverse=True)
        if evts:
            for d, ic, coul, txt, det in evts[:7]:
                self.zone_activite.addWidget(LigneActivite(ic, coul, txt, det, quand(d)))
        else:
            self.zone_activite.addWidget(EtatVide("activite", "Aucune activité pour l'instant",
                                                  "Les attestations, prêts et imports apparaîtront ici."))
        self.pied.setText(f"Données : {core.P.racine}")
