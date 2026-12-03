using System.Text.Json;
using System.Text.RegularExpressions;

namespace SigmaBrowser;

internal sealed class AccountSettings
{
    public string Id { get; set; } = "";
    public string Profile { get; set; } = "";
    public string Name { get; set; } = "";
    public string Url { get; set; } = NavigationPolicy.DefaultUrl;
    public string Theme { get; set; } = "treecko";
    public double Zoom { get; set; } = 1;
    public bool Muted { get; set; }

    public static string CleanName(string? name, string fallback)
    {
        var clean = string.Join(' ', (name ?? "").Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        return clean.Length == 0 ? fallback : clean[..Math.Min(clean.Length, 48)];
    }
}

internal sealed class WindowSettings
{
    public int Width { get; set; } = 1200;
    public int Height { get; set; } = 800;
    public bool Maximized { get; set; }
}

internal sealed class Preferences
{
    private const int CurrentVersion = 6;
    private static readonly Regex SafeKey = new(@"\A[A-Za-z0-9_-]{1,64}\z");
    private static readonly JsonSerializerOptions Format = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        WriteIndented = true,
    };

    public int Version { get; set; }
    public bool Grid { get; set; } = true;
    public bool AutoRetry { get; set; } = true;
    public bool SidebarVisible { get; set; } = true;
    public bool HeaderVisible { get; set; } = true;
    public bool Animations { get; set; } = true;
    public bool Notifications { get; set; } = true;
    public List<AccountSettings> Accounts { get; set; } = [];
    public List<string> VisibleIds { get; set; } = [];
    public List<string> FocusRestoreIds { get; set; } = [];
    public string? SelectedId { get; set; }
    public WindowSettings Window { get; set; } = new();

    public static readonly string Root = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SigmaBrowser");
    private static string FilePath => Path.Combine(Root, "preferences.json");

    public static Preferences Load()
    {
        try { return FromJson(File.ReadAllText(FilePath)); }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            return new() { Version = CurrentVersion };
        }
    }

    internal static Preferences FromJson(string json)
    {
        Preferences settings;
        try { settings = JsonSerializer.Deserialize<Preferences>(json, Format) ?? new(); }
        catch (JsonException) { settings = new(); }
        settings.Normalize();
        return settings;
    }

    private void Normalize()
    {
        var legacy = Version < CurrentVersion;
        var ids = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var profiles = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var accounts = new List<AccountSettings>();
        var original = Accounts ?? [];
        for (var i = 0; i < original.Count; i++)
        {
            var account = original[i];
            if (account is null || !NavigationPolicy.Allowed(account.Url)) continue;
            if (!SafeKey.IsMatch(account.Id ?? "") || !ids.Add(account.Id!))
            {
                account.Id = Guid.NewGuid().ToString("N");
                ids.Add(account.Id);
            }
            if (legacy && i < 2)
                account.Profile = $"Conta{i + 1}";
            if (!SafeKey.IsMatch(account.Profile ?? "") || !profiles.Add(account.Profile!))
            {
                account.Profile = $"conta-{Guid.NewGuid():N}";
                profiles.Add(account.Profile);
            }
            account.Name = AccountSettings.CleanName(account.Name, $"Conta {i + 1}");
            account.Zoom = double.IsFinite(account.Zoom) ? Math.Clamp(account.Zoom, .5, 2) : 1;
            account.Theme = legacy && i == 1 ? "mudkip" : account.Theme ?? "treecko";
            accounts.Add(account);
        }
        Accounts = accounts;
        var canonical = Accounts.Select(a => a.Id).ToHashSet(StringComparer.Ordinal);
        VisibleIds = (VisibleIds ?? []).Where(canonical.Contains).Distinct().Take(2).ToList();
        FocusRestoreIds = (FocusRestoreIds ?? []).Where(canonical.Contains).Distinct().Take(2).ToList();
        if (VisibleIds.Count == 0) VisibleIds = Accounts.Take(Grid ? 2 : 1).Select(a => a.Id).ToList();
        if (SelectedId is null || !VisibleIds.Contains(SelectedId)) SelectedId = VisibleIds.FirstOrDefault();
        if (!Grid && SelectedId is not null) VisibleIds = [SelectedId];
        Window ??= new();
        Window.Width = Math.Clamp(Window.Width, 640, 8192);
        Window.Height = Math.Clamp(Window.Height, 480, 8192);
        Version = CurrentVersion;
    }

    internal string ToJson() => JsonSerializer.Serialize(this, Format);

    public void Save()
    {
        Version = CurrentVersion;
        Directory.CreateDirectory(Root);
        var pending = Path.Combine(Root, $".preferences-{Guid.NewGuid():N}.tmp");
        try
        {
            File.WriteAllText(pending, ToJson());
            File.Move(pending, FilePath, overwrite: true);
        }
        finally { if (File.Exists(pending)) File.Delete(pending); }
    }
}
