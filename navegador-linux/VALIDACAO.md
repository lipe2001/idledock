# Validação do Idle Web 1.0.0 beta para Linux

A publicação é uma prévia de teste. Os cadastros e perfis mantêm seus caminhos e identificadores históricos para preservar as sessões e credenciais existentes.

- Os testes unitários cobrem contas, preferências, atalhos, backups anteriores e escolha de releases beta.
- A integração GTK/WebKit abre páginas locais em perfis descartáveis e confere restauração e comportamento em segundo plano.
- A integração de bandeja usa um ambiente D-Bus de teste. A visibilidade das animações é verificada em um display isolado.
- Os pacotes são extraídos e conferidos com o comando `./iniciar.sh --check`.
- Nenhum login real é usado nos testes.
