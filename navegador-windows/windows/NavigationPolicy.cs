namespace SigmaBrowser;
internal static class NavigationPolicy
{
    public static bool Allowed(string url) => Uri.TryCreate(url, UriKind.Absolute, out var u)
        && u.Scheme == "https" && u.IsDefaultPort && string.IsNullOrEmpty(u.UserInfo)
        && u.Host is "poke.sigmaproject.online" or "sigmaproject.online" or "www.sigmaproject.online";
}
