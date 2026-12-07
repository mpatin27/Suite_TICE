"""Base ACL : comptes réseau chiffrés."""
import os
import csv
import shutil
from datetime import datetime

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QKeySequence, QCursor
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
                             QFileDialog, QShortcut, QMenu, QDialog, QGridLayout, QFrame, QScrollArea)

from .. import core, theme as T, icons, pdf
from ..pdf import fitz
from .acl_import import DialogueImport, DialogueNettoyage
from ..widgets import (Carte, EnTetePage, Segments, ChampRecherche, bouton, libelle, configurer_table, toast,
                       confirmer, erreur, information, copier_temporairement, DialogueBase, EtatVide, separateur,
                       toast_annulable)


def style_menu():
    return (f"QMenu {{ background: {T.SURFACE_HAUTE}; border: 1px solid {T.BORDURE}; border-radius: 8px; padding: 6px; }}"
            f"QMenu::item {{ padding: 8px 18px 8px 10px; border-radius: 6px; }}"
            f"QMenu::item:selected {{ background: {T.BLEU_DOUX}; color: {T.TEXTE}; }}")

TYPES = ["Tous", "Élève", "Enseignant", "Personnel"]
COULEUR_TYPE = {"Élève": T.BLEU, "Enseignant": T.VIOLET, "Personnel": T.ORANGE}


class AffichagePleinEcran(QDialog):
    """Identifiants en grand, pour les dicter ou les montrer à l'utilisateur."""

    def __init__(self, parent, compte):
        super().__init__(parent)
        self.setWindowTitle("Identifiants")
        self.setStyleSheet(f"QDialog {{ background: {T.ANTHRACITE}; }}")
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        carte = QFrame()
        carte.setStyleSheet("QFrame { background: white; border-radius: 20px; }")
        carte.setFixedWidth(980)
        c = QVBoxLayout(carte)
        c.setContentsMargins(70, 54, 70, 54)
        c.setSpacing(18)
        nom = compte.get("nom", "")
        t_nom = QLabel(nom)
        t_nom.setWordWrap(True)
        t_nom.setAlignment(Qt.AlignCenter)
        taille = 22 if len(nom) > 30 else (26 if len(nom) > 20 else 32)
        t_nom.setStyleSheet(f"font-size: {taille}pt; font-weight: 800; color: {T.TEXTE};")
        c.addWidget(t_nom)
        sous = QLabel(f"{compte.get('type', '')}   {compte.get('classe', '') if compte.get('classe') not in ('', '-') else ''}".strip())
        sous.setAlignment(Qt.AlignCenter)
        sous.setStyleSheet(f"font-size: 12pt; color: {T.TEXTE_DOUX};")
        c.addWidget(sous)
        c.addSpacing(10)
        for titre, valeur, coul, fond in (("Identifiant", compte.get("login", ""), T.BLEU, T.BLEU_DOUX),
                                          ("Mot de passe", compte.get("mdp", "") or "Personnalisé par l'utilisateur", T.ROUGE, T.ROUGE_DOUX)):
            l = QLabel(titre)
            l.setAlignment(Qt.AlignCenter)
            l.setStyleSheet(f"font-size: 11pt; font-weight: 600; color: {T.TEXTE_DOUX};")
            c.addWidget(l)
            v = QLabel(valeur)
            v.setAlignment(Qt.AlignCenter)
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            mono = valeur == compte.get("login") or compte.get("mdp")
            v.setStyleSheet(f"font-family: '{T.POLICE_MONO if mono else T.POLICE}'; font-size: {30 if len(valeur) <= 18 else 22}pt; "
                            f"font-weight: 700; color: {coul}; background: {fond}; border-radius: 14px; padding: 18px 30px;")
            c.addWidget(v)
        lay.addWidget(carte, 0, Qt.AlignCenter)
        lay.addSpacing(26)
        fermer = bouton("Fermer  (Échap)", "fermer", "fantome", couleur_icone="#b2bec3")
        fermer.setStyleSheet("QPushButton { color: #b2bec3; border: 1px solid #4b5a65; border-radius: 22px; padding: 10px 26px; font-size: 11pt; }"
                             "QPushButton:hover { background: #2a353d; color: white; }")
        fermer.clicked.connect(self.close)
        lay.addWidget(fermer, 0, Qt.AlignCenter)
        self.showFullScreen()


class DialogueHistorique(DialogueBase):
    def __init__(self, parent):
        super().__init__(parent, "Historique des imports CMIL", "horloge", T.BLEU, 920)
        self.resize(980, 520)
        lignes = core.imports()
        if not lignes:
            self.zone.addWidget(EtatVide("importer", "Aucun import pour l'instant", "Importez un PDF CMIL depuis la Base ACL."))
        else:
            table = configurer_table(QTableWidget(), ["Date", "Fichier importé", "Archive", "Ajouts", "Mises à jour"], etirer=(1, 2), hauteur=38)
            for l in reversed(lignes):
                r = table.rowCount()
                table.insertRow(r)
                for col, val in enumerate(l):
                    table.setItem(r, col, QTableWidgetItem(val))
            self.zone.addWidget(table)
        fermer = bouton("Fermer", variant="secondaire")
        fermer.clicked.connect(self.accept)
        self.boutons.addWidget(fermer)


class DialogueAide(DialogueBase):
    RACCOURCIS = [
        ("Ctrl + F", "Aller à la recherche"),
        ("Ctrl + I", "Importer un PDF CMIL"),
        ("Ctrl + A", "Sélectionner tous les comptes affichés"),
        ("Ctrl + C", "Copier les identifiants sélectionnés"),
        ("Ctrl + P", "Imprimer la sélection"),
        ("Ctrl + E", "Exporter la sélection en PDF"),
        ("Ctrl + Maj + E", "Ouvrir la sélection en CSV (fichier temporaire)"),
        ("Ctrl + D", "Ouvrir la fiche utilisateur"),
        ("Entrée", "Afficher en plein écran"),
        ("Suppr", "Supprimer les comptes sélectionnés (annulable quelques secondes)"),
    ]

    def __init__(self, parent):
        super().__init__(parent, "Aide de la Base ACL", "aide", T.BLEU, 520)
        intro = QLabel("Cliquez sur un compte, ou utilisez Ctrl et Maj pour en sélectionner plusieurs. "
                       "Un clic sur un titre de colonne trie le tableau. Pour chercher plusieurs personnes "
                       "à la fois, séparez les termes par un point-virgule. Un PDF CMIL peut aussi être "
                       "glissé directement sur la fenêtre pour l'importer.")
        intro.setWordWrap(True)
        intro.setObjectName("SousTitrePage")
        self.zone.addWidget(intro)
        grille = QGridLayout()
        grille.setHorizontalSpacing(16)
        grille.setVerticalSpacing(8)
        for i, (touche, action) in enumerate(self.RACCOURCIS):
            k = QLabel(touche)
            k.setAlignment(Qt.AlignCenter)
            k.setStyleSheet(f"background: {T.FOND}; border: 1px solid {T.BORDURE_FORTE}; border-bottom-width: 2px; "
                            f"border-radius: 6px; padding: 3px 10px; font-family: '{T.POLICE_MONO}'; font-size: 9pt;")
            grille.addWidget(k, i, 0)
            grille.addWidget(QLabel(action), i, 1)
        grille.setColumnStretch(1, 1)
        self.zone.addLayout(grille)
        ok = bouton("Fermer", variant="secondaire")
        ok.clicked.connect(self.accept)
        self.boutons.addWidget(ok)


class PageACL(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.service = fenetre.service
        self.setObjectName("Page")
        self.setAcceptDrops(True)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 30, 36, 28)
        lay.setSpacing(18)

        self.entete = EnTetePage("Base ACL", "", "base", "acl")
        b_hist = bouton("Historique des imports", "horloge", "secondaire")
        b_hist.clicked.connect(lambda: DialogueHistorique(self).exec_())
        b_aide = bouton("", "aide", "icone", tooltip="Aide et raccourcis clavier")
        b_aide.clicked.connect(lambda: DialogueAide(self).exec_())
        self.b_import = bouton("Importer un PDF CMIL", "importer", "primaire", raccourci="Ctrl+I")
        self.b_import.clicked.connect(self.importer_pdf)
        self.entete.ajouter(b_aide)
        self.entete.ajouter(b_hist)
        self.entete.ajouter(self.b_import)
        lay.addWidget(self.entete)

        barre = QHBoxLayout()
        barre.setSpacing(12)
        self.recherche = ChampRecherche("Nom, classe ou login (plusieurs termes : séparez par ;)")
        self.recherche.textChanged.connect(lambda: self.minuteur.start(140))
        barre.addWidget(self.recherche, 1)
        self.filtre = Segments(["Tous", "Élèves", "Enseignants", "Personnels"])
        self.filtre.change.connect(lambda _i: self.filtrer())
        barre.addWidget(self.filtre)
        lay.addLayout(barre)

        corps = QHBoxLayout()
        corps.setSpacing(20)
        colonne = QVBoxLayout()
        colonne.setSpacing(8)
        self.table = configurer_table(QTableWidget(), ["Nom Prénom", "Type", "Classe", "Login ACL", "Mot de passe"],
                                      etirer=(0, 4), cle="acl")
        self.table.setSelectionMode(QTableWidget.ExtendedSelection)
        self.table.setSortingEnabled(True)
        self.table.itemSelectionChanged.connect(self.maj_selection)
        self.table.doubleClicked.connect(lambda _i: self.plein_ecran())
        colonne.addWidget(self.table, 1)
        self.vide = EtatVide("base", "Aucun compte", "Importez un PDF CMIL pour remplir la base.")
        self.vide.hide()
        colonne.addWidget(self.vide, 1)
        self.stats = libelle("", "Discret")
        colonne.addWidget(self.stats)
        corps.addLayout(colonne, 1)
        corps.addWidget(self._panneau())
        lay.addLayout(corps, 1)

        self.minuteur = QTimer(self)
        self.minuteur.setSingleShot(True)
        self.minuteur.timeout.connect(self.filtrer)

        QShortcut(QKeySequence("Ctrl+I"), self).activated.connect(self.importer_pdf)
        QShortcut(QKeySequence("Ctrl+E"), self).activated.connect(lambda: self.menu_formats("export"))
        QShortcut(QKeySequence("Ctrl+Shift+E"), self).activated.connect(lambda: self.exporter_csv(False))
        QShortcut(QKeySequence("Ctrl+D"), self).activated.connect(self.ouvrir_fiche)
        # Limités au tableau : Ctrl+C / Ctrl+A restent normaux dans la recherche
        QShortcut(QKeySequence("Ctrl+C"), self.table, context=Qt.WidgetShortcut).activated.connect(self.copier)
        QShortcut(QKeySequence("Ctrl+A"), self.table, context=Qt.WidgetShortcut).activated.connect(self.table.selectAll)
        QShortcut(QKeySequence(Qt.Key_Delete), self.table, context=Qt.WidgetShortcut).activated.connect(self.supprimer)
        QShortcut(QKeySequence(Qt.Key_Return), self.table, context=Qt.WidgetShortcut).activated.connect(self.plein_ecran)

        self.service.comptes_changes.connect(self.filtrer)

    # ------------------------------------------------------------------
    def _panneau(self):
        defil = QScrollArea()
        defil.setWidgetResizable(True)
        defil.setFrameShape(QFrame.NoFrame)
        defil.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        defil.setFixedWidth(340)
        panneau = QWidget()
        defil.setWidget(panneau)
        v = QVBoxLayout(panneau)
        v.setContentsMargins(0, 0, 8, 0)
        v.setSpacing(14)

        self.carte_sel = Carte("Sélection", "Aucun compte sélectionné", "utilisateur", T.BLEU, espacement=8)
        self.actions_sel = []

        def action(texte, icone, slot, raccourci=None, variant="secondaire"):
            b = bouton(texte, icone, variant, raccourci=raccourci)
            b.setStyleSheet("text-align: left; padding-left: 12px;")
            b.clicked.connect(slot)
            self.actions_sel.append(b)
            return b

        self.carte_sel.corps.addWidget(action("Plein écran", "plein_ecran", self.plein_ecran, "Entrée"))
        self.carte_sel.corps.addWidget(action("Copier", "copier", self.copier, "Ctrl+C"))
        self.carte_sel.corps.addWidget(action("Fiche utilisateur", "fiche", self.ouvrir_fiche, "Ctrl+D"))
        self.carte_sel.corps.addWidget(action("Attestation", "attestation", self.attestation))
        v.addWidget(self.carte_sel)

        carte_ed = Carte("Imprimer ou exporter", "Pour les comptes sélectionnés", "imprimer", T.BLEU, espacement=6)
        for titre, icone, fn in (("Fiches CMIL d'origine", "pdf", self.fiches),
                                 ("Tableau récapitulatif", "tableau", self.tableau),
                                 ("Pense-bêtes", "etiquette", self.pense_betes)):
            ligne = QHBoxLayout()
            ligne.setSpacing(4)
            ic = QLabel()
            ic.setPixmap(icons.pixmap(icone, T.TEXTE_PALE, 16))
            ligne.addWidget(ic)
            ligne.addSpacing(4)
            ligne.addWidget(QLabel(titre), 1)
            bi = bouton("", "imprimer", "icone", tooltip=f"Imprimer : {titre.lower()}")
            bi.clicked.connect(lambda _c, f=fn: f("print"))
            be = bouton("", "exporter", "icone", tooltip=f"Exporter en PDF : {titre.lower()}")
            be.clicked.connect(lambda _c, f=fn: f("export"))
            self.actions_sel += [bi, be]
            ligne.addWidget(bi)
            ligne.addWidget(be)
            carte_ed.corps.addLayout(ligne)
        carte_ed.corps.addWidget(separateur())
        bcsv = bouton("Exporter en CSV", "csv", "fantome")
        bcsv.setStyleSheet("text-align: left; padding-left: 4px;")
        bcsv.setToolTip("Ouvre un fichier temporaire, supprimé au bout de 12 h")
        bcsv.clicked.connect(lambda: self.menu_csv(False, bcsv))
        self.actions_sel.append(bcsv)
        carte_ed.corps.addWidget(bcsv)
        v.addWidget(carte_ed)

        carte_adm = Carte("Administration", None, "bouclier", T.TEXTE_DOUX, espacement=8)
        bsauv = bouton("Sauvegarde CSV complète", "base", "secondaire")
        bsauv.setStyleSheet("text-align: left; padding-left: 12px;")
        bsauv.setToolTip("Toute la base en clair : fichier temporaire, ou copie à conserver en lieu sûr")
        bsauv.clicked.connect(lambda: self.menu_csv(True, bsauv))
        carte_adm.corps.addWidget(bsauv)
        bnet = bouton("Nettoyer la base", "corbeille", "secondaire")
        bnet.setStyleSheet("text-align: left; padding-left: 12px;")
        bnet.setToolTip("Comptes absents des imports depuis la rentrée et archives CMIL inutiles")
        bnet.clicked.connect(self.nettoyer)
        carte_adm.corps.addWidget(bnet)
        self.b_suppr = bouton("Supprimer la sélection", "corbeille", "danger", raccourci="Suppr")
        self.b_suppr.setStyleSheet("text-align: left; padding-left: 12px;")
        self.b_suppr.clicked.connect(self.supprimer)
        self.actions_sel.append(self.b_suppr)
        carte_adm.corps.addWidget(self.b_suppr)
        v.addWidget(carte_adm)
        v.addStretch()
        return defil

    # ---- raccourcis communs (Ctrl+F, Ctrl+P, Ctrl+N), appelés par la fenêtre ----
    def focus_recherche(self):
        self.recherche.setFocus()
        self.recherche.selectAll()

    def imprimer(self):
        self.menu_formats("print")

    def nouveau(self):
        self.importer_pdf()

    # ------------------------------------------------------------------
    def actualiser(self):
        self.filtrer()

    def filtrer(self):
        termes = [t.strip() for t in core.normaliser_nom(self.recherche.text()).split(";") if t.strip()]
        type_voulu = TYPES[max(self.filtre.index(), 0)]
        comptes = self.service.comptes
        compte_type = {t: sum(1 for c in comptes if c.get("type") == t) for t in TYPES[1:]}
        self.filtre.renommer(0, f"Tous  {len(comptes)}")
        for i, t in enumerate(TYPES[1:], 1):
            self.filtre.renommer(i, f"{['Élèves', 'Enseignants', 'Personnels'][i - 1]}  {compte_type[t]}")

        self.table.setUpdatesEnabled(False)
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        police_mono = QFont(T.POLICE_MONO, 10)
        police_mdp = QFont(T.POLICE_MONO, 10)
        police_mdp.setBold(True)
        n = 0
        for c in comptes:
            if type_voulu != "Tous" and c.get("type") != type_voulu:
                continue
            if termes:
                cible = " ".join(core.normaliser_nom(c.get(k, "")) for k in ("nom", "classe", "login"))
                if not any(t in cible for t in termes):
                    continue
            r = self.table.rowCount()
            self.table.insertRow(r)
            it_nom = QTableWidgetItem(c.get("nom", ""))
            it_nom.setData(Qt.UserRole, c)
            f = it_nom.font()
            f.setWeight(QFont.DemiBold)
            it_nom.setFont(f)
            self.table.setItem(r, 0, it_nom)
            it_type = QTableWidgetItem(c.get("type", ""))
            it_type.setForeground(QColor(COULEUR_TYPE.get(c.get("type"), T.TEXTE_DOUX)))
            self.table.setItem(r, 1, it_type)
            self.table.setItem(r, 2, QTableWidgetItem(c.get("classe", "")))
            it_log = QTableWidgetItem(c.get("login", ""))
            it_log.setFont(police_mono)
            it_log.setForeground(QColor(T.BLEU))
            self.table.setItem(r, 3, it_log)
            mdp = c.get("mdp", "")
            it_mdp = QTableWidgetItem(mdp or "personnalisé")
            if mdp:
                it_mdp.setFont(police_mdp)
                it_mdp.setForeground(QColor(T.ROUGE))
            else:
                fi = it_mdp.font()
                fi.setItalic(True)
                it_mdp.setFont(fi)
                it_mdp.setForeground(QColor(T.TEXTE_PALE))
            self.table.setItem(r, 4, it_mdp)
            n += 1
        self.table.setSortingEnabled(True)
        self.table.setUpdatesEnabled(True)

        vide = not comptes
        self.table.setVisible(not vide)
        self.vide.setVisible(vide)
        self.entete.sous_titre.setText(f"{len(comptes)} comptes réseau, chiffrés sur ce poste" if comptes else "Base vide")
        self.stats.setText(core.nb(n, "compte affiché", "comptes affichés") if termes or type_voulu != "Tous" else "")
        self.maj_selection()

    def selection(self):
        lignes = sorted({i.row() for i in self.table.selectedItems()})
        return [self.table.item(r, 0).data(Qt.UserRole) for r in lignes]

    def maj_selection(self):
        sel = self.selection()
        n = len(sel)
        texte = "Aucun compte sélectionné" if not n else (sel[0]["nom"] if n == 1 else f"{n} comptes sélectionnés")
        self.carte_sel.label_sous_titre.setText(texte)
        for b in self.actions_sel:
            b.setEnabled(bool(n))

    # ------------------------------------------------------------------
    @staticmethod
    def pdf_glisse(evenement):
        """Chemin du PDF glissé (un seul fichier .pdf), sinon None."""
        urls = evenement.mimeData().urls() if evenement.mimeData().hasUrls() else []
        if len(urls) == 1 and urls[0].isLocalFile() and urls[0].toLocalFile().lower().endswith(".pdf"):
            return urls[0].toLocalFile()
        return None

    def dragEnterEvent(self, e):
        if self.pdf_glisse(e):
            e.acceptProposedAction()

    def dropEvent(self, e):
        fichier = self.pdf_glisse(e)
        if fichier:
            e.acceptProposedAction()
            QTimer.singleShot(0, lambda: self.importer_pdf(fichier))

    def importer_pdf(self, fichier=None):
        if not self.service.est_deverrouillee():
            toast(self, "Déverrouillez d'abord la base pour importer", "info")
            return
        if not fichier:
            fichier, _ = QFileDialog.getOpenFileName(self, "Importer un PDF CMIL", "", "Fichiers PDF (*.pdf)")
        if not fichier:
            return
        self.b_import.setEnabled(False)
        self.b_import.setText("Analyse en cours…")
        from PyQt5.QtWidgets import QApplication
        QApplication.processEvents()
        try:
            core.assurer_dossier(core.P.archives)
            nom_archive = f"{datetime.now():%Y%m%d_%H%M%S}_{os.path.basename(fichier)}"
            chemin_archive = os.path.join(core.P.archives, nom_archive)
            shutil.copy(fichier, chemin_archive)
            with fitz.open(chemin_archive) as doc:
                nouveaux = core.analyser_pdf_cmil(doc, nom_archive)
            if not any(c["login"] for c in nouveaux):
                os.remove(chemin_archive)
                erreur(self, "Aucun compte reconnu", "Ce PDF ne contient aucun compte CMIL lisible. "
                                                     "Vérifiez qu'il s'agit bien d'un export des identifiants Grand Est.")
                return
            self.b_import.setText("Importer un PDF CMIL")
            diff = core.comparer_import(self.service.coffre.lire(), nouveaux)
            dlg = DialogueImport(self, os.path.basename(fichier), diff)
            if not dlg.exec_():
                os.remove(chemin_archive)
                toast(self, "Import annulé : la base n'a pas été modifiée", "info")
                return
            absents = [c["login"] for c in dlg.a_supprimer()]
            ajouts, maj, _ignores = self.service.fusionner(nouveaux)
            supprimes = self.service.supprimer(absents) if absents else 0
            if absents:
                core.journaliser("Import CMIL : suppression des absents", dlg.a_supprimer())
            try:
                core.enregistrer_import(os.path.basename(fichier), nom_archive, ajouts, maj)
            except OSError:
                pass
            msg = f"Import terminé : {core.nb(ajouts, 'ajout')}, {core.nb(maj, 'mise à jour', 'mises à jour')}"
            if supprimes:
                msg += f", {core.nb(supprimes, 'suppression')}"
            toast(self, msg)
        except Exception as e:
            erreur(self, "Import impossible", str(e))
        finally:
            self.b_import.setEnabled(True)
            self.b_import.setText("Importer un PDF CMIL")

    def nettoyer(self):
        if not self.service.est_deverrouillee():
            return
        dlg = DialogueNettoyage(self, self.service.coffre.lire())
        if not dlg.exec_():
            return
        cibles = dlg.a_supprimer()
        if cibles and not confirmer(self, "Supprimer ces comptes ?",
                                    f"{core.nb(len(cibles), 'compte sera supprimé', 'comptes seront supprimés')} de la base. "
                                    "Une copie de la base actuelle est conservée dans Sauvegardes_Base.", "Supprimer", danger=True):
            return
        try:
            n = self.service.supprimer([c["login"] for c in cibles]) if cibles else 0
            if cibles:
                core.journaliser("Nettoyage de la base", cibles)
            n_arch = 0
            if dlg.archives.isChecked():
                for chemin in core.archives_orphelines(self.service.comptes):
                    try:
                        os.remove(chemin)
                        n_arch += 1
                    except OSError:
                        pass
            toast(self, f"Nettoyage : {core.nb(n, 'compte supprimé', 'comptes supprimés')}, "
                        f"{core.nb(n_arch, 'archive supprimée', 'archives supprimées')}")
        except Exception as e:
            erreur(self, "Nettoyage impossible", str(e))

    def copier(self):
        sel = self.selection()
        if not sel:
            return
        texte = "\n".join(f"{c['nom']} | Login : {c['login']} | Mot de passe : {c['mdp'] or '(personnalisé)'}" for c in sel)
        copier_temporairement(texte)
        core.journaliser("Copie des identifiants", sel)
        toast(self, f"{core.nb(len(sel), 'compte copié', 'comptes copiés')}, presse-papier effacé dans 60 s")

    def plein_ecran(self):
        sel = self.selection()
        if sel:
            core.journaliser("Affichage plein écran", sel[:1])
            AffichagePleinEcran(self, sel[0]).exec_()

    def ouvrir_fiche(self):
        sel = self.selection()
        if sel:
            self.fenetre.ouvrir_fiche(sel[0]["nom"])

    def attestation(self):
        sel = self.selection()
        if sel:
            self.fenetre.ouvrir_attestation(sel[0], "Perte ou oubli du mot de passe")

    def supprimer(self):
        sel = [dict(c) for c in self.selection()]
        if not sel:
            return
        try:
            n = self.service.supprimer([c["login"] for c in sel])
        except Exception as e:
            erreur(self, "Suppression impossible", str(e))
            return
        core.journaliser("Suppression", sel)

        def annuler():
            try:
                remis = self.service.restaurer(sel)
                core.journaliser("Suppression annulée", sel)
                toast(self, core.nb(remis, "compte restauré", "comptes restaurés"))
            except Exception as e:
                erreur(self, "Restauration impossible", str(e))
        texte = f"{sel[0]['nom']} supprimé" if n == 1 else core.nb(n, "compte supprimé", "comptes supprimés")
        toast_annulable(self, texte, annuler)

    def menu_formats(self, mode):
        if not self.selection():
            return
        menu = QMenu(self)
        menu.setStyleSheet(style_menu())
        for titre, icone, fn in (("Fiches CMIL d'origine", "pdf", self.fiches), ("Tableau récapitulatif", "tableau", self.tableau),
                                 ("Pense-bêtes", "etiquette", self.pense_betes)):
            a = menu.addAction(icons.icone(icone, T.TEXTE_DOUX), titre)
            a.triggered.connect(lambda _c, f=fn: f(mode))
        menu.exec_(QCursor.pos())

    def _destination(self, mode, nom_defaut, n):
        if mode == "print":
            return core.fichier_impression(f"{nom_defaut}_{n}.pdf")
        chemin, _ = QFileDialog.getSaveFileName(self, "Exporter en PDF", f"{nom_defaut}.pdf", "PDF (*.pdf)")
        return chemin

    def fiches(self, mode):
        sel = self.selection()
        if not sel:
            return
        chemin = self._destination(mode, "Fiches_CMIL", len(sel))
        if not chemin:
            return
        try:
            n = pdf.fiches_cmil(sel, chemin)
        except Exception as e:
            erreur(self, "Édition impossible", str(e))
            return
        if not n:
            erreur(self, "Aucune fiche trouvée", "Les PDF CMIL d'origine de ces comptes ne sont pas dans le dossier « Archives_CMIL ».")
            return
        if n < len(sel):
            toast(self, core.nb(len(sel) - n, "fiche introuvable", "fiches introuvables") + " dans les archives", "info")
        core.journaliser("Fiches CMIL " + ("imprimées" if mode == "print" else "exportées"), sel)
        core.ouvrir_fichier(chemin)

    def tableau(self, mode):
        sel = self.selection()
        chemin = sel and self._destination(mode, "Tableau_recapitulatif", len(sel))
        if chemin:
            core.journaliser("Tableau récapitulatif " + ("imprimé" if mode == "print" else "exporté"), sel)
            core.ouvrir_fichier(pdf.tableau_recapitulatif(sel, chemin))

    def pense_betes(self, mode):
        sel = self.selection()
        chemin = sel and self._destination(mode, "Pense_betes", len(sel))
        if chemin:
            core.journaliser("Pense-bêtes " + ("imprimés" if mode == "print" else "exportés"), sel)
            core.ouvrir_fichier(pdf.pense_betes(sel, chemin))

    def menu_csv(self, tout, ancre):
        if not (self.service.comptes if tout else self.selection()):
            return
        menu = QMenu(self)
        menu.setStyleSheet(style_menu())
        a = menu.addAction(icons.icone("lien_externe", T.TEXTE_DOUX), "Ouvrir (fichier temporaire, supprimé au bout de 12 h)")
        a.triggered.connect(lambda: self.exporter_csv(tout))
        a = menu.addAction(icons.icone("exporter", T.TEXTE_DOUX), "Enregistrer une copie…")
        a.triggered.connect(lambda: self.exporter_csv(tout, copie=True))
        menu.exec_(ancre.mapToGlobal(ancre.rect().bottomLeft()))

    def exporter_csv(self, tout, copie=False):
        """Par défaut : CSV temporaire ouvert dans le tableur, purgé au bout de 12 h. Copie permanente sur demande."""
        comptes = self.service.comptes if tout else self.selection()
        if not comptes:
            return
        defaut = f"Sauvegarde_Base_{datetime.now():%Y%m%d}.csv" if tout else "Selection_identifiants.csv"
        if copie:
            if not confirmer(self, "Copie en clair", "Ce fichier contiendra les mots de passe en clair et ne sera pas "
                             "supprimé automatiquement. Rangez-le dans un dossier protégé, puis supprimez-le dès qu'il "
                             "n'est plus utile.", "Continuer", danger=True):
                return
            chemin, _ = QFileDialog.getSaveFileName(self, "Enregistrer une copie CSV", defaut, "Fichiers CSV (*.csv)")
            if not chemin:
                return
        else:
            chemin = core.fichier_impression(defaut)
        try:
            with open(chemin, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["Nom Prénom", "Type", "Classe", "Login ACL", "Mot de passe"])
                for c in comptes:
                    w.writerow([c.get("nom"), c.get("type"), c.get("classe"), c.get("login"), c.get("mdp")])
        except OSError as e:
            erreur(self, "Export impossible", str(e))
            return
        action = ("Sauvegarde CSV complète" if tout else "Export CSV") + (" (copie enregistrée)" if copie else " (temporaire)")
        core.journaliser(action, comptes)
        if copie:
            toast(self, core.nb(len(comptes), "compte exporté", "comptes exportés") + " : mots de passe en clair", "info")
            core.montrer_dans_explorateur(chemin)
        else:
            toast(self, "CSV temporaire ouvert : il sera supprimé au bout de 12 h", "info")
            core.ouvrir_fichier(chemin)
