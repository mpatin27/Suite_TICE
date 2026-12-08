"""Service partagé : état de la base (verrouillée / déverrouillée) et accès aux comptes."""
import os

from PyQt5.QtCore import QObject, pyqtSignal

from . import core


class ServiceBase(QObject):
    etat_change = pyqtSignal(bool)        # True = déverrouillée
    comptes_changes = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.coffre = None
        self.comptes = []
        self.expiration = None
        core.supprimer_ancienne_session()

    # ---- état ----
    def existe(self):
        return os.path.exists(core.P.db)

    def est_deverrouillee(self):
        return self.coffre is not None

    def essayer_session(self):
        """Reprend une session encore valide (format v2 uniquement : le v1 doit être migré avec le PIN)."""
        coffre, expiration = core.charger_session()
        if coffre and coffre.version == 2:
            self._ouvrir(coffre, expiration)
            return True
        return False

    def _ouvrir(self, coffre, expiration=None):
        self.coffre = coffre
        self.comptes = coffre.lire()
        self.expiration = expiration
        self.etat_change.emit(True)
        self.comptes_changes.emit()

    def deverrouiller(self, pin):
        """Lève InvalidToken si le PIN est faux. Migre une base au format v1."""
        try:
            coffre = core.Coffre.depuis_pin(pin)
        except core.InvalidToken:
            core.echec_pin()
            core.journaliser("Code PIN incorrect")
            raise
        core.reussite_pin()
        info = {}
        if coffre.version == 1:
            comptes = coffre.lire()
            coffre = core.Coffre.nouveau(pin)
            coffre.ecrire(comptes)
            info["migree"] = True
            info["pin_court"] = len(pin) < core.LONGUEUR_MIN_PIN
        core.enregistrer_session(coffre)
        _c, exp = core.charger_session()
        self._ouvrir(coffre, exp)
        return info

    def creer(self, pin):
        coffre = core.Coffre.nouveau(pin)
        coffre.ecrire([])
        core.enregistrer_session(coffre)
        _c, exp = core.charger_session()
        self._ouvrir(coffre, exp)

    def verrouiller(self):
        core.fermer_session()
        self.coffre = None
        self.comptes = []
        self.expiration = None
        self.etat_change.emit(False)
        self.comptes_changes.emit()

    def changer_dossier(self):
        """Après un changement du dossier des données."""
        core.P.recharger()
        if self.coffre:
            self.coffre = None
            self.comptes = []
            self.etat_change.emit(False)
            self.comptes_changes.emit()
        self.essayer_session()

    # ---- modifications (relues depuis le disque : sûres si la base est partagée) ----
    def _modifier(self, operation):
        with core.verrou(core.P.db):
            comptes = self.coffre.lire()
            resultat = operation(comptes)
            self.coffre.ecrire(comptes)
        self.comptes = comptes
        self.comptes_changes.emit()
        return resultat

    def fusionner(self, nouveaux):
        return self._modifier(lambda comptes: core.fusionner_comptes(comptes, nouveaux))

    def supprimer(self, logins):
        cibles = set(logins)

        def op(comptes):
            avant = len(comptes)
            comptes[:] = [c for c in comptes if c.get("login") not in cibles]
            return avant - len(comptes)
        return self._modifier(op)

    def restaurer(self, anciens):
        """Annulation d'une suppression : remet les comptes qui ne sont pas revenus entre-temps."""
        def op(comptes):
            presents = {c.get("login") for c in comptes}
            remis = [dict(c) for c in anciens if c.get("login") not in presents]
            comptes.extend(remis)
            return len(remis)
        return self._modifier(op)

    def changer_pin(self, actuel, nouveau):
        try:
            core.Coffre.depuis_pin(actuel)  # vérifie l'actuel (InvalidToken sinon)
        except core.InvalidToken:
            core.echec_pin()
            core.journaliser("Code PIN incorrect (changement de PIN)")
            raise
        core.reussite_pin()
        comptes = self.coffre.lire()
        coffre = core.Coffre.nouveau(nouveau)
        coffre.ecrire(comptes)
        core.enregistrer_session(coffre)
        _c, self.expiration = core.charger_session()
        self.coffre = coffre
        self.etat_change.emit(True)

    def recharger(self):
        if self.coffre:
            self.comptes = self.coffre.lire()
            self.comptes_changes.emit()

    # ---- recherche ----
    def trouver(self, nom):
        cible = core.normaliser_nom(nom)
        for c in self.comptes:
            if core.normaliser_nom(c.get("nom")) == cible:
                return c
        return None

    def noms(self):
        return sorted({c["nom"] for c in self.comptes if c.get("nom")}, key=core.normaliser_nom)
