using SigmaBrowser;
static void Check(bool condition, string description) { if (!condition) throw new Exception(description); Console.WriteLine("PASS " + description); }
var now = new DateTime(2026, 12, 3, 12, 0, 0, DateTimeKind.Utc);
var recovery = new RecoveryState();
foreach (int delay in new[] { 10, 20, 40, 80, 120 }) {
    recovery.Fail(now);
    Check(recovery.RetryAt == now.AddSeconds(delay), $"espera progressiva {delay}s");
    Check(!recovery.IsDue(now.AddSeconds(delay - 1)) && recovery.IsDue(now.AddSeconds(delay)), "prazo respeitado");
    recovery.Loading();
    Check(!recovery.IsDue(now.AddHours(1)), "não repete enquanto recarrega");
}
recovery.Fail(now); Check(recovery.RetryAt == null && recovery.Attempts == 5, "limite de cinco tentativas");
recovery.Manual(); Check(recovery.Attempts == 0, "ação manual reinicia limite");
recovery.Fail(now, false); Check(recovery.RetryAt == null, "falha não recuperável não agenda");
recovery.Loaded(); Check(recovery.Attempts == 0 && recovery.Status == "Página carregada", "carga concluída limpa recuperação");
recovery.Enabled = false; recovery.Fail(now); Check(recovery.RetryAt == null, "opção desligada não agenda");
recovery.Enabled = true; recovery.Fail(now); recovery.Enabled = false; Check(!recovery.IsDue(now.AddHours(1)), "desativar impede tentativa já agendada");
Check(recovery.Failures == 9, "falhas contabilizadas sem confundir com tempo online");
foreach (var url in new[] { NavigationPolicy.DefaultUrl, "https://idle.example.com:8443/play", "https://auth.example.com/login" })
    Check(NavigationPolicy.Allowed(url), "permite endereço HTTPS de idle e redirecionamento");
foreach (var url in new[] { "javascript:alert(1)", "file:///C:/test", "http://poke.sigmaproject.online/", "https://name@poke.sigmaproject.online/", "https://@idle.example.com", "https://idle.example.com:0", "https://idle.example.com:70000", "https:idle.example.com", "https://idle.example.com /play", "https://idle.example.com\\other" })
    Check(!NavigationPolicy.Allowed(url), "bloqueia esquema, porta ou endereço inválido");

var empty = Preferences.FromJson("{}");
Check(empty.Accounts.Count == 0 && empty.SelectedId is null, "instalação começa sem cadastros");
var legacy = Preferences.FromJson("""
    {"version":2,"auto_retry":false,"grid":false,"accounts":[{"name":"Principal","zoom":1.4,"muted":true},{"name":"Alternativa"}]}
    """);
Check(legacy.Accounts.Select(a => a.Profile).SequenceEqual(new[] { "Conta1", "Conta2" }), "migração reutiliza os nomes dos perfis existentes");
Check(legacy.Accounts[0].Name == "Principal" && legacy.Accounts[0].Zoom == 1.4 && legacy.Accounts[0].Muted, "preferências antigas preservadas");
Check(!legacy.AutoRetry && legacy.VisibleIds.Count == 1, "recuperação e foco sobrevivem à atualização");

var workspace = new Workspace(empty);
var first = workspace.Add("Primeira", NavigationPolicy.DefaultUrl, "treecko");
var second = workspace.Add("Segunda", "https://idle.example.com/", "mudkip");
var pair = empty.VisibleIds.ToArray();
workspace.ToggleFocus(first);
Check(empty.VisibleIds.SequenceEqual(new[] { first.Id }) && !empty.Grid, "ampliar mantém uma conta na tela");
var restored = Preferences.FromJson(empty.ToJson());
new Workspace(restored).ToggleFocus(restored.Accounts[0]);
Check(restored.VisibleIds.SequenceEqual(pair) && restored.Grid, "restaurar reapresenta o mesmo par na mesma ordem após reinício");
workspace.ToggleFocus(first);
var third = workspace.Add("Terceira", "https://another.example.com/", "pikachu");
Check(empty.VisibleIds.Contains(first.Id) && !empty.VisibleIds.Contains(second.Id) && empty.VisibleIds.Contains(third.Id), "terceira conta substitui a menos recente");
for (var index = 0; index < 27; index++) workspace.Add($"Conta {index}", NavigationPolicy.DefaultUrl, "treecko");
Check(empty.Accounts.Count == 30 && empty.VisibleIds.Count == 2, "30 cadastros, com apenas duas contas visíveis");
Check(empty.Accounts.Select(a => a.Profile).Distinct().Count() == 30, "perfis separados inclusive para jogos com o mesmo endereço");
var roundtrip = Preferences.FromJson(empty.ToJson());
Check(roundtrip.VisibleIds.SequenceEqual(empty.VisibleIds) && roundtrip.Accounts.Count == 30, "cadastros e seleção persistem");
workspace.Remove(workspace.Selected!);
Check(empty.Accounts.Count == 29 && empty.VisibleIds.Count == 2 && empty.VisibleIds.Contains(empty.SelectedId!), "remoção restaura uma seleção válida");
