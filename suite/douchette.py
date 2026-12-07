"""Lecture des étiquettes à code-barres par une douchette USB.

Une douchette se comporte comme un clavier très rapide qui termine par Entrée. Quand aucun champ de saisie
n'a le focus, une suite de touches tapées en rafale (moins de 60 ms entre deux caractères) qui forme un
code d'exemplaire (ex. « CPC-03 ») est transmise à la page Prêts. Dans un champ de saisie, la frappe reste
normale : la page Prêts reconnaît aussi un code scanné dans ses propres champs.
"""
import time

from PyQt5.QtCore import QObject, QEvent, Qt, pyqtSignal
from PyQt5.QtWidgets import QApplication, QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QComboBox

from . import core

ECART_MAX = 0.06   # secondes entre deux caractères d'une même rafale


class LecteurCodes(QObject):
    code = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tampon = ""
        self.dernier = 0.0
        self.rafale = True

    def eventFilter(self, obj, ev):
        if ev.type() != QEvent.KeyPress:
            return False
        focus = QApplication.focusWidget()
        # Un même appui remonte d'un widget à ses parents : on ne le traite qu'une fois
        if obj is not (focus or QApplication.activeWindow()):
            return False
        if isinstance(focus, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QComboBox)):
            self.tampon = ""
            return False
        maintenant = time.monotonic()
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
            texte, rafale = self.tampon, self.rafale
            self.tampon = ""
            if rafale and core.MOTIF_CODE.match(texte.upper()):
                self.code.emit(texte.strip().upper())
                return True
            return False
        car = ev.text()
        if len(car) == 1 and car.isprintable() and not (ev.modifiers() & (Qt.ControlModifier | Qt.AltModifier)):
            if not self.tampon or maintenant - self.dernier > ECART_MAX:
                self.tampon, self.rafale = "", True
            elif maintenant - self.dernier > ECART_MAX:
                self.rafale = False
            self.tampon += car
            self.dernier = maintenant
        return False
