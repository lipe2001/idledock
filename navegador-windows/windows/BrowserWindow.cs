using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System.Diagnostics;
using System.Net.Http;
using System.Text.Json;
using System.Runtime.InteropServices;

namespace SigmaBrowser;

internal sealed class BrowserWindow : Form
{
    private sealed class Page(AccountSettings account, Panel card, Panel header, WebView2 view, PictureBox mascot,
        Label title, Label status, Button sound, Button focus, bool retry)
    {
        public AccountSettings Account { get; } = account;
        public Panel Card { get; } = card;
        public Panel Header { get; } = header;
        public WebView2 View { get; } = view;
        public PictureBox Mascot { get; } = mascot;
        public Label Title { get; } = title;
        public Label Status { get; } = status;
        public Button Sound { get; } = sound;
        public Button Focus { get; } = focus;
        public RecoveryState Recovery { get; } = new() { Enabled = retry };
        public bool Initializing { get; set; }
        public bool Broken { get; set; }
    }

    private sealed record AccountRow(Button Button, Label Name, Label Status, PictureBox Mascot, Button Rail);

    private readonly Preferences prefs = Preferences.Load();
    private readonly Workspace workspace;
    private readonly LayoutPalette[] palettes = DeckFeatures.LoadPalettes();
    private readonly ComboBox groupChoice = new() { DropDownStyle = ComboBoxStyle.DropDownList, Width = 184, AccessibleName = "Filtrar contas por grupo" };
    private readonly ComboBox paletteChoice = new() { DropDownStyle = ComboBoxStyle.DropDownList, Width = 184, DisplayMember = nameof(LayoutPalette.Name) };
    private string[] groupNames = [];
    private bool changingGroups, checkingUpdate;
    private readonly CancellationTokenSource updateLifetime = new();
    private WindowsRelease? nextRelease;
    private bool installerReady;
    private readonly Label updateStatus = DeckStyle.Label("", small: true);
    private Button updateAction = null!;
    private Button railUpdate = null!;
    public string? PendingInstaller { get; private set; }
    private Form? detachedWindow, usageWindow;
    private readonly ThemeArt art = new();
    private readonly Dictionary<string, Page> pages = new();
    private readonly Dictionary<string, AccountRow> rows = new();
    private readonly List<Control> accountControls = [];
    private readonly Panel sidebar = new() { Dock = DockStyle.Left, Width = 218, BackColor = DeckStyle.Sidebar };
    private readonly Panel rail = new() { Dock = DockStyle.Left, Width = 42, BackColor = DeckStyle.Sidebar };
    private readonly FlowLayoutPanel accountList = VerticalFlow(0);
    private readonly FlowLayoutPanel railList = VerticalFlow(0);
    private readonly Panel games = new() { Dock = DockStyle.Fill, BackColor = DeckStyle.Background };
    private readonly Panel divider = new() { BackColor = DeckStyle.Border, Cursor = Cursors.VSplit };
    private readonly TableLayoutPanel welcome = new() { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 5 };
    private readonly Label summary = DeckStyle.Label("", small: true);
    private readonly Label message = DeckStyle.Label("Contas fora da tela continuam abertas e ficam sem som.", small: true);
    private readonly Label selectedName = DeckStyle.Label("NENHUMA CONTA", small: true);
    private readonly Label zoomText = DeckStyle.Label("—");
    private readonly CheckBox audio = new() { Text = "Som desta conta", AutoSize = true };
    private readonly NotifyIcon tray = new() { Text = "IdleDock" };
    private readonly Icon trayIcon;
    private readonly ToolTip hints = new();
    private readonly System.Windows.Forms.Timer timer = new() { Interval = 1000 };
    private readonly System.Windows.Forms.Timer motion = new() { Interval = 63 };
    private readonly System.Windows.Forms.Timer saveZoom = new() { Interval = 300 };
    private readonly Stopwatch elapsed = Stopwatch.StartNew();
    private Task<CoreWebView2Environment>? environment;
    private bool closing, fullscreen, syncing;
    private Rectangle normalBounds;
    private FormWindowState normalState;
    private double split = .5;

    [DllImport("kernel32.dll")]
    private static extern uint SetThreadExecutionState(uint flags);

    public BrowserWindow()
    {
        DeckStyle.ApplyPalette(palettes.First(p => p.Id == prefs.Palette), this, sidebar, rail, games, divider, welcome, summary, message, selectedName, zoomText);
        workspace = new Workspace(prefs);
        Text = $"IdleDock {DeckFeatures.AppVersion} · idles";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath) ?? SystemIcons.Application;
        Font = DeckStyle.TextFont;
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = DeckStyle.Background;
        ForeColor = DeckStyle.Foreground;
        MinimumSize = new Size(900, 560);
        StartPosition = FormStartPosition.CenterScreen;
        var screen = Screen.PrimaryScreen?.WorkingArea.Size ?? new Size(1200, 800);
        Size = new Size(Math.Min(prefs.Window.Width, screen.Width), Math.Min(prefs.Window.Height, screen.Height));
        if (prefs.Window.Maximized) WindowState = FormWindowState.Maximized;

        BuildSidebar();
        BuildRail();
        BuildWelcome();
        games.Controls.AddRange([welcome, divider]);
        games.Resize += (_, _) => ArrangePanels();
        divider.MouseDown += (_, e) => { if (e.Button == MouseButtons.Left) divider.Capture = true; };
        divider.MouseUp += (_, _) => divider.Capture = false;
        divider.MouseMove += (_, _) =>
        {
            if (!divider.Capture || games.Width == 0) return;
            split = Math.Clamp((double)games.PointToClient(MousePosition).X / games.Width, .25, .75);
            ArrangePanels();
        };
        var footer = new Panel { Dock = DockStyle.Bottom, Height = 32, Padding = new Padding(8, 0, 8, 0) };
        summary.Dock = DockStyle.Top;
        summary.Height = 15;
        message.Dock = DockStyle.Fill;
        footer.Controls.AddRange([message, summary]);
        var content = new Panel { Dock = DockStyle.Fill };
        content.Controls.AddRange([games, footer]);
        Controls.AddRange([content, sidebar, rail]);

        using var iconStream = typeof(BrowserWindow).Assembly.GetManifestResourceStream("IdleDock.TrayIcon")!;
        using var traySource = new Icon(iconStream, SystemInformation.SmallIconSize);
        trayIcon = (Icon)traySource.Clone();
        tray.Icon = trayIcon;
        tray.Visible = true;
        var menu = new ContextMenuStrip();
        menu.Items.Add("Abrir IdleDock", null, (_, _) => RestoreWindow());
        menu.Items.Add("Sair e encerrar contas", null, (_, _) => RequestExit());
        tray.ContextMenuStrip = menu;
        tray.DoubleClick += (_, _) => RestoreWindow();
        FormClosing += OnClosing;
        Shown += async (_, _) =>
        {
            SyncLayout();
            await CheckForUpdates(automatic: true);
        };
        VisibleChanged += (_, _) => SyncAnimation();
        Resize += (_, _) => SyncAnimation();
        timer.Tick += (_, _) => Tick();
        motion.Tick += (_, _) => Animate();
        saveZoom.Tick += (_, _) => { saveZoom.Stop(); Save(); };
        timer.Start();
        RebuildRows();
        ApplyChrome();
        RefreshControls();
    }

    private static FlowLayoutPanel VerticalFlow(int padding) => new()
    {
        FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoScroll = true,
        Padding = new Padding(padding), Margin = Padding.Empty,
    };

    private void BuildSidebar()
    {
        var controls = VerticalFlow(8);
        controls.Dock = DockStyle.Fill;
        sidebar.Controls.Add(controls);
        var target = controls;
        var sections = new List<(Button Header, FlowLayoutPanel Body, string Title)>();
        var top = new Panel { Width = 184, Height = 34 };
        var brand = DeckStyle.Label($"IdleDock {DeckFeatures.AppVersion}", bold: true);
        brand.Location = new Point(33, 0);
        brand.Size = new Size(110, 30);
        var logo = new PictureBox { Image = (Icon ?? SystemIcons.Application).ToBitmap(), SizeMode = PictureBoxSizeMode.Zoom, Bounds = new Rectangle(0, 2, 26, 26) };
        var collapse = DeckStyle.Button("‹", () => ToggleSidebar(), 32, 30);
        collapse.Location = new Point(152, 0);
        hints.SetToolTip(collapse, "Recolher configurações · Ctrl+,");
        top.Controls.AddRange([brand, logo, collapse]);
        controls.Controls.Add(top);
        Add("+ Adicionar conta", () => EditAccount(null));
        controls.Controls.Add(groupChoice);
        groupChoice.BackColor = DeckStyle.Surface;
        groupChoice.ForeColor = DeckStyle.Foreground;
        groupChoice.SelectedIndexChanged += (_, _) =>
        {
            if (changingGroups || groupChoice.SelectedIndex < 0) return;
            ReturnDetached(false);
            workspace.ActivateGroup(groupNames[groupChoice.SelectedIndex]);
            RebuildRows();
            SyncLayout();
            Save();
        };
        accountList.Width = 184;
        controls.Controls.Add(accountList);
        target = Section("Opções da conta");
        selectedName.Width = 184;
        selectedName.Height = 23;
        selectedName.Margin = Padding.Empty;
        target.Controls.Add(selectedName);
        Add("Editar conta / idle", () => EditAccount(workspace.Selected), true);
        Add("Credenciais da conta", ShowCredentials, true);
        Add("Escolher mascote", ChooseTheme, true);
        var zoom = new Panel { Width = 184, Height = 34 };
        var less = DeckStyle.Button("−", () => ChangeZoom(-.1), 40, 30);
        var more = DeckStyle.Button("+", () => ChangeZoom(.1), 40, 30);
        more.Location = new Point(144, 0);
        zoomText.TextAlign = ContentAlignment.MiddleCenter;
        zoomText.Bounds = new Rectangle(42, 0, 106, 30);
        zoom.Controls.AddRange([less, zoomText, more]);
        target.Controls.Add(zoom);
        accountControls.Add(zoom);
        audio.CheckedChanged += (_, _) => { if (!syncing && workspace.Selected is { } account) SetMute(account, !audio.Checked); };
        target.Controls.Add(audio);
        accountControls.Add(audio);
        Add("Início do jogo", GoHome, true);
        Add("Remover conta", RemoveAccount, true);

        target = Section("Visualização");
        Add("Mostrar duas contas", () => SetGrid(true));
        Add("Focar selecionada", () => SetGrid(false), true);
        Add("Segundo monitor", DetachSelected, true);
        Add("Ocultar / mostrar cabeçalhos", ToggleHeaders);
        Add("Tela cheia · F11", ToggleFullscreen);

        target = Section("Preferências");
        var look = DeckStyle.Label("TEMA DO LAYOUT", small: true);
        look.Size = new Size(184, 23);
        look.Margin = Padding.Empty;
        target.Controls.Add(look);
        paletteChoice.BackColor = DeckStyle.Surface;
        paletteChoice.ForeColor = DeckStyle.Foreground;
        paletteChoice.Items.AddRange(palettes.Cast<object>().ToArray());
        paletteChoice.SelectedItem = palettes.First(p => p.Id == prefs.Palette);
        paletteChoice.SelectedIndexChanged += (_, _) =>
        {
            if (paletteChoice.SelectedItem is LayoutPalette palette && prefs.Palette != palette.Id)
            {
                prefs.Palette = palette.Id;
                DeckStyle.ApplyPalette(palette, this, detachedWindow, usageWindow);
                RefreshControls();
                Save();
            }
        };
        paletteChoice.Margin = new Padding(0, 0, 0, 6);
        target.Controls.Add(paletteChoice);
        Add("Exportar configurações", () => TransferSettings(false));
        Add("Importar configurações", () => TransferSettings(true));
        Check("Recuperar falhas", prefs.AutoRetry, enabled =>
        {
            prefs.AutoRetry = enabled;
            foreach (var page in pages.Values)
            {
                page.Recovery.Enabled = enabled;
                if (!enabled && page.Recovery.RetryAt.HasValue) page.Recovery.Stop("Recuperação pausada");
            }
        });
        Check("Animar mascotes", prefs.Animations, enabled => { prefs.Animations = enabled; SyncAnimation(); });
        Check("Notificações", prefs.Notifications, enabled => prefs.Notifications = enabled);
        Check("Manter PC acordado", false, enabled =>
        {
            if (SetThreadExecutionState(enabled ? 0x80000001u : 0x80000000u) == 0)
                message.Text = "O Windows não aceitou a mudança de suspensão.";
        });
        Add("Recolher janela", HideToTray);
        Add("Sair", RequestExit);

        var quickActions = VerticalFlow(8);
        quickActions.AutoScroll = false;
        quickActions.Dock = DockStyle.Bottom;
        quickActions.Height = 110;
        updateStatus.Size = new Size(184, 26);
        updateStatus.Margin = Padding.Empty;
        updateAction = DeckStyle.Button("Verificar atualização", () => _ = RequestUpdate(), 184);
        quickActions.Controls.Add(DeckStyle.Button("Painel de consumo", ShowUsage, 184));
        quickActions.Controls.Add(updateStatus);
        quickActions.Controls.Add(updateAction);
        sidebar.Controls.Add(quickActions);
        quickActions.BringToFront();

        void Add(string label, Action action, bool needsAccount = false)
        {
            var button = DeckStyle.Button(label, action, 184);
            target.Controls.Add(button);
            if (needsAccount) accountControls.Add(button);
        }

        void Check(string label, bool value, Action<bool> apply)
        {
            var check = new CheckBox { Text = label, Checked = value, AutoSize = true };
            check.CheckedChanged += (_, _) => { apply(check.Checked); Save(); };
            target.Controls.Add(check);
        }

        FlowLayoutPanel Section(string title)
        {
            var body = VerticalFlow(0);
            body.Width = 184;
            body.AutoScroll = false;
            body.AutoSize = true;
            body.AutoSizeMode = AutoSizeMode.GrowAndShrink;
            body.Visible = false;
            var header = DeckStyle.Button($"+  {title}", () =>
            {
                var expand = !body.Visible;
                controls.SuspendLayout();
                foreach (var entry in sections)
                {
                    var open = entry.Body == body && expand;
                    entry.Body.Visible = open;
                    entry.Header.Text = $"{(open ? '−' : '+')}  {entry.Title}";
                    entry.Header.AccessibleDescription = open ? "Seção aberta" : "Seção recolhida";
                }
                controls.ResumeLayout();
            }, 184);
            header.TextAlign = ContentAlignment.MiddleLeft;
            header.AccessibleName = title;
            header.AccessibleDescription = "Seção recolhida";
            sections.Add((header, body, title));
            controls.Controls.AddRange([header, body]);
            return body;
        }
    }

    private void BuildRail()
    {
        var show = DeckStyle.Button("›", ToggleSidebar, 38, 32);
        show.Dock = DockStyle.Top;
        hints.SetToolTip(show, "Mostrar configurações · Ctrl+,");
        var add = DeckStyle.Button("+", () => EditAccount(null), 38, 32);
        add.Dock = DockStyle.Bottom;
        hints.SetToolTip(add, "Adicionar conta");
        railUpdate = DeckStyle.Button("", ToggleSidebar, 38, 32);
        railUpdate.Image = DeckStyle.RefreshIcon;
        railUpdate.AccessibleName = "Abrir atualização do IdleDock";
        railUpdate.Dock = DockStyle.Bottom;
        railUpdate.Visible = false;
        railList.Dock = DockStyle.Fill;
        rail.Controls.AddRange([railList, railUpdate, add, show]);
    }

    private void BuildWelcome()
    {
        welcome.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        welcome.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
        welcome.RowStyles.Add(new RowStyle(SizeType.Absolute, 29));
        welcome.RowStyles.Add(new RowStyle(SizeType.Absolute, 30));
        welcome.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));
        welcome.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
        var title = DeckStyle.Label("Seu espaço para jogar", bold: true);
        var help = DeckStyle.Label("Adicione uma conta para começar. Você pode cadastrar vários idles.");
        foreach (var label in new[] { title, help }) { label.Dock = DockStyle.Fill; label.TextAlign = ContentAlignment.MiddleCenter; }
        var add = DeckStyle.Button("Adicionar primeira conta", () => EditAccount(null));
        add.Anchor = AnchorStyles.None;
        welcome.Controls.Add(title, 0, 1);
        welcome.Controls.Add(help, 0, 2);
        welcome.Controls.Add(add, 0, 3);
    }

    private void DetachSelected()
    {
        if (detachedWindow is not null) { ReturnDetached(); return; }
        if (workspace.Selected is not { } account || !pages.TryGetValue(account.Id, out var page)) return;
        var current = Screen.FromControl(this);
        var monitor = Screen.AllScreens.FirstOrDefault(screen => screen.DeviceName != current.DeviceName);
        if (monitor is null)
        {
            MessageBox.Show(this, "Conecte um segundo monitor para mover a conta.", "Segundo monitor");
            return;
        }
        workspace.SetGrid(true);
        workspace.DetachedId = account.Id;
        var window = new Form
        {
            Text = "IdleDock · segundo monitor", Icon = Icon, BackColor = DeckStyle.Background,
            StartPosition = FormStartPosition.Manual, Bounds = monitor.WorkingArea,
        };
        detachedWindow = window;
        var back = DeckStyle.Button("Voltar à janela principal", () => ReturnDetached());
        back.Dock = DockStyle.Top;
        window.FormClosing += (_, e) =>
        {
            if (detachedWindow == window && !closing)
            {
                e.Cancel = true;
                BeginInvoke(() => ReturnDetached());
            }
        };
        window.Show(this);
        page.Card.Dock = DockStyle.Fill;
        window.Controls.Add(page.Card);
        window.Controls.Add(back);
        SyncLayout();
        Save();
    }

    private void ReturnDetached(bool layout = true)
    {
        if (detachedWindow is not { } window) return;
        if (workspace.DetachedId is { } id && pages.TryGetValue(id, out var page))
        {
            page.Card.Dock = DockStyle.None;
            games.Controls.Add(page.Card);
        }
        detachedWindow = null;
        workspace.DetachedId = null;
        window.Close();
        if (layout) SyncLayout();
    }

    private void TransferSettings(bool importing)
    {
        var title = importing ? "Importar configurações" : "Exportar configurações";
        using FileDialog dialog = importing ? new OpenFileDialog() : new SaveFileDialog { FileName = "idledock-configuracoes.json" };
        dialog.Title = title;
        dialog.Filter = "Configurações JSON|*.json";
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        try
        {
            if (importing)
            {
                var (accounts, palette) = DeckFeatures.Import(dialog.FileName);
                var existing = prefs.Accounts.Select(a => (a.Name, NavigationPolicy.BackupUrlKey(a.Url), a.Group)).ToHashSet();
                var planned = new List<PortableAccount>();
                foreach (var a in accounts)
                {
                    var name = AccountSettings.CleanName(a.Name, "Conta importada");
                    var group = AccountSettings.CleanGroup(a.Group);
                    if (existing.Add((name, NavigationPolicy.BackupUrlKey(a.Url), group)))
                        planned.Add(a with { Name = name, Group = group });
                }
                var look = palettes.FirstOrDefault(p => p.Id == palette);
                var detail = $"Novas contas: {planned.Count}\nCadastros repetidos: {accounts.Count - planned.Count}\nAs sessões ficam nos perfis locais.";
                if (look is not null) detail += $"\nTema do layout: {look.Name}";
                if (MessageBox.Show(this, detail, "Importar configurações?", MessageBoxButtons.OKCancel,
                    MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.OK) return;
                foreach (var a in planned)
                {
                    var imported = workspace.Add(a.Name, a.Url, art.Get(a.Theme).Id, a.Group, false);
                    imported.Zoom = double.IsFinite(a.Zoom) && a.Zoom is >= .5 and <= 2 ? a.Zoom : 1;
                    imported.Muted = a.Muted;
                }
                if (look is not null) paletteChoice.SelectedItem = look;
                RebuildRows();
                RefreshControls();
                Save();
                MessageBox.Show(this, $"Contas adicionadas: {planned.Count}. Os cadastros existentes foram preservados.", title);
            }
            else
            {
                DeckFeatures.Export(dialog.FileName, prefs);
                MessageBox.Show(this, "Arquivo salvo com cadastros e preferências. O login continua sendo feito no jogo.", title);
            }
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException or InvalidDataException)
        {
            MessageBox.Show(this, error.Message, title, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    private void ShowUsage()
    {
        if (usageWindow is { } current)
        {
            current.Activate();
            return;
        }
        var form = usageWindow = new Form
        {
            Text = "Painel de consumo", ClientSize = new Size(415, 180), StartPosition = FormStartPosition.CenterParent,
            BackColor = DeckStyle.Background, ForeColor = DeckStyle.Foreground, Font = DeckStyle.TextFont,
            MinimizeBox = false, ShowInTaskbar = false,
        };
        var label = DeckStyle.Label("");
        label.Dock = DockStyle.Fill;
        label.Padding = new Padding(16);
        form.Controls.Add(label);
        var close = DeckStyle.Button("Fechar", form.Close);
        close.Dock = DockStyle.Bottom;
        form.Controls.Add(close);
        var usage = new ProcessUsage();
        var refresh = new System.Windows.Forms.Timer { Interval = 2000 };
        refresh.Tick += (_, _) => Sample();
        form.FormClosed += (_, _) =>
        {
            refresh.Dispose();
            usageWindow = null;
        };
        Sample();
        refresh.Start();
        form.Show(this);

        void Sample()
        {
            IEnumerable<int> pids = [];
            try
            {
                if (environment is { IsCompletedSuccessfully: true })
                    pids = environment.Result.GetProcessInfos().Select(process => process.ProcessId).ToArray();
            }
            catch (Exception error) when (error is COMException or InvalidOperationException) { }
            var (cpu, memory, processes, measured) = usage.Sample(pids);
            var percent = cpu is null ? "medindo…" : $"{cpu:0.0}%";
            var privateMemory = memory is { } mib ? $"{mib:0} MiB" : "indisponível";
            if (0 < measured && measured < processes) privateMemory += $" ({measured} de {processes} processos)";
            label.Text = $"CPU do computador usada pelo app: {percent}\nMemória privada alocada: {privateMemory}\nProcessos do app e do navegador: {processes}\nPáginas abertas: {pages.Count}";
        }
    }

    private async Task CheckForUpdates(bool automatic)
    {
        if (checkingUpdate || closing) return;
        checkingUpdate = true;
        ShowUpdate("Consultando versões…", "Verificar atualização");
        string status;
        try
        {
            var published = await WindowsUpdates.Check(updateLifetime.Token);
            if (closing) return;
            nextRelease = published is { } release && release.Version > WindowsUpdates.CurrentVersion ? release : null;
            installerReady = nextRelease?.Installer is { } asset &&
                await WindowsUpdates.IsVerified(asset, InstallerPath(asset), updateLifetime.Token);
            status = nextRelease is null
                ? published is null ? "Sem versão publicada" : "Seu IdleDock está atualizado"
                : installerReady ? $"{nextRelease.Version} pronta para instalar" : $"IdleDock {nextRelease.Version} disponível";
        }
        catch (Exception error) when (error is HttpRequestException or OperationCanceledException or JsonException)
        {
            status = automatic ? "" : "Consulta indisponível. Tente de novo.";
        }
        checkingUpdate = false;
        if (!closing) ShowUpdate(status);
    }

    private async Task RequestUpdate()
    {
        if (checkingUpdate || closing) return;
        if (nextRelease is not { } release)
        {
            await CheckForUpdates(automatic: false);
            return;
        }
        if (release.Installer is not { } asset)
        {
            try { Process.Start(new ProcessStartInfo(release.PageUrl) { UseShellExecute = true })?.Dispose(); }
            catch (System.ComponentModel.Win32Exception) { ShowUpdate("Falha ao abrir a página da versão."); }
            return;
        }

        checkingUpdate = true;
        var path = InstallerPath(asset);
        var installing = installerReady;
        var stage = installing ? "Conferindo o instalador…" : "Baixando… 0%";
        ShowUpdate($"IdleDock {release.Version}", stage);
        string status;
        try
        {
            if (!installing)
            {
                var progress = new Progress<int>(percent =>
                {
                    if (!closing && checkingUpdate && !installerReady)
                        ShowUpdate($"IdleDock {release.Version}", $"Baixando… {percent}%");
                });
                await WindowsUpdates.Download(asset, path, progress, updateLifetime.Token);
                installerReady = true;
                status = $"{release.Version} pronta para instalar";
            }
            else if (!await WindowsUpdates.IsVerified(asset, path, updateLifetime.Token))
            {
                installerReady = false;
                status = "Pacote alterado. Baixe de novo.";
            }
            else if (!closing)
            {
                RememberWindow();
                if (Save())
                {
                    PendingInstaller = path;
                    closing = true;
                    Close();
                    return;
                }
                status = "Falha ao salvar preferências.";
            }
            else return;
        }
        catch (InvalidDataException)
        {
            installerReady = false;
            status = "Pacote inválido. Tente baixar de novo.";
        }
        catch (Exception error) when (error is HttpRequestException or IOException or UnauthorizedAccessException or OperationCanceledException)
        {
            status = "Download interrompido. Tente de novo.";
        }
        checkingUpdate = false;
        if (!closing) ShowUpdate(status);
    }

    private static string InstallerPath(SetupAsset asset) => Path.Combine(Preferences.Root, "updates", asset.Name);

    private void ShowUpdate(string status, string? action = null)
    {
        updateStatus.Text = status;
        updateAction.Text = action ?? (nextRelease is null ? "Verificar atualização" : nextRelease.Installer is null
            ? "Abrir página da versão" : installerReady ? "Instalar e reiniciar" : "Baixar atualização");
        updateAction.Enabled = !checkingUpdate;
        updateAction.BackColor = nextRelease is null ? DeckStyle.Surface : DeckStyle.Selected;
        railUpdate.Visible = nextRelease is not null;
        hints.SetToolTip(railUpdate, status.Length == 0 ? updateAction.Text : status);
    }

    private void RebuildRows()
    {
        changingGroups = true;
        groupNames = ["", .. prefs.Accounts.Select(a => a.Group).Where(g => g.Length > 0).Distinct().OrderBy(g => g, StringComparer.CurrentCultureIgnoreCase)];
        groupChoice.Items.Clear();
        groupChoice.Items.AddRange(groupNames.Select(name => name.Length == 0 ? "Todas as contas" : name).Cast<object>().ToArray());
        groupChoice.SelectedIndex = Math.Max(0, Array.IndexOf(groupNames, prefs.ActiveGroup));
        changingGroups = false;
        foreach (var row in rows.Values) { row.Button.Dispose(); row.Rail.Dispose(); }
        rows.Clear();
        foreach (var account in workspace.Members)
        {
            var button = DeckStyle.Button("", () => SelectAccount(account), 168, 42);
            var sprite = new PictureBox { Bounds = new Rectangle(5, 5, 32, 32), SizeMode = PictureBoxSizeMode.Zoom };
            var name = DeckStyle.Label(account.Name);
            name.Bounds = new Rectangle(43, 4, 119, 18);
            var status = DeckStyle.Label("", small: true);
            status.Bounds = new Rectangle(43, 22, 121, 16);
            foreach (var control in new Control[] { sprite, name, status })
                control.Click += (_, _) => SelectAccount(account);
            button.Controls.AddRange([sprite, name, status]);
            var small = DeckStyle.Button("", () => SelectAccount(account), 33, 36);
            small.Image = art.Still(art.Get(account.Theme).Id, 26);
            hints.SetToolTip(small, account.Name);
            hints.SetToolTip(button, account.Name);
            accountList.Controls.Add(button);
            railList.Controls.Add(small);
            rows[account.Id] = new(button, name, status, sprite, small);
        }
        accountList.Height = Math.Min(205, rows.Count * 48);
        accountList.Visible = rows.Count != 0;
    }

    private void SelectAccount(AccountSettings account)
    {
        if (prefs.ActiveGroup.Length != 0 && account.Group != prefs.ActiveGroup)
        {
            ReturnDetached(false);
            workspace.ActivateGroup(account.Group);
            RebuildRows();
        }
        workspace.Select(account);
        SyncLayout();
        Save();
    }

    private void SetGrid(bool grid)
    {
        if (!grid) ReturnDetached(false);
        workspace.SetGrid(grid);
        SyncLayout();
        Save();
    }

    private void ToggleFocus(AccountSettings account)
    {
        ReturnDetached(false);
        workspace.ToggleFocus(account);
        SyncLayout();
        Save();
    }

    private void SyncLayout()
    {
        foreach (var account in prefs.Accounts.Where(a => prefs.VisibleIds.Contains(a.Id)))
        {
            if (!pages.TryGetValue(account.Id, out var page))
            {
                page = CreatePage(account);
                pages.Add(account.Id, page);
                games.Controls.Add(page.Card);
                _ = Initialize(page);
            }
        }
        ArrangePanels();
        foreach (var page in pages.Values) ApplyMute(page);
        RefreshControls();
        SyncAnimation();
    }

    private void ArrangePanels()
    {
        var ids = prefs.VisibleIds.Where(id => id != workspace.DetachedId).ToList();
        games.SuspendLayout();
        foreach (var (id, page) in pages)
        {
            page.Card.Visible = ids.Contains(id) || id == workspace.DetachedId;
            page.Header.Visible = prefs.HeaderVisible;
        }
        welcome.Visible = ids.Count == 0;
        divider.Visible = ids.Count == 2;
        var area = Rectangle.Inflate(games.ClientRectangle, -4, -4);
        if (area.Width <= 16 || area.Height <= 0) { games.ResumeLayout(); return; }
        if (ids.Count == 1 && pages.TryGetValue(ids[0], out var only)) only.Card.Bounds = area;
        if (ids.Count == 2 && pages.TryGetValue(ids[0], out var left) && pages.TryGetValue(ids[1], out var right))
        {
            var width = (int)((area.Width - 6) * split);
            left.Card.Bounds = new Rectangle(area.X, area.Y, width, area.Height);
            divider.Bounds = new Rectangle(left.Card.Right, area.Y, 6, area.Height);
            right.Card.Bounds = new Rectangle(divider.Right, area.Y, area.Right - divider.Right, area.Height);
        }
        games.ResumeLayout();
    }

    private Page CreatePage(AccountSettings account)
    {
        var card = new Panel { Padding = new Padding(1), BackColor = DeckStyle.Background, Visible = false };
        card.Paint += (_, e) =>
        {
            if (card.Width > 1 && card.Height > 1)
                ControlPaint.DrawBorder(e.Graphics, card.ClientRectangle, DeckStyle.Border, ButtonBorderStyle.Solid);
        };
        var theme = art.Get(account.Theme);
        var header = new Panel { Dock = DockStyle.Top, Height = 50, BackColor = DeckStyle.Surface };
        var title = DeckStyle.Label(account.Name, bold: true);
        title.ForeColor = DeckStyle.Foreground;
        title.Bounds = new Rectangle(54, 6, 120, 18);
        var status = DeckStyle.Label("", small: true);
        status.Bounds = new Rectangle(54, 24, 120, 18);
        var mascot = new PictureBox { Bounds = new Rectangle(4, 3, 44, 44), SizeMode = PictureBoxSizeMode.Zoom };
        var reload = IconButton(DeckStyle.RefreshIcon, "Recarregar esta conta", () => Reload(account, true));
        var sound = IconButton(DeckStyle.SoundIcon, "Alternar áudio desta conta", () => SetMute(account, !account.Muted));
        var focus = IconButton(DeckStyle.FocusIcon, "Ampliar esta conta", () => ToggleFocus(account));
        header.Controls.AddRange([mascot, title, status, reload, sound, focus]);
        header.Resize += (_, _) =>
        {
            focus.Location = new Point(header.Width - 40, 6);
            sound.Location = new Point(focus.Left - 39, 6);
            reload.Location = new Point(sound.Left - 39, 6);
            title.Width = status.Width = Math.Max(0, reload.Left - 58);
        };
        var view = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = DeckStyle.Background };
        card.Controls.AddRange([view, header]);
        view.Enter += (_, _) => SelectVisible(account);
        view.KeyDown += (_, e) => { if (HandleShortcut(e.KeyData, browserFocused: true)) e.Handled = true; };
        title.Click += (_, _) => SelectAccount(account);
        return new Page(account, card, header, view, mascot, title, status, sound, focus, prefs.AutoRetry);
    }

    private Button IconButton(Image icon, string label, Action action)
    {
        var button = DeckStyle.Button("", action, 36, 37);
        button.Image = icon;
        button.AccessibleName = label;
        hints.SetToolTip(button, label);
        return button;
    }

    private void SelectVisible(AccountSettings account)
    {
        if (!prefs.VisibleIds.Contains(account.Id) || prefs.SelectedId == account.Id) return;
        workspace.Select(account);
        RefreshControls();
        Save();
    }

    private async Task Initialize(Page page)
    {
        if (page.Initializing || closing || page.View.IsDisposed) return;
        page.Initializing = true;
        try
        {
            environment ??= CoreWebView2Environment.CreateAsync(userDataFolder: Path.Combine(Preferences.Root, "WebView2"));
            var env = await environment;
            if (closing || page.View.IsDisposed) return;
            var options = env.CreateCoreWebView2ControllerOptions();
            options.ProfileName = page.Account.Profile;
            await page.View.EnsureCoreWebView2Async(env, options);
            if (closing || page.View.IsDisposed) return;
            BindBrowser(page);
            page.View.CoreWebView2.Navigate(page.Account.Url);
        }
        catch (Exception error) when (error is WebView2RuntimeNotFoundException or COMException or InvalidOperationException or IOException or UnauthorizedAccessException)
        {
            if (environment?.IsFaulted == true || environment?.IsCanceled == true) environment = null;
            if (!closing && !page.View.IsDisposed)
            {
                page.Recovery.Stop(error is WebView2RuntimeNotFoundException ? "Instale o WebView2 Runtime" : "Falha ao iniciar · tente recarregar");
                message.Text = page.Recovery.Status;
            }
        }
        finally
        {
            page.Initializing = false;
            if (!closing && !page.View.IsDisposed) RefreshControls();
        }
    }

    private void BindBrowser(Page page)
    {
        var core = page.View.CoreWebView2;
        var settings = core.Settings;
        settings.AreHostObjectsAllowed = false;
        settings.IsWebMessageEnabled = false;
        settings.IsPasswordAutosaveEnabled = false;
        settings.IsGeneralAutofillEnabled = false;
        settings.AreDevToolsEnabled = false;
        settings.IsZoomControlEnabled = true;
        page.View.ZoomFactor = page.Account.Zoom;
        ApplyMute(page);
        page.View.ZoomFactorChanged += (_, _) =>
        {
            if (closing || page.Broken) return;
            var zoom = Math.Clamp(page.View.ZoomFactor, .5, 2);
            page.Account.Zoom = zoom;
            if (Math.Abs(page.View.ZoomFactor - zoom) > .001) page.View.ZoomFactor = zoom;
            RefreshControls();
            saveZoom.Stop();
            saveZoom.Start();
        };
        core.NavigationStarting += (_, e) =>
        {
            e.Cancel = !NavigationPolicy.Allowed(e.Uri);
            if (e.Cancel) message.Text = "Link bloqueado: use um endereço HTTPS válido.";
            else page.Recovery.Loading();
        };
        core.NavigationCompleted += (_, e) =>
        {
            if (e.IsSuccess && e.HttpStatusCode < 400) page.Recovery.Loaded();
            else if (e.WebErrorStatus != CoreWebView2WebErrorStatus.OperationCanceled)
                Fail(page, e.HttpStatusCode is not (401 or 403 or 429) && e.WebErrorStatus is not (
                    CoreWebView2WebErrorStatus.CertificateCommonNameIsIncorrect or CoreWebView2WebErrorStatus.CertificateExpired or
                    CoreWebView2WebErrorStatus.CertificateIsInvalid or CoreWebView2WebErrorStatus.ClientCertificateContainsErrors));
            RefreshControls();
        };
        core.ServerCertificateErrorDetected += (_, e) => e.Action = CoreWebView2ServerCertificateErrorAction.Cancel;
        core.NewWindowRequested += (_, e) =>
        {
            e.Handled = true;
            var uri = e.Uri;
            if (e.IsUserInitiated && NavigationPolicy.Allowed(uri))
                BeginInvoke(() => { if (!closing && !page.View.IsDisposed && !page.Broken) core.Navigate(uri); });
        };
        core.DownloadStarting += (_, e) => e.Cancel = true;
        core.PermissionRequested += (_, e) => e.State = CoreWebView2PermissionState.Deny;
        core.ProcessFailed += (_, e) =>
        {
            if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited)
            {
                page.Broken = true;
                page.Recovery.Stop("Navegador encerrado · reabra o app");
                Notify(page);
            }
            else if (e.ProcessFailedKind is CoreWebView2ProcessFailedKind.RenderProcessExited or CoreWebView2ProcessFailedKind.RenderProcessUnresponsive)
                Fail(page, true);
            RefreshControls();
        };
    }

    private void SetMute(AccountSettings account, bool muted)
    {
        account.Muted = muted;
        if (pages.TryGetValue(account.Id, out var page)) ApplyMute(page);
        RefreshControls();
        Save();
    }

    private void ApplyMute(Page page)
    {
        if (!page.Broken && page.View.CoreWebView2 is { } core)
            core.IsMuted = page.Account.Muted || !prefs.VisibleIds.Contains(page.Account.Id);
    }

    private void ChangeZoom(double delta)
    {
        if (workspace.Selected is not { } account) return;
        account.Zoom = Math.Round(Math.Clamp(account.Zoom + delta, .5, 2), 2);
        if (pages.TryGetValue(account.Id, out var page) && !page.Broken) page.View.ZoomFactor = account.Zoom;
        RefreshControls();
        Save();
    }

    private void GoHome()
    {
        if (workspace.Selected is { } account && pages.TryGetValue(account.Id, out var page) && !page.Broken)
            page.View.CoreWebView2?.Navigate(account.Url);
    }

    private void Reload(AccountSettings account, bool manual)
    {
        if (!pages.TryGetValue(account.Id, out var page) || page.Broken || page.Initializing) return;
        if (manual) page.Recovery.Manual(); else page.Recovery.Loading();
        if (page.View.CoreWebView2 is not { } core) { _ = Initialize(page); return; }
        try { core.Reload(); }
        catch (Exception error) when (error is InvalidOperationException or COMException)
        {
            page.Recovery.Stop("Reabra o aplicativo para recuperar");
        }
        RefreshControls();
    }

    private void EditAccount(AccountSettings? account)
    {
        using var dialog = new AccountDialog(art, account, prefs.ActiveGroup);
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        var group = AccountSettings.CleanGroup(dialog.AccountGroup);
        if (prefs.ActiveGroup.Length != 0 && group != prefs.ActiveGroup) ReturnDetached(false);
        if (account is null) workspace.Add(dialog.AccountName, dialog.AccountUrl, dialog.AccountTheme, group);
        else
        {
            var changed = dialog.AccountUrl != account.Url;
            account.Name = AccountSettings.CleanName(dialog.AccountName, account.Name);
            account.Url = dialog.AccountUrl;
            account.Theme = dialog.AccountTheme;
            account.Group = group;
            workspace.Select(account);
            if (changed) GoHome();
        }
        RebuildRows();
        SyncLayout();
        Save();
    }

    private void ChooseTheme()
    {
        if (workspace.Selected is not { } account) return;
        using var dialog = new ThemeDialog(art, account.Theme);
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        account.Theme = dialog.Selected;
        RefreshControls();
        Save();
    }

    private void ShowCredentials()
    {
        if (workspace.Selected is not { } account) return;
        using var dialog = new CredentialsDialog(account);
        dialog.ShowDialog(this);
    }

    private void RemoveAccount()
    {
        if (workspace.Selected is not { } account || MessageBox.Show(this,
            $"Remover {account.Name}? A página será encerrada e o perfil local será preservado.", "IdleDock",
            MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
        if (account.Id == workspace.DetachedId) ReturnDetached(false);
        if (pages.Remove(account.Id, out var page)) page.Card.Dispose();
        workspace.Remove(account);
        if (prefs.ActiveGroup.Length != 0 && !workspace.Members.Any()) workspace.ActivateGroup("");
        RebuildRows();
        SyncLayout();
        Save();
    }

    private void RefreshControls()
    {
        if (closing) return;
        syncing = true;
        var selected = workspace.Selected;
        selectedName.Text = selected?.Name ?? "NENHUMA CONTA";
        zoomText.Text = selected is null ? "—" : $"{selected.Zoom:0%}";
        audio.Checked = selected is not null && !selected.Muted;
        foreach (var control in accountControls) control.Enabled = selected is not null;
        foreach (var account in prefs.Accounts)
        {
            if (rows.TryGetValue(account.Id, out var row))
            {
                row.Name.Text = account.Name;
                row.Status.Text = prefs.VisibleIds.Contains(account.Id) ? "Na tela" : pages.ContainsKey(account.Id) ? "Em segundo plano · sem som" : "Clique para abrir";
                row.Button.BackColor = row.Rail.BackColor = account == selected ? DeckStyle.Selected : DeckStyle.Surface;
            }
            if (pages.TryGetValue(account.Id, out var page))
            {
                page.Header.BackColor = DeckStyle.Surface;
                page.Title.ForeColor = DeckStyle.Foreground;
                page.Title.Text = account.Name;
                page.Status.Text = $"{account.Zoom:0%} · {page.Recovery.Status}";
                page.Sound.Image = account.Muted ? DeckStyle.MuteIcon : DeckStyle.SoundIcon;
                page.Focus.Image = prefs.Grid ? DeckStyle.FocusIcon : DeckStyle.RestoreIcon;
                page.Focus.AccessibleName = prefs.Grid ? "Ampliar esta conta" : "Voltar às duas contas";
                hints.SetToolTip(page.Focus, page.Focus.AccessibleName);
            }
        }
        var time = elapsed.Elapsed;
        summary.Text = $"SESSÃO {(int)time.TotalHours:00}:{time.Minutes:00}:{time.Seconds:00} · {prefs.VisibleIds.Count} na tela · {pages.Count - prefs.VisibleIds.Count} em segundo plano";
        syncing = false;
        if (!motion.Enabled) PaintMascots(false);
    }

    private void Tick()
    {
        foreach (var page in pages.Values)
            if (page.Recovery.IsDue(DateTime.UtcNow)) Reload(page.Account, false);
        RefreshControls();
    }

    private void Fail(Page page, bool recoverable)
    {
        page.Recovery.Fail(DateTime.UtcNow, recoverable);
        if (page.Recovery.Attempts <= 1 || !page.Recovery.RetryAt.HasValue) Notify(page);
    }

    private void Notify(Page page)
    {
        if (prefs.Notifications && !closing) tray.ShowBalloonTip(4000, page.Account.Name, page.Recovery.Status, ToolTipIcon.Warning);
    }

    private void ToggleSidebar() { prefs.SidebarVisible = !prefs.SidebarVisible; ApplyChrome(); Save(); }
    private void ToggleHeaders() { prefs.HeaderVisible = !prefs.HeaderVisible; ApplyChrome(); Save(); }

    private void ApplyChrome()
    {
        sidebar.Visible = prefs.SidebarVisible;
        rail.Visible = !prefs.SidebarVisible;
        ArrangePanels();
        SyncAnimation();
    }

    private void SyncAnimation()
    {
        if (closing) return;
        motion.Enabled = prefs.Animations && Visible && WindowState != FormWindowState.Minimized && prefs.Accounts.Count != 0;
        if (!motion.Enabled) PaintMascots(false);
    }

    private void Animate() => PaintMascots(true);

    private void PaintMascots(bool animate)
    {
        foreach (var account in prefs.Accounts)
        {
            var theme = art.Get(account.Theme).Id;
            if (rows.TryGetValue(account.Id, out var row))
            {
                if (!animate || OnScreen(row.Mascot)) row.Mascot.Image = Frame(theme, 32);
                if (!animate || OnScreen(row.Rail)) row.Rail.Image = Frame(theme, 26);
            }
            if (pages.TryGetValue(account.Id, out var page) && (!animate || OnScreen(page.Mascot)))
                page.Mascot.Image = Frame(theme, 44);
        }
        Image Frame(string id, int size) => animate ? art.Frame(id, size, elapsed.ElapsedMilliseconds) : art.Still(id, size);
    }

    private static bool OnScreen(Control control)
    {
        if (!control.Visible) return false;
        var visible = control.RectangleToScreen(control.ClientRectangle);
        for (var parent = control.Parent; parent is not null; parent = parent.Parent)
        {
            visible.Intersect(parent.RectangleToScreen(parent.ClientRectangle));
            if (visible.Width <= 0 || visible.Height <= 0) return false;
        }
        return true;
    }

    private void ToggleFullscreen()
    {
        if (!fullscreen)
        {
            normalState = WindowState;
            normalBounds = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
            fullscreen = true;
            WindowState = FormWindowState.Normal;
            FormBorderStyle = FormBorderStyle.None;
            Bounds = Screen.FromControl(this).Bounds;
        }
        else
        {
            FormBorderStyle = FormBorderStyle.Sizable;
            Bounds = normalBounds;
            WindowState = normalState;
            fullscreen = false;
        }
    }

    protected override bool ProcessCmdKey(ref Message msg, Keys keys) => HandleShortcut(keys) || base.ProcessCmdKey(ref msg, keys);

    private bool HandleShortcut(Keys keys, bool browserFocused = false)
    {
        Action? action = keys switch
        {
            Keys.F11 => ToggleFullscreen,
            Keys.Control | Keys.N => () => EditAccount(null),
            Keys.Control | Keys.Oemcomma => ToggleSidebar,
            Keys.Control | Keys.Shift | Keys.L => ToggleSidebar,
            Keys.Control | Keys.Shift | Keys.H => ToggleHeaders,
            Keys.Control | Keys.Shift | Keys.T => ChooseTheme,
            Keys.Control | Keys.Q => RequestExit,
            Keys.F5 or (Keys.Control | Keys.R) => () => { if (workspace.Selected is { } account) Reload(account, true); },
            Keys.Control | Keys.Oemplus when !browserFocused => () => ChangeZoom(.1),
            Keys.Control | Keys.OemMinus when !browserFocused => () => ChangeZoom(-.1),
            _ => null,
        };
        var digit = (int)(keys & Keys.KeyCode) - (int)Keys.D1;
        if (action is null && (keys & Keys.Modifiers) == Keys.Control && digit >= 0 && digit < Math.Min(9, prefs.Accounts.Count))
            action = () => SelectAccount(prefs.Accounts[digit]);
        if (action is null) return false;
        BeginInvoke(action);
        return true;
    }

    private void HideToTray() { usageWindow?.Close(); detachedWindow?.Hide(); Hide(); }

    private void RestoreWindow()
    {
        Show();
        if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
        detachedWindow?.Show();
        Activate();
    }

    private void RequestExit()
    {
        RestoreWindow();
        if (MessageBox.Show(this, "Encerrar todas as contas?", "IdleDock", MessageBoxButtons.YesNo,
            MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
        closing = true;
        Close();
    }

    private void OnClosing(object? sender, FormClosingEventArgs e)
    {
        if (!closing && e.CloseReason == CloseReason.UserClosing) { e.Cancel = true; HideToTray(); return; }
        closing = true;
        updateLifetime.Cancel();
        updateLifetime.Dispose();
        usageWindow?.Close();
        ReturnDetached(false);
        if (PendingInstaller is null) { RememberWindow(); Save(); }
        timer.Dispose();
        motion.Dispose();
        saveZoom.Dispose();
        tray.Visible = false;
        tray.ContextMenuStrip?.Dispose();
        tray.Dispose();
        trayIcon.Dispose();
        hints.Dispose();
        art.Dispose();
        SetThreadExecutionState(0x80000000u);
    }

    private void RememberWindow()
    {
        var rect = fullscreen ? normalBounds : WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
        prefs.Window.Width = rect.Width;
        prefs.Window.Height = rect.Height;
        prefs.Window.Maximized = fullscreen ? normalState == FormWindowState.Maximized : WindowState == FormWindowState.Maximized;
    }

    private bool Save()
    {
        try { prefs.Save(); return true; }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        { if (!closing) message.Text = "Não foi possível salvar as preferências. Verifique espaço e permissões."; }
        return false;
    }
}
