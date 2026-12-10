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
using System.Diagnostics;
using System.IO;
using System.Reflection;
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
                throw new ErreurInstallation("Téléchargement non disponible dans cette version.");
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
