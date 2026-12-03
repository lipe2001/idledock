namespace SigmaBrowser;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        using var instance = new Mutex(true, @"Local\SigmaBrowser", out bool firstInstance);
        if (!firstInstance)
        {
            MessageBox.Show("O IdleDock já está aberto. Procure o ícone na bandeja.", "IdleDock");
            return;
        }
        ApplicationConfiguration.Initialize();
        Application.Run(new BrowserWindow());
    }
}
