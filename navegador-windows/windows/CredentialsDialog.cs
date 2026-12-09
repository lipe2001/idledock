using System.ComponentModel;

namespace SigmaBrowser;

internal sealed class CredentialsDialog : Form
{
    public CredentialsDialog(AccountSettings account)
    {
        Text = "Credenciais da conta";
        ClientSize = new Size(444, 270);
        BackColor = DeckStyle.Background;
        ForeColor = DeckStyle.Foreground;
        Font = DeckStyle.TextFont;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        ShowInTaskbar = MinimizeBox = MaximizeBox = false;
        StartPosition = FormStartPosition.CenterParent;
        var name = DeckStyle.Label(account.Name, bold: true);
        name.Bounds = new Rectangle(18, 10, 408, 25);
        Controls.Add(name);

        var user = Field("Usuário", 38, 256);
        var password = Field("Senha", 92, 640);
        password.UseSystemPasswordChar = true;
        var reveal = new CheckBox { Text = "Mostrar senha", AutoSize = true, Location = new Point(18, 147) };
        reveal.CheckedChanged += (_, _) => password.UseSystemPasswordChar = !reveal.Checked;
        var status = DeckStyle.Label("As credenciais ficam no cofre deste computador. O login é feito no jogo.", small: true);
        status.Bounds = new Rectangle(18, 169, 408, 52);

        var remove = DeckStyle.Button("Apagar credenciais", () => Write(() => CredentialVault.Remove(account.Profile)), 157);
        var cancel = DeckStyle.Button("Cancelar", () => DialogResult = DialogResult.Cancel, 110);
        var save = DeckStyle.Button("Salvar", () =>
        {
            if (string.IsNullOrWhiteSpace(user.Text) || password.Text.Length == 0)
            {
                status.Text = "Preencha o usuário e a senha.";
                return;
            }
            Write(() => CredentialVault.Save(account.Profile, user.Text, password.Text));
        }, 110);
        remove.Location = new Point(18, 226);
        cancel.Location = new Point(201, 226);
        save.Location = new Point(316, 226);
        Controls.AddRange([reveal, status, remove, cancel, save]);
        AcceptButton = save;
        CancelButton = cancel;

        try
        {
            var stored = CredentialVault.Lookup(account.Profile);
            remove.Enabled = stored.HasValue;
            if (stored is { } credentials)
            {
                user.Text = credentials.Username;
                password.Text = credentials.Password;
            }
        }
        catch (Win32Exception)
        {
            status.Text = "Não foi possível ler o Gerenciador de Credenciais do Windows.";
            user.Enabled = password.Enabled = remove.Enabled = save.Enabled = false;
        }

        TextBox Field(string title, int y, int maxLength)
        {
            var label = DeckStyle.Label(title);
            label.Bounds = new Rectangle(18, y, 408, 22);
            var input = new TextBox
            {
                Bounds = new Rectangle(18, y + 22, 408, 26), MaxLength = maxLength,
                AccessibleName = title, BackColor = DeckStyle.Surface, ForeColor = DeckStyle.Foreground,
            };
            Controls.AddRange([label, input]);
            return input;
        }

        void Write(Action change)
        {
            try { change(); DialogResult = DialogResult.OK; }
            catch (Win32Exception) { status.Text = "Não foi possível atualizar o Gerenciador de Credenciais do Windows."; }
        }
    }
}
