"""Thème de la Suite TICE : couleurs de la DA d'origine, couleur propre à chaque module, modes clair et sombre.

Le mode est choisi au démarrage par appliquer() (avant la construction des pages) : les pages lisent T.XXX.
"""


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def melange(c1, c2, t):
    """Couleur à t (0..1) entre c1 et c2."""
    a, b = _hex(c1), _hex(c2)
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


# Palette d'origine (mode clair, conservée)
CLAIR = {
    "BLEU": "#0984e3", "BLEU_FONCE": "#0770c2", "BLEU_DOUX": "#e8f2fd",
    "FOND": "#f4f6f9", "SURFACE": "#ffffff", "SURFACE_ALT": "#fafbfc", "SURFACE_HAUTE": "#ffffff",
    "NEUTRE": "#e9edf2", "NEUTRE_SURVOL": "#f1f4f8",
    "BORDURE": "#e3e7ee", "BORDURE_FORTE": "#d2d8e1", "BORDURE_SURVOL": "#b9c2cf", "LIGNE": "#f0f2f5",
    "TEXTE": "#2d3436", "TEXTE_DOUX": "#636e72", "TEXTE_PALE": "#95a1ac", "ICONE_VIDE": "#c0c8d2",
    "ROUGE": "#d63031", "ROUGE_DOUX": "#ffefef", "ROUGE_BORDURE": "#f3b5b5",
    "VERT": "#27ae60", "VERT_DOUX": "#e7f7ee", "VERT_BORDURE": "#a9dfbf",
    "ORANGE": "#e17055", "ORANGE_DOUX": "#fdeee9",
    "AMBRE": "#f39c12", "AMBRE_DOUX": "#fef5e5", "AMBRE_TEXTE": "#b9770e",
    "VIOLET": "#8e44ad",
    "DEFIL": "#cfd6df", "DEFIL_SURVOL": "#aeb8c4", "PRIMAIRE_INACTIF": "#9ccbf1",
    "ANTHRACITE": "#1e272e", "ANTHRACITE_2": "#2a353d",
}

# Mode sombre : mêmes teintes d'identité, éclaircies pour rester lisibles sur fond foncé
SOMBRE = {
    "BLEU": "#2e93ea", "BLEU_FONCE": "#1f7fd3",
    "FOND": "#151b20", "SURFACE": "#1e262d", "SURFACE_ALT": "#222b33", "SURFACE_HAUTE": "#2b3640",
    "NEUTRE": "#2a343c", "NEUTRE_SURVOL": "#28323a",
    "BORDURE": "#2d3841", "BORDURE_FORTE": "#3b4853", "BORDURE_SURVOL": "#536270", "LIGNE": "#26303800",
    "TEXTE": "#e4e9ed", "TEXTE_DOUX": "#a7b2bb", "TEXTE_PALE": "#7d8a94", "ICONE_VIDE": "#4a5864",
    "ROUGE": "#ef5d5d", "VERT": "#34c77b", "ORANGE": "#f0866d", "AMBRE": "#f5a623", "AMBRE_TEXTE": "#f5b94a",
    "VIOLET": "#b276d0",
    "DEFIL": "#3a4752", "DEFIL_SURVOL": "#4f5e6b", "PRIMAIRE_INACTIF": "#2a5578",
    "ANTHRACITE": "#10161a", "ANTHRACITE_2": "#1e2930",
}
SOMBRE["LIGNE"] = "#263038"
for _c in ("BLEU", "ROUGE", "VERT", "ORANGE", "AMBRE"):
    SOMBRE[f"{_c}_DOUX"] = melange(SOMBRE["SURFACE"], SOMBRE[_c], 0.18)
SOMBRE["ROUGE_BORDURE"] = melange(SOMBRE["SURFACE"], SOMBRE["ROUGE"], 0.45)
SOMBRE["VERT_BORDURE"] = melange(SOMBRE["SURFACE"], SOMBRE["VERT"], 0.45)

COULEURS_MODULES = {
    "accueil": "#0984e3", "acl": "#0984e3", "fiche": "#8e44ad", "attestations": "#d63031", "prets": "#e17055",
    "diagnostic": "#e58e0b", "portail": "#10b981", "statistiques": "#0fb9b1", "parametres": "#636e72",
    "interventions": "#6c5ce7",
}
COULEURS_MODULES_SOMBRE = {
    "accueil": "#2e93ea", "acl": "#2e93ea", "fiche": "#b276d0", "attestations": "#ef5d5d", "prets": "#f0866d",
    "diagnostic": "#f5a623", "portail": "#2fd29d", "statistiques": "#2fd1c9", "parametres": "#a7b2bb",
    "interventions": "#9187f2",
}

POLICE = "Segoe UI"
POLICE_MONO = "Consolas"   # identifiants et mots de passe : l/1 et O/0 distincts

MODE = "clair"
MODULES = {}
QSS = ""


def mode_windows():
    """'sombre' si Windows est réglé en mode sombre pour les applications."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return "clair" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "sombre"
    except OSError:
        return "clair"


def appliquer(choix="clair"):
    """choix : 'clair', 'sombre' ou 'auto'. Met à jour les constantes du module et la feuille de style."""
    global MODE, MODULES, QSS
    MODE = mode_windows() if choix == "auto" else ("sombre" if choix == "sombre" else "clair")
    pal = dict(CLAIR, **SOMBRE) if MODE == "sombre" else CLAIR
    globals().update(pal)
    couleurs = COULEURS_MODULES_SOMBRE if MODE == "sombre" else COULEURS_MODULES
    MODULES = {k: {"couleur": c, "doux": melange(pal["SURFACE"], c, 0.18 if MODE == "sombre" else 0.10)}
               for k, c in couleurs.items()}
    QSS = _feuille(pal)


def _feuille(p):
    BLEU, BLEU_FONCE, BLEU_DOUX = p["BLEU"], p["BLEU_FONCE"], p["BLEU_DOUX"]
    FOND, SURFACE, SURFACE_ALT, SURFACE_HAUTE = p["FOND"], p["SURFACE"], p["SURFACE_ALT"], p["SURFACE_HAUTE"]
    NEUTRE, NEUTRE_SURVOL = p["NEUTRE"], p["NEUTRE_SURVOL"]
    BORDURE, BORDURE_FORTE, BORDURE_SURVOL, LIGNE = p["BORDURE"], p["BORDURE_FORTE"], p["BORDURE_SURVOL"], p["LIGNE"]
    TEXTE, TEXTE_DOUX, TEXTE_PALE = p["TEXTE"], p["TEXTE_DOUX"], p["TEXTE_PALE"]
    ROUGE, ROUGE_BORDURE, VERT, VERT_DOUX, VERT_BORDURE = p["ROUGE"], p["ROUGE_BORDURE"], p["VERT"], p["VERT_DOUX"], p["VERT_BORDURE"]
    DEFIL, DEFIL_SURVOL, PRIMAIRE_INACTIF = p["DEFIL"], p["DEFIL_SURVOL"], p["PRIMAIRE_INACTIF"]
    ANTHRACITE, ANTHRACITE_2 = p["ANTHRACITE"], p["ANTHRACITE_2"]
    DOUX_SURVOL = melange(BLEU_DOUX, BLEU, 0.12)
    return f"""
* {{ font-family: '{POLICE}'; }}
QWidget {{ color: {TEXTE}; font-size: 10pt; }}
QMainWindow, QWidget#Racine, QWidget#Page, QStackedWidget#Pages {{ background: {FOND}; }}
QLabel {{ background: transparent; }}
QToolTip {{ background: {ANTHRACITE}; color: white; border: none; padding: 6px 8px; border-radius: 6px; }}

/* ---- Typographie ---- */
QLabel#TitrePage {{ font-size: 19pt; font-weight: 700; color: {TEXTE}; }}
QLabel#SousTitrePage {{ font-size: 10pt; color: {TEXTE_DOUX}; }}
QLabel#TitreCarte {{ font-size: 11.5pt; font-weight: 700; color: {TEXTE}; }}
QLabel#SousTitreCarte {{ font-size: 9pt; color: {TEXTE_PALE}; }}
QLabel#Libelle {{ font-size: 9pt; font-weight: 600; color: {TEXTE_DOUX}; }}
QLabel#Discret {{ color: {TEXTE_PALE}; font-size: 9pt; }}
QLabel#Valeur {{ font-size: 10pt; font-weight: 600; color: {TEXTE}; }}

/* ---- Cartes ---- */
QFrame#Carte {{ background: {SURFACE}; border: 1px solid {BORDURE}; border-radius: 12px; }}
QFrame#Carte QLabel {{ border: none; }}
QFrame#Separateur {{ background: {BORDURE}; max-height: 1px; min-height: 1px; border: none; }}

/* ---- Champs ---- */
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QDateEdit {{
    background: {SURFACE}; border: 1px solid {BORDURE_FORTE}; border-radius: 8px;
    padding: 7px 10px; font-size: 10pt; selection-background-color: {BLEU};
}}
QLineEdit:hover, QTextEdit:hover, QComboBox:hover {{ border-color: {BORDURE_SURVOL}; }}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus {{ border: 1px solid {BLEU}; }}
QLineEdit:disabled {{ background: {FOND}; color: {TEXTE_PALE}; }}
QLineEdit#Recherche {{ padding-left: 6px; border-radius: 9px; min-height: 22px; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{ border: 1px solid {BORDURE}; background: {SURFACE_HAUTE}; selection-background-color: {BLEU_DOUX}; selection-color: {TEXTE}; outline: none; padding: 4px; }}

/* ---- Boutons ---- */
QPushButton {{ border-radius: 8px; padding: 8px 14px; font-weight: 600; font-size: 10pt; border: 1px solid transparent; }}
QPushButton:focus {{ outline: none; }}
QPushButton[variant="primaire"] {{ background: {BLEU}; color: white; }}
QPushButton[variant="primaire"]:hover {{ background: {BLEU_FONCE}; }}
QPushButton[variant="primaire"]:disabled {{ background: {PRIMAIRE_INACTIF}; }}
QPushButton[variant="secondaire"] {{ background: {SURFACE}; color: {TEXTE}; border: 1px solid {BORDURE_FORTE}; }}
QPushButton[variant="secondaire"]:hover {{ background: {NEUTRE_SURVOL}; border-color: {BORDURE_SURVOL}; }}
QPushButton[variant="doux"] {{ background: {BLEU_DOUX}; color: {BLEU}; }}
QPushButton[variant="doux"]:hover {{ background: {DOUX_SURVOL}; }}
QPushButton[variant="fantome"] {{ background: transparent; color: {TEXTE_DOUX}; }}
QPushButton[variant="fantome"]:hover {{ background: {NEUTRE}; color: {TEXTE}; }}
QPushButton[variant="danger"] {{ background: {SURFACE}; color: {ROUGE}; border: 1px solid {ROUGE_BORDURE}; }}
QPushButton[variant="danger"]:hover {{ background: {ROUGE}; color: white; border-color: {ROUGE}; }}
QPushButton[variant="succes"] {{ background: {SURFACE}; color: {VERT}; border: 1px solid {VERT_BORDURE}; }}
QPushButton[variant="succes"]:hover {{ background: {VERT_DOUX}; }}
QPushButton[variant="icone"] {{ background: transparent; padding: 6px; border-radius: 8px; }}
QPushButton[variant="icone"]:hover {{ background: {NEUTRE}; }}
QPushButton[variant="lien"] {{ background: transparent; color: {BLEU}; padding: 2px 0; font-weight: 600; }}
QPushButton[variant="lien"]:hover {{ color: {BLEU_FONCE}; text-decoration: underline; }}

/* Segments (filtres, onglets) */
QFrame#Segments {{ background: {NEUTRE}; border-radius: 9px; }}
QPushButton[variant="segment"] {{ background: transparent; color: {TEXTE_DOUX}; padding: 6px 14px; border-radius: 7px; }}
QPushButton[variant="segment"]:hover {{ color: {TEXTE}; }}
QPushButton[variant="segment"]:checked {{ background: {SURFACE_HAUTE}; color: {TEXTE}; }}

/* Étiquettes rapides (prêts) */
QPushButton[variant="puce"] {{ background: {SURFACE}; color: {TEXTE_DOUX}; border: 1px solid {BORDURE_FORTE}; border-radius: 13px; padding: 4px 12px; font-size: 9pt; }}
QPushButton[variant="puce"]:hover {{ color: {BLEU}; border-color: {BLEU}; background: {BLEU_DOUX}; }}
QPushButton[variant="puce"]:checked {{ color: {ORANGE}; border-color: {ORANGE}; background: {ORANGE_DOUX}; font-weight: 600; }}

/* ---- Tableaux ---- */
QTableWidget {{
    background: {SURFACE}; border: 1px solid {BORDURE}; border-radius: 12px;
    gridline-color: transparent; outline: none; alternate-background-color: {SURFACE_ALT};
    selection-background-color: {BLEU_DOUX}; selection-color: {TEXTE};
}}
QTableWidget::item {{ padding: 0 10px; border-bottom: 1px solid {LIGNE}; }}
QTableWidget::item:selected {{ background: {BLEU_DOUX}; color: {TEXTE}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{
    background: {SURFACE}; color: {TEXTE_PALE}; font-weight: 600; font-size: 9pt;
    padding: 10px; border: none; border-bottom: 1px solid {BORDURE};
}}
QTableCornerButton::section {{ background: {SURFACE}; border: none; }}

/* ---- Listes ---- */
QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ border-radius: 8px; padding: 2px; }}
QListWidget::item:hover {{ background: {SURFACE_ALT}; }}
QListWidget::item:selected {{ background: {BLEU_DOUX}; color: {TEXTE}; }}

/* ---- Barres de défilement ---- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: {DEFIL}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {DEFIL_SURVOL}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px 4px; }}
QScrollBar::handle:horizontal {{ background: {DEFIL}; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; width: 0; height: 0; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}

/* ---- Barre latérale ---- */
QFrame#Sidebar {{ background: {ANTHRACITE}; border: none; }}
QFrame#Sidebar QLabel {{ color: #dfe6e9; }}
QLabel#SidebarTitre {{ color: white; font-size: 12.5pt; font-weight: 700; }}
QLabel#SidebarSousTitre {{ color: #8d9aa5; font-size: 9pt; }}
QLabel#SidebarSection {{ color: #6f7d88; font-size: 8.5pt; font-weight: 600; padding-left: 14px; }}
QPushButton[variant="nav"] {{
    background: transparent; color: #b2bec3; text-align: left; padding: 8px 12px;
    border-radius: 8px; font-weight: 600; font-size: 10pt; border: none;
}}
QPushButton[variant="nav"]:hover {{ background: {ANTHRACITE_2}; color: white; }}
QPushButton[variant="nav"]:checked {{ background: #2c3a44; color: white; }}
QFrame#SessionBox {{ background: {ANTHRACITE_2}; border-radius: 10px; }}
QPushButton#BoutonRecherche {{ background: {ANTHRACITE_2}; color: #8d9aa5; font-weight: 500; padding: 8px 12px; }}
QPushButton#BoutonRecherche:hover {{ background: #33414b; color: white; }}
QLabel#RaccourciRecherche {{ color: #8d9aa5; border: 1px solid #3d4a54; border-radius: 5px; padding: 0 5px; font-size: 8pt; background: transparent; }}

/* ---- Dialogues ---- */
QDialog {{ background: {FOND}; }}
QMessageBox {{ background: {SURFACE}; }}
QMessageBox QLabel {{ font-size: 10pt; }}
QMessageBox QPushButton {{ background: {SURFACE}; border: 1px solid {BORDURE_FORTE}; min-width: 80px; }}
QMessageBox QPushButton:hover {{ background: {NEUTRE_SURVOL}; }}
QMessageBox QPushButton:default {{ background: {BLEU}; color: white; border-color: {BLEU}; }}
QInputDialog QPushButton {{ background: {SURFACE}; border: 1px solid {BORDURE_FORTE}; min-width: 80px; }}

/* ---- Notifications ---- */
QFrame#Toast {{ background: {ANTHRACITE}; border-radius: 10px; }}
QFrame#Toast QLabel {{ color: white; font-weight: 600; }}

QProgressBar {{ background: {NEUTRE}; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {BLEU}; border-radius: 3px; }}
"""


appliquer("clair")
