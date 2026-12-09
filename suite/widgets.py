"""Composants d'interface partagés par toutes les pages."""
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QPropertyAnimation, QEasingCurve, QSize
from PyQt5.QtGui import QColor, QPainter, QFont, QBrush, QPen
from PyQt5.QtWidgets import (QFrame, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QWidget, QLineEdit,
                             QButtonGroup, QAbstractItemView, QHeaderView, QDialog, QSizePolicy,
                             QMessageBox, QGraphicsOpacityEffect, QApplication)

from . import theme as T
from . import icons
from . import core


# ---------------------------------------------------------------------------
# Briques de base
# ---------------------------------------------------------------------------

class Bouton(QPushButton):
    """QPushButton qui laisse un espace entre l'icône et le texte."""

    def setText(self, texte):
        super().setText((" " + texte) if texte and not self.icon().isNull() else texte)

    def setIcon(self, ic):
        texte = self.text()
        super().setIcon(ic)
        self.setText(texte)

    def text(self):
        return super().text().lstrip(" ")


def bouton(texte="", icone=None, variant="secondaire", couleur_icone=None, raccourci=None, tooltip=None):
    b = Bouton(texte)
    b.setProperty("variant", variant)
    b.setCursor(Qt.PointingHandCursor)
    if icone:
        if couleur_icone is None:
            couleur_icone = {"primaire": "#ffffff", "doux": T.BLEU, "danger": T.ROUGE, "succes": T.VERT,
                             "lien": T.BLEU}.get(variant, T.TEXTE_DOUX if variant in ("fantome", "icone") else T.TEXTE)
        b.setIcon(icons.icone(icone, couleur_icone))
        b.setIconSize(QSize(16, 16))
    if tooltip or raccourci:
        b.setToolTip(f"{tooltip or texte.strip()}" + (f"  ({raccourci})" if raccourci else ""))
    return b


def libelle(texte, nom="Libelle"):
    l = QLabel(texte)
    l.setObjectName(nom)
    return l


def separateur():
    f = QFrame()
    f.setObjectName("Separateur")
    return f


class Carte(QFrame):
    """Carte blanche avec en-tête optionnel (icône, titre, sous-titre, actions)."""

    def __init__(self, titre=None, sous_titre=None, icone=None, couleur=T.BLEU, marges=(20, 18, 20, 18), espacement=12):
        super().__init__()
        self.setObjectName("Carte")
        self.corps = QVBoxLayout(self)
        self.corps.setContentsMargins(*marges)
        self.corps.setSpacing(espacement)
        self.entete = None
        if titre:
            self.entete = QHBoxLayout()
            self.entete.setSpacing(10)
            if icone:
                self.entete.addWidget(PastilleIcone(icone, couleur, 30))
            textes = QVBoxLayout()
            textes.setSpacing(0)
            textes.addWidget(libelle(titre, "TitreCarte"))
            if sous_titre:
                self.label_sous_titre = libelle(sous_titre, "SousTitreCarte")
                textes.addWidget(self.label_sous_titre)
            self.entete.addLayout(textes, 1)
            self.corps.addLayout(self.entete)

    def ajouter_action(self, widget):
        if self.entete is not None:
            self.entete.addWidget(widget)


class PastilleIcone(QLabel):
    """Icône dans un carré arrondi teinté de la couleur du module."""

    def __init__(self, icone, couleur=T.BLEU, taille=36, fond=None):
        super().__init__()
        self.setFixedSize(taille, taille)
        self.setAlignment(Qt.AlignCenter)
        fond = fond or _teinte(couleur, 0.12)
        self.setStyleSheet(f"background: {fond}; border-radius: {int(taille * 0.28)}px;")
        self.setPixmap(icons.pixmap(icone, couleur, int(taille * 0.52)))


class LogoApplication(QLabel):
    """Logo du Service Informatique (ressources/logo.svg), net sur les écrans à haute densité."""

    def __init__(self, taille=38):
        super().__init__()
        self.setFixedSize(taille, taille)
        self.taille = taille
        self._dessiner()

    def _dessiner(self):
        from PyQt5.QtSvg import QSvgRenderer
        from PyQt5.QtGui import QPixmap, QPainter
        ratio = max(1.0, self.devicePixelRatioF())
        cote = int(round(self.taille * ratio))
        pix = QPixmap(cote, cote)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        QSvgRenderer(core.ressource("logo.svg")).render(p)
        p.end()
        pix.setDevicePixelRatio(ratio)
        self.setPixmap(pix)

    def showEvent(self, e):
        super().showEvent(e)
        self._dessiner()          # densité de l'écran connue une fois affiché


def _teinte(hex_couleur, alpha):
    """Couleur atténuée sur la surface des cartes (claire ou sombre selon le thème)."""
    return T.melange(T.SURFACE, QColor(hex_couleur).name(), alpha * (1.6 if T.MODE == "sombre" else 1))


class Badge(QLabel):
    STYLES = {
        "bleu": (T.BLEU_DOUX, T.BLEU), "rouge": (T.ROUGE_DOUX, T.ROUGE), "vert": (T.VERT_DOUX, T.VERT),
        "orange": (T.ORANGE_DOUX, T.ORANGE), "gris": (T.NEUTRE, T.TEXTE_DOUX), "ambre": (T.AMBRE_DOUX, T.AMBRE_TEXTE),
        "violet": (T.MODULES["fiche"]["doux"], T.VIOLET),
    }

    def __init__(self, texte="", genre="gris"):
        super().__init__(texte)
        self.definir(texte, genre)

    def definir(self, texte, genre="gris"):
        fond, coul = self.STYLES.get(genre, self.STYLES["gris"])
        self.setText(texte)
        self.setStyleSheet(f"background: {fond}; color: {coul}; border-radius: 10px; padding: 3px 10px; "
                           f"font-size: 8.5pt; font-weight: 600;")


class EnTetePage(QWidget):
    """Titre de page avec pastille de couleur du module et zone d'actions à droite."""

    def __init__(self, titre, sous_titre="", icone=None, module="accueil"):
        super().__init__()
        couleur = T.MODULES[module]["couleur"]
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        if icone:
            lay.addWidget(PastilleIcone(icone, couleur, 44), 0, Qt.AlignTop)
        textes = QVBoxLayout()
        textes.setSpacing(2)
        self.titre = libelle(titre, "TitrePage")
        self.sous_titre = libelle(sous_titre, "SousTitrePage")
        self.sous_titre.setMinimumWidth(1)
        textes.addWidget(self.titre)
        textes.addWidget(self.sous_titre)
        lay.addLayout(textes, 1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        lay.addLayout(self.actions)

    def ajouter(self, widget):
        if isinstance(widget, QPushButton):
            widget.setMinimumWidth(widget.sizeHint().width())  # le sous-titre s'efface avant les boutons
        self.actions.addWidget(widget)


class Segments(QFrame):
    """Groupe de boutons exclusifs (filtres / onglets)."""
    change = pyqtSignal(int)

    def __init__(self, libelles, index=0):
        super().__init__()
        self.setObjectName("Segments")
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)  # jamais tronqué par le champ voisin
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self.groupe = QButtonGroup(self)
        self.groupe.setExclusive(True)
        self.boutons = []
        for i, txt in enumerate(libelles):
            b = bouton(txt, variant="segment")
            b.setCheckable(True)
            self.groupe.addButton(b, i)
            lay.addWidget(b)
            self.boutons.append(b)
            b.setMinimumWidth(b.sizeHint().width())
        self.boutons[index].setChecked(True)
        self.groupe.buttonClicked[int].connect(self.change.emit)

    def index(self):
        return self.groupe.checkedId()

    def selectionner(self, i):
        self.boutons[i].setChecked(True)
        self.change.emit(i)

    def renommer(self, i, texte):
        b = self.boutons[i]
        if b.text() == texte:
            return
        b.setText(texte)
        b.setMinimumWidth(b.sizeHint().width())  # les compteurs changent la largeur : jamais de texte coupé
        self.updateGeometry()


class ChampRecherche(QLineEdit):
    def __init__(self, texte_indicatif="Rechercher"):
        super().__init__()
        self.setObjectName("Recherche")
        self.setPlaceholderText(texte_indicatif)
        self.setClearButtonEnabled(True)
        self.addAction(icons.icone("recherche", T.TEXTE_PALE), QLineEdit.LeadingPosition)


class Tuile(QFrame):
    """Indicateur chiffré de l'accueil."""
    clique = pyqtSignal()

    def __init__(self, icone, libelle_txt, couleur=T.BLEU):
        super().__init__()
        self.setObjectName("Carte")
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(14)
        lay.addWidget(PastilleIcone(icone, couleur, 42))
        v = QVBoxLayout()
        v.setSpacing(0)
        self.valeur = QLabel("–")
        self.valeur.setStyleSheet(f"font-size: 20pt; font-weight: 700; color: {T.TEXTE};")
        self.libelle = libelle(libelle_txt, "SousTitrePage")
        v.addWidget(self.valeur)
        v.addWidget(self.libelle)
        lay.addLayout(v, 1)

    def definir(self, valeur, texte=None):
        self.valeur.setText(str(valeur))
        if texte:
            self.libelle.setText(texte)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clique.emit()
        super().mousePressEvent(e)


class EtatVide(QWidget):
    """Message d'état vide : explique quoi faire."""

    def __init__(self, icone, titre, texte="", action=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 30, 20, 30)
        lay.setSpacing(8)
        lay.setAlignment(Qt.AlignCenter)
        pic = QLabel()
        pic.setAlignment(Qt.AlignCenter)
        pic.setPixmap(icons.pixmap(icone, T.ICONE_VIDE, 40, 1.6))
        lay.addWidget(pic)
        t = QLabel(titre)
        t.setAlignment(Qt.AlignCenter)
        t.setStyleSheet(f"font-size: 11pt; font-weight: 700; color: {T.TEXTE_DOUX};")
        lay.addWidget(t)
        self.texte = QLabel(texte)
        self.texte.setAlignment(Qt.AlignCenter)
        self.texte.setWordWrap(True)
        self.texte.setObjectName("Discret")
        lay.addWidget(self.texte)
        if action:
            lay.addSpacing(6)
            lay.addWidget(action, 0, Qt.AlignCenter)


class Avatar(QLabel):
    """Cercle avec les initiales, couleur stable dérivée du nom."""
    COULEURS = ["#0984e3", "#8e44ad", "#e17055", "#00a383", "#d63031", "#e58e0b", "#2d6cdf", "#6c5ce7"]

    def __init__(self, taille=56):
        super().__init__()
        self.taille = taille
        self.setFixedSize(taille, taille)
        self.texte, self.couleur = "?", QColor("#b2bec3")

    def definir(self, nom):
        self.texte = core.initiales(nom) if nom else "?"
        idx = sum(ord(c) for c in (nom or "")) % len(self.COULEURS)
        self.couleur = QColor(self.COULEURS[idx]) if nom else QColor("#b2bec3")
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QBrush(self.couleur))
        p.setPen(Qt.NoPen)
        p.drawEllipse(0, 0, self.taille, self.taille)
        p.setPen(QPen(Qt.white))
        f = QFont(T.POLICE, int(self.taille * 0.3))
        f.setBold(True)
        p.setFont(f)
        p.drawText(self.rect(), Qt.AlignCenter, self.texte)


class Identifiant(QFrame):
    """Valeur d'identifiant (login / mot de passe) en police à chasse fixe, avec bouton copier."""

    def __init__(self, libelle_txt, couleur=T.BLEU, fond=T.BLEU_DOUX):
        super().__init__()
        self.setStyleSheet(f"QFrame {{ background: {fond}; border-radius: 9px; }}")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 6, 6, 6)
        lay.setSpacing(8)
        v = QVBoxLayout()
        v.setSpacing(0)
        l = QLabel(libelle_txt)
        l.setStyleSheet(f"color: {couleur}; font-size: 8.5pt; font-weight: 600;")
        self.valeur = QLabel("–")
        self.valeur.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.valeur.setStyleSheet(f"color: {couleur}; font-family: '{T.POLICE_MONO}'; font-size: 12.5pt; font-weight: 700;")
        v.addWidget(l)
        v.addWidget(self.valeur)
        lay.addLayout(v, 1)
        self.btn = bouton("", "copier", "icone", couleur_icone=couleur, tooltip="Copier")
        self.btn.clicked.connect(self.copier)
        lay.addWidget(self.btn)

    def definir(self, texte):
        self.valeur.setText(texte or "–")
        self.btn.setEnabled(bool(texte))

    def copier(self):
        copier_temporairement(self.valeur.text())
        toast(self, "Copié dans le presse-papier (effacé dans 60 s)")


class ChampDate(QLineEdit):
    """Champ JJ/MM/AAAA : le curseur se place au début quand il est vide."""

    def __init__(self):
        super().__init__()
        self.setInputMask("00/00/0000")

    def _debut(self):
        if not self.text().replace("/", "").strip():
            QTimer.singleShot(0, lambda: self.setCursorPosition(0))

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self._debut()

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        self._debut()

    def valeur(self):
        return "" if not self.text().replace("/", "").strip() else self.text()


class MemoireTable:
    """
    Mémorise sur le poste la largeur des colonnes (redimensionnables à la souris) et le tri d'un tableau.
    Les colonnes non étirées s'ajustent au contenu tant que l'utilisateur ne les a pas redimensionnées.
    """

    def __init__(self, table, cle, etirer):
        from PyQt5.QtCore import QTimer as _QTimer
        from .reglages import reglages
        self.table, self.cle, self.etirer = table, f"tables/{cle}", set(etirer)
        self.r = reglages()
        lu = self.r.value(f"{self.cle}/largeurs") or {}
        self.largeurs = {int(k): int(v) for k, v in dict(lu).items()} if isinstance(lu, dict) else {}
        self.auto = False
        entete = table.horizontalHeader()
        for i in range(table.columnCount()):
            if i not in self.etirer:
                entete.setSectionResizeMode(i, QHeaderView.Interactive)
                if i in self.largeurs:
                    table.setColumnWidth(i, self.largeurs[i])
        self.minuteur = _QTimer(table)
        self.minuteur.setSingleShot(True)
        self.minuteur.timeout.connect(self.ajuster)
        modele = table.model()
        for sig in (modele.rowsInserted, modele.modelReset, modele.dataChanged):
            sig.connect(lambda *_a: self.minuteur.start(0))
        entete.sectionResized.connect(self._redimensionnee)
        tri = self.r.value(f"{self.cle}/tri")
        if table.isSortingEnabled() and tri:
            try:
                col, ordre = (int(x) for x in str(tri).split(","))
                table.sortByColumn(col, Qt.SortOrder(ordre))
            except ValueError:
                pass
        entete.sortIndicatorChanged.connect(
            lambda col, ordre: table.isSortingEnabled() and self.r.setValue(f"{self.cle}/tri", f"{col},{int(ordre)}"))

    LARGEUR_AUTO_MAX = 240

    def ajuster(self):
        self.auto = True
        try:
            for i in range(self.table.columnCount()):
                mode = self.table.horizontalHeader().sectionResizeMode(i)
                if i not in self.etirer and i not in self.largeurs and mode == QHeaderView.Interactive:
                    self.table.resizeColumnToContents(i)
                    if self.table.columnWidth(i) > self.LARGEUR_AUTO_MAX:
                        self.table.setColumnWidth(i, self.LARGEUR_AUTO_MAX)
        finally:
            self.auto = False

    def _redimensionnee(self, i, _ancienne, nouvelle):
        if self.auto or i in self.etirer or not self.table.isVisible():
            return
        if self.table.horizontalHeader().sectionResizeMode(i) != QHeaderView.Interactive:
            return
        self.largeurs[i] = nouvelle
        self.r.setValue(f"{self.cle}/largeurs", {str(k): v for k, v in self.largeurs.items()})

    def reinitialiser(self):
        self.largeurs.clear()
        self.r.remove(self.cle)
        self.ajuster()


def configurer_table(table, entetes, etirer=(), hauteur=42, cle=None):
    table.setColumnCount(len(entetes))
    table.setHorizontalHeaderLabels(entetes)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(hauteur)
    table.setShowGrid(False)
    table.setAlternatingRowColors(True)
    table.setFocusPolicy(Qt.StrongFocus)
    table.setWordWrap(False)
    table.horizontalHeader().setHighlightSections(False)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    for i in range(len(entetes)):
        table.horizontalHeader().setSectionResizeMode(i, QHeaderView.Stretch if i in etirer else QHeaderView.ResizeToContents)
    if cle:
        table.memoire = MemoireTable(table, cle, etirer)
    return table


# ---------------------------------------------------------------------------
# Presse-papier, notifications, confirmations
# ---------------------------------------------------------------------------

def copier_temporairement(texte, delai_ms=60_000):
    """Copie, puis efface le presse-papier s'il contient encore ce texte."""
    cb = QApplication.clipboard()
    cb.setText(texte)

    def effacer():
        if cb.text() == texte:
            cb.clear()
    QTimer.singleShot(delai_ms, effacer)


class Toast(QFrame):
    def __init__(self, parent, message, genre="info", action=None, rappel=None):
        super().__init__(parent)
        self.setObjectName("Toast")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 16, 10)
        lay.setSpacing(10)
        ic = {"succes": ("valider", "#55efc4"), "erreur": ("alerte", "#ff7675"), "info": ("info", "#74b9ff")}[genre]
        pic = QLabel()
        pic.setPixmap(icons.pixmap(ic[0], ic[1], 18))
        lay.addWidget(pic)
        lay.addWidget(QLabel(message))
        if action:
            b = QPushButton(action)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet("QPushButton { color: #74b9ff; font-weight: 700; background: transparent; border: none; "
                            "padding: 0 0 0 10px; } QPushButton:hover { color: white; }")

            def cliquer():
                b.setEnabled(False)
                self.cacher()
                rappel()
            b.clicked.connect(cliquer)
            lay.addWidget(b)
        self.adjustSize()
        self.effet = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effet)
        self.anim = QPropertyAnimation(self.effet, b"opacity", self)
        self.anim.setDuration(180)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)

    def montrer(self, duree=3200):
        p = self.parent()
        self.move(p.width() - self.width() - 28, p.height() - self.height() - 28)
        self.show()
        self.raise_()
        self.anim.start()
        QTimer.singleShot(duree, self.cacher)

    def cacher(self):
        if getattr(self, "_cache", False):
            return
        self._cache = True
        self.anim.setDirection(QPropertyAnimation.Backward)
        self.anim.finished.connect(self.deleteLater)
        self.anim.start()


def toast(widget, message, genre="succes"):
    fen = widget.window() if widget else None
    if fen is None or not fen.isVisible():
        return
    for t in fen.findChildren(Toast):
        t.deleteLater()
    Toast(fen, message, genre).montrer()


def toast_annulable(widget, message, annuler, duree=8000):
    """Notification avec un bouton « Annuler » pendant quelques secondes (remplace les confirmations)."""
    fen = widget.window() if widget else None
    if fen is None or not fen.isVisible():
        return
    for t in fen.findChildren(Toast):
        t.deleteLater()
    Toast(fen, message, "succes", "Annuler", annuler).montrer(duree)


def confirmer(parent, titre, texte, bouton_ok="Confirmer", danger=False):
    box = QMessageBox(parent)
    box.setWindowTitle(titre)
    box.setText(f"<b>{core.esc(titre)}</b>")
    box.setInformativeText(texte)
    box.setIconPixmap(icons.pixmap("alerte" if danger else "info", T.ROUGE if danger else T.BLEU, 36))
    ok = box.addButton(bouton_ok, QMessageBox.AcceptRole)
    box.addButton("Annuler", QMessageBox.RejectRole)
    box.setDefaultButton(ok)
    box.exec_()
    return box.clickedButton() is ok


def erreur(parent, titre, texte):
    box = QMessageBox(parent)
    box.setWindowTitle(titre)
    box.setText(f"<b>{core.esc(titre)}</b>")
    box.setInformativeText(texte)
    box.setIconPixmap(icons.pixmap("alerte", T.ROUGE, 36))
    box.addButton("Fermer", QMessageBox.AcceptRole)
    box.exec_()


def information(parent, titre, texte):
    box = QMessageBox(parent)
    box.setWindowTitle(titre)
    box.setText(f"<b>{core.esc(titre)}</b>")
    box.setInformativeText(texte)
    box.setIconPixmap(icons.pixmap("info", T.BLEU, 36))
    box.addButton("OK", QMessageBox.AcceptRole)
    box.exec_()


# ---------------------------------------------------------------------------
# Dialogues
# ---------------------------------------------------------------------------

class DialogueBase(QDialog):
    """Dialogue avec carte blanche, titre et boutons en bas à droite."""

    def __init__(self, parent, titre, icone="info", couleur=T.BLEU, largeur=440):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.setMinimumWidth(largeur)
        externe = QVBoxLayout(self)
        externe.setContentsMargins(0, 0, 0, 0)
        self.carte = Carte(titre, icone=icone, couleur=couleur, marges=(24, 22, 24, 20), espacement=14)
        self.carte.setStyleSheet("QFrame#Carte { border-radius: 0; border: none; }")
        externe.addWidget(self.carte)
        self.corps = self.carte.corps
        self.zone = QVBoxLayout()
        self.zone.setSpacing(10)
        self.corps.addLayout(self.zone)
        self.boutons = QHBoxLayout()
        self.boutons.addStretch()
        self.corps.addSpacing(4)
        self.corps.addLayout(self.boutons)


class DialoguePin(DialogueBase):
    """Saisie d'un nouveau PIN (+ confirmation), et éventuellement de l'actuel."""

    def __init__(self, parent, titre="Changer le code PIN", demander_actuel=True):
        super().__init__(parent, titre, "cle")
        self.actuel = None
        if demander_actuel:
            self.zone.addWidget(libelle("Code PIN actuel"))
            self.actuel = self._champ()
            self.zone.addWidget(self.actuel)
        self.zone.addWidget(libelle(f"Nouveau code PIN ({core.LONGUEUR_MIN_PIN} caractères minimum)"))
        self.nouveau = self._champ()
        self.zone.addWidget(self.nouveau)
        self.zone.addWidget(libelle("Confirmer le nouveau code PIN"))
        self.confirmation = self._champ()
        self.zone.addWidget(self.confirmation)
        self.message = QLabel("")
        self.message.setStyleSheet(f"color: {T.ROUGE}; font-weight: 600;")
        self.zone.addWidget(self.message)
        annuler = bouton("Annuler", variant="secondaire")
        annuler.clicked.connect(self.reject)
        ok = bouton("Enregistrer le PIN", "valider", "primaire")
        ok.setDefault(True)
        ok.clicked.connect(self.valider)
        self.boutons.addWidget(annuler)
        self.boutons.addWidget(ok)

    def _champ(self):
        c = QLineEdit()
        c.setEchoMode(QLineEdit.Password)
        return c

    def valider(self):
        if len(self.nouveau.text()) < core.LONGUEUR_MIN_PIN:
            self.message.setText(f"Le PIN doit contenir au moins {core.LONGUEUR_MIN_PIN} caractères.")
        elif self.nouveau.text() != self.confirmation.text():
            self.message.setText("Les deux saisies du nouveau PIN sont différentes.")
        else:
            self.accept()


class EcranVerrou(QWidget):
    """Écran de déverrouillage intégré à la page (remplace les fenêtres de saisie du PIN)."""

    def __init__(self, service, module, texte):
        super().__init__()
        self.service = service
        couleur = T.MODULES[module]["couleur"]
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        carte = Carte(marges=(36, 32, 36, 30), espacement=10)
        carte.setFixedWidth(420)
        lay.addWidget(carte)
        c = carte.corps
        c.addWidget(PastilleIcone("cadenas", couleur, 54), 0, Qt.AlignHCenter)
        c.addSpacing(6)
        self.titre = QLabel()
        self.titre.setAlignment(Qt.AlignCenter)
        self.titre.setStyleSheet("font-size: 14pt; font-weight: 700;")
        c.addWidget(self.titre)
        self.texte = QLabel(texte)
        self.texte.setAlignment(Qt.AlignCenter)
        self.texte.setWordWrap(True)
        self.texte.setObjectName("SousTitrePage")
        c.addWidget(self.texte)
        c.addSpacing(10)
        self.pin = QLineEdit()
        self.pin.setEchoMode(QLineEdit.Password)
        self.pin.setAlignment(Qt.AlignCenter)
        self.pin.setStyleSheet("font-size: 13pt; padding: 9px; letter-spacing: 3px;")
        self.pin.returnPressed.connect(self.valider)
        c.addWidget(self.pin)
        self.pin2 = QLineEdit()
        self.pin2.setEchoMode(QLineEdit.Password)
        self.pin2.setAlignment(Qt.AlignCenter)
        self.pin2.setStyleSheet("font-size: 13pt; padding: 9px; letter-spacing: 3px;")
        self.pin2.returnPressed.connect(self.valider)
        c.addWidget(self.pin2)
        self.message = QLabel("")
        self.message.setAlignment(Qt.AlignCenter)
        self.message.setWordWrap(True)
        self.message.setStyleSheet(f"color: {T.ROUGE}; font-weight: 600;")
        c.addWidget(self.message)
        self.btn = bouton("Déverrouiller", "cadenas_ouvert", "primaire")
        self.btn.clicked.connect(self.valider)
        c.addWidget(self.btn)
        self.emplacement = libelle("", "Discret")
        self.emplacement.setAlignment(Qt.AlignCenter)
        self.emplacement.setWordWrap(True)
        c.addWidget(self.emplacement)
        self.compte_rebours = QTimer(self)
        self.compte_rebours.timeout.connect(self._maj_attente)
        self.actualiser()

    def _maj_attente(self):
        """Après plusieurs erreurs de PIN : saisie bloquée et compte à rebours."""
        reste = core.attente_pin() if self.service.existe() else 0
        bloque = reste > 0
        self.pin.setEnabled(not bloque)
        self.btn.setEnabled(not bloque)
        if bloque:
            self.pin.clear()
            minutes, secondes = divmod(reste, 60)
            duree = f"{minutes} min {secondes:02d} s" if minutes else f"{secondes} s"
            self.message.setText(f"Trop d'erreurs de code PIN. Réessayez dans {duree}.")
            if not self.compte_rebours.isActive():
                self.compte_rebours.start(1000)
        else:
            if self.compte_rebours.isActive():
                self.compte_rebours.stop()
                self.message.setText("")
                self.pin.setFocus()
        return bloque

    def actualiser(self):
        creation = not self.service.existe()
        self.titre.setText("Créer la base des identifiants" if creation else "Base verrouillée")
        self.pin.setPlaceholderText(f"Nouveau code PIN ({core.LONGUEUR_MIN_PIN} caractères min.)" if creation else "Code PIN")
        self.pin2.setPlaceholderText("Confirmer le code PIN")
        self.pin2.setVisible(creation)
        self.btn.setText("Créer la base" if creation else "Déverrouiller")
        fm = self.emplacement.fontMetrics()
        self.emplacement.setText("Données : " + fm.elidedText(core.P.racine, Qt.ElideMiddle, 250))
        self.emplacement.setToolTip(core.P.racine)
        self.message.setText("")
        self.pin.clear()
        self.pin2.clear()
        self._maj_attente()

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self.pin.setFocus)

    def valider(self):
        pin = self.pin.text()
        if not pin or self._maj_attente():
            return
        try:
            if not self.service.existe():
                if len(pin) < core.LONGUEUR_MIN_PIN:
                    self.message.setText(f"Le PIN doit contenir au moins {core.LONGUEUR_MIN_PIN} caractères.")
                    return
                if pin != self.pin2.text():
                    self.message.setText("Les deux saisies sont différentes.")
                    return
                self.service.creer(pin)
                toast(self, "Base créée")
                return
            self.btn.setEnabled(False)
            self.btn.setText("Vérification…")
            QApplication.processEvents()
            info = self.service.deverrouiller(pin)
            if info.get("migree"):
                information(self, "Sécurité renforcée",
                            "La base a été convertie au nouveau format de chiffrement. "
                            "Une copie de l'ancienne version est conservée dans « Sauvegardes_Base ».")
            if info.get("pin_court"):
                information(self, "Code PIN trop court",
                            f"Votre PIN fait moins de {core.LONGUEUR_MIN_PIN} caractères. "
                            "Changez-le dans Paramètres, rubrique Sécurité.")
        except core.InvalidToken:
            self.message.setText("Code PIN incorrect.")
            self.pin.selectAll()
            self.pin.setFocus()
            QTimer.singleShot(0, self._maj_attente)
        except OSError as e:
            self.message.setText(f"Lecture impossible : {e}")
        finally:
            self.btn.setEnabled(not self.compte_rebours.isActive())
            if self.service.existe():
                self.btn.setText("Déverrouiller")
