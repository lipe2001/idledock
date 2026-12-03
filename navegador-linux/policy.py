from urllib.parse import urlsplit

from accounts import valid_url


def allowed(url, test_origin=None):
    try:
        u = urlsplit(url)
        if u.username is not None or u.password is not None:
            return False
        if test_origin:
            t = urlsplit(test_origin)
            if t.scheme == "http" and t.hostname == "127.0.0.1" and u.scheme == "http":
                return (u.hostname, u.port) == (t.hostname, t.port)
        return valid_url(url)
    except (ValueError, TypeError):
        return False


class Recovery:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.attempts = 0
        self.retry_at = None
        self.failures = 0
        self.status = "Iniciando"
        self.loading_since = None

    def loading(self, now):
        self.retry_at = None
        self.loading_since = now
        self.status = "Carregando"

    def loaded(self):
        self.attempts = 0
        self.retry_at = self.loading_since = None
        self.status = "Página carregada"

    def manual(self, now):
        self.attempts = 0
        self.loading(now)

    def fail(self, now, recoverable=True):
        self.failures += 1
        self.loading_since = self.retry_at = None
        if self.enabled and recoverable and self.attempts < 5:
            self.retry_at = now + (10, 20, 40, 80, 120)[self.attempts]
            self.attempts += 1
        self.status = (
            "Falha · nova tentativa"
            if self.retry_at is not None
            else "Precisa de atenção"
        )

    def due(self, now):
        return self.enabled and self.retry_at is not None and now >= self.retry_at

    def stop(self, text):
        self.retry_at = self.loading_since = None
        self.status = text
