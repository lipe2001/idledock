# Validação do IdleDock para Windows

## Versão 0.9.0

- Compilação x64 concluída sem avisos. Passaram 67 verificações de lógica, incluindo escolha da versão estável, restrição ao instalador da própria release, tamanho, SHA-256 e nova conferência antes de executar.
- No Wine, o instalador 0.9.0 criou o aplicativo por usuário, o atalho no menu Iniciar e o registro de desinstalação.
- Com uma release de teste servida localmente, a interface consultou a versão, exibiu **Baixar atualização**, verificou o instalador e mostrou **Instalar e reiniciar** no mesmo botão. O clique encerrou a 0.9.0, instalou a 0.9.1 na mesma pasta e reabriu a nova versão com os dois cadastros e a paleta preservados.
- O teste usou um prefixo Wine isolado, cadastros descartáveis e um registro simulado de presença do WebView2. O instalador distribuído consulta o GitHub. A instalação do runtime, o comportamento com WebView2 e o aviso do SmartScreen ainda precisam de validação em Windows real.

### Teste em Windows real

1. Execute o instalador 0.9.0 e abra o IdleDock pelo menu Iniciar. Em uma máquina sem WebView2 Runtime, confira a instalação desse componente.
2. Crie duas contas de teste, escolha uma paleta e confirme que a edição instalada reaproveita os cadastros de uma edição portátil usada antes.
3. Quando houver uma versão estável mais nova com instalador nas Releases, confira o aviso no rodapé. Clique em **Baixar atualização**, espere aparecer **Instalar e reiniciar** e clique novamente.
4. Confira se a versão mudou, se a janela abriu sozinha e se os cadastros e preferências continuam disponíveis.

## Versão 0.8.0

- Compilação cruzada para Windows x64 e 58 testes de lógica, com casos de normalização de endereço na importação.
- No Wine, foram conferidos o menu lateral, a abertura de **Opções da conta** e o **Painel de consumo**, com três cadastros de teste. O WebView2 estava ausente nesse ambiente e a API de memória privada não informou valores utilizáveis.
- O painel passou a somar memória privada dos processos. O consumo de jogos, o WebView2 em execução e a configuração com dois monitores ainda precisam de teste em Windows real.

## Versão 0.7.0

- Compilação cruzada para Windows x64 concluída sem avisos. Os 53 testes de lógica passaram, incluindo grupos, portabilidade das configurações, paletas e seleção de versões.
- Os ZIPs leve e portable passaram na verificação de integridade e incluem o catálogo das quatro paletas.
- No Wine, a revisão gráfica confirmou as quatro paletas e o rodapé com os botões de consumo e atualização. O painel abre uma janela independente, mostra CPU, RAM e a quantidade de páginas criadas. O WebView2 estava ausente, portanto a medição abrangeu somente o processo do aplicativo.
- O código Windows leu um JSON exportado pelo Linux. No Wine, as chamadas do cofre gravaram, releram, separaram por conta e apagaram credenciais fictícias. A senha voltou mascarada no formulário.
- A execução com WebView2, o consumo com jogos, a bandeja nativa e o posicionamento em dois monitores ainda precisam de teste em Windows real.

## Versão 0.6.3

- Compilação cruzada com SDK .NET 10.0.404, WinForms e WebView2 1.0.4314.35.
- Testes de lógica executados no Linux: migração das duas contas antigas, preservação dos nomes dos perfis, cadastro e persistência de 30 contas, limite de duas páginas visíveis, alternância, restauração do par, remoção, recuperação e política HTTPS.
- A janela foi aberta no Wine, com três perfis descartáveis e dois painéis visíveis. Foram inspecionados os cabeçalhos, os botões e os mascotes. O Wine estava sem WebView2, e a interface exibiu a mensagem de dependência ausente.
- Os ZIPs leve e portable incluem `IdleDock.exe`, o carregador WebView2, as 13 artes, as 13 animações, o catálogo e os avisos de licença. Foram conferidos por teste de integridade e SHA-256.

## Testar em Windows real

1. Abra o ZIP portable em uma sessão com WebView2. Em uma instalação nova, a lista começa vazia.
2. Cadastre três contas, incluindo um idle HTTPS diferente. Verifique o isolamento dos logins.
3. Alterne entre elas, ajuste o zoom com Ctrl + roda e clique duas vezes no botão de ampliar para voltar ao par.
4. Troque o mascote e a paleta, recolha na bandeja e restaure pelo ícone. Observe o áudio e os mascotes.
5. Em uma atualização, confira se as duas contas antigas reaparecem com os dados de sessão.
6. Com dois monitores, mova uma conta para o outro monitor e confirme que o jogo mantém a sessão ao voltar para a janela principal.
7. Abra o **Painel de consumo** com 2, 5 e 10 contas de teste. Confira CPU, RAM, contagem de páginas e se a janela dos jogos continua interativa com o painel aberto. Pelo botão **Verificar atualização**, compare a versão instalada e a última publicação estável.
8. Importe um JSON exportado no Linux em uma instalação Windows com contas já cadastradas. Confira a prévia, cancele e repita confirmando. Verifique que as contas existentes e seus cookies continuam nos mesmos perfis.
9. Salve credenciais fictícias para uma conta, feche o app, abra de novo e confira que a senha volta mascarada. Confira uma segunda conta e apague o registro de teste.

A compilação cruzada e os testes de lógica não exercitam o WebView2 em execução. O comportamento real de sites ocultos também depende de cada jogo.
