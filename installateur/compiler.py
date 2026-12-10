"""Compile l'installateur graphique avec le csc.exe du .NET Framework 4.8 (présent dans Windows).

    py -3 installateur/compiler.py <sortie.exe> [<moteur Inno à embarquer>]

Sans moteur : net-install (télécharge la dernière version sur GitHub).
Avec moteur : installateur hors ligne (le moteur Inno est embarqué comme ressource « charge »).
"""
import os
import re
import subprocess
import tempfile
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
REFERENCES = ["System.dll", "System.Drawing.dll", "System.Windows.Forms.dll", "System.Web.Extensions.dll"]


def trouver_csc() -> str:
    windir = os.environ.get("WINDIR", r"C:\Windows")
    for cadre in ("Framework64", "Framework"):
        chemin = os.path.join(windir, "Microsoft.NET", cadre, "v4.0.30319", "csc.exe")
        if os.path.isfile(chemin):
            return chemin
    raise RuntimeError("csc.exe du .NET Framework 4 introuvable")


def compiler_source(source: str, sortie: str, cible: str = "winexe", options=()) -> str:
    sortie = os.path.abspath(sortie)
    commande = [trouver_csc(), "/nologo", "/optimize+", "/codepage:65001", f"/target:{cible}", f"/out:{sortie}"]
    commande += [f"/reference:{r}" for r in REFERENCES] + list(options) + [source]
    p = subprocess.run(commande, capture_output=True, text=True, encoding="oem", errors="replace")
    if p.returncode != 0 or not os.path.isfile(sortie):
        raise RuntimeError(f"Échec de la compilation de {os.path.basename(source)} :\n{p.stdout}{p.stderr}")
    return sortie


def compiler(sortie: str, charge: str = None) -> str:
    options = [
        "/win32manifest:" + os.path.join(ICI, "app.manifest"),
        "/win32icon:" + os.path.join(RACINE, "suite", "ressources", "icone.ico"),
        "/resource:" + os.path.join(ICI, "logo.png") + ",logo.png",
    ]
    if not charge:
        return compiler_source(os.path.join(ICI, "Installateur.cs"), sortie, options=options)
    options.append("/resource:" + os.path.abspath(charge) + ",charge")
    # Version affichée par la fenêtre : tirée du nom du moteur (Suite_TICE_moteur_v<version>.exe)
    m = re.match(r"Suite_TICE_moteur_v(.+)\.exe$", os.path.basename(charge), re.I)
    with tempfile.TemporaryDirectory() as d:
        if m:
            fichier = os.path.join(d, "version.txt")
            with open(fichier, "w", encoding="utf-8") as f:
                f.write(m.group(1))
            options.append("/resource:" + fichier + ",version")
        return compiler_source(os.path.join(ICI, "Installateur.cs"), sortie, options=options)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    print(compiler(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else None))
