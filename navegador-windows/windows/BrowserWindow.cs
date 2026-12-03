using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System.Diagnostics;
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
        workspace = new Workspace(prefs);
        Text = "IdleDock · idles";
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
        Shown += (_, _) => SyncLayout();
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
        var top = new Panel { Width = 184, Height = 34 };
        var brand = DeckStyle.Label("IdleDock", bold: true);
        brand.Location = new Point(33, 0);
        brand.Size = new Size(110, 30);
        var logo = new PictureBox { Image = (Icon ?? SystemIcons.Application).ToBitmap(), SizeMode = PictureBoxSizeMode.Zoom, Bounds = new Rectangle(0, 2, 26, 26) };
        var collapse = DeckStyle.Button("‹", () => ToggleSidebar(), 32, 30);
        collapse.Location = new Point(152, 0);
        hints.SetToolTip(collapse, "Recolher configurações · Ctrl+,");
        top.Controls.AddRange([brand, logo, collapse]);
        controls.Controls.Add(top);
        Add("+ Adicionar conta", () => EditAccount(null));
        accountList.Width = 184;
        controls.Controls.Add(accountList);
        selectedName.Width = 184;
        selectedName.Height = 23;
        controls.Controls.Add(selectedName);
        Add("Editar conta / idle", () => EditAccount(workspace.Selected), true);
        Add("Aparência · escolher tema", ChooseTheme, true);
        var zoom = new Panel { Width = 184, Height = 34 };
        var less = DeckStyle.Button("−", () => ChangeZoom(-.1), 40, 30);
        var more = DeckStyle.Button("+", () => ChangeZoom(.1), 40, 30);
        more.Location = new Point(144, 0);
        zoomText.TextAlign = ContentAlignment.MiddleCenter;
        zoomText.Bounds = new Rectangle(42, 0, 106, 30);
        zoom.Controls.AddRange([less, zoomText, more]);
        controls.Controls.Add(zoom);
        accountControls.Add(zoom);
        audio.CheckedChanged += (_, _) => { if (!syncing && workspace.Selected is { } account) SetMute(account, !audio.Checked); };
        controls.Controls.Add(audio);
        accountControls.Add(audio);
        Add("Início do jogo", GoHome, true);
        Add("Mostrar duas contas", () => SetGrid(true));
        Add("Focar selecionada", () => SetGrid(false), true);
        Add("Remover conta", RemoveAccount, true);
        var general = DeckStyle.Label("GERAL", small: true);
        general.Width = 184;
        general.Height = 24;
        controls.Controls.Add(general);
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
        Add("Ocultar / mostrar cabeçalhos", ToggleHeaders);
        Add("Tela cheia · F11", ToggleFullscreen);
        Add("Recolher janela", Hide);
        Add("Sair", RequestExit);

        void Add(string label, Action action, bool needsAccount = false)
        {
            var button = DeckStyle.Button(label, action, 184);
            controls.Controls.Add(button);
            if (needsAccount) accountControls.Add(button);
        }

        void Check(string label, bool value, Action<bool> apply)
        {
            var check = new CheckBox { Text = label, Checked = value, AutoSize = true };
            check.CheckedChanged += (_, _) => { apply(check.Checked); Save(); };
            controls.Controls.Add(check);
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
        railList.Dock = DockStyle.Fill;
        rail.Controls.AddRange([railList, add, show]);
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

    private void RebuildRows()
    {
        foreach (var row in rows.Values) { row.Button.Dispose(); row.Rail.Dispose(); }
        rows.Clear();
        foreach (var account in prefs.Accounts)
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
        accountList.Height = Math.Min(205, prefs.Accounts.Count * 48);
        accountList.Visible = prefs.Accounts.Count != 0;
    }

    private void SelectAccount(AccountSettings account)
    {
        workspace.Select(account);
        SyncLayout();
        Save();
    }

    private void SetGrid(bool grid)
    {
        workspace.SetGrid(grid);
        SyncLayout();
        Save();
    }

    private void ToggleFocus(AccountSettings account)
    {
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
        var ids = prefs.VisibleIds;
        games.SuspendLayout();
        foreach (var (id, page) in pages)
        {
            page.Card.Visible = ids.Contains(id);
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
        var header = new Panel { Dock = DockStyle.Top, Height = 50, BackColor = ColorTranslator.FromHtml(theme.Surface) };
        var title = DeckStyle.Label(account.Name, bold: true);
        title.ForeColor = ColorTranslator.FromHtml(theme.Accent);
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
        using var dialog = new AccountDialog(art, account);
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        if (account is null) workspace.Add(dialog.AccountName, dialog.AccountUrl, dialog.AccountTheme);
        else
        {
            var changed = dialog.AccountUrl != account.Url;
            account.Name = AccountSettings.CleanName(dialog.AccountName, account.Name);
            account.Url = dialog.AccountUrl;
            account.Theme = dialog.AccountTheme;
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

    private void RemoveAccount()
    {
        if (workspace.Selected is not { } account || MessageBox.Show(this,
            $"Remover {account.Name}? A página será encerrada e o perfil local será preservado.", "IdleDock",
            MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
        if (pages.Remove(account.Id, out var page)) page.Card.Dispose();
        workspace.Remove(account);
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
            if (!rows.TryGetValue(account.Id, out var row)) continue;
            var theme = art.Get(account.Theme);
            row.Name.Text = account.Name;
            row.Status.Text = prefs.VisibleIds.Contains(account.Id) ? "Na tela" : pages.ContainsKey(account.Id) ? "Em segundo plano · sem som" : "Clique para abrir";
            row.Button.BackColor = row.Rail.BackColor = account == selected ? DeckStyle.Selected : DeckStyle.Surface;
            if (pages.TryGetValue(account.Id, out var page))
            {
                page.Header.BackColor = ColorTranslator.FromHtml(theme.Surface);
                page.Title.ForeColor = ColorTranslator.FromHtml(theme.Accent);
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
            if (!rows.TryGetValue(account.Id, out var row)) continue;
            if (!animate || OnScreen(row.Mascot)) row.Mascot.Image = Frame(theme, 32);
            if (!animate || OnScreen(row.Rail)) row.Rail.Image = Frame(theme, 26);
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

    private void RestoreWindow() { Show(); if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal; Activate(); }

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
        if (!closing && e.CloseReason == CloseReason.UserClosing) { e.Cancel = true; Hide(); return; }
        closing = true;
        var rect = fullscreen ? normalBounds : WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
        prefs.Window.Width = rect.Width;
        prefs.Window.Height = rect.Height;
        prefs.Window.Maximized = fullscreen ? normalState == FormWindowState.Maximized : WindowState == FormWindowState.Maximized;
        Save();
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

    private void Save()
    {
        try { prefs.Save(); }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        { if (!closing) message.Text = "Não foi possível salvar as preferências. Verifique espaço e permissões."; }
    }
}
