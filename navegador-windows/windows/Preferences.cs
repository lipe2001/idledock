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
    public string Group { get; set; } = "";
    public double Zoom { get; set; } = 1;
    public bool Muted { get; set; }

    public static string CleanGroup(string? group)
    {
        var clean = string.Join(' ', (group ?? "").Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        return clean[..Math.Min(clean.Length, 40)];
    }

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
    private const int CurrentVersion = 7;
    private static readonly Regex SafeKey = new(@"\A[A-Za-z0-9_-]{1,64}\z");
    private static readonly JsonSerializerOptions Format = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        WriteIndented = true,
    };

    public int Version { get; set; }
    public bool Grid { get; set; } = true;
    public string Palette { get; set; } = "ocean";
    public string ActiveGroup { get; set; } = "";
    public Dictionary<string, List<string>> GroupViews { get; set; } = new();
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
        var legacy = Version < 6;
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
            account.Group = AccountSettings.CleanGroup(account.Group);
            account.Zoom = double.IsFinite(account.Zoom) ? Math.Clamp(account.Zoom, .5, 2) : 1;
            account.Theme = legacy && i == 1 ? "mudkip" : account.Theme ?? "treecko";
            accounts.Add(account);
        }
        Accounts = accounts;
        ActiveGroup = AccountSettings.CleanGroup(ActiveGroup);
        if (!Accounts.Any(a => a.Group == ActiveGroup)) ActiveGroup = "";
        Palette = Palette is "black" or "light" or "coffee" or "ocean" ? Palette : "ocean";
        var members = Accounts.Where(a => ActiveGroup.Length == 0 || a.Group == ActiveGroup).ToList();
        var canonical = members.Select(a => a.Id).ToHashSet(StringComparer.Ordinal);
        GroupViews ??= new();
        foreach (var group in GroupViews.Keys.ToArray())
        {
            var memberIds = Accounts.Where(a => group.Length == 0 || a.Group == group).Select(a => a.Id).ToHashSet(StringComparer.Ordinal);
            if (memberIds.Count == 0) GroupViews.Remove(group);
            else GroupViews[group] = (GroupViews[group] ?? []).Where(memberIds.Contains).Distinct().Take(2).ToList();
        }
        VisibleIds = (VisibleIds ?? []).Where(canonical.Contains).Distinct().Take(2).ToList();
        FocusRestoreIds = (FocusRestoreIds ?? []).Where(canonical.Contains).Distinct().Take(2).ToList();
        if (legacy && VisibleIds.Count == 0) VisibleIds = members.Take(Grid ? 2 : 1).Select(a => a.Id).ToList();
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
