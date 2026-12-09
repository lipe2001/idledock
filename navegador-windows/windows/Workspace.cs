namespace SigmaBrowser;

internal sealed class Workspace(Preferences settings)
{
    private long clock;
    public string? DetachedId { get; set; }
    public IEnumerable<AccountSettings> Members => settings.Accounts.Where(a => settings.ActiveGroup.Length == 0 || a.Group == settings.ActiveGroup);
    private readonly Dictionary<string, long> recent = new();

    public AccountSettings? Selected => settings.Accounts.FirstOrDefault(a => a.Id == settings.SelectedId);

    public AccountSettings Add(string name, string url, string theme, string group = "", bool activate = true)
    {
        if (!NavigationPolicy.Allowed(url)) throw new ArgumentException("Informe um endereço HTTPS válido.", nameof(url));
        var id = Guid.NewGuid().ToString("N");
        var account = new AccountSettings
        {
            Id = id, Profile = $"conta-{id}", Name = AccountSettings.CleanName(name, $"Conta {settings.Accounts.Count + 1}"),
            Url = url, Theme = theme, Group = AccountSettings.CleanGroup(group),
        };
        settings.Accounts.Add(account);
        if (activate) Select(account);
        return account;
    }

    public void Select(AccountSettings account)
    {
        if (settings.ActiveGroup.Length != 0 && account.Group != settings.ActiveGroup) ActivateGroup(account.Group);
        var visible = settings.VisibleIds;
        if (!settings.Grid) settings.VisibleIds = [account.Id];
        else if (!visible.Contains(account.Id))
        {
            if (visible.Count < 2) visible.Add(account.Id);
            else
            {
                var victim = visible.Where(id => id != DetachedId).OrderBy(LastUsed).First();
                visible[visible.IndexOf(victim)] = account.Id;
            }
        }
        settings.SelectedId = account.Id;
        recent[account.Id] = ++clock;
    }

    public void ActivateGroup(string group)
    {
        if (settings.ActiveGroup == group) return;
        settings.GroupViews[settings.ActiveGroup] = [.. settings.VisibleIds];
        settings.ActiveGroup = group;
        var members = Members.Select(a => a.Id).ToList();
        var previous = settings.GroupViews.GetValueOrDefault(group) ?? [];
        settings.VisibleIds = previous.Where(members.Contains).Concat(members).Distinct().Take(settings.Grid ? 2 : 1).ToList();
        settings.SelectedId = settings.VisibleIds.FirstOrDefault();
    }

    public void SetGrid(bool enabled)
    {
        settings.Grid = enabled;
        var active = Selected ?? Members.FirstOrDefault();
        if (active is null)
        {
            settings.VisibleIds = [];
            settings.SelectedId = null;
            return;
        }
        Select(active);
        if (enabled && settings.VisibleIds.Count == 1)
        {
            var other = Members.Where(a => a != active).OrderByDescending(a => LastUsed(a.Id)).FirstOrDefault();
            if (other is not null) settings.VisibleIds.Add(other.Id);
        }
    }

    public void ToggleFocus(AccountSettings account)
    {
        if (settings.Grid)
        {
            Select(account);
            settings.FocusRestoreIds = [.. settings.VisibleIds];
            SetGrid(false);
            return;
        }
        Select(account);
        SetGrid(true);
        var pair = settings.FocusRestoreIds;
        if (pair.Count == 2 && pair.Contains(account.Id) && pair.All(id => Members.Any(a => a.Id == id)))
            settings.VisibleIds = [.. pair];
    }

    public void Remove(AccountSettings account)
    {
        settings.Accounts.Remove(account);
        settings.VisibleIds.Remove(account.Id);
        settings.FocusRestoreIds.Remove(account.Id);
        recent.Remove(account.Id);
        if (settings.SelectedId == account.Id)
            settings.SelectedId = settings.VisibleIds.FirstOrDefault();
        SetGrid(settings.Grid);
    }

    private long LastUsed(string id) => recent.GetValueOrDefault(id, -1);
}
