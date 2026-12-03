using System.Text.Json;

namespace SigmaBrowser;

internal sealed class AccountSettings
{
    public string Name { get; set; } = "";
    public double Zoom { get; set; } = 1;
    public bool Muted { get; set; }
}

internal sealed class WindowSettings
{
    public int Width { get; set; } = 1200;
    public int Height { get; set; } = 800;
    public bool Maximized { get; set; }
}

internal sealed class Preferences
{
    public int Version { get; set; } = 2;
    public bool Grid { get; set; } = true;
    public bool AutoRetry { get; set; } = true;
    public AccountSettings[] Accounts { get; set; } = [new() { Name = "Conta 1" }, new() { Name = "Conta 2" }];
    public WindowSettings Window { get; set; } = new();

    public static readonly string Root = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SigmaBrowser");
    private static readonly string FilePath = Path.Combine(Root, "preferences.json");
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        WriteIndented = true
    };

    public static Preferences Load()
    {
        try
        {
            var settings = JsonSerializer.Deserialize<Preferences>(File.ReadAllText(FilePath), JsonOptions) ?? new();
            settings.Normalize();
            return settings;
        }
        catch (Exception error) when (error is IOException or JsonException or UnauthorizedAccessException)
        {
            return new();
        }
    }

    private void Normalize()
    {
        var original = Accounts ?? [];
        Accounts = Enumerable.Range(0, 2).Select(i =>
        {
            var account = i < original.Length ? original[i] ?? new() : new AccountSettings();
            account.Name = string.Join(" ", (account.Name ?? "").Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
            if (account.Name.Length == 0) account.Name = $"Conta {i + 1}";
            if (account.Name.Length > 32) account.Name = account.Name[..32];
            account.Zoom = double.IsFinite(account.Zoom) ? Math.Clamp(account.Zoom, 0.5, 2) : 1;
            return account;
        }).ToArray();
        Window ??= new();
        Window.Width = Math.Clamp(Window.Width, 640, 8192);
        Window.Height = Math.Clamp(Window.Height, 480, 8192);
    }

    public void Save()
    {
        Normalize();
        Directory.CreateDirectory(Root);
        var pending = Path.Combine(Root, $".preferences-{Guid.NewGuid():N}.tmp");
        try
        {
            File.WriteAllText(pending, JsonSerializer.Serialize(this, JsonOptions));
            File.Move(pending, FilePath, overwrite: true);
        }
        finally
        {
            if (File.Exists(pending)) File.Delete(pending);
        }
    }
}
