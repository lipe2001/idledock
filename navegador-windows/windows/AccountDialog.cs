namespace SigmaBrowser;

internal sealed class AccountDialog : Form
{
    private readonly TextBox name = new() { MaxLength = 48 };
    private readonly TextBox group = new() { MaxLength = 40 };
    private readonly TextBox url = new();
    private readonly ComboBox idle = new() { DropDownStyle = ComboBoxStyle.DropDownList };
    private readonly ComboBox theme = new() { DropDownStyle = ComboBoxStyle.DropDownList };

    public string AccountName => name.Text;
    public string AccountGroup => group.Text;
    public string AccountUrl => url.Text.Trim();
    public string AccountTheme => ((Theme)theme.SelectedItem!).Id;

    public AccountDialog(ThemeArt art, AccountSettings? account, string currentGroup = "")
    {
        Text = account is null ? "Adicionar conta" : "Editar conta";
        Font = DeckStyle.TextFont;
        BackColor = DeckStyle.Background;
        ForeColor = DeckStyle.Foreground;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MinimizeBox = MaximizeBox = ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(478, 430);
        name.Text = account?.Name ?? "";
        group.Text = account?.Group ?? currentGroup;
        group.PlaceholderText = "Opcional · ex.: PokeSigma";
        idle.Items.AddRange(["PokeSigma (sugestão)", "Outro idle · informar link"]);
        url.Text = account?.Url ?? NavigationPolicy.DefaultUrl;
        idle.SelectedIndex = url.Text == NavigationPolicy.DefaultUrl ? 0 : 1;
        idle.SelectedIndexChanged += (_, _) =>
        {
            url.Text = idle.SelectedIndex == 0 ? NavigationPolicy.DefaultUrl : "";
            if (idle.SelectedIndex == 1) url.Focus();
        };
        theme.Items.AddRange(art.Catalog.Cast<object>().ToArray());
        theme.SelectedItem = art.Get(account?.Theme);
        LayoutField("Nome da conta", name, 16);
        LayoutField("Grupo", group, 72);
        LayoutField("Idle", idle, 128);
        LayoutField("Endereço HTTPS", url, 184);
        LayoutField("Mascote", theme, 240, 314);
        var gallery = DeckStyle.Button("Ver mascotes", () =>
        {
            using var dialog = new ThemeDialog(art, AccountTheme);
            if (dialog.ShowDialog(this) == DialogResult.OK) theme.SelectedItem = art.Get(dialog.Selected);
        }, 102);
        gallery.Location = new Point(352, 261);
        Controls.Add(gallery);
        var preview = new PictureBox { Bounds = new Rectangle(18, 302, 56, 56), Image = art.Still(AccountTheme, 56) };
        theme.SelectedIndexChanged += (_, _) => preview.Image = art.Still(AccountTheme, 56);
        Controls.Add(preview);
        var help = DeckStyle.Label("O login é feito no jogo. Cada conta tem seus próprios cookies.", small: true);
        help.Bounds = new Rectangle(84, 302, 366, 56);
        Controls.Add(help);
        var cancel = DeckStyle.Button("Cancelar", () => DialogResult = DialogResult.Cancel, 100);
        cancel.Location = new Point(250, 380);
        var save = DeckStyle.Button(account is null ? "Adicionar" : "Salvar", Save, 100);
        save.Location = new Point(354, 380);
        Controls.AddRange([cancel, save]);
        AcceptButton = save;
        CancelButton = cancel;
    }

    private void LayoutField(string text, Control field, int y, int width = 436)
    {
        var label = DeckStyle.Label(text);
        label.Bounds = new Rectangle(18, y, width, 22);
        field.Bounds = new Rectangle(18, y + 22, width, 26);
        field.BackColor = DeckStyle.Surface;
        field.ForeColor = DeckStyle.Foreground;
        Controls.AddRange([label, field]);
    }

    private void Save()
    {
        if (NavigationPolicy.Allowed(AccountUrl)) DialogResult = DialogResult.OK;
        else
        {
            MessageBox.Show(this, "Informe um endereço HTTPS válido, sem credenciais na URL.", "Endereço do idle", MessageBoxButtons.OK, MessageBoxIcon.Information);
            url.Focus();
        }
    }
}

internal sealed class ThemeDialog : Form
{
    public string Selected { get; private set; }

    public ThemeDialog(ThemeArt art, string selected)
    {
        Selected = art.Get(selected).Id;
        Text = "Mascotes das contas";
        ClientSize = new Size(672, 562);
        MinimumSize = new Size(520, 440);
        BackColor = DeckStyle.Background;
        ForeColor = DeckStyle.Foreground;
        Font = DeckStyle.TextFont;
        StartPosition = FormStartPosition.CenterParent;
        ShowInTaskbar = false;
        MinimizeBox = MaximizeBox = false;
        var list = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoScroll = true, Padding = new Padding(14) };
        var buttons = new Dictionary<string, Button>();
        foreach (var theme in art.Catalog)
        {
            var button = DeckStyle.Button($"{theme.Name}\n{theme.Region}", () =>
            {
                buttons[Selected].BackColor = DeckStyle.Surface;
                Selected = theme.Id;
                buttons[Selected].BackColor = DeckStyle.Selected;
            }, 148, 108);
            button.Image = art.Still(theme.Id, 56);
            button.TextImageRelation = TextImageRelation.ImageAboveText;
            button.Margin = new Padding(4);
            button.BackColor = theme.Id == Selected ? DeckStyle.Selected : DeckStyle.Surface;
            button.FlatAppearance.BorderColor = ColorTranslator.FromHtml(theme.Accent);
            buttons.Add(theme.Id, button);
            list.Controls.Add(button);
        }
        var footer = new FlowLayoutPanel { Dock = DockStyle.Bottom, Height = 48, Padding = new Padding(12, 4, 12, 0), FlowDirection = FlowDirection.RightToLeft };
        var apply = DeckStyle.Button("Aplicar mascote", () => DialogResult = DialogResult.OK, 108);
        var cancel = DeckStyle.Button("Cancelar", () => DialogResult = DialogResult.Cancel, 108);
        footer.Controls.AddRange([apply, cancel]);
        Controls.Add(list);
        Controls.Add(footer);
        AcceptButton = apply;
        CancelButton = cancel;
    }
}
