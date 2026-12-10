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
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using Microsoft.Win32;
using System.Windows.Forms;

[assembly: AssemblyTitle("Installateur de la Suite TICE")]
[assembly: AssemblyProduct("Suite TICE")]
[assembly: AssemblyCompany("Service Informatique, Lycée François 1er")]

static class Programme
{
    [STAThread]
    static int Main(string[] args)
    {
        if (EstSilencieux(Moteur.ParametresBruts()))
            return Silencieux.Executer();
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Fenetre());
        return 0;
    }

    // Découpe la ligne comme Inno (règles Delphi : un guillemet ouvre ou ferme, sans échappement).
    // Les règles de .NET (args) traitent \" comme un guillemet échappé : un /DOSSIER="C:\x\" avalerait /VERYSILENT.
    static bool EstSilencieux(string parametres)
    {
        foreach (string a in Moteur.DecouperCommeInno(parametres))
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

    public static List<string> DecouperCommeInno(string ligne)
    {
        var liste = new List<string>();
        var courant = new StringBuilder();
        bool guillemets = false, jeton = false;
        foreach (char c in ligne)
        {
            if (c == '"') { guillemets = !guillemets; jeton = true; }
            else if ((c == ' ' || c == '\t') && !guillemets)
            {
                if (jeton) liste.Add(courant.ToString());
                courant.Length = 0; jeton = false;
            }
            else { courant.Append(c); jeton = true; }
        }
        if (jeton) liste.Add(courant.ToString());
        return liste;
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
            using (var corps = new MemoryStream())
            {
                reponse.GetResponseStream().CopyTo(corps);
                if (reponse.ContentLength > 0 && corps.Length < reponse.ContentLength)
                    throw new IOException("réponse incomplète");
                json = Encoding.UTF8.GetString(corps.ToArray());
            }
        }
        catch (WebException e)
        {
            throw new ErreurInstallation("Impossible de joindre GitHub : " + MessageReseau(e) + ".");
        }
        catch (IOException)
        {
            throw new ErreurInstallation("Impossible de joindre GitHub : connexion interrompue.");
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

// ---------------------------------------------------------------------------------------- Fenêtre
static class Installation
{
    public const string Parametres = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /CURRENTUSER /SANSRELANCE";
    const string Cle = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\{E2C05B0C-879D-4292-B33D-9CA59B58BEF5}_is1";

    public static string ExeInstalle
    {
        get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), @"Suite_TICE\Suite_TICE.exe"); }
    }

    // Version déjà installée (clé de désinstallation Inno), ou null.
    public static string VersionInstallee()
    {
        var emplacements = new[] {
            new { Ruche = RegistryHive.CurrentUser, Vue = RegistryView.Default },
            new { Ruche = RegistryHive.LocalMachine, Vue = RegistryView.Registry32 },
            new { Ruche = RegistryHive.LocalMachine, Vue = RegistryView.Registry64 } };
        foreach (var e in emplacements)
        {
            try
            {
                using (RegistryKey racine = RegistryKey.OpenBaseKey(e.Ruche, e.Vue))
                using (RegistryKey cle = racine.OpenSubKey(Cle))
                {
                    object v = cle == null ? null : cle.GetValue("DisplayVersion");
                    if (v != null) return v.ToString();
                }
            }
            catch (Exception) { }
        }
        return File.Exists(ExeInstalle) ? "" : null;
    }

    // Ferme proprement la Suite TICE ouverte (comme un clic sur ×) avant d'installer : Inno, en mode invisible,
    // abandonne s'il ne peut pas fermer tous ses processus (le moteur web de Qt n'a pas de fenêtre).
    public static void FermerApplication()
    {
        string dossier = Path.GetDirectoryName(ExeInstalle);
        List<Process> ouverts = Processus(dossier);
        if (ouverts.Count == 0) return;
        foreach (Process p in ouverts)
            if (string.Equals(p.ProcessName, "Suite_TICE", StringComparison.OrdinalIgnoreCase))
                p.CloseMainWindow();
        for (int i = 0; i < 40; i++)
        {
            Thread.Sleep(500);
            if (Processus(dossier).Count == 0) return;
        }
        throw new ErreurInstallation("La Suite TICE est encore ouverte. Fermez-la, puis cliquez sur « Réessayer ».");
    }

    static List<Process> Processus(string dossier)
    {
        var liste = new List<Process>();
        string prefixe = dossier.TrimEnd('\\') + "\\";
        foreach (Process p in Process.GetProcesses())
        {
            try
            {
                if (p.MainModule.FileName.StartsWith(prefixe, StringComparison.OrdinalIgnoreCase)) liste.Add(p);
            }
            catch (Exception) { }   // processus système ou déjà terminé
        }
        return liste;
    }

    // Version embarquée (installateur hors ligne), ou null.
    public static string VersionEmbarquee()
    {
        using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream("version"))
        {
            if (s == null) return null;
            using (var l = new StreamReader(s, Encoding.UTF8)) return l.ReadToEnd().Trim();
        }
    }
}

enum Etape { Accueil, Options, Telechargement, Installation, Termine, Erreur }

class Fenetre : Form
{
    static readonly Color Nuit = Color.FromArgb(0x14, 0x27, 0x5e);
    static readonly Color Bleu = Color.FromArgb(0x25, 0x63, 0xd6);
    static readonly Color Turquoise = Color.FromArgb(0x18, 0xb4, 0xc8);
    static readonly Color Orange = Color.FromArgb(0xf2, 0x8c, 0x28);
    static readonly Color Texte = Color.FromArgb(0x1f, 0x2a, 0x3c);
    static readonly Color Gris = Color.FromArgb(0x5b, 0x65, 0x76);
    static readonly Color Clair = Color.FromArgb(0x9f, 0xd8, 0xe3);
    static readonly Color Piste = Color.FromArgb(0xe5, 0xeb, 0xf3);

    readonly float S;                       // facteur d'échelle (DPI)
    readonly Font fTitre, fSousTitre, fTexte, fFort, fBouton;
    readonly Image logo;
    readonly bool horsLigne = Moteur.EstHorsLigne();
    readonly string versionInstallee = Installation.VersionInstallee();

    Etape etape = Etape.Accueil;
    string version;                         // version qui sera installée
    InfoVersion info;                       // net-install : fichier à télécharger
    string message = "";                    // erreur affichée
    long recu, total;
    int marquee;
    bool survolBouton, survolLien;
    string dossierTemp;
    Rectangle rBouton, rLien, rFermer, rBarre;
    readonly System.Windows.Forms.Timer minuterie = new System.Windows.Forms.Timer { Interval = 30 };
    readonly TextBox champDossier = new TextBox(), champPortail = new TextBox();
    readonly CheckBox caseBureau = new CheckBox { Text = "Créer un raccourci sur le Bureau", Checked = true };
    readonly Button boutonParcourir = new Button { Text = "Parcourir…" };
    readonly Label lDossier = new Label { Text = "Dossier des données partagé" };
    readonly Label lPortail = new Label { Text = "Adresse du portail" };

    public Fenetre()
    {
        using (Graphics g = CreateGraphics()) S = g.DpiX / 96f;
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(P(460), P(520));
        BackColor = Color.White;
        Text = "Installation de la Suite TICE";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        DoubleBuffered = true;
        KeyPreview = true;
        fTitre = new Font("Segoe UI Semibold", 22 * S, GraphicsUnit.Pixel);
        fSousTitre = new Font("Segoe UI", 13 * S, GraphicsUnit.Pixel);
        fTexte = new Font("Segoe UI", 13.5f * S, GraphicsUnit.Pixel);
        fFort = new Font("Segoe UI Semibold", 15 * S, GraphicsUnit.Pixel);
        fBouton = new Font("Segoe UI Semibold", 14.5f * S, GraphicsUnit.Pixel);
        using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream("logo.png"))
            logo = Image.FromStream(new MemoryStream(LireTout(s)));
        version = horsLigne ? Installation.VersionEmbarquee() : null;

        PreparerOptions();
        minuterie.Tick += delegate { marquee = (marquee + P(5)) % (rBarre.Width * 2 + 1); Invalidate(rBarre); };
        Shown += delegate { if (!horsLigne) ChercherVersion(); };
        FormClosed += delegate { Moteur.Supprimer(dossierTemp); };
    }

    int P(float v) { return (int)Math.Round(v * S); }

    static byte[] LireTout(Stream s)
    {
        using (var m = new MemoryStream()) { s.CopyTo(m); return m.ToArray(); }
    }

    // Ombre portée de la fenêtre sans bordure
    protected override CreateParams CreateParams
    {
        get { CreateParams cp = base.CreateParams; cp.ClassStyle |= 0x20000; return cp; }
    }

    // ------------------------------------------------------------------ options d'installation
    void PreparerOptions()
    {
        int x = P(40), l = P(380);
        foreach (Control c in new Control[] { lDossier, lPortail, caseBureau })
        {
            c.Font = fTexte; c.ForeColor = Texte; c.AutoSize = true; c.BackColor = Color.White;
        }
        foreach (TextBox t in new[] { champDossier, champPortail }) t.Font = fTexte;
        boutonParcourir.Font = fTexte;
        lDossier.Location = new Point(x, P(252));
        champDossier.SetBounds(x, P(276), l - P(110), P(28));
        boutonParcourir.SetBounds(x + l - P(102), P(275), P(102), champDossier.Height + P(2));
        lPortail.Location = new Point(x, P(316));
        champPortail.SetBounds(x, P(340), l, P(28));
        caseBureau.Location = new Point(x, P(380));
        boutonParcourir.Click += delegate
        {
            using (var d = new FolderBrowserDialog { Description = "Dossier des données partagé (sur le serveur)" })
                if (d.ShowDialog(this) == DialogResult.OK) champDossier.Text = d.SelectedPath;
        };
        foreach (Control c in new Control[] { lDossier, champDossier, boutonParcourir, lPortail, champPortail, caseBureau })
        {
            c.Visible = false;
            Controls.Add(c);
        }
        champDossier.HandleCreated += delegate { Indice(champDossier, @"Vide : garder le réglage actuel"); };
        champPortail.HandleCreated += delegate { Indice(champPortail, "Vide : garder le réglage actuel"); };
    }

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, string l);
    [DllImport("user32.dll")]
    static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, IntPtr l);
    [DllImport("user32.dll")]
    static extern bool ReleaseCapture();

    static void Indice(TextBox t, string texte) { SendMessage(t.Handle, 0x1501, (IntPtr)1, texte); }

    string ParametresOptions()
    {
        var sb = new StringBuilder(Installation.Parametres);
        if (champDossier.Text.Trim().Length > 0) sb.Append(" " + Moteur.Citer("/DOSSIER=" + champDossier.Text.Trim()));
        if (champPortail.Text.Trim().Length > 0) sb.Append(" " + Moteur.Citer("/PORTAIL=" + champPortail.Text.Trim()));
        if (!caseBureau.Checked) sb.Append(" /BUREAU=0");
        return sb.ToString();
    }

    // ------------------------------------------------------------------ déroulement
    void Aller(Etape e)
    {
        etape = e;
        bool options = e == Etape.Options;
        foreach (Control c in new Control[] { lDossier, champDossier, boutonParcourir, lPortail, champPortail, caseBureau })
            c.Visible = options;
        if (e == Etape.Installation) minuterie.Start(); else minuterie.Stop();
        Cursor = Cursors.Default;
        Invalidate();
    }

    void Ui(Action a)
    {
        if (IsDisposed) return;
        try { BeginInvoke(a); } catch (InvalidOperationException) { }
    }

    void ChercherVersion()
    {
        new Thread(() =>
        {
            try { InfoVersion i = Reseau.DerniereVersion(); Ui(() => { info = i; version = i.Version; Invalidate(); }); }
            catch (Exception) { }   // signalé au clic sur « Installer »
        }) { IsBackground = true }.Start();
    }

    void Installer()
    {
        string parametres = ParametresOptions();
        Aller(horsLigne ? Etape.Installation : Etape.Telechargement);
        new Thread(() =>
        {
            try
            {
                Moteur.Supprimer(dossierTemp);
                dossierTemp = Moteur.DossierTemporaire();
                string moteur;
                if (horsLigne)
                    moteur = Moteur.Extraire(dossierTemp);
                else
                {
                    InfoVersion i = info ?? Reseau.DerniereVersion();
                    Ui(() => { info = i; version = i.Version; });
                    moteur = Reseau.Telecharger(i, dossierTemp, (r, t) => Ui(() => { recu = r; total = t; Invalidate(); }));
                    Ui(() => Aller(Etape.Installation));
                }
                Installation.FermerApplication();
                int code = Moteur.Lancer(moteur, parametres);
                if (code == 5)
                    throw new ErreurInstallation("L'installation a été interrompue : un fichier de la Suite TICE est encore utilisé. Fermez la Suite TICE, puis cliquez sur « Réessayer ».");
                if (code != 0)
                    throw new ErreurInstallation("L'installation a échoué (code " + code + "). Fermez la Suite TICE si elle est ouverte, puis réessayez.");
                Ui(() => Aller(Etape.Termine));
            }
            catch (Exception e)
            {
                string texte = e is ErreurInstallation ? e.Message : "Erreur inattendue : " + e.Message;
                Ui(() => { message = texte; Aller(Etape.Erreur); });
            }
        }) { IsBackground = true }.Start();
    }

    bool Occupe { get { return etape == Etape.Telechargement || etape == Etape.Installation; } }

    void ActionPrincipale()
    {
        switch (etape)
        {
            case Etape.Accueil:
            case Etape.Options:
            case Etape.Erreur: Installer(); break;
            case Etape.Termine:
                try { Process.Start(new ProcessStartInfo(Installation.ExeInstalle) { WorkingDirectory = Path.GetDirectoryName(Installation.ExeInstalle) }); }
                catch (Exception) { }
                Close();
                break;
        }
    }

    void ActionLien()
    {
        switch (etape)
        {
            case Etape.Accueil: Aller(Etape.Options); break;
            case Etape.Options: Aller(Etape.Accueil); break;
            case Etape.Termine:
            case Etape.Erreur: Close(); break;
        }
    }

    // ------------------------------------------------------------------ souris et clavier
    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        bool b = !rBouton.IsEmpty && rBouton.Contains(e.Location), l = !rLien.IsEmpty && rLien.Contains(e.Location);
        bool f = !Occupe && rFermer.Contains(e.Location);
        Cursor = b || l || f ? Cursors.Hand : Cursors.Default;
        if (b != survolBouton || l != survolLien) { survolBouton = b; survolLien = l; Invalidate(); }
    }

    protected override void OnMouseDown(MouseEventArgs e)
    {
        base.OnMouseDown(e);
        if (e.Button != MouseButtons.Left) return;
        if (!Occupe && rFermer.Contains(e.Location)) Close();
        else if (!rBouton.IsEmpty && rBouton.Contains(e.Location)) ActionPrincipale();
        else if (!rLien.IsEmpty && rLien.Contains(e.Location)) ActionLien();
        else if (e.Y < P(232))
        {
            ReleaseCapture();                                         // déplacer la fenêtre par l'en-tête
            SendMessage(Handle, 0xA1, (IntPtr)2, IntPtr.Zero);
        }
    }

    protected override void OnKeyDown(KeyEventArgs e)
    {
        base.OnKeyDown(e);
        if (e.KeyCode == Keys.Enter && !Occupe && !boutonParcourir.Focused) { ActionPrincipale(); e.Handled = true; }
        if (e.KeyCode == Keys.Escape && !Occupe) Close();
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (Occupe && e.CloseReason == CloseReason.UserClosing) e.Cancel = true;   // pas d'abandon en pleine installation
        base.OnFormClosing(e);
    }

    // ------------------------------------------------------------------ dessin
    static GraphicsPath Arrondi(RectangleF r, float rayon)
    {
        var p = new GraphicsPath();
        float d = rayon * 2;
        p.AddArc(r.X, r.Y, d, d, 180, 90);
        p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
        p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        p.CloseFigure();
        return p;
    }

    void Ecrire(Graphics g, string texte, Font f, Color c, Rectangle r, TextFormatFlags extra)
    {
        TextRenderer.DrawText(g, texte, f, r, c, TextFormatFlags.NoPadding | TextFormatFlags.HorizontalCenter | extra);
    }

    void Degrade(Graphics g, RectangleF r, float rayon)
    {
        using (var b = new LinearGradientBrush(new RectangleF(r.X - 1, r.Y, r.Width + 2, r.Height), Bleu, Turquoise, 0f))
        using (GraphicsPath p = Arrondi(r, rayon))
            g.FillPath(b, p);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        int L = ClientSize.Width, H = P(232);

        // En-tête bleu nuit, puis le filet dégradé aux couleurs du service
        using (var b = new SolidBrush(Nuit)) g.FillRectangle(b, 0, 0, L, H);
        using (var b = new LinearGradientBrush(new Rectangle(0, H, L, P(4)), Bleu, Turquoise, 0f)) g.FillRectangle(b, 0, H, L, P(4));

        var tuile = new RectangleF((L - P(92)) / 2f, P(36), P(92), P(92));
        Degrade(g, tuile, P(20));
        g.DrawImage(logo, tuile.X + P(14), tuile.Y + P(14), P(64), P(64));
        if (etape == Etape.Termine)
        {
            var pastille = new RectangleF(tuile.Right - P(22), tuile.Bottom - P(22), P(32), P(32));
            using (var b = new SolidBrush(Orange)) g.FillEllipse(b, pastille);
            using (var p = new Pen(Color.White, P(3)) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round })
                g.DrawLines(p, new[] {
                    new PointF(pastille.X + P(9), pastille.Y + P(16.5f)),
                    new PointF(pastille.X + P(14), pastille.Y + P(21)),
                    new PointF(pastille.X + P(23), pastille.Y + P(11)) });
        }
        bool fini = etape == Etape.Termine;
        Ecrire(g, fini ? "C'est installé" : "Suite TICE", fTitre, Color.White, new Rectangle(0, P(144), L, P(34)), 0);
        Ecrire(g, fini ? "Suite TICE " + version : "Service Informatique, Lycée François 1er", fSousTitre, Clair,
               new Rectangle(0, P(182), L, P(22)), 0);

        // Fermer (×)
        rFermer = new Rectangle(L - P(44), P(8), P(36), P(36));
        if (!Occupe)
            using (var p = new Pen(Color.FromArgb(170, Color.White), P(1.6f)))
            {
                int c = rFermer.X + rFermer.Width / 2, m = rFermer.Y + rFermer.Height / 2, d = P(6);
                g.DrawLine(p, c - d, m - d, c + d, m + d);
                g.DrawLine(p, c - d, m + d, c + d, m - d);
            }

        rBouton = rLien = Rectangle.Empty;
        string bouton = null, lien = null;
        var zone = new Rectangle(P(40), P(262), L - P(80), P(120));
        switch (etape)
        {
            case Etape.Accueil:
                string v = version != null ? "Version " + version : horsLigne ? "Dernière version" : "Recherche de la dernière version…";
                if (version != null && !string.IsNullOrEmpty(versionInstallee))
                    v = versionInstallee == version ? "Version " + version + " (déjà installée)" : "Mise à jour " + versionInstallee + " → " + version;
                Ecrire(g, v, fFort, Texte, new Rectangle(zone.X, zone.Y, zone.Width, P(24)), 0);
                Ecrire(g, "S'installe dans votre session, sans droits administrateur. Vos données sont conservées.",
                       fTexte, Gris, new Rectangle(zone.X, zone.Y + P(36), zone.Width, P(60)), TextFormatFlags.WordBreak);
                bouton = LibelleBouton();
                lien = "Options d'installation";
                break;
            case Etape.Options:
                bouton = LibelleBouton();
                lien = "Retour";
                break;
            case Etape.Telechargement:
                int pc = total > 0 ? (int)(recu * 100 / total) : 0;
                Ecrire(g, "Téléchargement… " + pc + " %", fFort, Texte, new Rectangle(zone.X, P(282), zone.Width, P(24)), TextFormatFlags.Left);
                rBarre = new Rectangle(zone.X, P(318), zone.Width, P(8));
                Barre(g, rBarre, total > 0 ? (float)recu / total : 0f, false);
                Ecrire(g, (recu / 1048576) + " Mo sur " + (total / 1048576) + " Mo", fTexte, Gris,
                       new Rectangle(zone.X, P(338), zone.Width, P(22)), TextFormatFlags.Left);
                Ecrire(g, "Ensuite : installation, environ une minute", fTexte, Color.FromArgb(0x8a, 0x93, 0xa3),
                       new Rectangle(zone.X, P(440), zone.Width, P(22)), TextFormatFlags.Left);
                break;
            case Etape.Installation:
                Ecrire(g, "Installation…", fFort, Texte, new Rectangle(zone.X, P(282), zone.Width, P(24)), TextFormatFlags.Left);
                rBarre = new Rectangle(zone.X, P(318), zone.Width, P(8));
                Barre(g, rBarre, 0f, true);
                Ecrire(g, "Environ une minute. La Suite TICE se ferme si elle est ouverte.", fTexte, Gris,
                       new Rectangle(zone.X, P(338), zone.Width, P(44)), TextFormatFlags.Left | TextFormatFlags.WordBreak);
                break;
            case Etape.Termine:
                Ecrire(g, "Raccourcis ajoutés au menu Démarrer" + (caseBureau.Checked ? " et au Bureau." : "."),
                       fTexte, Gris, new Rectangle(zone.X, zone.Y + P(10), zone.Width, P(60)), TextFormatFlags.WordBreak);
                bouton = "Ouvrir la Suite TICE";
                lien = "Fermer";
                break;
            case Etape.Erreur:
                Ecrire(g, "Installation interrompue", fFort, Texte, new Rectangle(zone.X, zone.Y, zone.Width, P(24)), 0);
                Ecrire(g, message, fTexte, Gris, new Rectangle(zone.X, zone.Y + P(36), zone.Width, P(90)), TextFormatFlags.WordBreak);
                bouton = "Réessayer";
                lien = "Fermer";
                break;
        }

        if (bouton != null)
        {
            rBouton = new Rectangle(P(40), P(418), L - P(80), P(46));
            Degrade(g, rBouton, P(9));
            if (survolBouton)
                using (var b = new SolidBrush(Color.FromArgb(28, Color.Black)))
                using (GraphicsPath p = Arrondi(rBouton, P(9)))
                    g.FillPath(b, p);
            Ecrire(g, bouton, fBouton, Color.White, rBouton, TextFormatFlags.VerticalCenter);
        }
        if (lien != null)
        {
            Size t = TextRenderer.MeasureText(lien, fTexte);
            rLien = new Rectangle((L - t.Width) / 2 - P(8), P(474), t.Width + P(16), P(30));
            using (var f = new Font(fTexte, survolLien ? FontStyle.Underline : FontStyle.Regular))
                Ecrire(g, lien, f, Bleu, rLien, TextFormatFlags.VerticalCenter);
        }
        using (var p = new Pen(Color.FromArgb(40, Nuit))) g.DrawRectangle(p, 0, 0, L - 1, ClientSize.Height - 1);
    }

    string LibelleBouton()
    {
        if (versionInstallee == null) return "Installer";
        return versionInstallee == version ? "Réinstaller" : "Mettre à jour";
    }

    void Barre(Graphics g, Rectangle r, float part, bool animee)
    {
        float rayon = r.Height / 2f;
        using (var b = new SolidBrush(Piste))
        using (GraphicsPath p = Arrondi(r, rayon))
            g.FillPath(b, p);
        RectangleF plein;
        if (animee)
        {
            float l = r.Width * 0.3f, x = r.X - l + marquee % (r.Width + l);
            plein = RectangleF.Intersect(new RectangleF(x, r.Y, l, r.Height), r);
        }
        else
            plein = new RectangleF(r.X, r.Y, Math.Max(r.Height, r.Width * Math.Min(1f, part)), r.Height);
        if (plein.Width >= r.Height) Degrade(g, plein, rayon);
    }
}
