"""Paramètres : dossier des données, portail, sécurité."""
import os
import webbrowser
from datetime import datetime

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QFileDialog, QScrollArea, QFrame, QCheckBox

from .. import core, pdf, theme as T
from PyQt5.QtWidgets import QTableWidget, QTableWidgetItem, QApplication

from ..widgets import (Carte, EnTetePage, bouton, toast, erreur, information, DialoguePin, DialogueBase,
                       configurer_table, EtatVide, Segments)


class DialogueJournal(DialogueBase):
    def __init__(self, parent):
        super().__init__(parent, "Journal des accès aux identifiants", "horloge", T.TEXTE_DOUX, 900)
        self.resize(980, 560)
        lignes = core.journal()
        if not lignes:
            self.zone.addWidget(EtatVide("horloge", "Journal vide",
                                         "Les affichages, copies, impressions et exports d'identifiants seront tracés ici."))
        else:
            t = configurer_table(QTableWidget(), ["Date", "Poste", "Utilisateur", "Action", "Comptes"], etirer=(4,), hauteur=34)
            for l in reversed(lignes[-2000:]):
                r = t.rowCount()
                t.insertRow(r)
                for col, v in enumerate(l):
                    t.setItem(r, col, QTableWidgetItem(v))
            self.zone.addWidget(t)
        fermer = bouton("Fermer", variant="secondaire")
        fermer.clicked.connect(self.accept)
        self.boutons.addWidget(fermer)


class PageParametres(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.service = fenetre.service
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
        lay.setSpacing(18)
        lay.addWidget(EnTetePage("Paramètres", "Emplacement des données, portail web et sécurité", "parametres", "parametres"))

        colonne = QVBoxLayout()
        colonne.setSpacing(16)

        # Données
        c = Carte("Dossier des données", "Base chiffrée, archives CMIL, attestations, bons de prêt et historiques",
                  "dossier", T.BLEU)
        self.lbl_dossier = QLabel()
        self.lbl_dossier.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_dossier.setStyleSheet(f"font-family: '{T.POLICE_MONO}'; background: {T.FOND}; border-radius: 8px; padding: 9px 12px;")
        c.corps.addWidget(self.lbl_dossier)
        aide = QLabel("Pour partager la même base entre plusieurs postes, choisissez un dossier réseau commun "
                      "et copiez-y le contenu du dossier actuel.")
        aide.setWordWrap(True)
        aide.setObjectName("Discret")
        c.corps.addWidget(aide)
        h = QHBoxLayout()
        b1 = bouton("Choisir un autre dossier", "dossier", "secondaire")
        b1.clicked.connect(self.choisir_dossier)
        self.b_defaut = bouton("Revenir au dossier par défaut", "retour", "fantome")
        self.b_defaut.clicked.connect(self.dossier_defaut)
        b3 = bouton("Ouvrir", "lien_externe", "fantome")
        b3.clicked.connect(lambda: core.ouvrir_fichier(core.P.racine))
        h.addWidget(b1)
        h.addWidget(self.b_defaut)
        h.addStretch()
        h.addWidget(b3)
        c.corps.addLayout(h)
        colonne.addWidget(c)

        # Signature et tampon
        c = Carte("Signature et tampon", "Apposés automatiquement sur les attestations et les bons de prêt",
                  "attestation", T.MODULES["attestations"]["couleur"])
        self.apercu_sig, self.lbl_sig, self.b_retirer_sig = self._ligne_image(
            c, "Signature", "Scan ou photo de la signature sur fond blanc : le fond est retiré automatiquement",
            self.choisir_signature, self.retirer_signature)
        self.apercu_tampon, self.lbl_tampon, self.b_retirer_tampon = self._ligne_image(
            c, "Tampon", "Scan ou image du tampon sur fond blanc : il est apposé par-dessus la signature, légèrement incliné",
            self.choisir_tampon, self.retirer_tampon)
        colonne.addWidget(c)

        # Portail
        c = Carte("Portail interventions", "Adresse du registre web ouvert depuis le menu", "portail", T.MODULES["portail"]["couleur"])
        h = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://")
        self.url.returnPressed.connect(self.enregistrer_url)
        h.addWidget(self.url, 1)
        b = bouton("Enregistrer", "valider", "primaire")
        b.clicked.connect(self.enregistrer_url)
        bt = bouton("Tester", "lien_externe", "secondaire")
        bt.clicked.connect(lambda: self.url.text().strip() and webbrowser.open(self.url.text().strip()))
        h.addWidget(bt)
        h.addWidget(b)
        c.corps.addLayout(h)
        colonne.addWidget(c)

        # Sécurité
        c = Carte("Sécurité", None, "bouclier", T.TEXTE_DOUX)
        self.lbl_secu = QLabel()
        self.lbl_secu.setWordWrap(True)
        c.corps.addWidget(self.lbl_secu)
        h = QHBoxLayout()
        self.b_pin = bouton("Changer le code PIN", "cle", "secondaire")
        self.b_pin.clicked.connect(self.changer_pin)
        self.b_verrou = bouton("Verrouiller maintenant", "cadenas", "secondaire")
        self.b_verrou.clicked.connect(self.verrouiller)
        h.addWidget(self.b_pin)
        h.addWidget(self.b_verrou)
        h.addStretch()
        b_journal = bouton("Journal des accès", "horloge", "fantome")
        b_journal.setToolTip("Affichages, copies, impressions et exports d'identifiants")
        b_journal.clicked.connect(lambda: DialogueJournal(self).exec_())
        h.addWidget(b_journal)
        c.corps.addLayout(h)
        self.c_verrou_win = QCheckBox("Verrouiller la base quand la session Windows est verrouillée (Win+L)")
        self.c_verrou_win.setChecked(bool(core.charger_config().get("verrou_windows", True)))
        self.c_verrou_win.toggled.connect(lambda v: self._option("verrou_windows", v))
        c.corps.addWidget(self.c_verrou_win)
        colonne.addWidget(c)

        # Apparence
        c = Carte("Apparence", "Automatique suit le mode clair ou sombre de Windows", "parametres", T.TEXTE_DOUX)
        h = QHBoxLayout()
        self.CHOIX_THEME = ["clair", "sombre", "auto"]
        self.seg_theme = Segments(["Clair", "Sombre", "Automatique"])
        actuel = core.charger_config().get("theme", "clair")
        self.seg_theme.selectionner(self.CHOIX_THEME.index(actuel) if actuel in self.CHOIX_THEME else 0)
        self.seg_theme.change.connect(self.changer_theme)
        h.addWidget(self.seg_theme)
        h.addStretch()
        self.b_redemarrer = bouton("Redémarrer pour appliquer", "rafraichir", "primaire")
        self.b_redemarrer.clicked.connect(self.redemarrer)
        self.b_redemarrer.hide()
        h.addWidget(self.b_redemarrer)
        c.corps.addLayout(h)
        colonne.addWidget(c)

        # À propos
        c = Carte("À propos", None, "info", T.TEXTE_DOUX)
        a = QLabel(f"Suite TICE, version {core.VERSION}{' (portable)' if core.est_portable() else ''}<br>Développée par le service informatique du Lycée François 1er.")
        a.setObjectName("SousTitrePage")
        c.corps.addWidget(a)
        h = QHBoxLayout()
        b_maj = bouton("Rechercher une mise à jour", "rafraichir", "secondaire")
        b_maj.setToolTip("Compare avec la dernière version publiée sur GitHub")
        b_maj.clicked.connect(lambda: self.fenetre.verifier_maj(manuel=True))
        h.addWidget(b_maj)
        b_aide = bouton("Raccourcis clavier", "clavier", "fantome", raccourci="F1")
        b_aide.clicked.connect(self.fenetre.aide_raccourcis)
        h.addWidget(b_aide)
        b_diag = bouton("Copier le diagnostic", "copier", "fantome",
                        tooltip="Copie la version, le système et les dernières erreurs du journal, pour signaler un problème")
        b_diag.clicked.connect(self.copier_diagnostic)
        h.addWidget(b_diag)
        h.addStretch()
        c.corps.addLayout(h)
        self.c_beta = QCheckBox("Recevoir aussi les préversions (pour tester une version avant de la déployer partout)")
        self.c_beta.setChecked(core.charger_config().get("canal") == "beta")
        self.c_beta.toggled.connect(lambda v: self._option("canal", "beta" if v else "stable"))
        c.corps.addWidget(self.c_beta)
        if core.est_portable():
            p = QLabel("Version portable : les mises à jour se téléchargent depuis la page GitHub.")
            p.setObjectName("Discret")
            c.corps.addWidget(p)
        colonne.addWidget(c)

        cadre = QHBoxLayout()
        cadre.addLayout(colonne, 1)
        cadre.addStretch(0)
        conteneur = QWidget()
        conteneur.setMaximumWidth(860)
        conteneur.setLayout(cadre)
        lay.addWidget(conteneur)
        lay.addStretch()
        self.service.etat_change.connect(lambda _o: self.actualiser())

    def _ligne_image(self, carte, titre, aide, choisir, retirer):
        h = QHBoxLayout()
        apercu = QLabel()
        apercu.setFixedSize(220, 84)
        apercu.setAlignment(Qt.AlignCenter)
        apercu.setStyleSheet("background: #ffffff; border: 1px solid %s; border-radius: 8px; color: #8d99a6;" % T.BORDURE)
        h.addWidget(apercu)
        v = QVBoxLayout()
        nom = QLabel(titre)
        nom.setStyleSheet("font-weight: 600;")
        v.addWidget(nom)
        lbl = QLabel()
        lbl.setWordWrap(True)
        lbl.setObjectName("Discret")
        v.addWidget(lbl)
        hb = QHBoxLayout()
        b = bouton("Choisir une image", "dossier", "secondaire", tooltip=aide)
        b.clicked.connect(choisir)
        b_retirer = bouton("Retirer", "corbeille", "fantome")
        b_retirer.clicked.connect(retirer)
        hb.addWidget(b)
        hb.addWidget(b_retirer)
        hb.addStretch()
        v.addLayout(hb)
        h.addLayout(v, 1)
        carte.corps.addLayout(h)
        return apercu, lbl, b_retirer

    def actualiser(self):
        self.lbl_dossier.setText(core.P.racine)
        self._actualiser_signature()
        self.b_defaut.setVisible(bool(core.charger_config().get("dossier_donnees")))
        self.url.setText(core.charger_config().get("url_portail", ""))
        ouverte = self.service.est_deverrouillee()
        if ouverte and self.service.expiration:
            fin = datetime.fromtimestamp(self.service.expiration).strftime("%H:%M")
            texte = (f"La base est déverrouillée sur ce poste jusqu'à {fin}. Le code PIN n'est jamais enregistré : "
                     f"seule une clé protégée par votre compte Windows est conservée pendant {core.DUREE_SESSION_HEURES} heures.")
        elif ouverte:
            texte = "La base est déverrouillée."
        else:
            texte = "La base est verrouillée. Le code PIN sera demandé à l'ouverture de la Base ACL ou d'une fiche utilisateur."
        self.lbl_secu.setText(texte)
        self.b_pin.setEnabled(ouverte)
        self.b_verrou.setEnabled(ouverte)

    IMAGES = {
        "signature": ("Signature", "Sans signature, la place reste libre pour signer à la main."),
        "tampon": ("Tampon", "Sans tampon, seule la signature est apposée."),
    }

    def _widgets(self, genre):
        if genre == "signature":
            return core.P.signature, pdf.signature_service, self.apercu_sig, self.lbl_sig, self.b_retirer_sig
        return core.P.tampon, pdf.tampon_service, self.apercu_tampon, self.lbl_tampon, self.b_retirer_tampon

    def _actualiser_signature(self):
        from PyQt5.QtGui import QPixmap
        for genre, (_nom, sans) in self.IMAGES.items():
            _chemin, lire, apercu, lbl, b_retirer = self._widgets(genre)
            img = lire()
            if img is None:
                apercu.setPixmap(QPixmap())
                apercu.setText("Aucune image")
                lbl.setText(sans)
            else:
                apercu.setPixmap(QPixmap.fromImage(img).scaled(200, 70, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                lbl.setText("Enregistrée dans le dossier des données : tous les postes qui le partagent "
                            "l'apposent sur leurs documents.")
            b_retirer.setVisible(img is not None)

    def _choisir_image(self, genre):
        nom = self.IMAGES[genre][0]
        source, _f = QFileDialog.getOpenFileName(self, f"Image : {nom.lower()}", os.path.expanduser("~"),
                                                 "Images (*.png *.jpg *.jpeg *.bmp)")
        if not source:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            donnees = pdf.preparer_signature(source)
        finally:
            QApplication.restoreOverrideCursor()
        if not donnees:
            erreur(self, "Image inutilisable", "Cette image est illisible ou ne contient aucun trait sur fond clair.")
            return
        try:
            core.ecrire_atomique(self._widgets(genre)[0], donnees)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        self._actualiser_signature()
        toast(self, f"{nom} enregistré{'e' if genre == 'signature' else ''}")

    def _retirer_image(self, genre):
        nom = self.IMAGES[genre][0]
        try:
            core.supprimer_fichier(self._widgets(genre)[0])
        except FileNotFoundError:
            pass
        except OSError as e:
            erreur(self, "Suppression impossible", str(e))
            return
        self._actualiser_signature()
        toast(self, f"{nom} retiré{'e' if genre == 'signature' else ''}")

    def choisir_signature(self):
        self._choisir_image("signature")

    def retirer_signature(self):
        self._retirer_image("signature")

    def choisir_tampon(self):
        self._choisir_image("tampon")

    def retirer_tampon(self):
        self._retirer_image("tampon")

    def copier_diagnostic(self):
        from .. import erreurs
        QApplication.clipboard().setText(erreurs.diagnostic())
        n = len(erreurs.dernieres())
        toast(self, "Diagnostic copié" + (f" avec {core.nb(n, 'erreur récente', 'erreurs récentes')}" if n
                                          else " : aucune erreur enregistrée sur ce poste"), "info")

    def _option(self, cle, valeur):
        cfg = core.charger_config()
        cfg[cle] = valeur
        try:
            core.sauvegarder_config(cfg)
            toast(self, "Réglage enregistré")
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))

    def changer_theme(self, i):
        cfg = core.charger_config()
        cfg["theme"] = self.CHOIX_THEME[i]
        try:
            core.sauvegarder_config(cfg)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        voulu = T.mode_windows() if cfg["theme"] == "auto" else cfg["theme"]
        self.b_redemarrer.setVisible(voulu != T.MODE)

    def redemarrer(self):
        """Relance l'application : la session reste ouverte (clé protégée par Windows), sans ressaisir le PIN."""
        import sys
        from PyQt5.QtCore import QProcess
        from PyQt5.QtWidgets import QApplication
        if core.est_compile():
            ok = QProcess.startDetached(sys.executable, [])
        else:
            ok = QProcess.startDetached(sys.executable, [os.path.join(os.path.dirname(os.path.dirname(__file__)), "main.py")])
        if ok:
            QApplication.quit()
        else:
            erreur(self, "Redémarrage impossible", "Fermez puis rouvrez la Suite TICE pour appliquer le thème.")

    def focus_portail(self):
        self.url.setFocus()

    def enregistrer_url(self):
        url = self.url.text().strip()
        if url and not url.lower().startswith(("http://", "https://")):
            url = "https://" + url
            self.url.setText(url)
        cfg = core.charger_config()
        cfg["url_portail"] = url
        try:
            core.sauvegarder_config(cfg)
            toast(self, "Adresse du portail enregistrée")
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))

    def _appliquer_dossier(self, valeur):
        cfg = core.charger_config()
        cfg["dossier_donnees"] = valeur
        try:
            core.sauvegarder_config(cfg)
        except OSError as e:
            erreur(self, "Enregistrement impossible", str(e))
            return
        self.service.changer_dossier()
        self.actualiser()
        self.fenetre.p_accueil.actualiser()

    def choisir_dossier(self):
        dossier = QFileDialog.getExistingDirectory(self, "Dossier des données de la Suite TICE", core.P.racine)
        if not dossier:
            return
        self._appliquer_dossier(os.path.normpath(dossier))
        if not os.path.exists(core.P.db):
            information(self, "Dossier sans base",
                        "Ce dossier ne contient pas encore de base. Pour reprendre l'existante, copiez-y "
                        "« base_identifiants.enc », les dossiers « Archives_CMIL », « Attestations_Reset », "
                        "« Bons_de_Pret » et les fichiers CSV d'historique.")
        else:
            toast(self, "Dossier des données modifié")

    def dossier_defaut(self):
        self._appliquer_dossier("")
        toast(self, "Retour au dossier par défaut")

    def changer_pin(self):
        reste = core.attente_pin()
        if reste:
            erreur(self, "Trop d'erreurs de code PIN", f"Réessayez dans {reste // 60} min {reste % 60:02d} s.")
            return
        d = DialoguePin(self)
        if not d.exec_():
            return
        try:
            self.service.changer_pin(d.actuel.text(), d.nouveau.text())
            toast(self, "Code PIN modifié. Les autres postes devront saisir le nouveau.")
        except core.InvalidToken:
            erreur(self, "Code PIN incorrect", "Le code PIN actuel saisi n'est pas le bon. Rien n'a été modifié.")
        except Exception as e:
            erreur(self, "Changement impossible", str(e))

    def verrouiller(self):
        self.service.verrouiller()
        toast(self, "Base verrouillée", "info")
