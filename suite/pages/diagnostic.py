"""Diagnostic matériel du poste."""
import socket
import uuid
import platform
import re
from datetime import datetime

import psutil

import os

from PyQt5.QtCore import Qt, QTimer, QRectF, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QApplication, QScrollArea, QFrame,
                             QStackedWidget)

from .. import core, theme as T, icons, pdf
from ..reseau import TestsReseau
from ..widgets import Carte, EnTetePage, EtatVide, bouton, toast, erreur


class LectureMateriel(QThread):
    """Interrogation WMI (lente : plusieurs secondes) hors du fil de l'interface."""
    fini = pyqtSignal(dict)

    def run(self):
        # COM est initialisé pour ce fil sans CoUninitialize : le module wmi garde des objets
        # en cache, et les libérer après la fermeture de COM afficherait des erreurs à la sortie.
        try:
            import pythoncom
            pythoncom.CoInitialize()
        except Exception:
            pass
        self.fini.emit(self.lire())

    @staticmethod
    def lire():
        res = {}
        try:
            import wmi
            w = wmi.WMI()
            try:
                cs = w.Win32_ComputerSystem()[0]
                res["modele"] = f"{cs.Manufacturer} {cs.Model}".strip()
            except Exception:
                pass
            try:
                for a in w.Win32_NetworkAdapterConfiguration(IPEnabled=True):
                    if a.DefaultIPGateway:
                        res["passerelle"] = a.DefaultIPGateway[0]
                        break
            except Exception:
                pass
            try:
                cpu = w.Win32_Processor()[0]
                res["cpu"] = nettoyer_cpu(cpu.Name)
                res["coeurs"] = f"{cpu.NumberOfCores} cœurs, {cpu.NumberOfLogicalProcessors} threads"
            except Exception:
                pass
            try:
                res["gpu"] = w.Win32_VideoController()[0].Name.strip().replace("(R)", "").replace("(TM)", "")
            except Exception:
                pass
            try:
                ld = w.query("SELECT * FROM Win32_LogicalDisk WHERE DeviceID='C:'")[0]
                for part in ld.associators("Win32_LogicalDiskToPartition"):
                    for disk in part.associators("Win32_DiskDriveToDiskPartition"):
                        res["disque"] = PageDiagnostic.type_disque(wmi, disk)
            except Exception:
                pass
        except Exception:
            pass
        return res


class LigneTest(QWidget):
    """Une ligne de test réseau : pastille d'état, nom, détail."""

    def __init__(self, titre):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(12)
        self.icone = QLabel()
        self.icone.setFixedWidth(20)
        lay.addWidget(self.icone)
        t = QLabel(titre)
        t.setStyleSheet("font-weight: 600;")
        t.setFixedWidth(220)
        lay.addWidget(t)
        self.detail = QLabel()
        self.detail.setStyleSheet(f"color: {T.TEXTE_DOUX};")
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.detail, 1)
        self.ok = None
        self.definir("attente", "")

    def definir(self, ok, detail):
        self.ok = ok
        icone, couleur = {True: ("valider", T.VERT), False: ("alerte", T.ROUGE), None: ("info", T.TEXTE_PALE),
                          "attente": ("horloge", T.TEXTE_PALE)}[ok]
        self.icone.setPixmap(icons.pixmap(icone, couleur, 18))
        self.detail.setText(detail if ok != "attente" else "En cours…")
        self.etat = {True: "OK", False: "Échec", None: "Non testé", "attente": ""}[ok]


def ip_locale():
    """IP de l'interface réellement utilisée pour sortir (aucun paquet envoyé)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def nettoyer_cpu(nom):
    nom = nom.replace("(R)", "").replace("(TM)", "").replace(" CPU", "")
    return re.sub(r"^\d+(th|st|nd|rd)\s+Gen\s+", "", nom).strip()


class Jauge(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(92, 92)
        self.valeur, self.couleur, self.texte = 0, QColor(T.BLEU), "–"

    def definir(self, valeur, couleur, texte=None):
        self.valeur = min(max(valeur, 0), 100)
        self.couleur = QColor(couleur)
        self.texte = texte or f"{int(round(self.valeur))} %"
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(7, 7, self.width() - 14, self.height() - 14)
        fond = QPen(QColor(T.NEUTRE), 7)
        fond.setCapStyle(Qt.RoundCap)
        p.setPen(fond)
        p.drawArc(r, 0, 360 * 16)
        avant = QPen(self.couleur, 7)
        avant.setCapStyle(Qt.RoundCap)
        p.setPen(avant)
        p.drawArc(r, 90 * 16, int(-self.valeur * 3.6 * 16))
        p.setPen(QColor(T.TEXTE))
        f = QFont(T.POLICE, 11)
        f.setBold(True)
        p.setFont(f)
        p.drawText(self.rect(), Qt.AlignCenter, self.texte)


class CarteInfo(Carte):
    def __init__(self, titre, icone, jauge=False):
        super().__init__(titre, None, icone, T.MODULES["diagnostic"]["couleur"], espacement=10)
        self.setMinimumHeight(170)
        corps = QHBoxLayout()
        corps.setSpacing(16)
        self.lignes = QVBoxLayout()
        self.lignes.setSpacing(8)
        corps.addLayout(self.lignes, 1)
        self.jauge = Jauge() if jauge else None
        if self.jauge:
            corps.addWidget(self.jauge, 0, Qt.AlignVCenter)
        self.corps.addLayout(corps)
        self.corps.addStretch()

    def ligne(self, cle):
        h = QHBoxLayout()
        k = QLabel(cle)
        k.setStyleSheet(f"color: {T.TEXTE_DOUX};")
        v = QLabel("–")
        v.setStyleSheet("font-weight: 600;")
        v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        v.setWordWrap(True)
        v.setTextInteractionFlags(Qt.TextSelectableByMouse)
        h.addWidget(k)
        h.addWidget(v, 1)
        self.lignes.addLayout(h)
        return v


class PageDiagnostic(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.setObjectName("Page")
        self.lance = False
        self.lecture = None
        externe = QVBoxLayout(self)
        externe.setContentsMargins(0, 0, 0, 0)
        self.pile = QStackedWidget()
        externe.addWidget(self.pile)

        # Avant le lancement : rien n'est mesuré, ouvrir la page par erreur ne coûte rien
        intro = QWidget()
        li = QVBoxLayout(intro)
        li.setContentsMargins(36, 30, 36, 28)
        li.setSpacing(20)
        li.addWidget(EnTetePage("Diagnostic PC", "Matériel, système et réseau de ce poste", "diagnostic", "diagnostic"))
        self.b_lancer = bouton("Lancer le diagnostic", "diagnostic", "primaire")
        self.b_lancer.setMinimumHeight(40)
        self.b_lancer.clicked.connect(self.lancer)
        li.addWidget(EtatVide("diagnostic", "Diagnostic de ce poste",
                              "Lit le modèle, le processeur, la mémoire et le disque, puis teste le réseau "
                              "jusqu'au portail et au dossier des données. Comptez quelques secondes.",
                              self.b_lancer), 1)
        self.pile.addWidget(intro)

        defil = QScrollArea()
        defil.setWidgetResizable(True)
        defil.setFrameShape(QFrame.NoFrame)
        self.pile.addWidget(defil)
        contenu = QWidget()
        defil.setWidget(contenu)
        lay = QVBoxLayout(contenu)
        lay.setContentsMargins(36, 30, 36, 28)
        lay.setSpacing(20)
        self.entete = EnTetePage("Diagnostic PC", "Mesures de ce poste, actualisées chaque seconde", "diagnostic", "diagnostic")
        self.b_relancer = bouton("Relancer", "rafraichir", "secondaire", tooltip="Relire le matériel et refaire les tests (F5)")
        self.b_relancer.clicked.connect(self.lancer)
        self.entete.ajouter(self.b_relancer)
        self.b_copier = bouton("Copier", "copier", "secondaire", tooltip="Copier le rapport texte")
        self.b_copier.clicked.connect(self.copier_rapport)
        self.entete.ajouter(self.b_copier)
        self.b_pdf = bouton("Rapport PDF", "pdf", "primaire", tooltip="Enregistrer et ouvrir le rapport complet en PDF")
        self.b_pdf.clicked.connect(self.rapport_pdf)
        self.entete.ajouter(self.b_pdf)
        lay.addWidget(self.entete)

        g = QGridLayout()
        g.setSpacing(16)
        self.c_sys = CarteInfo("Poste et système", "diagnostic")
        self.v_host = self.c_sys.ligne("Nom du poste")
        self.v_modele = self.c_sys.ligne("Modèle")
        self.v_os = self.c_sys.ligne("Système")
        self.v_uptime = self.c_sys.ligne("Allumé depuis")
        self.c_net = CarteInfo("Réseau local", "reseau")
        self.v_ip = self.c_net.ligne("Adresse IP")
        self.v_gw = self.c_net.ligne("Passerelle")
        self.v_mac = self.c_net.ligne("Adresse MAC")
        self.c_cpu = CarteInfo("Processeur et carte graphique", "cpu", True)
        self.v_cpu = self.c_cpu.ligne("Processeur")
        self.v_gpu = self.c_cpu.ligne("Carte graphique")
        self.v_coeurs = self.c_cpu.ligne("Cœurs")
        self.c_ram = CarteInfo("Mémoire vive", "memoire", True)
        self.v_ram_tot = self.c_ram.ligne("Capacité")
        self.v_ram_use = self.c_ram.ligne("Utilisée")
        self.c_disk = CarteInfo("Stockage (C:)", "disque", True)
        self.v_disk_type = self.c_disk.ligne("Type")
        self.v_disk_use = self.c_disk.ligne("Utilisé")
        self.v_disk_free = self.c_disk.ligne("Libre")
        self.c_batt = CarteInfo("Alimentation", "batterie", True)
        self.v_batt = self.c_batt.ligne("État")
        self.v_batt_pct = self.c_batt.ligne("Niveau")
        for i, c in enumerate((self.c_sys, self.c_net, self.c_cpu, self.c_ram, self.c_disk, self.c_batt)):
            g.addWidget(c, i // 2, i % 2)
        lay.addLayout(g)

        self.c_tests = Carte("Tests réseau", "Du câble jusqu'à Internet, puis le portail et le dossier des données", "reseau",
                             T.MODULES["diagnostic"]["couleur"], espacement=4)
        self.b_tests = bouton("Relancer", "rafraichir", "secondaire")
        self.b_tests.clicked.connect(self.lancer_tests)
        self.c_tests.ajouter_action(self.b_tests)
        self.lignes_tests = {}
        for cle, titre in TestsReseau.TESTS:
            self.lignes_tests[cle] = LigneTest(titre)
            self.c_tests.corps.addWidget(self.lignes_tests[cle])
        lay.addWidget(self.c_tests)
        lay.addStretch()
        self.fil = None

        self.minuteur = QTimer(self)
        self.minuteur.timeout.connect(self.mesurer)
        self.disk_tot = 0.0
        self.ram_tot = psutil.virtual_memory().total / 1024 ** 3

    # Mesures uniquement quand le diagnostic a été lancé et que la page est visible
    def showEvent(self, e):
        super().showEvent(e)
        if self.lance:
            self.mesurer()
            self.minuteur.start(1000)

    def lancer(self):
        """Bouton « Lancer le diagnostic » (ou « Relancer ») : lecture du matériel en arrière-plan, puis tests réseau."""
        if self.lecture and self.lecture.isRunning():
            return
        self.lance = True
        self.pile.setCurrentIndex(1)
        self.charger_statique()
        self.mesurer()
        self.minuteur.start(1000)

    def lancer_tests(self):
        if self.fil and self.fil.isRunning():
            return
        for l in self.lignes_tests.values():
            l.definir("attente", "")
        gw = self.v_gw.text()
        self.fil = TestsReseau(gw if re.match(r"^\d+\.\d+\.\d+\.\d+$", gw) else None,
                               core.charger_config().get("url_portail", ""), self)
        self.fil.resultat.connect(lambda cle, ok, detail: self.lignes_tests[cle].definir(ok, detail))
        self.fil.finished.connect(self._maj_boutons)
        self.fil.start()
        self._maj_boutons()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.minuteur.stop()

    def charger_statique(self):
        self.hostname = socket.gethostname()
        self.v_host.setText(self.hostname)
        self.os_nom = f"{platform.system()} {platform.release()}"
        self.v_os.setText(self.os_nom)
        mac = f"{uuid.getnode():012X}"
        self.mac = "-".join(mac[i:i + 2] for i in range(0, 12, 2))
        self.v_mac.setText(self.mac)
        self.v_ram_tot.setText(f"{self.ram_tot:.1f} Go")
        for v in (self.v_modele, self.v_gw, self.v_gpu, self.v_disk_type, self.v_cpu, self.v_coeurs):
            v.setText("Lecture…")
        for l in self.lignes_tests.values():
            l.definir("attente", "")
        self.lecture = LectureMateriel(self)
        self.lecture.fini.connect(self._materiel_lu)
        self._maj_boutons()
        self.lecture.start()

    def _materiel_lu(self, res):
        self.v_modele.setText(res.get("modele") or "PC générique")
        self.v_gw.setText(res.get("passerelle") or "Inconnue")
        self.v_cpu.setText(res.get("cpu") or platform.processor() or "Inconnu")
        self.v_coeurs.setText(res.get("coeurs") or f"{psutil.cpu_count(logical=False) or '?'} cœurs, "
                                                   f"{psutil.cpu_count() or '?'} threads")
        self.v_gpu.setText(res.get("gpu") or "Non détectée")
        self.v_disk_type.setText(res.get("disque") or "Type inconnu")
        self._maj_boutons()
        self.lancer_tests()

    def _maj_boutons(self):
        occupe = bool((self.lecture and self.lecture.isRunning()) or (self.fil and self.fil.isRunning()))
        self.b_relancer.setEnabled(not occupe)
        self.b_tests.setEnabled(not occupe)

    @staticmethod
    def type_disque(wmi, disk):
        modele = (disk.Model or "").strip()
        try:
            stockage = wmi.WMI(namespace="root\\Microsoft\\Windows\\Storage")
            for pd in stockage.MSFT_PhysicalDisk():
                if int(pd.DeviceId) == int(disk.Index):
                    bus = " NVMe" if int(pd.BusType or 0) == 17 else ""
                    if int(pd.MediaType or 0) == 4:
                        return f"SSD{bus}, {modele}" if modele else f"SSD{bus}"
                    if int(pd.MediaType or 0) == 3:
                        return f"Disque dur, {modele}" if modele else "Disque dur"
        except Exception:
            pass
        return modele or "Type inconnu"

    @staticmethod
    def couleur(pct, inverse=False):
        if inverse:
            return T.ROUGE if pct < 20 else (T.AMBRE if pct < 40 else T.VERT)
        return T.ROUGE if pct > 90 else (T.AMBRE if pct > 75 else T.BLEU)

    def mesurer(self):
        try:
            up = datetime.now() - datetime.fromtimestamp(psutil.boot_time())
            h, reste = divmod(up.seconds, 3600)
            self.v_uptime.setText(f"{up.days} j {h} h {reste // 60} min" if up.days else f"{h} h {reste // 60} min")
        except Exception:
            self.v_uptime.setText("Inconnu")
        self.v_ip.setText(ip_locale() or "Non connecté")
        cpu = psutil.cpu_percent()
        self.c_cpu.jauge.definir(cpu, self.couleur(cpu))
        ram = psutil.virtual_memory()
        self.v_ram_use.setText(f"{ram.used / 1024 ** 3:.1f} Go")
        self.c_ram.jauge.definir(ram.percent, self.couleur(ram.percent))
        try:
            d = psutil.disk_usage("C:\\")
            self.disk_tot = d.total / 1024 ** 3
            self.v_disk_use.setText(f"{d.used / 1024 ** 3:.1f} Go sur {self.disk_tot:.0f} Go")
            self.v_disk_free.setText(f"{d.free / 1024 ** 3:.1f} Go ({100 - d.percent:.0f} %)")
            self.c_disk.jauge.definir(d.percent, self.couleur(d.percent))
        except Exception:
            pass
        b = psutil.sensors_battery()
        if b:
            self.v_batt.setText("Sur secteur, en charge" if b.power_plugged else "Sur batterie")
            self.v_batt_pct.setText(f"{b.percent:.0f} %")
            self.c_batt.jauge.definir(b.percent, self.couleur(b.percent, True))
        else:
            self.v_batt.setText("Poste fixe, sur secteur")
            self.v_batt_pct.setText("–")
            self.c_batt.jauge.definir(100, T.VERT, "OK")

    def copier_rapport(self):
        rapport = f"""RAPPORT DE DIAGNOSTIC TICE
Capturé le {datetime.now():%d/%m/%Y à %H:%M:%S}

Poste : {self.v_host.text()}
Modèle : {self.v_modele.text()}
Système : {self.v_os.text()}
Allumé depuis : {self.v_uptime.text()}
IP : {self.v_ip.text()} (passerelle {self.v_gw.text()})
MAC : {self.v_mac.text()}

Processeur : {self.v_cpu.text()} ({self.v_coeurs.text()}), charge {self.c_cpu.jauge.texte}
Carte graphique : {self.v_gpu.text()}
Mémoire : {self.v_ram_use.text()} sur {self.ram_tot:.1f} Go ({self.c_ram.jauge.texte})
Stockage C: : {self.v_disk_use.text()} ({self.v_disk_type.text()})
Alimentation : {self.v_batt.text()} ({self.c_batt.jauge.texte})
"""
        rapport += "\nTests réseau :\n" + "\n".join(
            f"  {t} : {l.etat or 'en cours'}, {l.detail.text()}" for (k, t), l in
            ((kt, self.lignes_tests[kt[0]]) for kt in TestsReseau.TESTS))
        QApplication.clipboard().setText(rapport)
        toast(self, "Rapport copié dans le presse-papier")

    def imprimer(self):
        if self.lance:
            self.rapport_pdf()

    def actualiser_tout(self):
        self.lancer()

    def rapport_pdf(self):
        sections = [
            ("Poste et système", [("Nom du poste", self.v_host.text()), ("Modèle", self.v_modele.text()),
                                  ("Système", self.v_os.text()), ("Allumé depuis", self.v_uptime.text())]),
            ("Réseau local", [("Adresse IP", self.v_ip.text()), ("Passerelle", self.v_gw.text()),
                              ("Adresse MAC", self.v_mac.text())]),
            ("Processeur et carte graphique", [("Processeur", self.v_cpu.text()), ("Cœurs", self.v_coeurs.text()),
                                               ("Charge", self.c_cpu.jauge.texte), ("Carte graphique", self.v_gpu.text())]),
            ("Mémoire et stockage", [("Mémoire", f"{self.v_ram_use.text()} sur {self.ram_tot:.1f} Go ({self.c_ram.jauge.texte})"),
                                     ("Stockage C:", self.v_disk_use.text()), ("Libre", self.v_disk_free.text()),
                                     ("Type de disque", self.v_disk_type.text())]),
            ("Alimentation", [("État", self.v_batt.text()), ("Niveau", self.c_batt.jauge.texte)]),
        ]
        tests = [(titre, self.lignes_tests[cle].etat or "En cours", self.lignes_tests[cle].detail.text())
                 for cle, titre in TestsReseau.TESTS]
        dossier = core.assurer_dossier(core.P.rapports)
        chemin = os.path.join(dossier, f"Diagnostic_{core.nom_fichier_sur(self.v_host.text())}_{datetime.now():%Y%m%d_%H%M%S}.pdf")
        try:
            pdf.rapport_diagnostic(self.v_host.text(), sections, tests, chemin)
            core.ouvrir_fichier(chemin)
        except Exception as e:
            erreur(self, "Rapport impossible", str(e))
