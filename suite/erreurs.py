"""
Journal des erreurs inattendues : chaque erreur est écrite dans erreurs.log (dossier local du poste)
et une fenêtre propose de copier un diagnostic à transmettre. L'application continue de tourner.
"""
import os
import sys
import platform
import threading
import traceback
from datetime import datetime

from . import core

TAILLE_MAX = 512 * 1024        # au-delà, le journal repart de sa moitié la plus récente
_en_cours = threading.local()
_fenetre_ouverte = False


def fichier():
    return os.path.join(core.P.local, "erreurs.log")


def infos_poste():
    portable = " (portable)" if core.est_portable() else ""
    return (f"Suite TICE {core.VERSION}{portable}\n"
            f"Système : {platform.system()} {platform.release()} ({platform.version()})\n"
            f"Python {platform.python_version()}, {'exécutable' if core.est_compile() else 'sources'}")


def ecrire(texte):
    """Ajoute une entrée datée au journal. Ne lève jamais d'exception."""
    try:
        chemin = fichier()
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        if os.path.exists(chemin) and os.path.getsize(chemin) > TAILLE_MAX:
            with open(chemin, "r", encoding="utf-8", errors="replace") as f:
                garde = f.read()[-TAILLE_MAX // 2:]
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(garde[garde.find("\n=====") + 1:] if "\n=====" in garde else garde)
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(f"===== {datetime.now():%d/%m/%Y %H:%M:%S} =====\n{texte.rstrip()}\n\n")
    except OSError:
        pass


def dernieres(n=3):
    """Les n dernières entrées du journal (les plus récentes en dernier)."""
    try:
        with open(fichier(), "r", encoding="utf-8", errors="replace") as f:
            contenu = f.read()
    except OSError:
        return []
    entrees = [e.strip() for e in ("\n" + contenu).split("\n=====") if e.strip()]
    return ["=====" + e for e in entrees[-n:]]


def diagnostic(trace=None):
    """Texte à copier : version, système, puis l'erreur donnée ou les dernières du journal."""
    corps = trace.rstrip() if trace else "\n\n".join(dernieres()) or "Aucune erreur enregistrée sur ce poste."
    return f"DIAGNOSTIC SUITE TICE, {datetime.now():%d/%m/%Y %H:%M}\n{infos_poste()}\n\n{corps}\n"


def _gerer(type_, valeur, tb):
    if issubclass(type_, KeyboardInterrupt):
        sys.__excepthook__(type_, valeur, tb)
        return
    trace = "".join(traceback.format_exception(type_, valeur, tb))
    ecrire(trace)
    sys.stderr.write(trace)
    if getattr(_en_cours, "actif", False):
        return
    _en_cours.actif = True
    try:
        _afficher(trace, valeur)
    except Exception:
        pass
    finally:
        _en_cours.actif = False


def _afficher(trace, valeur):
    """Fenêtre d'erreur (fil principal Qt uniquement ; une seule à la fois)."""
    global _fenetre_ouverte
    from PyQt5.QtCore import QThread
    from PyQt5.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance()
    if app is None or QThread.currentThread() is not app.thread() or _fenetre_ouverte:
        return
    _fenetre_ouverte = True
    try:
        box = QMessageBox(app.activeWindow())
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Erreur inattendue")
        box.setText("<b>Une erreur inattendue s'est produite</b>")
        box.setInformativeText("L'action en cours n'a peut-être pas abouti. Vous pouvez continuer à utiliser "
                               "l'application.\n\nPour signaler le problème, copiez le diagnostic et "
                               "transmettez-le avec ce que vous faisiez à ce moment-là.")
        copier = box.addButton("Copier le diagnostic", QMessageBox.ActionRole)
        ok = box.addButton("Continuer", QMessageBox.AcceptRole)
        box.setDefaultButton(ok)
        box.exec_()
        if box.clickedButton() is copier:
            app.clipboard().setText(diagnostic(trace))
    finally:
        _fenetre_ouverte = False


def installer():
    """Remplace le gestionnaire par défaut (qui, avec PyQt5, ferme l'application sur toute erreur non gérée)."""
    sys.excepthook = _gerer
    threading.excepthook = lambda args: _gerer(args.exc_type, args.exc_value, args.exc_traceback)
