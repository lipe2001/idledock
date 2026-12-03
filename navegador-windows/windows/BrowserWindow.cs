using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System.Runtime.InteropServices;

namespace SigmaBrowser;

internal sealed class BrowserWindow : Form
{
    private const string GameUrl = "https://poke.sigmaproject.online/";
    private readonly Preferences prefs = Preferences.Load();
    private readonly WebView2?[] views = new WebView2?[2];
    private readonly Panel[] cards = new Panel[2];
    private readonly Label[] titles = new Label[2];
    private readonly Label[] states = new Label[2];
    private readonly Button[] selectors = new Button[2];
    private readonly RecoveryState[] recovery = [new(), new()];
    private readonly TableLayoutPanel workspace = new() { Dock = DockStyle.Fill, Padding = new Padding(12), ColumnCount = 2, RowCount = 1 };
    private readonly Label summary = new() { Dock = DockStyle.Bottom, Height = 64, Padding = new Padding(20, 10, 10, 6) };
    private readonly Label activeLabel = new() { AutoSize = true, Margin = new Padding(8, 14, 12, 0) };
    private readonly NotifyIcon tray = new() { Text = "IdleDock" };
    private readonly Icon trayIcon;
    private readonly System.Windows.Forms.Timer timer = new() { Interval = 1000 };
    private readonly DateTime started = DateTime.Now;
    private CoreWebView2Environment? environment;
    private bool initializing, exiting, fullScreen;
    private int selected;
    private Rectangle normalBounds;
    private FormWindowState normalState;
    private readonly Color surface = Color.FromArgb(24, 30, 43);
    private readonly Color accent = Color.FromArgb(94, 224, 176);

    [DllImport("kernel32.dll")] private static extern uint SetThreadExecutionState(uint flags);

    public BrowserWindow()
    {
        Text = "IdleDock · PokeSigma";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath) ?? SystemIcons.Application;
        using var iconStream = typeof(BrowserWindow).Assembly.GetManifestResourceStream("IdleDock.TrayIcon")!;
        using var traySource = new Icon(iconStream, SystemInformation.SmallIconSize);
        trayIcon = (Icon)traySource.Clone();
        tray.Icon = trayIcon;
        tray.Visible = true;
        Font = new Font("Segoe UI", 10);
        BackColor = Color.FromArgb(13, 18, 28); ForeColor = Color.FromArgb(224, 231, 241);
        MinimumSize = new Size(940, 620); StartPosition = FormStartPosition.CenterScreen;
        Size = new Size(prefs.Window.Width, prefs.Window.Height);
        if (prefs.Window.Maximized) WindowState = FormWindowState.Maximized;
        var sidebar = new FlowLayoutPanel { Dock = DockStyle.Left, Width = 210, Padding = new Padding(16, 24, 12, 12), BackColor = surface, FlowDirection = FlowDirection.TopDown, WrapContents = false };
        sidebar.Controls.Add(new Label { Text = "IdleDock", ForeColor = accent, Font = new Font("Segoe UI", 16, FontStyle.Bold), Width = 180, Height = 48 });
        sidebar.Controls.Add(new Label { Text = "SEU ESPAÇO DE JOGO", Width = 180, Height = 38, Font = new Font("Segoe UI", 8) });
        for (int i = 0; i < 2; i++) { int n = i; selectors[i] = MakeButton(prefs.Accounts[i].Name, () => SelectAccount(n)); selectors[i].Width = 174; sidebar.Controls.Add(selectors[i]); }
        sidebar.Controls.Add(new Label { Text = "VISUALIZAÇÃO", Width = 180, Height = 38, Padding = new Padding(0, 18, 0, 0), Font = new Font("Segoe UI", 8) });
        sidebar.Controls.Add(MakeButton("▦  Lado a lado", () => SetLayout(true)));
        sidebar.Controls.Add(MakeButton("▣  Focar conta", () => SetLayout(false)));
        sidebar.Controls.Add(MakeButton("Recolher na bandeja", Hide));
        var retry = new CheckBox { Text = "Recuperar falhas", Checked = prefs.AutoRetry, Width = 180, Height = 42 };
        retry.CheckedChanged += (_, _) => { prefs.AutoRetry = retry.Checked; foreach (var r in recovery) { r.Enabled = retry.Checked; if (!retry.Checked) r.Stop("Recuperação pausada"); } Save(); };
        foreach (var r in recovery) r.Enabled = prefs.AutoRetry;
        sidebar.Controls.Add(retry);
        var awake = new CheckBox { Text = "Manter PC acordado", Checked = false, Width = 180, Height = 44 };
        awake.CheckedChanged += (_, _) => SetThreadExecutionState(awake.Checked ? 0x80000001u : 0x80000000u);
        sidebar.Controls.Add(awake);
        sidebar.Controls.Add(new Label { Text = "Logins separados.\nDados neste computador.\n\nPágina carregada não confirma conexão no jogo.", Width = 175, Height = 115, ForeColor = Color.FromArgb(152, 166, 188), Font = new Font("Segoe UI", 9) });
        var toolbar = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 60, Padding = new Padding(10, 6, 0, 0), BackColor = surface, WrapContents = false };
        toolbar.Controls.Add(activeLabel);
        toolbar.Controls.Add(MakeButton("↻ Recarregar", () => Reload(selected, true), 122));
        toolbar.Controls.Add(MakeButton("Início", () => views[selected]?.CoreWebView2?.Navigate(GameUrl), 66));
        toolbar.Controls.Add(MakeButton("−", () => Zoom(-0.1), 36));
        toolbar.Controls.Add(MakeButton("+", () => Zoom(0.1), 36));
        toolbar.Controls.Add(MakeButton("Som", ToggleMute, 58));
        toolbar.Controls.Add(MakeButton("Nome", Rename, 66));
        toolbar.Controls.Add(MakeButton("F11", ToggleFullScreen, 50));
        workspace.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 50)); workspace.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 50));
        workspace.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        for (int i = 0; i < 2; i++)
        {
            int n = i;
            var card = cards[i] = new Panel { Dock = DockStyle.Fill, BackColor = surface, Padding = new Padding(2), Margin = new Padding(5) };
            var header = new Panel { Dock = DockStyle.Top, Height = 66 };
            titles[i] = new Label { Dock = DockStyle.Top, Height = 30, Padding = new Padding(10, 7, 0, 0), Font = new Font("Segoe UI", 11, FontStyle.Bold) };
            states[i] = new Label { Dock = DockStyle.Bottom, Height = 30, Padding = new Padding(10, 3, 0, 0), ForeColor = accent, Font = new Font("Segoe UI", 9) };
            titles[i].Click += (_, _) => SelectAccount(n); header.Controls.Add(titles[i]); header.Controls.Add(states[i]); card.Controls.Add(header);
            workspace.Controls.Add(card, i, 0);
        }
        var body = new Panel { Dock = DockStyle.Fill }; body.Controls.Add(workspace); body.Controls.Add(summary); body.Controls.Add(toolbar);
        Controls.Add(body); Controls.Add(sidebar);
        var menu = new ContextMenuStrip(); menu.Items.Add("Abrir IdleDock", null, (_, _) => Restore()); menu.Items.Add("Sair e encerrar contas", null, (_, _) => Exit());
        tray.ContextMenuStrip = menu; tray.DoubleClick += (_, _) => Restore();
        Shown += async (_, _) => await Initialize();
        FormClosing += OnClosing;
        timer.Tick += (_, _) => Tick(); timer.Start();
        SetLayout(prefs.Grid); RefreshLabels();
    }

    private Button MakeButton(string text, Action action, int width = 174)
    {
        var button = new Button { Text = text, Width = width, Height = 36, FlatStyle = FlatStyle.Flat, BackColor = surface, ForeColor = ForeColor, Margin = new Padding(2, 4, 4, 4), Cursor = Cursors.Hand };
        button.FlatAppearance.BorderColor = Color.FromArgb(54, 66, 85); button.Click += (_, _) => action(); return button;
    }
    private void SelectAccount(int i) { selected = i; if (!prefs.Grid) SetLayout(false); RefreshLabels(); }
    private void SetLayout(bool grid)
    {
        prefs.Grid = grid;
        workspace.SuspendLayout();
        for (int i = 0; i < 2; i++) { cards[i].Visible = grid || i == selected; workspace.SetColumnSpan(cards[i], 1); workspace.SetColumn(cards[i], i); }
        if (!grid) { workspace.SetColumn(cards[selected], 0); workspace.SetColumnSpan(cards[selected], 2); }
        workspace.ResumeLayout(); Save();
    }
    private async Task Initialize()
    {
        if (initializing || IsDisposed) return; initializing = true;
        try
        {
            environment ??= await CoreWebView2Environment.CreateAsync(userDataFolder: Path.Combine(Preferences.Root, "WebView2"), options: new CoreWebView2EnvironmentOptions("--disable-background-timer-throttling --disable-renderer-backgrounding --disable-backgrounding-occluded-windows"));
            for (int i = 0; i < 2; i++)
            {
                if (IsDisposed) return;
                if (views[i]?.CoreWebView2 != null) continue;
                views[i]?.Dispose();
                var view = views[i] = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = surface };
                cards[i].Controls.Add(view); view.BringToFront();
                var options = environment.CreateCoreWebView2ControllerOptions(); options.ProfileName = $"Conta{i + 1}";
                await view.EnsureCoreWebView2Async(environment, options);
                if (IsDisposed) return;
                Configure(i); view.CoreWebView2.Navigate(GameUrl);
            }
        }
        catch (Exception e) when (e is not OutOfMemoryException)
        {
            foreach (var r in recovery) r.Stop(e is WebView2RuntimeNotFoundException ? "Instale o WebView2 Runtime" : $"Falha ao iniciar: 0x{e.HResult:X8}");
            MessageBox.Show(this, "Não foi possível iniciar o navegador. Verifique o WebView2 Runtime e consulte o LEIA-ME.\nCódigo: 0x" + e.HResult.ToString("X8"), "IdleDock");
        }
        finally { initializing = false; RefreshLabels(); }
    }
    private static bool Allowed(string url) => NavigationPolicy.Allowed(url);
    private void Configure(int i)
    {
        var view = views[i]!; var core = view.CoreWebView2;
        core.Settings.AreHostObjectsAllowed = false; core.Settings.IsWebMessageEnabled = false;
        core.Settings.IsPasswordAutosaveEnabled = false; core.Settings.IsGeneralAutofillEnabled = false;
        core.Settings.IsZoomControlEnabled = false; core.IsMuted = prefs.Accounts[i].Muted; view.ZoomFactor = prefs.Accounts[i].Zoom;
        core.NavigationStarting += (_, a) => { a.Cancel = !Allowed(a.Uri); if (!a.Cancel) recovery[i].Loading(); };
        core.NavigationCompleted += (_, a) =>
        {
            if (a.IsSuccess && a.HttpStatusCode < 400) recovery[i].Loaded();
            else if (a.WebErrorStatus != CoreWebView2WebErrorStatus.OperationCanceled)
                Fail(i, a.HttpStatusCode is not (401 or 403 or 429) && a.WebErrorStatus is not (CoreWebView2WebErrorStatus.CertificateCommonNameIsIncorrect or CoreWebView2WebErrorStatus.CertificateExpired or CoreWebView2WebErrorStatus.CertificateIsInvalid));
            RefreshLabels();
        };
        core.NewWindowRequested += (_, a) => { a.Handled = true; if (a.IsUserInitiated && Allowed(a.Uri)) BeginInvoke(() => core.Navigate(a.Uri)); };
        core.DownloadStarting += (_, a) => a.Cancel = true;
        core.PermissionRequested += (_, a) => a.State = CoreWebView2PermissionState.Deny;
        core.ProcessFailed += (_, a) =>
        {
            if (a.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited) { recovery[i].Stop("Navegador encerrado · reabra o app"); Notify(i); }
            else if (a.ProcessFailedKind is CoreWebView2ProcessFailedKind.RenderProcessExited or CoreWebView2ProcessFailedKind.RenderProcessUnresponsive) Fail(i, true);
        };
    }
    private void Fail(int i, bool recoverable) { recovery[i].Fail(DateTime.UtcNow, recoverable); if (recovery[i].Attempts <= 1 || !recovery[i].RetryAt.HasValue) Notify(i); }
    private void Notify(int i) { tray.ShowBalloonTip(4000, prefs.Accounts[i].Name, recovery[i].Status, ToolTipIcon.Warning); }
    private void Tick()
    {
        for (int i = 0; i < 2; i++) if (recovery[i].IsDue(DateTime.UtcNow)) Reload(i, false);
        RefreshLabels();
    }
    private async void Reload(int i, bool manual)
    {
        if (manual) recovery[i].Manual(); else recovery[i].Loading();
        if (views[i]?.CoreWebView2 == null) { await Initialize(); return; }
        try { views[i]!.CoreWebView2.Reload(); } catch (Exception e) when (e is InvalidOperationException or System.Runtime.InteropServices.COMException) { recovery[i].Stop("Reabra o aplicativo para recuperar"); }
    }
    private void RefreshLabels()
    {
        for (int i = 0; i < 2; i++)
        {
            titles[i].Text = $"{(i == selected ? "●" : "○")}  {prefs.Accounts[i].Name}";
            selectors[i].Text = prefs.Accounts[i].Name;
            selectors[i].ForeColor = i == selected ? accent : ForeColor;
            var r = recovery[i]; states[i].Text = r.Status + (r.RetryAt.HasValue ? $" · {Math.Max(0, (int)(r.RetryAt.Value - DateTime.UtcNow).TotalSeconds)}s" : "");
        }
        activeLabel.Text = $"{prefs.Accounts[selected].Name} · {prefs.Accounts[selected].Zoom:P0}";
        summary.Text = $"SESSÃO  {(DateTime.Now - started):hh\\:mm\\:ss}     •     FALHAS DE PÁGINA  {recovery.Sum(r => r.Failures)}\nFaça login manualmente em cada conta. O app não monitora a conexão interna do jogo.";
    }
    private void Zoom(double delta) { var a = prefs.Accounts[selected]; a.Zoom = Math.Round(Math.Clamp(a.Zoom + delta, .5, 2), 2); if (views[selected]?.CoreWebView2 != null) views[selected]!.ZoomFactor = a.Zoom; Save(); RefreshLabels(); }
    private void ToggleMute() { var a = prefs.Accounts[selected]; a.Muted = !a.Muted; if (views[selected]?.CoreWebView2 != null) views[selected]!.CoreWebView2.IsMuted = a.Muted; Save(); tray.ShowBalloonTip(1500, a.Name, a.Muted ? "Som desativado" : "Som ativado", ToolTipIcon.Info); }
    private void Rename()
    {
        using var dialog = new Form { Text = "Nome da conta", ClientSize = new Size(340, 105), StartPosition = FormStartPosition.CenterParent, FormBorderStyle = FormBorderStyle.FixedDialog, MinimizeBox = false, MaximizeBox = false };
        var entry = new TextBox { Left = 16, Top = 15, Width = 308, Text = prefs.Accounts[selected].Name, MaxLength = 32 };
        var ok = new Button { Text = "Salvar", DialogResult = DialogResult.OK, Left = 235, Top = 58, Width = 90 };
        dialog.Controls.AddRange([entry, ok]); dialog.AcceptButton = ok;
        if (dialog.ShowDialog(this) == DialogResult.OK && !string.IsNullOrWhiteSpace(entry.Text)) { prefs.Accounts[selected].Name = entry.Text.Trim(); Save(); RefreshLabels(); }
    }
    private void ToggleFullScreen()
    {
        if (!fullScreen) { normalState = WindowState; normalBounds = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds; fullScreen = true; WindowState = FormWindowState.Normal; FormBorderStyle = FormBorderStyle.None; Bounds = Screen.FromControl(this).Bounds; }
        else { FormBorderStyle = FormBorderStyle.Sizable; Bounds = normalBounds; WindowState = normalState; fullScreen = false; }
    }
    protected override bool ProcessCmdKey(ref Message msg, Keys keys)
    {
        Action? action = keys switch { Keys.F11 => ToggleFullScreen, Keys.F5 or (Keys.Control | Keys.R) => () => Reload(selected, true), (Keys.Control | Keys.D1) => () => SelectAccount(0), (Keys.Control | Keys.D2) => () => SelectAccount(1), _ => null };
        if (action == null) return base.ProcessCmdKey(ref msg, keys); BeginInvoke(action); return true;
    }
    private void Restore() { Show(); if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal; Activate(); }
    private void Exit() { Restore(); if (MessageBox.Show(this, "Encerrar as duas contas? Os logins serão preservados.", "IdleDock", MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) == DialogResult.Yes) { exiting = true; Close(); } }
    private void OnClosing(object? sender, FormClosingEventArgs e)
    {
        if (!exiting && e.CloseReason == CloseReason.UserClosing) { e.Cancel = true; Hide(); tray.ShowBalloonTip(2500, "IdleDock continua aberto", "Use o ícone na bandeja e escolha Sair para encerrar.", ToolTipIcon.Info); return; }
        var rect = fullScreen ? normalBounds : WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
        prefs.Window.Width = rect.Width; prefs.Window.Height = rect.Height; prefs.Window.Maximized = fullScreen ? normalState == FormWindowState.Maximized : WindowState == FormWindowState.Maximized;
        Save(); timer.Stop(); timer.Dispose(); tray.Visible = false; tray.Dispose(); trayIcon.Dispose(); SetThreadExecutionState(0x80000000u);
    }
    private void Save() { try { prefs.Save(); } catch (Exception e) when (e is IOException or UnauthorizedAccessException) { summary.Text = "Não foi possível salvar as preferências. Verifique espaço e permissões."; } }
}
