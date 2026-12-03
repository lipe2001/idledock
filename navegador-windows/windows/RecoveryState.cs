namespace SigmaBrowser;
internal sealed class RecoveryState
{
    public int Attempts { get; private set; }
    public DateTime? RetryAt { get; private set; }
    public string Status { get; private set; } = "Iniciando";
    public int Failures { get; private set; }
    public bool Enabled { get; set; } = true;
    public void Loaded() { Attempts = 0; RetryAt = null; Status = "Página carregada"; }
    public void Loading() { RetryAt = null; Status = "Carregando"; }
    public void Manual() { Attempts = 0; Loading(); }
    public void Stop(string reason) { RetryAt = null; Status = reason; }
    public void Fail(DateTime now, bool recoverable = true)
    {
        Failures++;
        RetryAt = Enabled && recoverable && Attempts < 5
            ? now.AddSeconds(Math.Min(120, 10 * Math.Pow(2, Attempts++))) : null;
        Status = RetryAt.HasValue ? "Falha · tentando novamente" : "Precisa de atenção";
    }
    public bool IsDue(DateTime now) => Enabled && RetryAt.HasValue && now >= RetryAt.Value;
}
