# Idle Web · Windows 1.0.0 beta

O cadastro, a lista de contas e as configurações ficam à esquerda. A área dos jogos mostra até duas páginas lado a lado, com um cabeçalho por conta.

## Instalar

Abra `idleweb-1.0.0-windows-x64-setup.exe` no Windows 10 ou 11 x64. O instalador inclui o .NET e prepara o WebView2 Runtime pela internet quando necessário. A instalação é por usuário em `%LOCALAPPDATA%\Programs\Idle Web`, com atalho no menu Iniciar e opção de desinstalação em **Aplicativos instalados**. A área de trabalho pode receber um atalho opcional.

Se preferir a edição portátil, extraia todo o ZIP e abra `IdleWeb.exe`. O ZIP leve precisa do .NET Desktop Runtime 10 x64. Para criar um atalho a partir do ZIP, execute `Instalar-atalho.cmd`.

Com o PowerShell aberto na pasta do download, rode `Get-FileHash .\idleweb-1.0.0-windows-x64-setup.exe -Algorithm SHA256` e compare com a linha do pacote em `SHA256SUMS-windows.txt`. O instalador está sem assinatura, então o SmartScreen pode exibir um aviso de reputação. Confira a origem do arquivo e o hash antes de abrir. [Microsoft Defender SmartScreen](https://learn.microsoft.com/en-us/windows/security/operating-system-security/virus-and-threat-protection/microsoft-defender-smartscreen/)

## Usar

- Em **Adicionar conta**, escolha PokeSigma ou informe o endereço HTTPS de outro idle. Faça login dentro do jogo.
- Clique no ícone à esquerda para trocar de página. As outras páginas abertas ficam carregadas em segundo plano, sem som. O comportamento em segundo plano depende do site e do WebView2.
- Clique no botão de ampliar do cabeçalho para focar uma conta. Clique de novo para restaurar o par anterior.
- Segure **Ctrl** e gire a roda do mouse sobre o jogo para ajustar o zoom daquela conta.
- Escolha um dos 13 Pokémon em **Escolher mascote**. Os mascotes animam nos cabeçalhos e na lateral. O botão **Animar mascotes** liga e desliga o movimento.
- **Recolher janela** e o **X** deixam o Idle Web na bandeja com os jogos abertos. Para encerrar as páginas, use **Sair** na lateral ou **Sair e encerrar contas** no menu do ícone.

## Atualizar

O Idle Web verifica as versões estáveis para Windows ao abrir. Você também pode clicar em **Verificar atualização** no rodapé da lateral. Quando houver uma versão compatível, o mesmo botão muda para **Baixar atualização**. A janela continua funcionando durante o download.

Depois de conferir tamanho e SHA-256 com os dados publicados no GitHub, o botão muda para **Instalar e reiniciar**. Ao clicar, o Idle Web salva as preferências, encerra as páginas, instala na mesma pasta e reabre quando a instalação termina. Se você usa o ZIP, o instalador cria a instalação no menu Iniciar e a edição instalada reaproveita seus dados locais.

Versões que oferecem apenas ZIP continuam acessíveis pela página da release. Se já tiver o pacote baixado, o Idle Web confere o arquivo ao encontrar a mesma versão de novo.

Os perfis e as preferências ficam em `%LOCALAPPDATA%\SigmaBrowser\`. O nome histórico dessa pasta é mantido para preservar as sessões existentes. Várias páginas abertas continuam carregadas em segundo plano e podem consumir memória e CPU.

A compilação e os testes de lógica rodaram no Linux. WebView2, login e bandeja ainda precisam de validação em Windows real.

## Menu lateral

A lateral abre com a lista de contas e o filtro de grupos. **Opções da conta** reúne edição, senha, mascote, som e zoom. **Visualização** reúne foco, duas contas, segundo monitor, cabeçalhos e tela cheia. Abra **Preferências** para trocar a paleta, importar ou exportar configurações, recolher a janela ou sair.

- **Grupos:** preencha **Grupo** ao cadastrar ou editar a conta. O seletor na lateral filtra as contas e recupera o par de cada grupo. As páginas já abertas nos outros grupos ficam em segundo plano.
- **Credenciais da conta:** selecione a conta e salve usuário e senha no Gerenciador de Credenciais do Windows. Use **Mostrar senha** para consultar ou **Apagar credenciais** para remover o registro do cofre. O login continua manual. As credenciais ficam fora do JSON de backup.
- **Exportar e importar:** transfira cadastros, grupos, mascotes, zoom, som e tema do layout em um JSON entre Linux e Windows. A prévia mostra novas contas, cadastros repetidos e paleta. A importação compara nome, grupo e endereço normalizado para preservar os cadastros existentes. Cookies, sessões e credenciais ficam no computador.
- **Segundo monitor:** selecione uma conta aberta e clique em **Segundo monitor**. A página vai para outra janela. Use **Voltar à janela principal** para reunir as duas.
- **Painel de consumo:** no rodapé da lateral. Mostra CPU, memória privada alocada, processos e páginas abertas. O total soma só a memória privada dos processos monitorados, incluindo páginas privadas que podem estar fora da RAM física. Quando a leitura é parcial, o painel informa quantos processos foram medidos. [Métrica privada no .NET](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.privatememorysize64)
- **Verificar atualização:** no mesmo rodapé. Mostra a versão disponível, o progresso do download e o botão de instalação.
- **Tema do layout:** escolha **Preto**, **Claro**, **Café** ou **Oceano**. A cor da interface e o mascote de cada conta são ajustes separados.

## Compilar

A partir da pasta `navegador-windows/`, use SDK .NET 10, Python 3 e acesso ao NuGet. Para gerar o instalador, use também o Inno Setup e o executável oficial do WebView2 Runtime Bootstrapper. [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/)

```powershell
python scripts/build_windows.py --iscc 'C:\Program Files\Inno Setup 7\ISCC.exe' --webview2-bootstrapper 'C:\Downloads\MicrosoftEdgeWebview2Setup.exe'
dotnet run --project tests/RecoveryTests.csproj
```

O build usa as mesmas artes da pasta `navegador-linux/assets/mascots/`. O instalador, os ZIPs e os checksums saem em `entregas/`. Uma release compatível com a atualização pelo app é publicada com a tag `windows-vX.Y.Z` e o arquivo `idleweb-X.Y.Z-windows-x64-setup.exe`. [Validação](VALIDACAO.md)

## Assinatura do instalador

O build aceita `--signtool`, `--certificate-thumbprint` e `--timestamp-url` para assinar os binários do aplicativo, o instalador e o desinstalador com Authenticode e carimbo de tempo RFC 3161. A verificação das assinaturas precede a entrega dos pacotes e a geração dos checksums.

O certificado precisa estar disponível no repositório de certificados do usuário do Windows, com acesso à chave em token ou serviço de assinatura compatível. A beta atual é distribuída sem assinatura.
