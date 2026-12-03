namespace SigmaBrowser;

internal static class NavigationPolicy
{
    public const string DefaultUrl = "https://poke.sigmaproject.online/";

    public static bool Allowed(string? url) => url is not null
        && url.StartsWith("https://", StringComparison.OrdinalIgnoreCase)
        && !url.Any(c => char.IsWhiteSpace(c) || char.IsControl(c) || c == '\\')
        && Uri.TryCreate(url, UriKind.Absolute, out var address)
        && address.Scheme == Uri.UriSchemeHttps
        && address.Host.Length != 0
        && address.Port > 0
        && !url[8..].Split('/', '?', '#')[0].Contains('@');
}
