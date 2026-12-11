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
Check(NavigationPolicy.BackupUrlKey("HTTPS://Idle.Example:443") == "https://idle.example/", "backup identifica host sem diferença de caixa, porta padrão e barra inicial");
Check(NavigationPolicy.BackupUrlKey("https://idle.example?x=1#lobby") == "https://idle.example/?x=1#lobby", "backup preserva consulta e fragmento");
Check(NavigationPolicy.BackupUrlKey("https://idle.example:8443/Game") == "https://idle.example:8443/Game", "backup preserva porta não padrão e rota");
Check(NavigationPolicy.BackupUrlKey("https://idle.example/Game/") != NavigationPolicy.BackupUrlKey("https://idle.example/Game"), "backup distingue barras em caminhos internos");
Check(NavigationPolicy.BackupUrlKey("https://idle.example/%41") != NavigationPolicy.BackupUrlKey("https://idle.example/A"), "backup preserva escapes no caminho");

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

var grouped = Preferences.FromJson("{}");
var groups = new Workspace(grouped);
var a = groups.Add("A", NavigationPolicy.DefaultUrl, "treecko", "Grupo 1", false);
var b = groups.Add("B", NavigationPolicy.DefaultUrl, "mudkip", "Grupo 1", false);
var c = groups.Add("C", NavigationPolicy.DefaultUrl, "pikachu", "Grupo 1", false);
var d = groups.Add("D", NavigationPolicy.DefaultUrl, "treecko", "Grupo 2", false);
groups.ActivateGroup("Grupo 1");
groups.Select(b); groups.Select(c);
var ordered = grouped.VisibleIds.ToArray();
groups.ActivateGroup("Grupo 2");
Check(grouped.VisibleIds.SequenceEqual(new[] { d.Id }), "grupo filtra as contas e exibe suas páginas");
groups.ActivateGroup("Grupo 1");
Check(grouped.VisibleIds.SequenceEqual(ordered), "volta para o par do grupo");
groups.DetachedId = c.Id;
groups.Select(a);
Check(grouped.VisibleIds.Contains(c.Id) && grouped.VisibleIds.Count == 2, "seleção preserva a janela destacada e o limite de duas páginas");
grouped.Palette = "coffee";
var file = Path.GetTempFileName();
try
{
    DeckFeatures.Export(file, grouped);
    var text = File.ReadAllText(file);
    Check(!text.Contains("profile") && !text.Contains(c.Profile), "backup não inclui perfis de login");
    var imported = DeckFeatures.Import(file);
    Check(imported.Palette == "coffee" && imported.Accounts[2].Group == "Grupo 1" && imported.Accounts[2].Theme == "pikachu", "backup mantém tema do layout, mascote e grupos");
    File.WriteAllText(file, text.Replace("idleweb-settings", "idledock-settings"));
    Check(DeckFeatures.Import(file).Accounts.Count == grouped.Accounts.Count,
        "importação preserva compatibilidade com backups anteriores à mudança de nome");
}
finally { File.Delete(file); }
using var releases = System.Text.Json.JsonDocument.Parse("""
[{"tag_name":"linux-v8.0.0","draft":false,"prerelease":false},
 {"tag_name":"windows-v0.9.0","draft":true,"prerelease":false},
 {"tag_name":"windows-v0.7.1","draft":false,"prerelease":false},
 {"tag_name":"windows-v0.8.0","draft":false,"prerelease":false}]
""");
Check(WindowsUpdates.LatestRelease(releases.RootElement)?.Version == new Version(0, 8, 0), "atualização seleciona a maior versão estável do Windows");
await UpdaterTests.Run(Check);
var latestPrefs = Preferences.FromJson(legacy.ToJson());
Check(latestPrefs.Accounts.Select(a => a.Profile).SequenceEqual(new[]{"Conta1", "Conta2"}), "a revisão de formato preserva perfis já migrados");
