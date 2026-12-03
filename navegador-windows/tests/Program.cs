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
foreach (var url in new[] { "https://poke.sigmaproject.online/", "https://poke.sigmaproject.online/play", "https://sigmaproject.online/" })
    Check(NavigationPolicy.Allowed(url), "permite origem oficial " + url);
foreach (var url in new[] { "javascript:alert(1)", "file:///C:/test", "http://poke.sigmaproject.online/", "https://poke.sigmaproject.online.evil.test", "https://evil.test/?game=poke.sigmaproject.online", "https://poke.sigmaproject.online:8443/", "https://name@poke.sigmaproject.online/" })
    Check(!NavigationPolicy.Allowed(url), "bloqueia destino externo/esquema/porta " + url);
