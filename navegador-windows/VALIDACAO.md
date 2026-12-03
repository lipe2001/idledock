# Validação do IdleDock 0.6.3 para Windows

- Compilação cruzada com SDK .NET 10.0.404, WinForms e WebView2 1.0.4314.35.
- Testes de lógica executados no Linux: migração das duas contas antigas, preservação dos nomes dos perfis, cadastro e persistência de 30 contas, limite de duas páginas visíveis, alternância, restauração do par, remoção, recuperação e política HTTPS.
- A janela foi aberta no Wine, com três perfis descartáveis e dois painéis visíveis. Foram inspecionados os cabeçalhos, os botões e os mascotes. O Wine estava sem WebView2, e a interface exibiu a mensagem de dependência ausente.
- Os ZIPs leve e portable incluem `IdleDock.exe`, o carregador WebView2, as 13 artes, as 13 animações, o catálogo e os avisos de licença. Foram conferidos por teste de integridade e SHA-256.

## Testar em Windows real

1. Abra o ZIP portable em uma sessão com WebView2. Em uma instalação nova, a lista começa vazia.
2. Cadastre três contas, incluindo um idle HTTPS diferente. Verifique o isolamento dos logins.
3. Alterne entre elas, ajuste o zoom com Ctrl + roda e clique duas vezes no botão de ampliar para voltar ao par.
4. Troque um tema, recolha na bandeja e restaure pelo ícone. Observe o áudio e os mascotes.
5. Em uma atualização, confira se as duas contas antigas reaparecem com os dados de sessão.

A compilação cruzada e os testes de lógica não exercitam o WebView2 em execução. O comportamento real de sites ocultos também depende de cada jogo.
