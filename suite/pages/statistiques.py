"""Statistiques : bilan des attestations, des prêts et de la base, par année scolaire."""
from collections import Counter
from datetime import datetime

from PyQt5.QtCore import Qt, QRectF, QPointF
from PyQt5.QtGui import QColor, QPainter, QFont, QPainterPath, QPen
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QScrollArea, QFrame, QToolTip

from .. import core, theme as T
from ..widgets import Carte, EnTetePage, Segments, Tuile

MOIS = ["sept.", "oct.", "nov.", "déc.", "janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août"]


def _barre(p, rect, couleur, rayon=4, horizontale=False):
    """Barre aux coins arrondis côté valeur seulement, ancrée à la ligne de base."""
    chemin = QPainterPath()
    r = min(rayon, (rect.height() if horizontale else rect.width()) / 2, (rect.width() if horizontale else rect.height()))
    if horizontale:
        chemin.moveTo(rect.left(), rect.top())
        chemin.lineTo(rect.right() - r, rect.top())
        chemin.quadTo(rect.right(), rect.top(), rect.right(), rect.top() + r)
        chemin.lineTo(rect.right(), rect.bottom() - r)
        chemin.quadTo(rect.right(), rect.bottom(), rect.right() - r, rect.bottom())
        chemin.lineTo(rect.left(), rect.bottom())
    else:
        chemin.moveTo(rect.left(), rect.bottom())
        chemin.lineTo(rect.left(), rect.top() + r)
        chemin.quadTo(rect.left(), rect.top(), rect.left() + r, rect.top())
        chemin.lineTo(rect.right() - r, rect.top())
        chemin.quadTo(rect.right(), rect.top(), rect.right(), rect.top() + r)
        chemin.lineTo(rect.right(), rect.bottom())
    chemin.closeSubpath()
    p.fillPath(chemin, QColor(couleur))


class Colonnes(QWidget):
    """Histogramme mensuel (une seule série) avec info-bulle au survol."""

    def __init__(self, couleur, unite):
        super().__init__()
        self.couleur, self.unite = couleur, unite
        self.donnees = []
        self.survol = -1
        self.zones = []
        self.setMinimumHeight(210)
        self.setMouseTracking(True)

    def definir(self, donnees):
        self.donnees = donnees
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g, d, h, b = 30, 6, 18, 24
        zone = QRectF(g, h, self.width() - g - d, self.height() - h - b)
        maxi = max([v for _l, v in self.donnees] + [1])
        pas = max(1, -(-maxi // 4))
        haut = pas * 4
        f = QFont(T.POLICE, 8)
        p.setFont(f)
        for i in range(5):
            y = zone.bottom() - zone.height() * i / 4
            p.setPen(QPen(QColor(T.BORDURE), 1))
            p.drawLine(QPointF(zone.left(), y), QPointF(zone.right(), y))
            p.setPen(QColor(T.TEXTE_PALE))
            p.drawText(QRectF(0, y - 8, g - 6, 16), Qt.AlignRight | Qt.AlignVCenter, str(pas * i))
        n = len(self.donnees) or 1
        largeur = zone.width() / n
        epaisseur = min(28, largeur * 0.62)
        self.zones = []
        for i, (lib, v) in enumerate(self.donnees):
            x = zone.left() + largeur * i + (largeur - epaisseur) / 2
            hauteur = zone.height() * v / haut
            if v:
                c = QColor(self.couleur)
                if self.survol not in (-1, i):
                    c.setAlpha(150)
                _barre(p, QRectF(x, zone.bottom() - hauteur, epaisseur, hauteur), c)
            self.zones.append(QRectF(zone.left() + largeur * i, zone.top(), largeur, zone.height() + b))
            p.setPen(QColor(T.TEXTE_DOUX))
            p.drawText(QRectF(zone.left() + largeur * i, zone.bottom() + 4, largeur, 18), Qt.AlignCenter, lib)
        # Étiquette directe sur le maximum uniquement
        if self.donnees and maxi > 0:
            i = max(range(len(self.donnees)), key=lambda k: self.donnees[k][1])
            hauteur = zone.height() * self.donnees[i][1] / haut
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(T.TEXTE))
            p.drawText(QRectF(zone.left() + largeur * i, zone.bottom() - hauteur - 17, largeur, 16), Qt.AlignCenter,
                       str(self.donnees[i][1]))

    def mouseMoveEvent(self, e):
        i = next((k for k, z in enumerate(self.zones) if z.contains(QPointF(e.pos()))), -1)
        if i != self.survol:
            self.survol = i
            self.update()
        if i >= 0:
            lib, v = self.donnees[i]
            QToolTip.showText(e.globalPos(), f"{lib} : {core.nb(v, self.unite)}", self)
        else:
            QToolTip.hideText()

    def leaveEvent(self, _):
        self.survol = -1
        self.update()


class Classement(QWidget):
    """Barres horizontales triées (top N), libellé à gauche, valeur à droite."""

    def __init__(self, couleur, vide="Aucune donnée"):
        super().__init__()
        self.couleur, self.vide = couleur, vide
        self.donnees = []

    def definir(self, donnees):
        self.donnees = donnees
        self.setMinimumHeight(max(60, 30 * len(donnees) + 6))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont(T.POLICE, 9)
        p.setFont(f)
        if not self.donnees:
            p.setPen(QColor(T.TEXTE_PALE))
            p.drawText(self.rect(), Qt.AlignCenter, self.vide)
            return
        maxi = max(v for _l, v in self.donnees) or 1
        g, d = 150, 40
        for i, (lib, v) in enumerate(self.donnees):
            y = 4 + i * 30
            p.setPen(QColor(T.TEXTE))
            p.drawText(QRectF(0, y, g - 12, 22), Qt.AlignLeft | Qt.AlignVCenter,
                       p.fontMetrics().elidedText(lib, Qt.ElideRight, g - 14))
            larg = (self.width() - g - d) * v / maxi
            p.fillRect(QRectF(g, y + 7, self.width() - g - d, 8), QColor(T.SURFACE_ALT))
            _barre(p, QRectF(g, y + 5, max(larg, 3), 12), self.couleur, horizontale=True)
            p.setPen(QColor(T.TEXTE_DOUX))
            p.drawText(QRectF(self.width() - d + 6, y, d - 6, 22), Qt.AlignLeft | Qt.AlignVCenter, str(v))


class PageStatistiques(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.service = fenetre.service
        self.setObjectName("Page")
        couleur = T.MODULES["statistiques"]["couleur"]
        externe = QVBoxLayout(self)
        externe.setContentsMargins(0, 0, 0, 0)
        defil = QScrollArea()
        defil.setWidgetResizable(True)
        defil.setFrameShape(QFrame.NoFrame)
        defil.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        externe.addWidget(defil)
        contenu = QWidget()
        defil.setWidget(contenu)
        lay = QVBoxLayout(contenu)
        lay.setContentsMargins(36, 30, 36, 28)
        lay.setSpacing(18)

        self.entete = EnTetePage("Statistiques", "", "activite", "statistiques")
        self.periode = Segments(["Cette année scolaire", "L'an dernier"])
        self.periode.change.connect(lambda _i: self.actualiser())
        self.entete.ajouter(self.periode)
        lay.addWidget(self.entete)

        tuiles = QGridLayout()
        tuiles.setSpacing(14)
        coul_tk = T.MODULES["interventions"]["couleur"]
        self.t_attest = Tuile("attestation", "attestations", T.MODULES["attestations"]["couleur"])
        self.t_prets = Tuile("pret", "prêts", T.MODULES["prets"]["couleur"])
        self.t_duree = Tuile("horloge", "durée moyenne d'un prêt", T.MODULES["prets"]["couleur"])
        self.t_retards = Tuile("alerte", "rendus après la date prévue", T.ORANGE)
        self.t_tickets = Tuile("outil", "interventions", coul_tk)
        self.t_delai = Tuile("horloge", "délai moyen de résolution", coul_tk)
        for i, t in enumerate((self.t_attest, self.t_prets, self.t_duree, self.t_tickets, self.t_delai, self.t_retards)):
            t.setCursor(Qt.ArrowCursor)
            tuiles.addWidget(t, i // 3, i % 3)
        lay.addLayout(tuiles)

        g = QGridLayout()
        g.setSpacing(16)
        self.c_att_mois = Carte("Attestations par mois", None, "attestation", T.MODULES["attestations"]["couleur"])
        self.g_att_mois = Colonnes(couleur, "attestation")
        self.c_att_mois.corps.addWidget(self.g_att_mois)
        self.c_pret_mois = Carte("Prêts par mois", None, "pret", T.MODULES["prets"]["couleur"])
        self.g_pret_mois = Colonnes(couleur, "prêt")
        self.c_pret_mois.corps.addWidget(self.g_pret_mois)
        self.c_classes = Carte("Classes les plus concernées", "Attestations élèves", "utilisateurs",
                               T.MODULES["attestations"]["couleur"])
        self.g_classes = Classement(couleur, "Aucune attestation élève")
        self.c_classes.corps.addWidget(self.g_classes)
        self.c_materiel = Carte("Matériel le plus prêté", None, "pret", T.MODULES["prets"]["couleur"])
        self.g_materiel = Classement(couleur, "Aucun prêt")
        self.c_materiel.corps.addWidget(self.g_materiel)
        self.c_types = Carte("Attestations par public", None, "attestation", T.MODULES["attestations"]["couleur"])
        self.g_types = Classement(couleur, "Aucune attestation")
        self.c_types.corps.addWidget(self.g_types)
        self.c_base = Carte("Comptes dans la base", "Situation actuelle", "base", T.MODULES["acl"]["couleur"])
        self.g_base = Classement(couleur, "Déverrouillez la base pour voir sa composition")
        self.c_base.corps.addWidget(self.g_base)
        self.c_tk_mois = Carte("Interventions par mois", "Demandes saisies", "outil", coul_tk)
        self.g_tk_mois = Colonnes(couleur, "intervention")
        self.c_tk_mois.corps.addWidget(self.g_tk_mois)
        self.c_lieux = Carte("Lieux les plus signalés", "Interventions", "outil", coul_tk)
        self.g_lieux = Classement(couleur, "Aucune intervention")
        self.c_lieux.corps.addWidget(self.g_lieux)
        for i, c in enumerate((self.c_att_mois, self.c_pret_mois, self.c_tk_mois, self.c_lieux, self.c_classes,
                               self.c_materiel, self.c_types, self.c_base)):
            c.corps.addStretch()
            g.addWidget(c, i // 2, i % 2)
        lay.addLayout(g)
        lay.addStretch()
        self.service.comptes_changes.connect(lambda: self.isVisible() and self.actualiser())

    def _bornes(self):
        debut = core.debut_annee_scolaire()
        debut = datetime(debut.year, 9, 1)
        if self.periode.index() == 1:
            debut = datetime(debut.year - 1, 9, 1)
        return debut, datetime(debut.year + 1, 9, 1)

    def actualiser(self):
        debut, fin = self._bornes()
        self.entete.sous_titre.setText(f"Année scolaire {debut.year}-{fin.year}")
        dans = lambda d: d is not None and debut <= d < fin  # noqa: E731

        interv = [i for i in core.interventions() if dans(core.parse_date(i["date"]))]
        prets = [p for p in core.prets() if dans(core.parse_date(p["date"]))]

        def par_mois(dates):
            c = Counter((d.month - 9) % 12 for d in dates)
            return [(MOIS[m], c.get(m, 0)) for m in range(12)]

        self.g_att_mois.definir(par_mois(core.parse_date(i["date"]) for i in interv))
        self.g_pret_mois.definir(par_mois(core.parse_date(p["date"]) for p in prets))

        try:
            tickets = [t for t in core.tickets() if dans(core.parse_date(t["date"]))]
        except OSError:
            tickets = []
        self.g_tk_mois.definir(par_mois(core.parse_date(t["date"]) for t in tickets))
        lieux, noms_lieux = Counter(), {}
        for t in tickets:
            lieu = t["lieu"].strip() or "Lieu non précisé"
            k = core.normaliser_nom(lieu)
            lieux[k] += 1
            noms_lieux.setdefault(k, lieu)
        self.g_lieux.definir([(noms_lieux[k], n) for k, n in lieux.most_common(8)])
        self.t_tickets.definir(len(tickets), "intervention" if len(tickets) <= 1 else "interventions")
        delais = []
        for t in tickets:
            d, r = core.parse_date(t["date"]), core.parse_date(t.get("resolu", ""))
            if t["statut"] == "Résolu" and d and r:
                delais.append(max(0, (r.date() - d.date()).days))
        ouvertes = sum(1 for t in tickets if t["statut"] != "Résolu")
        if delais:
            moy = sum(delais) / len(delais)
            self.t_delai.definir("< 1 j" if moy < 0.5 else f"{moy:.1f} j".replace(".", ","), "délai moyen de résolution")
        else:
            self.t_delai.definir("–", "délai moyen de résolution")
        self.t_delai.setToolTip(f"Sur {core.nb(len(delais), 'intervention résolue', 'interventions résolues')}"
                                + (f", {core.nb(ouvertes, 'encore ouverte', 'encore ouvertes')}" if ouvertes else ""))

        eleves = [i for i in interv if "Élève" in i["type"]]
        classes = Counter(i["classe"].strip() or "Sans classe" for i in eleves)
        self.g_classes.definir(classes.most_common(8))
        self.g_types.definir([(lib, n) for lib, n in (("Élèves", len(eleves)), ("Personnels et enseignants",
                                                                                len(interv) - len(eleves))) if n])
        materiel = Counter()
        noms = {}
        for p in prets:
            k = core.normaliser_nom(p["materiel"])
            materiel[k] += 1
            noms.setdefault(k, p["materiel"])
        self.g_materiel.definir([(noms[k], n) for k, n in materiel.most_common(8)])

        if self.service.est_deverrouillee():
            self.g_base.definir(Counter(c.get("type", "Autre") for c in self.service.comptes).most_common())
        else:
            self.g_base.definir([])

        self.t_attest.definir(len(interv), "attestation" if len(interv) <= 1 else "attestations")
        self.t_prets.definir(len(prets), "prêt" if len(prets) <= 1 else "prêts")
        durees, retards = [], 0
        for p in prets:
            d, r = core.parse_date(p["date"]), core.parse_date(p["retour"])
            if p["statut"] == "Rendu" and d and r:
                durees.append((r - d).days)
                prevu = core.parse_date(p.get("prevu", ""))
                if prevu and r.date() > prevu.date():
                    retards += 1
        moyenne = sum(durees) / len(durees) if durees else 0
        self.t_duree.definir(f"{moyenne:.0f} j" if durees else "–")
        self.t_retards.definir(retards, "rendu après la date prévue" if retards <= 1 else "rendus après la date prévue")
