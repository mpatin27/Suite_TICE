"""Barre de titre Windows aux couleurs de la Suite TICE.

Windows 11 permet de changer la couleur de la barre de titre native (DWM) : la fenêtre garde son
comportement normal (ancrage, redimensionnement, ombre). Sous Windows 10, les appels sont ignorés.
"""
import ctypes

from PyQt5.QtCore import QObject, QEvent, Qt

from . import theme as T

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36


def _colorref(hexa):
    r, g, b = (int(hexa.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return ctypes.c_uint(r | (g << 8) | (b << 16))


def _attribut(hwnd, attribut, valeur):
    try:
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), ctypes.c_uint(attribut),
                                                   ctypes.byref(valeur), ctypes.sizeof(valeur))
    except (AttributeError, OSError):
        pass


def colorer(fenetre):
    hwnd = int(fenetre.winId())
    _attribut(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.c_int(1))   # boutons système clairs sur fond foncé
    _attribut(hwnd, DWMWA_CAPTION_COLOR, _colorref(T.ANTHRACITE))
    _attribut(hwnd, DWMWA_BORDER_COLOR, _colorref(T.ANTHRACITE))
    _attribut(hwnd, DWMWA_TEXT_COLOR, _colorref("#dfe6e9"))


class FiltreBarresTitre(QObject):
    """Colore la barre de titre de chaque fenêtre et dialogue à sa première apparition."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Show and obj.isWidgetType() and obj.isWindow() and not obj.property("_tice_titre"):
            type_fen = obj.windowType()
            if type_fen in (Qt.Window, Qt.Dialog) and not (obj.windowFlags() & Qt.FramelessWindowHint):
                obj.setProperty("_tice_titre", True)
                colorer(obj)
        return False
