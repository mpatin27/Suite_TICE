// Faux moteur Inno pour les tests : note la ligne de commande reçue et sort avec le code demandé.
using System;
using System.IO;
using System.Text;

static class FauxMoteur
{
    static int Main()
    {
        string sortie = Environment.GetEnvironmentVariable("FAUX_MOTEUR_SORTIE");
        if (!string.IsNullOrEmpty(sortie))
            File.WriteAllText(sortie, Environment.CommandLine, new UTF8Encoding(false));
        int attente;
        if (int.TryParse(Environment.GetEnvironmentVariable("FAUX_MOTEUR_ATTENTE"), out attente))
            System.Threading.Thread.Sleep(attente);   // captures de l'étape « Installation… »
        int code;
        return int.TryParse(Environment.GetEnvironmentVariable("FAUX_MOTEUR_CODE"), out code) ? code : 0;
    }
}
