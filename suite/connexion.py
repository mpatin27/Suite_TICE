"""
Accès HTTPS pour les mises à jour, par la même pile réseau que le navigateur (WinINet) :
proxy des paramètres Windows ou script PAC, identification automatique au proxy avec la session
Windows (NTLM, Kerberos), certificats du magasin Windows (filtrage HTTPS de l'établissement).
Si WinINet échoue, urllib prend le relais (variables HTTPS_PROXY, autres environnements).
"""
import ctypes
import socket
import ssl
import sys
import urllib.error
import urllib.request
from ctypes import wintypes

AGENT = "Suite-TICE-maj"


class ErreurConnexion(Exception):
    """Message lisible par l'utilisateur ; code : statut HTTP s'il y en a un."""

    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


MESSAGES_HTTP = {
    407: "le proxy du réseau demande une identification",
    403: "accès refusé (filtrage du réseau ou limite de requêtes GitHub)",
    404: "introuvable",
    429: "trop de requêtes vers GitHub, réessayez plus tard",
}

# Codes d'erreur WinINet (wininet.h)
MESSAGES_WININET = {
    12002: "délai dépassé : le proxy ou le pare-feu bloque peut-être GitHub",
    12007: "nom de serveur introuvable : pas d'accès à Internet ou DNS indisponible",
    12029: "connexion impossible : le proxy ou le pare-feu bloque peut-être GitHub",
    12030: "connexion interrompue",
    12031: "connexion réinitialisée par le réseau",
    12038: "certificat du serveur refusé (nom incorrect)",
    12037: "certificat du serveur expiré, ou horloge du poste incorrecte",
    12044: "le serveur demande un certificat client",
    12045: "certificat refusé : autorité inconnue (filtrage HTTPS du réseau ?)",
    12057: "vérification de révocation du certificat impossible",
    12152: "réponse invalide du serveur ou du proxy",
    12175: "erreur de sécurité de la connexion (certificat refusé)",
    12180: "détection automatique du proxy impossible",
}


def message_http(code):
    return MESSAGES_HTTP.get(code, f"GitHub a répondu {code}")


def message_urllib(e):
    """Traduit une exception urllib en phrase compréhensible."""
    if isinstance(e, urllib.error.HTTPError):
        return message_http(e.code)
    raison = getattr(e, "reason", e)
    texte = str(raison)
    if "407" in texte:
        return MESSAGES_HTTP[407]
    if isinstance(raison, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in texte:
        return "certificat refusé (filtrage HTTPS du réseau ?)"
    if isinstance(raison, (socket.timeout, TimeoutError)) or "timed out" in texte:
        return MESSAGES_WININET[12002]
    if isinstance(raison, socket.gaierror):
        return MESSAGES_WININET[12007]
    if isinstance(raison, ConnectionRefusedError):
        return "connexion refusée : le proxy ou le pare-feu bloque peut-être GitHub"
    if isinstance(raison, ConnectionResetError):
        return MESSAGES_WININET[12031]
    return texte or raison.__class__.__name__


# ---------------------------------------------------------------------------
# WinINet
# ---------------------------------------------------------------------------

INTERNET_OPEN_TYPE_PRECONFIG = 0
INTERNET_OPTION_CONNECT_TIMEOUT, INTERNET_OPTION_SEND_TIMEOUT, INTERNET_OPTION_RECEIVE_TIMEOUT = 2, 5, 6
DRAPEAUX = (0x80000000      # INTERNET_FLAG_RELOAD : jamais depuis le cache
            | 0x04000000    # INTERNET_FLAG_NO_CACHE_WRITE
            | 0x00400000    # INTERNET_FLAG_KEEP_CONNECTION : nécessaire à l'identification NTLM
            | 0x00000200)   # INTERNET_FLAG_NO_UI
HTTP_QUERY_FLAG_NUMBER, HTTP_QUERY_STATUS_CODE, HTTP_QUERY_CONTENT_LENGTH = 0x20000000, 19, 5


def _wininet():
    if sys.platform != "win32":
        return None
    try:
        w = ctypes.WinDLL("wininet", use_last_error=True)
    except OSError:
        return None
    w.InternetOpenW.restype = ctypes.c_void_p
    w.InternetOpenW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    w.InternetOpenUrlW.restype = ctypes.c_void_p
    w.InternetOpenUrlW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                   wintypes.DWORD, ctypes.c_void_p]
    w.InternetSetOptionW.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    w.HttpQueryInfoW.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                                 ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)]
    w.InternetReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    w.InternetCloseHandle.argtypes = [ctypes.c_void_p]
    return w


class _ReponseWinINet:
    def __init__(self, url, entetes, delai):
        self.w = w = _wininet()
        self.session = self.requete = None
        self.session = w.InternetOpenW(AGENT, INTERNET_OPEN_TYPE_PRECONFIG, None, None, 0)
        if not self.session:
            self._echec()
        ms = wintypes.DWORD(int(delai * 1000))
        for opt in (INTERNET_OPTION_CONNECT_TIMEOUT, INTERNET_OPTION_SEND_TIMEOUT, INTERNET_OPTION_RECEIVE_TIMEOUT):
            w.InternetSetOptionW(self.session, opt, ctypes.byref(ms), ctypes.sizeof(ms))
        texte = "".join(f"{k}: {v}\r\n" for k, v in entetes.items())
        self.requete = w.InternetOpenUrlW(self.session, url, texte or None, len(texte), DRAPEAUX, None)
        if not self.requete:
            self._echec()
        self.statut = self._nombre(HTTP_QUERY_STATUS_CODE) or 0
        self.taille = self._nombre(HTTP_QUERY_CONTENT_LENGTH) or 0
        if self.statut != 200:
            self.fermer()
            raise ErreurConnexion(message_http(self.statut), self.statut)

    def _echec(self):
        code = ctypes.get_last_error()
        self.fermer()
        raise ErreurConnexion(MESSAGES_WININET.get(code, f"erreur réseau Windows {code}"))

    def _nombre(self, info):
        v, n = wintypes.DWORD(0), wintypes.DWORD(ctypes.sizeof(wintypes.DWORD))
        ok = self.w.HttpQueryInfoW(self.requete, info | HTTP_QUERY_FLAG_NUMBER, ctypes.byref(v), ctypes.byref(n), None)
        return v.value if ok else None

    def lire(self, taille=256 * 1024):
        tampon = ctypes.create_string_buffer(taille)
        lu = wintypes.DWORD(0)
        if not self.w.InternetReadFile(self.requete, tampon, taille, ctypes.byref(lu)):
            self._echec()
        return tampon.raw[:lu.value]

    def fermer(self):
        for attr in ("requete", "session"):
            h = getattr(self, attr, None)
            if h:
                self.w.InternetCloseHandle(h)
                setattr(self, attr, None)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.fermer()


class _ReponseUrllib:
    def __init__(self, url, entetes, delai):
        try:
            self.r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT, **entetes}),
                                            timeout=delai)
        except Exception as e:
            raise ErreurConnexion(message_urllib(e), getattr(e, "code", None)) from e
        self.statut = self.r.status
        self.taille = int(self.r.headers.get("Content-Length") or 0)

    def lire(self, taille=256 * 1024):
        try:
            return self.r.read(taille)
        except Exception as e:
            raise ErreurConnexion(message_urllib(e)) from e

    def fermer(self):
        self.r.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.fermer()


def ouvrir(url, entetes=None, delai=15):
    """
    Ouvre une URL HTTPS ; renvoie un objet avec statut, taille, lire(n) et fermer() (gestionnaire de contexte).
    Lève ErreurConnexion avec un message compréhensible.
    """
    entetes = dict(entetes or {})
    premiere = None
    if _wininet() is not None:
        try:
            return _ReponseWinINet(url, entetes, delai)
        except ErreurConnexion as e:
            if e.code is not None:          # le serveur a répondu (404, 407…) : inutile d'insister
                raise
            premiere = e
    try:
        return _ReponseUrllib(url, entetes, delai)
    except ErreurConnexion as e:
        if premiere is not None and e.code is None:
            raise premiere from e           # le message de la pile Windows est le plus parlant
        raise


def lire_tout(url, entetes=None, delai=15):
    with ouvrir(url, entetes, delai) as r:
        morceaux = []
        while True:
            bloc = r.lire()
            if not bloc:
                return b"".join(morceaux)
            morceaux.append(bloc)
