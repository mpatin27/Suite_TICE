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


SERVICE = "Service Informatique"
ETABLISSEMENT = "Lycée François 1er"


def _image(chemin):
    from PyQt5.QtGui import QImage
    if not os.path.isfile(chemin):
        return None
    img = QImage(chemin)
    return None if img.isNull() else img


def signature_service():
    """Image de la signature du Service Informatique (Paramètres), ou None si aucune n'est enregistrée."""
    return _image(core.P.signature)


def tampon_service():
    """Image du tampon du Service Informatique (Paramètres), ou None si aucun n'est enregistré."""
    return _image(core.P.tampon)


def _data_uri(chemin):
    import base64
    try:
        with open(chemin, "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")
    except OSError:
        return ""


# Tampon apposé comme à la main : gros, encre irrégulière, jamais posé deux fois pareil
OPACITE_TAMPON = 0.88


def coup_de_tampon(graine=None):
    """Tirage d'un coup de tampon : inclinaison (jamais droite), décalage et taille, en fractions."""
    import random
    r = random.Random(graine)
    angle = r.choice((-1, 1)) * r.uniform(5, 17) - 2          # un peu plus souvent penché vers la gauche
    return {"angle": angle, "dx": r.uniform(-0.12, 0.12), "dy": r.uniform(-0.14, 0.14),
            "echelle": r.uniform(0.93, 1.07), "graine": r.random()}


def encrer(img, graine=0.0):
    """Copie du tampon avec une encre inégale : taches plus claires et un côté moins appuyé."""
    import random
    from PyQt5.QtCore import Qt, QPointF
    from PyQt5.QtGui import QImage, QPainter, QColor, QLinearGradient
    r = random.Random(graine)
    res = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    bruit = QImage(18, 18, QImage.Format_ARGB32_Premultiplied)
    for x in range(18):
        for y in range(18):
            a = r.randint(195, 255) if r.random() > 0.12 else r.randint(115, 185)
            bruit.setPixelColor(x, y, QColor(0, 0, 0, a))
    bruit = bruit.scaled(res.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    p = QPainter(res)
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    p.drawImage(0, 0, bruit)
    angle = r.uniform(0, 6.283)
    import math
    c = QPointF(res.width() / 2, res.height() / 2)
    d = QPointF(math.cos(angle) * res.width() / 2, math.sin(angle) * res.height() / 2)
    g = QLinearGradient(c - d, c + d)
    g.setColorAt(0, QColor(0, 0, 0, 255))
    g.setColorAt(1, QColor(0, 0, 0, r.randint(150, 200)))       # côté moins appuyé
    p.fillRect(res.rect(), g)
    p.end()
    return res


def _png_data_uri(img):
    import base64
    from PyQt5.QtCore import QBuffer, QByteArray, QIODevice
    octets = QByteArray()
    tampon = QBuffer(octets)
    tampon.open(QIODevice.WriteOnly)
    img.save(tampon, "PNG")
    return "data:image/png;base64," + base64.b64encode(bytes(octets)).decode("ascii")


def dessiner_signature_et_tampon(p, zone, signature, tampon, graine=None):
    """Signature dans la zone ; tampon gros et penché par-dessus, à droite (ou au centre s'il est seul).
    Il peut déborder du cadre, comme un vrai coup de tampon."""
    from PyQt5.QtCore import QRectF
    from PyQt5.QtGui import QPainter

    def ajuster(img, w_max, h_max):
        e = min(w_max / img.width(), h_max / img.height())
        return img.width() * e, img.height() * e

    if signature is not None:
        largeur = zone.width() * (0.7 if tampon is not None else 1)
        w, h = ajuster(signature, largeur * 0.62, zone.height() * 0.5)     # taille d'une vraie signature
        p.drawImage(QRectF(zone.x() + (largeur - w) / 2, zone.center().y() - h / 2, w, h), signature)
    if tampon is not None:
        t = coup_de_tampon(graine)
        cote = zone.height() * (1.6 if signature is not None else 1.6) * t["echelle"]
        cote = min(cote, zone.width() * 0.62)
        w, h = ajuster(tampon, cote, cote)
        cx = (zone.right() - w * 0.42 if signature is not None else zone.center().x()) + t["dx"] * zone.width() * 0.5
        cy = zone.center().y() + t["dy"] * zone.height()
        p.save()
        p.setCompositionMode(QPainter.CompositionMode_Multiply)
        p.translate(cx, cy)
        p.rotate(t["angle"])
        p.setOpacity(OPACITE_TAMPON)
        p.drawImage(QRectF(-w / 2, -h / 2, w, h), encrer(tampon, t["graine"]))
        p.restore()


def bloc_signature_et_tampon(graine=None):
    """HTML de l'encadré « Service Informatique » des attestations : signature, gros tampon penché par-dessus.
    Sans image, la place reste libre pour signer à la main."""
    sig = _data_uri(core.P.signature) if signature_service() is not None else ""
    img_tampon = tampon_service()
    if not sig and img_tampon is None:
        return "<br><br><br><br>"
    haut = 96
    html = f'<div style="position: relative; height: {haut}px; margin-bottom: 2px;">'
    if sig:
        largeur = "66%" if img_tampon is not None else "100%"
        html += (f'<div style="position: absolute; left: 0; top: 0; width: {largeur}; height: {haut}px; '
                 f'display: flex; align-items: center; justify-content: center;">'
                 f'<img src="{sig}" style="max-width: 62%; max-height: 40px;"></div>')
    if img_tampon is not None:
        t = coup_de_tampon(graine)
        cote = round((150 if sig else 140) * t["echelle"])
        centre_x = (73 if sig else 50) + t["dx"] * 40              # en % de la largeur de l'encadré
        centre_y = haut / 2 + (0 if sig else 8) + t["dy"] * haut
        tam = _png_data_uri(encrer(img_tampon, t["graine"]))
        html += (f'<img src="{tam}" style="position: absolute; width: {cote}px; height: {cote}px; '
                 f'object-fit: contain; left: calc({centre_x:.1f}% - {cote / 2:.0f}px); '
                 f'top: {centre_y - cote / 2:.0f}px; transform: rotate({t["angle"]:.1f}deg); '
                 f'opacity: {OPACITE_TAMPON}; mix-blend-mode: multiply;">')
    return html + "</div>"


def preparer_signature(source):
    """
    Convertit une image (scan, photo, PNG) en signature prête à apposer : recadrée sur le trait,
    fond blanc rendu transparent, 900 px de large au plus. Renvoie les octets PNG, ou None si illisible.
    """
    from PyQt5.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PyQt5.QtGui import QImage, QColor
    img = QImage(source)
    if img.isNull():
        return None
    if img.width() > 900:
        img = img.scaledToWidth(900, Qt.SmoothTransformation)
    img = img.convertToFormat(QImage.Format_ARGB32)
    gauche, haut, droite, bas = img.width(), img.height(), -1, -1
    for y in range(img.height()):
        for x in range(img.width()):
            c = QColor.fromRgba(img.pixel(x, y))
            clarte = (c.red() * 299 + c.green() * 587 + c.blue() * 114) // 1000
            if c.alpha() < 20 or clarte > 225:                  # fond : transparent
                img.setPixel(x, y, 0)
                continue
            if clarte > 170:                                    # bord du trait : adouci
                c.setAlpha(min(c.alpha(), int(255 * (225 - clarte) / 55)))
                img.setPixel(x, y, c.rgba())
            gauche, haut, droite, bas = min(gauche, x), min(haut, y), max(droite, x), max(bas, y)
    if droite < 0:
        return None                                             # image vide
    m = 6
    img = img.copy(max(0, gauche - m), max(0, haut - m),
                   min(img.width(), droite + m + 1) - max(0, gauche - m),
                   min(img.height(), bas + m + 1) - max(0, haut - m))
    tampon = QByteArray()
    buf = QBuffer(tampon)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(tampon)


def bon_de_pret(id_pret, date_pret, emprunteur, materiel, commentaire, chemin, prevu=""):
    """Bon de prêt A4 : exemplaire du service en haut, exemplaire de l'emprunteur en bas, à découper."""
    from PyQt5.QtCore import QRectF, QPointF, Qt
    from PyQt5.QtGui import QPainter, QFont, QColor, QPen, QFontMetricsF

    printer = QPrinter(QPrinter.HighResolution)
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(chemin)
    printer.setPageSize(QPrinter.A4)
    printer.setFullPage(True)
    printer.setDocName(f"Bon de prêt {emprunteur}")
    mm = printer.resolution() / 25.4
    signature = signature_service()
    tampon = tampon_service()
    from PyQt5.QtGui import QImage
    embleme = QImage(core.ressource("logo-embleme.png"))
    trait, filet, fond_doux = QColor("#c9d1d9"), QColor("#e3e8ee"), QColor("#f3f6f9")

    def police(taille, gras=False, famille="Segoe UI"):
        f = QFont(famille)
        f.setPointSizeF(taille)
        f.setBold(gras)
        return f

    def texte(p, x, y, largeur, contenu, f, couleur=TEXTE, aligne=Qt.AlignLeft, lignes_max=2):
        """Écrit un texte (retour à la ligne, coupé au-delà de lignes_max) ; renvoie sa hauteur."""
        p.setFont(f)
        p.setPen(QColor(couleur))
        fm = QFontMetricsF(f, printer)
        h_max = fm.lineSpacing() * lignes_max
        r = fm.boundingRect(QRectF(0, 0, largeur, 10000), int(Qt.TextWordWrap | aligne), contenu)
        h = min(r.height(), h_max)
        if r.height() > h_max:                                  # trop long : dernière ligne élidée
            contenu = fm.elidedText(contenu, Qt.ElideRight, largeur * lignes_max - fm.averageCharWidth() * 4)
        p.drawText(QRectF(x, y, largeur, h + 1), int(Qt.TextWordWrap | aligne), contenu)
        return h

    def cadre(p, r, couleur_fond=None, couleur_trait=None, rayon=2.2):
        p.setPen(QPen(couleur_trait, 0.25 * mm) if couleur_trait else Qt.NoPen)
        p.setBrush(couleur_fond if couleur_fond else Qt.NoBrush)
        p.drawRoundedRect(r, rayon * mm, rayon * mm)
        p.setBrush(Qt.NoBrush)

    def exemplaire(p, y0, titre):
        x0, larg = 16 * mm, (210 - 32) * mm
        # En-tête : emblème et établissement à gauche, titre du document à droite
        decal = 0
        if not embleme.isNull():
            p.drawImage(QRectF(x0, y0 - 2.2 * mm, 15 * mm, 15 * mm), embleme)
            decal = 18 * mm
        texte(p, x0 + decal, y0, larg / 2, ETABLISSEMENT, police(12, True))
        texte(p, x0 + decal, y0 + 5.6 * mm, larg / 2, SERVICE, police(9), DOUX)
        texte(p, x0 + larg / 2, y0 - 1 * mm, larg / 2, "Bon de prêt de matériel", police(17, True), aligne=Qt.AlignRight)
        texte(p, x0 + larg / 2, y0 + 7 * mm, larg / 2, titre, police(8.5, True), BLEU, aligne=Qt.AlignRight)
        y = y0 + 13.5 * mm
        p.fillRect(QRectF(x0, y, larg, 0.7 * mm), QColor(BLEU))
        y += 6 * mm

        # Emprunteur et matériel à gauche ; dates à droite
        g = larg * 0.62
        texte(p, x0, y, g, "Emprunteur", police(8), DOUX)
        h = texte(p, x0, y + 4.2 * mm, g - 6 * mm, emprunteur, police(14, True))
        y_mat = y + 4.2 * mm + h + 4 * mm
        texte(p, x0, y_mat, g, "Matériel prêté", police(8), DOUX)
        h = texte(p, x0, y_mat + 4.2 * mm, g - 6 * mm, materiel, police(14, True), BLEU)
        y_fin_g = y_mat + 4.2 * mm + h

        xd, ld = x0 + g, larg - g
        for i, (lib, val) in enumerate((("Date du prêt", date_pret),
                                         ("Retour prévu le", prevu) if prevu else
                                         ("Retour", "À la fin de l'utilisation"))):
            r = QRectF(xd, y + i * 15 * mm, ld, 12.5 * mm)
            cadre(p, r, fond_doux)
            texte(p, r.x() + 4 * mm, r.y() + 2 * mm, ld - 8 * mm, lib, police(8), DOUX)
            texte(p, r.x() + 4 * mm, r.y() + 6 * mm, ld - 8 * mm, val, police(11 if prevu or i == 0 else 9.5, True), lignes_max=1)
        y = max(y_fin_g, y + 27.5 * mm) + 5 * mm

        if commentaire:
            texte(p, x0, y, 40 * mm, "Note, état du matériel", police(8), DOUX)
            h = texte(p, x0 + 40 * mm, y, larg - 40 * mm, commentaire, police(9.5))
            y += max(h, 4 * mm) + 4 * mm

        p.fillRect(QRectF(x0, y, larg, 0.25 * mm), filet)
        y += 3.5 * mm
        h = texte(p, x0, y, larg,
                  "Je soussigné(e) reconnais avoir reçu le matériel désigné ci-dessus en bon état de fonctionnement "
                  "et m'engage à le restituer au Service Informatique à la date prévue, ou dès la fin de son utilisation.",
                  police(8.5), TEXTE, lignes_max=3)
        y += h + 4 * mm

        # Signatures
        haut_sig, ecart = 30 * mm, 6 * mm
        ls = (larg - ecart) / 2
        r_srv = QRectF(x0, y, ls, haut_sig)
        r_emp = QRectF(x0 + ls + ecart, y, ls, haut_sig)
        for r in (r_srv, r_emp):
            cadre(p, r, None, trait)
        texte(p, r_srv.x() + 4 * mm, r_srv.y() + 2.5 * mm, ls - 8 * mm, f"{SERVICE}, le {date_pret}", police(8.5, True))
        texte(p, r_emp.x() + 4 * mm, r_emp.y() + 2.5 * mm, ls - 8 * mm, "Signature de l'emprunteur", police(8.5, True))
        texte(p, r_emp.x() + 4 * mm, r_emp.y() + 6.5 * mm, ls - 8 * mm, "précédée de « Lu et approuvé »", police(7.5), DOUX)
        zone = QRectF(r_srv.x() + 4 * mm, r_srv.y() + 8 * mm, ls - 8 * mm, haut_sig - 10 * mm)
        dessiner_signature_et_tampon(p, zone, signature, tampon)
        texte(p, x0, r_srv.bottom() + 2 * mm, larg, f"Réf. {id_pret}", police(7, famille="Consolas"), DOUX,
              aligne=Qt.AlignRight, lignes_max=1)

    p = QPainter(printer)
    try:
        exemplaire(p, 14 * mm, "Exemplaire du Service Informatique")
        # Ligne de découpe au milieu de la page
        y = 148.5 * mm
        p.setPen(QPen(QColor("#a4afba"), 0.25 * mm, Qt.DashLine))
        p.drawLine(QPointF(20 * mm, y), QPointF(194 * mm, y))
        p.drawImage(QRectF(13.5 * mm, y - 2.6 * mm, 5.2 * mm, 5.2 * mm), icons.image("ciseaux", "#8d99a6", 96))
        exemplaire(p, y + 10.5 * mm, "Exemplaire de l'emprunteur")
    finally:
        p.end()
    return chemin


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
        bloc = (f'<div style="text-align: center; margin-top: 6px;">{bloc_signature_et_tampon()}'
                + f'<span style="font-size: 9pt;">{SERVICE}, {ETABLISSEMENT}<br>le {esc(date_demande) or datetime.now().strftime("%d/%m/%Y")}</span></div>')
        html = html.replace("<!--signature_service-->", bloc)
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


CASES_PLANCHE = 24       # 3 colonnes × 8 lignes


def positions_etiquettes(n, libres=None):
    """Emplacements [(planche, case)] de n étiquettes : d'abord les cases libres de la planche entamée
    (toutes si libres vaut None, aucune si elle est vide), dans l'ordre, puis des planches neuves."""
    libres = sorted(set(libres)) if libres else list(range(CASES_PLANCHE)) if libres is None else []
    res = [(0, c) for c in libres[:n]]
    planche = 1 if libres else 0
    while len(res) < n:
        res += [(planche, c) for c in range(min(CASES_PLANCHE, n - len(res)))]
        planche += 1
    return res


def cases_occupees_apres(occupees, positions):
    """Cases déjà utilisées de la planche qui reste en main après l'impression (vide : planche neuve)."""
    if not positions:
        return set(occupees)
    derniere = positions[-1][0]
    cases = {c for pl, c in positions if pl == derniere}
    if derniere == 0:
        cases |= set(occupees)
    return set() if len(cases) >= CASES_PLANCHE else cases


def etiquettes(liste, chemin, libres=None):
    """
    Planche A4 d'étiquettes à code-barres (3 × 8 étiquettes de 70 × 37 mm, format courant).
    liste : [(code, libellé)], ex. [("CPC-03", "Chargeur PC n° 3")].
    libres : cases encore disponibles de la planche entamée (0 à 23, de gauche à droite et de haut en bas).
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
        planche = 0
        for (code, libelle_txt), (pl, pos) in zip(liste, positions_etiquettes(len(liste), libres)):
            while planche < pl:
                printer.newPage()
                planche += 1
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
