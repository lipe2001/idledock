using System.Net;
using System.Security.Cryptography;
using System.Text.Json;
using SigmaBrowser;

internal static class UpdaterTests
{
    public static async Task Run(Action<bool, string> check)
    {
        var bytes = "instalador fictício para teste de integridade"u8.ToArray();
        var digest = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
        const string tag = "windows-v0.9.1";
        const string name = "idleweb-0.9.1-windows-x64-setup.exe";
        const string url = $"https://github.com/lipe2001/idle-web/releases/download/{tag}/{name}";
        var feed = $$"""
            [{"tag_name":"{{tag}}","draft":false,"prerelease":false,"assets":[
              {"name":"{{name}}","state":"uploaded","browser_download_url":"{{url}}","size":{{bytes.Length}},"digest":"sha256:{{digest}}"}
            ]},{"tag_name":"windows-v100.0.0","draft":true}, {"tag_name":"linux-v100.0.0"}]
            """;
        using var json = JsonDocument.Parse(feed);
        var release = WindowsUpdates.LatestRelease(json.RootElement);
        check(release?.Installer is { } asset && asset.Name == name && asset.Sha256 == digest && asset.Size == bytes.Length,
            "atualização aceita o instalador oficial e seu hash SHA-256");
        using var beta = JsonDocument.Parse(feed.Replace(tag, "windows-v1.0.0-beta.1")
            .Replace(name, "idleweb-1.0.0-windows-x64-setup.exe").Replace("\"prerelease\":false", "\"prerelease\":true"));
        check(WindowsUpdates.LatestRelease(beta.RootElement)?.Installer?.Name == "idleweb-1.0.0-windows-x64-setup.exe",
            "edição beta reconhece a release pública e o instalador com o novo nome");
        foreach (var invalid in new[]
        {
            feed.Replace(url, "https://example.invalid/setup.exe"),
            feed.Replace("sha256:", "md5:"),
            feed.Replace("\"uploaded\"", "\"new\""),
            feed.Replace(name, "idleweb-0.9.1-windows-x64-portable.zip"),
        })
        {
            using var unsupported = JsonDocument.Parse(invalid);
            check(WindowsUpdates.LatestRelease(unsupported.RootElement)?.Installer is null,
                "instalador fora do padrão fica restrito à página da release");
        }

        var root = Directory.CreateTempSubdirectory("idleweb-test-update-").FullName;
        var path = Path.Combine(root, name);
        try
        {
            var installer = release!.Installer!;
            var progress = new ImmediateProgress();
            using var good = new HttpClient(new Fixture(bytes));
            await WindowsUpdates.Download(good, installer, path, progress, CancellationToken.None);
            check(progress.Percent == 100 && await WindowsUpdates.IsVerified(installer, path, CancellationToken.None),
                "download verificado é movido para o nome final e chega a 100%");
            check(!File.Exists(path + ".part"), "arquivo parcial é limpo após o sucesso");

            var changed = bytes.ToArray();
            changed[0] ^= 1;
            using var bad = new HttpClient(new Fixture(changed));
            var rejected = false;
            try { await WindowsUpdates.Download(bad, installer, path, null, CancellationToken.None); }
            catch (InvalidDataException) { rejected = true; }
            check(rejected && !File.Exists(path + ".part") && File.ReadAllBytes(path).SequenceEqual(bytes),
                "hash divergente é rejeitado e preserva o instalador anterior validado");

            await File.WriteAllBytesAsync(path, changed);
            check(!await WindowsUpdates.IsVerified(installer, path, CancellationToken.None),
                "instalador alterado depois do download falha na segunda verificação");
        }
        finally { Directory.Delete(root, recursive: true); }
    }

    private sealed class Fixture(byte[] bytes) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token) =>
            Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new ByteArrayContent(bytes) });
    }

    private sealed class ImmediateProgress : IProgress<int>
    {
        public int Percent { get; private set; }
        public void Report(int value) => Percent = value;
    }
}
