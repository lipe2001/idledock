<div align="center">
  <img src="navegador-linux/assets/idledock.png" width="96" alt="Ícone do IdleDock">
  <h1>IdleDock</h1>
  <p>Suas contas de jogos idle, lado a lado.</p>
  <p>
    <strong><a href="https://github.com/lipe2001/idledock/releases/download/linux-v0.6.3/idledock-0.6.3-linux.tar.gz">↓ Linux x64 · 0.6.3</a></strong>
    &nbsp; · &nbsp;
    <strong><a href="https://github.com/lipe2001/idledock/releases/download/windows-v0.3.1/idledock-0.3.1-windows-x64-portable.zip">↓ Windows x64 · 0.3.1</a></strong>
  </p>
  <p><a href="https://github.com/lipe2001/idledock/releases">Todas as versões e checksums</a></p>
</div>

<img src="docs/interface.png" width="920" alt="IdleDock no Linux com duas contas lado a lado e a lista de contas na lateral">

Cada conta tem sua própria sessão. No Linux, você pode cadastrar vários jogos, manter duas contas na tela e alternar entre elas pela lateral. No Windows, a edição atual abre duas contas do PokeSigma.

## Instalação

### Linux

No Ubuntu ou Debian, instale GTK e WebKitGTK:

```sh
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
```

Extraia o `.tar.gz` e execute `./iniciar.sh` na pasta extraída. Para adicionar o IdleDock ao menu de aplicativos, rode `/usr/bin/python3 instalar_atalho.py`.

### Windows 10 ou 11

Extraia o ZIP inteiro e abra `IdleDock.exe`. O pacote portable inclui o .NET e depende do WebView2 Runtime. Para criar um atalho no menu Iniciar, execute `Instalar-atalho.cmd`. [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/)

O executável não tem assinatura digital. A compilação e os testes de lógica passaram no Linux. A interface ainda precisa de teste em um Windows real.

## No dia a dia

No IdleDock, clique em **Adicionar conta**, escolha PokeSigma ou informe o endereço HTTPS de outro idle e faça login na página do jogo.

| Controle | O que faz |
| --- | --- |
| Conta na lateral | Abre a conta ou volta à página que já estava carregada. |
| Ampliar | Dá o espaço dos jogos a uma conta. Clique de novo para voltar ao mesmo par. |
| Ctrl + roda do mouse | Ajusta o zoom da conta sob o ponteiro. |
| Recolher janela | Deixa o IdleDock na bandeja, quando o desktop oferece suporte. |
| Aparência | Escolhe um dos 13 temas animados. [Ver os temas](docs/temas.png) |

As contas abertas continuam carregadas em segundo plano, com o som das páginas fora da tela silenciado. Cada jogo define o que acontece enquanto sua página está oculta. Para encerrar as contas, escolha **Sair e encerrar contas** no menu do ícone da bandeja.

## Sessões e atualizações

Feche o IdleDock antes de atualizar. Seus perfis e preferências ficam no computador e são reaproveitados ao extrair uma nova versão. Se mudar a pasta do programa, rode novamente o instalador do atalho.

O login e os comandos do jogo são manuais. A opção de recuperar falhas apenas recarrega páginas. O aplicativo não inclui bot, macro ou telemetria.

[Guia Linux](navegador-linux/README.md) · [Guia Windows](navegador-windows/README.md) · [Créditos](THIRD_PARTY.md)
