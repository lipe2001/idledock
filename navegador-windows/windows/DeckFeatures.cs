using System.Diagnostics;
using System.Net.Http;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace SigmaBrowser;

internal sealed record LayoutPalette(string Id, string Name, string Background, string Sidebar, string Surface,
    string Border, string Selected, string Foreground, string Muted);

internal sealed record PortableAccount(string Name, string Url, string Theme, string Group, double Zoom, bool Muted);

internal static class DeckFeatures
{
    public const string AppVersion = "0.8.0";
    private const string BackupFormat = "idledock-settings";
    private const int MaxBytes = 2_000_000;
    private const string Releases = "https://api.github.com/repos/lipe2001/idledock/releases?per_page=100";
    private const string ReleasePage = "https://github.com/lipe2001/idledock/releases/tag/";
    private static readonly JsonSerializerOptions Json = new() { PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower, WriteIndented = true };
    private sealed record Backup(string Format, int Version, string? Palette, List<PortableAccount> Accounts);

    public static LayoutPalette[] LoadPalettes() => JsonSerializer.Deserialize<LayoutPalette[]>(
        File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "assets", "layout-palettes.json")), Json)!;

    public static void Export(string path, Preferences prefs)
    {
        var accounts = prefs.Accounts.Select(a => new PortableAccount(a.Name, a.Url, a.Theme, a.Group, a.Zoom, a.Muted)).ToList();
        File.WriteAllText(path, JsonSerializer.Serialize(new Backup(BackupFormat, 1, prefs.Palette, accounts), Json));
    }

    public static (List<PortableAccount> Accounts, string? Palette) Import(string path)
    {
        using var stream = File.OpenRead(path);
        if (stream.Length > MaxBytes) throw new InvalidDataException("O arquivo de configurações é grande demais.");
        var backup = JsonSerializer.Deserialize<Backup>(stream, Json);
        if (backup is null || backup.Format != BackupFormat || backup.Version != 1 || backup.Accounts is null)
            throw new InvalidDataException("Escolha um arquivo de configurações exportado pelo IdleDock.");
        if (backup.Accounts.Any(a => a is null || !NavigationPolicy.Allowed(a.Url)))
            throw new InvalidDataException("O arquivo contém uma conta com endereço HTTPS inválido.");
        return (backup.Accounts, backup.Palette);
    }

    internal static (Version Version, string Url)? LatestRelease(JsonElement releases)
    {
        (Version Version, string Url)? latest = null;
        if (releases.ValueKind != JsonValueKind.Array) return null;
        foreach (var release in releases.EnumerateArray())
        {
            if (release.ValueKind != JsonValueKind.Object || Flag(release, "draft") || Flag(release, "prerelease")) continue;
            if (!release.TryGetProperty("tag_name", out var tagValue) || tagValue.ValueKind != JsonValueKind.String) continue;
            var tag = tagValue.GetString();
            if (tag is null || !Regex.IsMatch(tag, @"\Awindows-v\d+\.\d+\.\d+\z") || !Version.TryParse(tag[9..], out var version)) continue;
            if (latest is null || version > latest.Value.Version) latest = (version, ReleasePage + tag);
        }
        return latest;

        static bool Flag(JsonElement release, string name) =>
            release.TryGetProperty(name, out var flag) && flag.ValueKind == JsonValueKind.True;
    }

    public static async Task<(Version Version, string Url)?> CheckUpdates()
    {
        using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(8), MaxResponseContentBufferSize = MaxBytes };
        client.DefaultRequestHeaders.UserAgent.ParseAdd("IdleDock");
        client.DefaultRequestHeaders.Accept.ParseAdd("application/vnd.github+json");
        var payload = await client.GetByteArrayAsync(Releases);
        using var json = JsonDocument.Parse(payload);
        return LatestRelease(json.RootElement);
    }
}

internal sealed class ProcessUsage
{
    private readonly Stopwatch clock = Stopwatch.StartNew();
    private Dictionary<(int Pid, DateTime Started), double> previous = new();
    private double previousTime;

    public (double? Cpu, double? PrivateMiB, int Count, int Measured) Sample(IEnumerable<int> browserPids)
    {
        var current = new Dictionary<(int, DateTime), double>();
        long memory = 0;
        var measured = 0;
        foreach (var pid in browserPids.Append(Environment.ProcessId).Distinct())
        {
            try
            {
                using var process = Process.GetProcessById(pid);
                if (process.HasExited) continue;
                var key = (pid, process.StartTime);
                var cpuSeconds = process.TotalProcessorTime.TotalSeconds;
                var privateBytes = process.PrivateMemorySize64;
                if (privateBytes > 0)
                {
                    memory += privateBytes;
                    measured++;
                }
                current[key] = cpuSeconds;
            }
            catch (Exception error) when (error is ArgumentException or InvalidOperationException or System.ComponentModel.Win32Exception) { }
        }
        var time = clock.Elapsed.TotalSeconds;
        var delta = current.Where(entry => previous.ContainsKey(entry.Key)).Sum(entry => Math.Max(0, entry.Value - previous[entry.Key]));
        double? cpu = previous.Count == 0 ? null : 100 * delta / (Math.Max(.01, time - previousTime) * Environment.ProcessorCount);
        previous = current;
        previousTime = time;
        return (cpu, measured == 0 ? null : memory / (1024d * 1024d), current.Count, measured);
    }
}
