"""Génération des documents PDF."""
import os
import re
from datetime import datetime

try:
    import pymupdf as fitz
except ImportError:  # anciennes versions
    import fitz

from PyQt5.QtCore import QUrl, QObject, pyqtSignal
from PyQt5.QtGui import QTextDocument
from PyQt5.QtPrintSupport import QPrinter

from . import core, icons
from .core import esc

BLEU, TEXTE, DOUX, ROUGE = "#0984e3", "#2d3436", "#636e72", "#d63031"


def _imprimer_html(html, chemin, marges_mm=15, ressources=None):
    doc = QTextDocument()
    for nom, img in (ressources or {}).items():
        doc.addResource(QTextDocument.ImageResource, QUrl(nom), img)
    doc.setHtml(html)
    printer = QPrinter(QPrinter.HighResolution)
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(chemin)
    printer.setPageSize(QPrinter.A4)
    printer.setPageMargins(marges_mm, marges_mm, marges_mm, marges_mm, QPrinter.Millimeter)
    doc.print_(printer)
    return chemin


def _entete(titre, sous_titre):
    return (f"<table width='100%' cellspacing='0' cellpadding='0' style='margin-bottom: 14px;'><tr>"
            f"<td><span style='font-family: Segoe UI, Arial; font-size: 16pt; font-weight: bold; color: {TEXTE};'>{esc(titre)}</span><br>"
            f"<span style='font-family: Segoe UI, Arial; font-size: 9pt; color: {DOUX};'>{esc(sous_titre)}</span></td>"
            f"<td align='right' style='font-family: Segoe UI, Arial; font-size: 9pt; color: {DOUX};'>Lycée François 1er<br>"
            f"Service informatique</td></tr></table>"
            f"<hr style='background-color: {BLEU}; height: 2px; border: none;'>")


def tableau_recapitulatif(comptes, chemin):
    lignes = "".join(
        f"<tr style='background-color: {'#ffffff' if i % 2 == 0 else '#f6f8fb'};'>"
        f"<td>{esc(c.get('nom'))}</td><td>{esc(c.get('classe'))}</td>"
        f"<td style='font-family: Consolas;'>{esc(c.get('login'))}</td>"
        f"<td style='font-family: Consolas; color: {ROUGE};'><b>{esc(c.get('mdp')) or '<i>personnalisé</i>'}</b></td></tr>"
        for i, c in enumerate(comptes))
    html = (_entete("Tableau récapitulatif", f"{core.nb(len(comptes), 'compte')}, édité le {datetime.now():%d/%m/%Y à %H:%M}") +
            f"<table width='100%' cellspacing='0' cellpadding='7' style='font-family: Segoe UI, Arial; font-size: 10pt; "
            f"border-collapse: collapse;'>"
            f"<tr style='background-color: {BLEU}; color: white;'><th align='left'>Nom Prénom</th><th align='left'>Classe</th>"
            f"<th align='left'>Login ACL</th><th align='left'>Mot de passe</th></tr>{lignes}</table>")
    return _imprimer_html(html, chemin)


def rapport_diagnostic(poste, sections, tests, chemin):
    """sections : [(titre, [(clé, valeur)])] ; tests : [(nom, état, détail)]."""
    police = "font-family: Segoe UI, Arial;"
    blocs = ""
    for titre, lignes in sections:
        corps = "".join(f"<tr><td width='34%' style='color: {DOUX};'>{esc(k)}</td><td><b>{esc(v)}</b></td></tr>"
                        for k, v in lignes)
        blocs += (f"<p style='{police} font-size: 11pt; font-weight: bold; color: {BLEU}; margin: 14px 0 4px 0;'>{esc(titre)}</p>"
                  f"<table width='100%' cellspacing='0' cellpadding='4' style='{police} font-size: 10pt;'>{corps}</table>")
    couleurs = {"OK": "#27ae60", "Échec": ROUGE}
    lignes_tests = "".join(
        f"<tr style='background-color: {'#ffffff' if i % 2 == 0 else '#f6f8fb'};'><td>{esc(n)}</td>"
        f"<td style='color: {couleurs.get(e, DOUX)};'><b>{esc(e)}</b></td><td style='color: {DOUX};'>{esc(d)}</td></tr>"
        for i, (n, e, d) in enumerate(tests))
    html = (_entete(f"Diagnostic du poste {poste}", f"Rapport établi le {datetime.now():%d/%m/%Y à %H:%M}") + blocs +
            f"<p style='{police} font-size: 11pt; font-weight: bold; color: {BLEU}; margin: 14px 0 4px 0;'>Tests réseau</p>"
            f"<table width='100%' cellspacing='0' cellpadding='5' style='{police} font-size: 10pt;'>"
            f"<tr style='background-color: {BLEU}; color: white;'><th align='left'>Test</th><th align='left'>Résultat</th>"
            f"<th align='left'>Détail</th></tr>{lignes_tests}</table>")
    return _imprimer_html(html, chemin)


def pense_betes(comptes, chemin):
    html = ""
    for debut in range(0, len(comptes), 10):
        if debut:
            html += "<p style='page-break-before: always;'></p>"
        html += _entete("Identifiants de connexion", "À découper et remettre à chaque utilisateur")
        html += "<table width='100%' cellpadding='14' cellspacing='12' style='font-family: Segoe UI, Arial;'>"
        bloc = comptes[debut:debut + 10]
        for i in range(0, len(bloc), 2):
            html += "<tr>"
            for c in bloc[i:i + 2]:
                mdp = esc(c.get("mdp")) or "________________"
                html += (f"<td width='50%' style='border: 1px dashed #b2bec3;'>"
                         f"<span style='font-size: 12.5pt; font-weight: bold; color: {TEXTE};'>{esc(c.get('nom'))}</span><br>"
                         f"<span style='font-size: 9pt; color: {DOUX};'>Classe : {esc(c.get('classe'))}</span><br><br>"
                         f"<span style='font-size: 9pt; color: {DOUX};'>Identifiant</span><br>"
                         f"<span style='font-family: Consolas; font-size: 12pt; color: {BLEU};'><b>{esc(c.get('login'))}</b></span><br>"
                         f"<span style='font-size: 9pt; color: {DOUX};'>Mot de passe</span><br>"
                         f"<span style='font-family: Consolas; font-size: 12pt; color: {ROUGE};'><b>{mdp}</b></span></td>")
            if len(bloc[i:i + 2]) == 1:
                html += "<td width='50%'></td>"
            html += "</tr>"
        html += "</table>"
    return _imprimer_html(html, chemin)


def fiches_cmil(comptes, chemin):
    """Assemble les pages originales des PDF CMIL. Retourne le nombre de pages trouvées."""
    sortie = fitz.open()
    try:
        for c in comptes:
            if not c.get("archive") or c.get("page") is None:
                continue
            source = os.path.join(core.P.archives, c["archive"])
            if not os.path.exists(source):
                continue
            with fitz.open(source) as doc:
                sortie.insert_pdf(doc, from_page=c["page"], to_page=c["page"])
        n = sortie.page_count
        if n:
            sortie.save(chemin)
        return n
    finally:
        sortie.close()


def bon_de_pret(id_pret, date_pret, emprunteur, materiel, commentaire, chemin, prevu=""):
    id_pret, date_pret, emprunteur, materiel, commentaire, prevu = (
        esc(v) for v in (id_pret, date_pret, emprunteur, materiel, commentaire, prevu))

    def exemplaire(titre):
        ligne_com = (f"<tr><td width='32%' style='color: {DOUX};'>Note / état</td><td>{commentaire}</td></tr>"
                     if commentaire else "")
        ligne_prevu = (f"<tr><td width='32%' style='color: {DOUX};'>Retour prévu le</td><td><b>{prevu}</b></td></tr>"
                       if prevu else "")
        return f"""
        <table width="100%" cellpadding="0" cellspacing="0" style="border: 1px solid #b2bec3; font-family: Segoe UI, Arial;">
          <tr><td style="background-color: {BLEU}; padding: 10px 16px;">
              <span style="color: white; font-size: 13pt; font-weight: bold;">Lycée François 1er</span><br>
              <span style="color: white; font-size: 9.5pt;">Bon de prêt de matériel informatique</span></td>
              <td align="right" style="background-color: {BLEU}; padding: 10px 16px; color: white; font-size: 8.5pt;">
              <b>{titre}</b><br>Réf. {id_pret}</td></tr>
          <tr><td colspan="2" style="padding: 12px 18px;">
            <table width="100%" cellpadding="4" cellspacing="0" style="font-size: 10.5pt;">
              <tr><td width="32%" style="color: {DOUX};">Date du prêt</td><td>{date_pret}</td></tr>
              <tr><td width="32%" style="color: {DOUX};">Emprunteur</td><td style="font-size: 12pt;"><b>{emprunteur}</b></td></tr>
              <tr><td width="32%" style="color: {DOUX};">Matériel prêté</td><td style="font-size: 12pt; color: {ROUGE};"><b>{materiel}</b></td></tr>
              {ligne_prevu}
              {ligne_com}
            </table></td></tr>
          <tr><td colspan="2" style="padding: 0 18px 10px 18px;">
            <table width="100%" cellpadding="8" cellspacing="0" style="background-color: #f4f6f9;">
              <tr><td style="font-size: 9pt; color: {TEXTE};">Je soussigné(e) reconnais avoir reçu le matériel désigné
              ci-dessus en bon état de fonctionnement et m'engage à le restituer au service informatique dès la fin
              de son utilisation.</td></tr></table></td></tr>
          <tr><td width="50%" align="center" style="padding: 6px 0 34px 0; font-size: 9.5pt;"><b>Visa du service informatique</b></td>
              <td width="50%" align="center" style="padding: 6px 0 34px 0; font-size: 9.5pt;"><b>Signature de l'emprunteur</b><br>
              <span style="color: {DOUX}; font-size: 8.5pt;">précédée de « Lu et approuvé »</span></td></tr>
        </table>"""

    html = f"""<html><body>{exemplaire("Exemplaire service informatique")}
        <table width="100%" cellpadding="0" cellspacing="0" style="margin: 16px 0;"><tr>
          <td width="22"><img src="ciseaux" width="16" height="16"></td>
          <td style="color: #b2bec3; font-size: 9pt;">- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -</td>
        </tr></table>
        {exemplaire("Exemplaire emprunteur")}</body></html>"""
    return _imprimer_html(html, chemin, 12, {"ciseaux": icons.image("ciseaux", "#95a1ac", 64)})


class GenerateurAttestation(QObject):
    """Rendu fidèle des modèles HTML officiels via le moteur Chromium (QtWebEngine), asynchrone."""
    termine = pyqtSignal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.page = None

    def generer(self, eleve, nom, naissance, classe, date_demande, motif, chemin):
        from PyQt5.QtWebEngineWidgets import QWebEnginePage
        modele = core.ressource("autorisation_mdp_eleve.html" if eleve else "autorisation_mdp_prof.html")
        with open(modele, "r", encoding="utf-8") as f:
            html = f.read()
        champs = f"""
            <div class="fields" style="font-weight: bold; font-size: 11.5pt;">
                M./Mme. {esc(nom)}<br>
                Né(e) le : {esc(naissance) or '___/___/____'}<br>
                Classe : {esc(classe) or '_______________________'}<br>
                Date de la demande : {esc(date_demande) or '___/___/____'}<br>
                Commentaire : {esc(motif).replace(chr(10), '<br>') or '_______________________'}<br>
            </div>"""
        # Fonction de remplacement : les « \\ » de la saisie ne sont pas interprétés par re.sub
        html = re.sub(r'<div class="fields">[\s\S]*?</div>', lambda _m: champs, html, count=1)
        html = html.replace("</head>", """<style> body { zoom: 0.9; margin: 0 auto; padding-top: 30mm;
            padding-left: 25mm; padding-right: 25mm; max-width: 195mm; } </style></head>""")
        self.page = QWebEnginePage(self)
        self.page.pdfPrintingFinished.connect(self._fin)
        # Même appel que la version d'origine : mise en page identique des attestations
        self.page.loadFinished.connect(lambda ok: self.page.printToPdf(chemin) if ok else self._fin(chemin, False))
        self.page.setHtml(html)

    def _fin(self, chemin, ok):
        self.termine.emit(chemin, bool(ok))
        if self.page:
            self.page.deleteLater()
            self.page = None


def etiquettes(liste, chemin):
    """
    Planche A4 d'étiquettes à code-barres (3 × 8 étiquettes de 70 × 37 mm, format courant).
    liste : [(code, libellé)], ex. [("CPC-03", "Chargeur PC n° 3")].
    """
    from PyQt5.QtCore import QRectF, Qt
    from PyQt5.QtGui import QPainter, QFont, QColor
    from . import code128

    printer = QPrinter(QPrinter.HighResolution)
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(chemin)
    printer.setPageSize(QPrinter.A4)
    printer.setFullPage(True)
    mm = printer.resolution() / 25.4
    colonnes, lignes, larg, haut = 3, 8, 70.0, 37.0
    marge_haut = (297.0 - lignes * haut) / 2
    p = QPainter(printer)
    try:
        for i, (code, libelle_txt) in enumerate(liste):
            if i and i % (colonnes * lignes) == 0:
                printer.newPage()
            pos = i % (colonnes * lignes)
            x0 = (pos % colonnes) * larg * mm
            y0 = (marge_haut + (pos // colonnes) * haut) * mm
            interieur = QRectF(x0 + 4 * mm, y0 + 3 * mm, (larg - 8) * mm, (haut - 6) * mm)

            f = QFont("Segoe UI", 9)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(TEXTE))
            p.drawText(QRectF(interieur.x(), interieur.y(), interieur.width(), 5 * mm),
                       Qt.AlignHCenter | Qt.AlignVCenter, p.fontMetrics().elidedText(libelle_txt, Qt.ElideRight, int(interieur.width())))

            barres = code128.largeurs(code)
            total = code128.nb_modules(code)
            module = min(interieur.width() / total, 0.5 * mm)
            x = interieur.x() + (interieur.width() - total * module) / 2 + code128.MARGE * module
            y, h = interieur.y() + 6 * mm, 14 * mm
            barre = True
            for w in barres:
                if barre:
                    p.fillRect(QRectF(x, y, w * module, h), QColor("#000000"))
                x += w * module
                barre = not barre

            f = QFont("Consolas", 11)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(interieur.x(), y + h + 0.8 * mm, interieur.width(), 5 * mm), Qt.AlignHCenter | Qt.AlignTop, code)
            f = QFont("Segoe UI")
            f.setPointSizeF(6.5)
            p.setFont(f)
            p.setPen(QColor(DOUX))
            p.drawText(QRectF(interieur.x(), interieur.bottom() - 3.2 * mm, interieur.width(), 3.2 * mm),
                       Qt.AlignHCenter | Qt.AlignBottom, "Service informatique, Lycée François 1er")
    finally:
        p.end()
    return chemin
