using System.Net.Http;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace SigmaBrowser;

internal sealed record WindowsRelease(Version Version, string PageUrl, SetupAsset? Installer);
internal sealed record SetupAsset(string Name, Uri Url, long Size, string Sha256);

internal static class WindowsUpdates
{
    private const string ReleasesApi = "https://api.github.com/repos/lipe2001/idle-web/releases?per_page=100";
    private const string ReleasesPage = "https://github.com/lipe2001/idle-web/releases/";
    public static readonly Version CurrentVersion = typeof(WindowsUpdates).Assembly.GetName().Version!;

    internal static WindowsRelease? LatestRelease(JsonElement releases)
    {
        WindowsRelease? latest = null;
        if (releases.ValueKind != JsonValueKind.Array) return null;
        foreach (var release in releases.EnumerateArray())
        {
            if (release.ValueKind != JsonValueKind.Object || Flag(release, "draft")) continue;
            var tag = ReadString(release, "tag_name");
            if (tag is null || !Regex.IsMatch(tag, @"\Awindows-v[0-9]+\.[0-9]+\.[0-9]+(?:-beta\.[0-9]+)?\z") ||
                (Flag(release, "prerelease") && !tag.Contains("-beta.")) ||
                !Version.TryParse(tag[9..].Split('-')[0], out var version) ||
                (latest is not null && version <= latest.Version)) continue;
            latest = new(version, ReleasesPage + "tag/" + tag, FindInstaller(release, version, tag));
        }
        return latest;
    }

    private static SetupAsset? FindInstaller(JsonElement release, Version version, string tag)
    {
        if (!release.TryGetProperty("assets", out var assets) || assets.ValueKind != JsonValueKind.Array) return null;
        var name = $"idleweb-{version}-windows-x64-setup.exe";
        var url = $"{ReleasesPage}download/{tag}/{name}";
        foreach (var asset in assets.EnumerateArray())
        {
            if (asset.ValueKind != JsonValueKind.Object || ReadString(asset, "name") != name ||
                ReadString(asset, "state") != "uploaded" || ReadString(asset, "browser_download_url") != url) continue;
            var digest = ReadString(asset, "digest");
            if (digest is null || !Regex.IsMatch(digest, @"\Asha256:[0-9a-fA-F]{64}\z")) continue;
            if (asset.TryGetProperty("size", out var assetSize) && assetSize.ValueKind == JsonValueKind.Number &&
                assetSize.TryGetInt64(out var bytes) && bytes > 0)
                return new(name, new Uri(url), bytes, digest[7..]);
        }
        return null;
    }

    private static string? ReadString(JsonElement value, string name) =>
        value.TryGetProperty(name, out var entry) && entry.ValueKind == JsonValueKind.String ? entry.GetString() : null;

    private static bool Flag(JsonElement value, string name) =>
        value.TryGetProperty(name, out var entry) && entry.ValueKind == JsonValueKind.True;

    public static async Task<WindowsRelease?> Check(CancellationToken cancellationToken)
    {
        using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(8), MaxResponseContentBufferSize = 2_000_000 };
        client.DefaultRequestHeaders.UserAgent.ParseAdd("Idle Web");
        client.DefaultRequestHeaders.Accept.ParseAdd("application/vnd.github+json");
        var payload = await client.GetByteArrayAsync(ReleasesApi, cancellationToken).ConfigureAwait(false);
        using var json = JsonDocument.Parse(payload);
        return LatestRelease(json.RootElement);
    }

    public static async Task Download(SetupAsset asset, string path, IProgress<int> progress, CancellationToken cancellationToken)
    {
        using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeout.CancelAfter(TimeSpan.FromMinutes(10));
        await Download(client, asset, path, progress, timeout.Token).ConfigureAwait(false);
    }

    internal static async Task Download(HttpClient client, SetupAsset asset, string path, IProgress<int>? progress, CancellationToken cancellationToken)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var temporary = path + ".part";
        try
        {
            using var response = await client.GetAsync(asset.Url, HttpCompletionOption.ResponseHeadersRead, cancellationToken).ConfigureAwait(false);
            response.EnsureSuccessStatusCode();
            if (response.Content.Headers.ContentLength is { } length && length != asset.Size)
                throw new InvalidDataException("O tamanho do instalador mudou. Verifique a atualização novamente.");

            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            await using (var output = new FileStream(temporary, FileMode.Create, FileAccess.Write, FileShare.None, 64 * 1024, true))
            await using (var input = await response.Content.ReadAsStreamAsync(cancellationToken).ConfigureAwait(false))
            {
                var buffer = new byte[64 * 1024];
                long total = 0;
                var lastPercent = -1;
                int read;
                while ((read = await input.ReadAsync(buffer, cancellationToken).ConfigureAwait(false)) != 0)
                {
                    total += read;
                    if (total > asset.Size) throw new InvalidDataException("O instalador ultrapassou o tamanho publicado.");
                    hash.AppendData(buffer, 0, read);
                    await output.WriteAsync(buffer.AsMemory(0, read), cancellationToken).ConfigureAwait(false);
                    var percent = (int)(100.0 * total / asset.Size);
                    if (percent != lastPercent) progress?.Report(lastPercent = percent);
                }
                if (total != asset.Size || !DigestMatches(hash.GetHashAndReset(), asset))
                    throw new InvalidDataException("O instalador baixado não corresponde ao SHA-256 publicado no GitHub.");
            }
            cancellationToken.ThrowIfCancellationRequested();
            File.Move(temporary, path, overwrite: true);
        }
        finally
        {
            try { File.Delete(temporary); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        }
    }

    public static async Task<bool> IsVerified(SetupAsset asset, string path, CancellationToken cancellationToken)
    {
        try
        {
            await using var input = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 64 * 1024, true);
            return input.Length == asset.Size && DigestMatches(await SHA256.HashDataAsync(input, cancellationToken).ConfigureAwait(false), asset);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return false; }
    }

    private static bool DigestMatches(byte[] hash, SetupAsset asset) =>
        Convert.ToHexString(hash).Equals(asset.Sha256, StringComparison.OrdinalIgnoreCase);
}
