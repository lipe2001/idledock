# IdleDock para Windows

A versão 0.7.0 usa o layout da edição Linux. O cadastro, a lista de contas e as configurações ficam à esquerda. A área dos jogos mostra até duas páginas lado a lado, com um cabeçalho por conta.

## Instalar

Extraia todo o ZIP portable e abra `IdleDock.exe`. Requer Windows 10 ou 11 x64 e Microsoft Edge WebView2 Runtime. O pacote portable já inclui o .NET. O ZIP leve também exige o .NET Desktop Runtime 10 x64.

Para criar um atalho no menu Iniciar, execute `Instalar-atalho.cmd`. Mantenha a pasta do programa no mesmo local ou recrie o atalho se mudar de pasta.

## Usar

- Em **Adicionar conta**, escolha PokeSigma ou informe o endereço HTTPS de outro idle. Faça login dentro do jogo.
- Clique no ícone à esquerda para trocar de página. As outras páginas abertas ficam carregadas em segundo plano, sem som. O comportamento em segundo plano depende do site e do WebView2.
- Clique no botão de ampliar do cabeçalho para focar uma conta. Clique de novo para restaurar o par anterior.
- Segure **Ctrl** e gire a roda do mouse sobre o jogo para ajustar o zoom daquela conta.
- Escolha um dos 13 Pokémon em **Escolher mascote**. Os mascotes animam nos cabeçalhos e na lateral. O botão **Animar mascotes** liga e desliga o movimento.
- **Recolher janela** e o **X** deixam o IdleDock na bandeja com os jogos abertos. Para encerrar as páginas, use **Sair** na lateral ou **Sair e encerrar contas** no menu do ícone.

Ao atualizar, feche a edição anterior e abra a nova em outra pasta. Os perfis e as preferências existentes ficam em `%LOCALAPPDATA%\SigmaBrowser\`. A atualização reaproveita os perfis das duas contas antigas.

O executável não tem assinatura digital. A compilação e os testes de lógica rodaram no Linux. A interface, o login e a bandeja ainda precisam de validação em Windows real.

## Configurações da versão 0.7.0

- **Grupos:** preencha **Grupo** ao cadastrar ou editar a conta. O seletor na lateral filtra as contas e recupera o par de cada grupo. As páginas já abertas nos outros grupos ficam em segundo plano.
- **Credenciais da conta:** selecione a conta e salve usuário e senha no Gerenciador de Credenciais do Windows. Use **Mostrar senha** para consultar ou **Apagar credenciais** para remover o registro do cofre. O login continua manual. As credenciais ficam fora do JSON de backup.
- **Exportar e importar:** transfira cadastros, grupos, mascotes, zoom, som e tema do layout em um JSON entre Linux e Windows. Antes de aplicar, confira o resumo de novas contas, cadastros repetidos e tema do layout. Cookies e sessões ficam nos perfis locais.
- **Segundo monitor:** selecione uma conta aberta e clique em **Segundo monitor**. A página vai para outra janela. Use **Voltar à janela principal** para reunir as duas.
- **Painel de consumo:** no rodapé da lateral. Mostra CPU, RAM aproximada, quantidade de processos e páginas abertas. A RAM é a soma da memória residente do app e do navegador. A memória compartilhada pode aparecer mais de uma vez nessa soma.
- **Verificar atualização:** no mesmo rodapé. Consulta as versões estáveis da plataforma no GitHub quando você clica. Se houver uma mais recente, o app oferece abrir a página de download.
- **Tema do layout:** escolha **Preto**, **Claro**, **Café** ou **Oceano**. A cor da interface e o mascote de cada conta são ajustes separados.

## Compilar

A partir da pasta `navegador-windows/`, use SDK .NET 10, Python 3 e acesso ao NuGet:

```sh
python3 scripts/build_windows.py
dotnet run --project tests/RecoveryTests.csproj
```

O build usa as mesmas artes da pasta `navegador-linux/assets/mascots/`. Os ZIPs e checksums saem em `entregas/`. [Validação](VALIDACAO.md)
