# IdleDock 0.3.1 para Windows

Esta é a versão anterior, com duas contas do PokeSigma. Os recursos mais recentes
de cadastro de idles e temas estão na versão Linux.

## Instalar

Baixe o pacote portable nas Releases, extraia o ZIP inteiro e abra
`IdleDock.exe`. Requer Windows 10/11 x64 e Microsoft Edge WebView2 Runtime.
O portable já inclui o .NET. O pacote leve também exige .NET Desktop Runtime 10 x64.

`Instalar-atalho.cmd` cria uma entrada no menu Iniciar. Mantenha a pasta no mesmo
local depois disso. O executável não tem assinatura digital.

O X recolhe a janela na bandeja. Para encerrar, use **Sair e encerrar contas** no
menu do ícone. As sessões ficam em `%LOCALAPPDATA%\SigmaBrowser\` e são mantidas
entre atualizações. Não compartilhe essa pasta.

A compilação e os testes de lógica passaram no Linux. Interface, logins e atividade
minimizada ainda precisam de validação em Windows real.

## Compilar

Com SDK .NET 10, Python 3 e acesso ao NuGet:

```sh
python3 scripts/build_windows.py
```

Os pacotes leve e portable são gerados em `entregas/`, com avisos de licença e
checksums SHA256. Para testar a recuperação e a política de navegação:

```sh
dotnet run --project tests/RecoveryTests.csproj
```
