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
                MessageBox.Show("O Idle Web já está aberto. Procure o ícone na bandeja.", "Idle Web");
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
                Arguments = $"/SP- /SILENT /NORESTART /IDLEWEBUPDATE=1 /IDLEWEBPID={Environment.ProcessId}",
            })?.Dispose();
        }
        catch (System.ComponentModel.Win32Exception)
        {
            MessageBox.Show("Não foi possível abrir o instalador. Abra o Idle Web novamente para tentar de novo.", "Idle Web", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
