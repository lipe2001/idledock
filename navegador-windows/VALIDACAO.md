# Validação do Idle Web 1.0.0 beta para Windows

A publicação é uma prévia de teste. Os cadastros e perfis mantêm seus caminhos e identificadores históricos para preservar as sessões e credenciais existentes.

- As verificações de lógica cobrem foco, zoom, importação de backups antigos e seleção de releases beta.
- Os pacotes x64 são compilados com .NET 10 e WebView2. O instalador continua por usuário e aceita Authenticode quando um certificado estiver configurado.
- O teste isolado no Wine instala a versão anterior, atualiza para o Idle Web e confere preferências, marcador de perfil, registro de desinstalação e atalhos.
- O teste no Wine usa um registro fictício de presença do WebView2. A instalação real do runtime, logins nos jogos, SmartScreen e múltiplos monitores precisam de validação em Windows real.
- Esta beta ainda é distribuída sem assinatura digital.
