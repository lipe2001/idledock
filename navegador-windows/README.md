# IdleDock para Windows

A versão 0.6.3 usa o layout da edição Linux. O cadastro, a lista de contas e as configurações ficam à esquerda. A área dos jogos mostra até duas páginas lado a lado, com um cabeçalho por conta.

## Instalar

Extraia todo o ZIP portable e abra `IdleDock.exe`. Requer Windows 10 ou 11 x64 e Microsoft Edge WebView2 Runtime. O pacote portable já inclui o .NET. O ZIP leve também exige o .NET Desktop Runtime 10 x64.

Para criar um atalho no menu Iniciar, execute `Instalar-atalho.cmd`. Mantenha a pasta do programa no mesmo local ou recrie o atalho se mudar de pasta.

## Usar

- Em **Adicionar conta**, escolha PokeSigma ou informe o endereço HTTPS de outro idle. Faça login dentro do jogo.
- Clique no ícone à esquerda para trocar de página. As outras páginas abertas ficam carregadas em segundo plano, sem som. O comportamento em segundo plano depende do site e do WebView2.
- Clique no botão de ampliar do cabeçalho para focar uma conta. Clique de novo para restaurar o par anterior.
- Segure **Ctrl** e gire a roda do mouse sobre o jogo para ajustar o zoom daquela conta.
- Escolha um dos 13 temas em **Aparência**. Os mascotes animam nos cabeçalhos e na lateral. O botão **Animar mascotes** liga e desliga o movimento.
- **Recolher janela** e o **X** deixam o IdleDock na bandeja. Use o menu do ícone para reabrir ou sair.

Ao atualizar, feche a edição anterior e abra a nova em outra pasta. Os perfis e as preferências existentes ficam em `%LOCALAPPDATA%\SigmaBrowser\`. A atualização reaproveita os perfis das duas contas antigas.

O executável não tem assinatura digital. A compilação e os testes de lógica rodaram no Linux. A interface, o login e a bandeja ainda precisam de validação em Windows real.

## Compilar

A partir da pasta `navegador-windows/`, use SDK .NET 10, Python 3 e acesso ao NuGet:

```sh
python3 scripts/build_windows.py
dotnet run --project tests/RecoveryTests.csproj
```

O build usa as mesmas artes da pasta `navegador-linux/assets/mascots/`. Os ZIPs e checksums saem em `entregas/`. [Validação](VALIDACAO.md)
