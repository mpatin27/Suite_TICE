// Installateur de la Suite TICE aux couleurs du Service Informatique.
//
// Un seul programme, deux versions (voir compiler.py) :
//  - net-install : télécharge la dernière version sur GitHub ;
//  - hors ligne  : le moteur Inno Setup est embarqué comme ressource « charge ».
// Dans les deux cas, c'est le moteur Inno qui installe, en mode invisible.
//
// Avec /SILENT ou /VERYSILENT (mises à jour automatiques, scripts de déploiement), aucune fenêtre
// ne s'affiche : la ligne de commande est transmise telle quelle au moteur et son code de sortie est renvoyé.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Installateur de la Suite TICE")]
[assembly: AssemblyProduct("Suite TICE")]
[assembly: AssemblyCompany("Service Informatique, Lycée François 1er")]

static class Programme
{
    [STAThread]
    static int Main(string[] args)
    {
        if (EstSilencieux(args))
            return Silencieux.Executer();
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Form { Text = "Suite TICE" });
        return 0;
    }

    static bool EstSilencieux(string[] args)
    {
        foreach (string a in args)
            if (string.Equals(a, "/SILENT", StringComparison.OrdinalIgnoreCase)
                || string.Equals(a, "/VERYSILENT", StringComparison.OrdinalIgnoreCase))
                return true;
        return false;
    }
}

// Message d'erreur destiné à l'utilisateur (déjà rédigé en français).
class ErreurInstallation : Exception
{
    public ErreurInstallation(string message) : base(message) { }
}

static class Silencieux
{
    public static int Executer()
    {
        string dossier = null;
        try
        {
            string moteur;
            if (Moteur.EstHorsLigne())
            {
                dossier = Moteur.DossierTemporaire();
                moteur = Moteur.Extraire(dossier);
            }
            else
            {
                InfoVersion info = Reseau.DerniereVersion();
                dossier = Moteur.DossierTemporaire();
                moteur = Reseau.Telecharger(info, dossier, null);
            }
            return Moteur.Lancer(moteur, Moteur.ParametresBruts());
        }
        catch (Exception e)
        {
            Journal.Ecrire(e is ErreurInstallation ? e.Message : e.ToString());
            return 1;
        }
        finally
        {
            Moteur.Supprimer(dossier);
        }
    }
}

static class Journal
{
    // Mode silencieux : pas de fenêtre, les erreurs sont notées ici.
    public static string Chemin
    {
        get { return Path.Combine(Path.GetTempPath(), "SuiteTICE_installateur.log"); }
    }

    public static void Ecrire(string message)
    {
        try { File.AppendAllText(Chemin, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "  " + message + Environment.NewLine); }
        catch (IOException) { }
    }
}

static class Moteur
{
    public static bool EstHorsLigne()
    {
        return Assembly.GetExecutingAssembly().GetManifestResourceInfo("charge") != null;
    }

    public static string DossierTemporaire()
    {
        string d = Path.Combine(Path.GetTempPath(), "SuiteTICE_" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(d);
        return d;
    }

    // Extrait le moteur Inno embarqué ; renvoie son chemin.
    public static string Extraire(string dossier)
    {
        string chemin = Path.Combine(dossier, "moteur.exe");
        using (Stream source = Assembly.GetExecutingAssembly().GetManifestResourceStream("charge"))
        using (FileStream cible = File.Create(chemin))
            source.CopyTo(cible);
        return chemin;
    }

    // Paramètres reçus, à l'identique : la ligne de commande brute sans le nom du programme.
    // Inno lit ses paramètres avec ses propres règles : les ré-échapper risquerait de les altérer.
    public static string ParametresBruts()
    {
        string ligne = Environment.CommandLine.TrimStart();
        int fin;
        if (ligne.StartsWith("\""))
        {
            fin = ligne.IndexOf('"', 1);
            fin = fin < 0 ? ligne.Length : fin + 1;
        }
        else
        {
            fin = ligne.IndexOfAny(new[] { ' ', '\t' });
            if (fin < 0) fin = ligne.Length;
        }
        return ligne.Substring(fin).TrimStart(' ', '\t');
    }

    // Paramètre construit par l'installateur (fenêtre) : entre guillemets s'il contient un espace.
    // Inno ne connaît pas d'échappement : un guillemet dans la valeur est retiré.
    public static string Citer(string valeur)
    {
        valeur = valeur.Replace("\"", "");
        return valeur.IndexOfAny(new[] { ' ', '\t' }) >= 0 ? "\"" + valeur + "\"" : valeur;
    }

    public static int Lancer(string moteur, string parametres)
    {
        var info = new ProcessStartInfo(moteur, parametres) { UseShellExecute = false };
        using (Process p = Process.Start(info))
        {
            p.WaitForExit();
            return p.ExitCode;
        }
    }

    // Le moteur peut garder son fichier ouvert quelques instants après sa sortie.
    public static void Supprimer(string dossier)
    {
        if (dossier == null) return;
        for (int essai = 0; essai < 20 && Directory.Exists(dossier); essai++)
        {
            try { Directory.Delete(dossier, true); }
            catch (IOException) { Thread.Sleep(250); }
            catch (UnauthorizedAccessException) { Thread.Sleep(250); }
        }
    }
}

// Version publiée sur GitHub : le fichier hors ligne Setup_Suite_TICE_v<version>.exe.
class InfoVersion
{
    public string Version;
    public string Nom;
    public string Url;
    public long Taille;
    public string Sha256;   // vide si GitHub n'a pas fourni d'empreinte
}

static class Reseau
{
    const string Api = "https://api.github.com/repos/mpatin27/Suite_TICE/releases/latest";
    const string Agent = "Suite-TICE-installateur";

    static Reseau()
    {
        ServicePointManager.SecurityProtocol |= (SecurityProtocolType)3072;   // TLS 1.2
    }

    // Même réseau que le navigateur : proxy de Windows, identification automatique au proxy.
    static HttpWebRequest Requete(string url, int delai)
    {
        var r = (HttpWebRequest)WebRequest.Create(url);
        r.UserAgent = Agent;
        r.Timeout = delai;
        r.ReadWriteTimeout = 30000;
        r.UseDefaultCredentials = true;
        IWebProxy proxy = WebRequest.DefaultWebProxy;
        if (proxy != null)
        {
            proxy.Credentials = CredentialCache.DefaultCredentials;
            r.Proxy = proxy;
        }
        return r;
    }

    public static InfoVersion DerniereVersion()
    {
        string url = Environment.GetEnvironmentVariable("SUITE_TICE_API");
        if (string.IsNullOrEmpty(url)) url = Api;
        string json;
        try
        {
            HttpWebRequest r = Requete(url, 15000);
            r.Accept = "application/vnd.github+json";
            using (var reponse = (HttpWebResponse)r.GetResponse())
            using (var lecteur = new StreamReader(reponse.GetResponseStream(), Encoding.UTF8))
                json = lecteur.ReadToEnd();
        }
        catch (WebException e)
        {
            throw new ErreurInstallation("Impossible de joindre GitHub : " + MessageReseau(e) + ".");
        }
        try
        {
            var d = (Dictionary<string, object>)new System.Web.Script.Serialization.JavaScriptSerializer().DeserializeObject(json);
            foreach (object o in (IEnumerable)d["assets"])
            {
                var a = (Dictionary<string, object>)o;
                string nom = (string)a["name"];
                if (!nom.StartsWith("Setup_Suite_TICE_v", StringComparison.OrdinalIgnoreCase)
                    || !nom.EndsWith(".exe", StringComparison.OrdinalIgnoreCase))
                    continue;
                object digest;
                a.TryGetValue("digest", out digest);
                return new InfoVersion
                {
                    Version = ((string)d["tag_name"]).TrimStart('v', 'V'),
                    Nom = nom,
                    Url = (string)a["browser_download_url"],
                    Taille = Convert.ToInt64(a["size"]),
                    Sha256 = (digest as string ?? "").Replace("sha256:", "").ToLowerInvariant(),
                };
            }
        }
        catch (Exception e)
        {
            if (e is ErreurInstallation) throw;
            throw new ErreurInstallation("Réponse de GitHub illisible.");
        }
        throw new ErreurInstallation("La dernière version publiée ne contient pas d'installateur.");
    }

    // Télécharge le fichier dans « dossier », vérifie sa taille et son empreinte ; renvoie son chemin.
    public static string Telecharger(InfoVersion info, string dossier, Action<long, long> progression)
    {
        string chemin = Path.Combine(dossier, Path.GetFileName(info.Nom));
        long recu = 0;
        try
        {
            using (var reponse = (HttpWebResponse)Requete(info.Url, 30000).GetResponse())
            using (Stream source = reponse.GetResponseStream())
            using (FileStream cible = File.Create(chemin))
            using (SHA256 sha = SHA256.Create())
            {
                long total = reponse.ContentLength > 0 ? reponse.ContentLength : info.Taille;
                var tampon = new byte[81920];
                int n;
                while ((n = source.Read(tampon, 0, tampon.Length)) > 0)
                {
                    cible.Write(tampon, 0, n);
                    sha.TransformBlock(tampon, 0, n, null, 0);
                    recu += n;
                    if (progression != null) progression(recu, total);
                }
                sha.TransformFinalBlock(tampon, 0, 0);
                if ((info.Taille > 0 && recu != info.Taille) || (total > 0 && recu != total))
                    throw new ErreurInstallation("Téléchargement incomplet (" + recu + " octets sur " + total + "). Réessayez.");
                string empreinte = BitConverter.ToString(sha.Hash).Replace("-", "").ToLowerInvariant();
                if (info.Sha256.Length > 0 && empreinte != info.Sha256)
                    throw new ErreurInstallation("Le fichier téléchargé est altéré (empreinte SHA-256 incorrecte). Réessayez.");
            }
        }
        catch (WebException e)
        {
            throw new ErreurInstallation("Téléchargement impossible : " + MessageReseau(e) + ".");
        }
        catch (IOException)
        {
            throw new ErreurInstallation("Téléchargement interrompu (" + recu + " octets reçus). Réessayez.");
        }
        return chemin;
    }

    // Mêmes phrases que l'application (suite/connexion.py).
    public static string MessageReseau(WebException e)
    {
        var http = e.Response as HttpWebResponse;
        if (e.Status == WebExceptionStatus.ProtocolError && http != null)
        {
            switch ((int)http.StatusCode)
            {
                case 407: return "le proxy du réseau demande une identification";
                case 403: return "accès refusé (filtrage du réseau ou limite de requêtes GitHub)";
                case 404: return "introuvable";
                case 429: return "trop de requêtes vers GitHub, réessayez plus tard";
                default: return "GitHub a répondu " + (int)http.StatusCode;
            }
        }
        switch (e.Status)
        {
            case WebExceptionStatus.Timeout: return "délai dépassé : le proxy ou le pare-feu bloque peut-être GitHub";
            case WebExceptionStatus.NameResolutionFailure: return "nom de serveur introuvable : pas d'accès à Internet ou DNS indisponible";
            case WebExceptionStatus.ProxyNameResolutionFailure: return "proxy du réseau introuvable";
            case WebExceptionStatus.ConnectFailure: return "connexion impossible : le proxy ou le pare-feu bloque peut-être GitHub";
            case WebExceptionStatus.TrustFailure: return "certificat refusé (filtrage HTTPS du réseau ?)";
            case WebExceptionStatus.SecureChannelFailure: return "erreur de sécurité de la connexion (certificat refusé)";
            case WebExceptionStatus.ConnectionClosed:
            case WebExceptionStatus.ReceiveFailure: return "connexion interrompue";
            default: return e.Message;
        }
    }
}
