"""Réglages propres au poste (taille de fenêtre, colonnes, dernière page) : registre Windows,
ou fichier reglages.ini à côté de l'exe en version portable."""
import os

from PyQt5.QtCore import QSettings

from . import core

_instance = None


def reglages():
    global _instance
    if _instance is None:
        if core.est_portable():
            _instance = QSettings(os.path.join(core.get_install_dir(), "reglages.ini"), QSettings.IniFormat)
        else:
            _instance = QSettings("Suite_TICE", "Suite_TICE")
    return _instance
