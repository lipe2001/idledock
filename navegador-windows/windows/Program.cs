using System.Diagnostics;

namespace SigmaBrowser;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        string? installer;
        using (var instance = new Mutex(true, @"Local\SigmaBrowser", out bool firstInstance))
        {
            if (!firstInstance)
            {
                MessageBox.Show("O IdleDock já está aberto. Procure o ícone na bandeja.", "IdleDock");
                return;
            }
            ApplicationConfiguration.Initialize();
            using var window = new BrowserWindow();
            Application.Run(window);
            installer = window.PendingInstaller;
        }
        if (installer is null) return;
        try
        {
            Process.Start(new ProcessStartInfo(installer)
            {
                UseShellExecute = true,
                Arguments = $"/SP- /SILENT /NORESTART /IDLEDOCKUPDATE=1 /IDLEDOCKPID={Environment.ProcessId}",
            })?.Dispose();
        }
        catch (System.ComponentModel.Win32Exception)
        {
            MessageBox.Show("Não foi possível abrir o instalador. Abra o IdleDock novamente para tentar de novo.", "IdleDock", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
