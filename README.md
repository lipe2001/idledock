<div align="center">
  <img src="navegador-linux/assets/idledock.png" width="96" alt="Ícone do IdleDock">
  <h1>IdleDock</h1>
  <p>Suas contas de jogos idle, lado a lado.</p>
  <p>
    <strong><a href="https://github.com/lipe2001/idledock/releases/download/linux-v0.7.0/idledock-0.7.0-linux.tar.gz">↓ Linux x64 · 0.7.0</a></strong>
    &nbsp; · &nbsp;
    <strong><a href="https://github.com/lipe2001/idledock/releases/download/windows-v0.7.0/idledock-0.7.0-windows-x64-portable.zip">↓ Windows x64 · 0.7.0</a></strong>
  </p>
  <p><a href="https://github.com/lipe2001/idledock/releases">Todas as versões e checksums</a></p>
</div>

Cada conta tem sua própria sessão. No Linux e no Windows, você pode cadastrar vários jogos, manter duas contas na tela e alternar entre elas pela lateral.

<img src="docs/interface.png" width="920" alt="IdleDock 0.7.0 no Linux com duas contas de demonstração e os atalhos de consumo e atualização na lateral">

## Instalação

### Linux

No Ubuntu ou Debian, instale GTK e WebKitGTK.

```sh
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
```

Extraia o `.tar.gz` e execute `./iniciar.sh` na pasta extraída. Para adicionar o IdleDock ao menu de aplicativos, rode `/usr/bin/python3 instalar_atalho.py`.

Para usar o cofre de credenciais, instale também `gir1.2-secret-1` e use um ambiente com Secret Service, como o GNOME Keyring.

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
| Escolher mascote | Escolhe um dos 13 Pokémon que representam a conta na lateral e no cabeçalho. |

As contas abertas continuam carregadas em segundo plano, com o som das páginas fora da tela silenciado. Cada jogo define o que acontece enquanto sua página está oculta. Para encerrar as contas, escolha **Sair e encerrar contas** no menu do ícone da bandeja.

## Controles da versão 0.7.0

- **Tema do layout** muda as cores da interface geral. Escolha **Preto**, **Claro**, **Café** ou **Oceano**. O mascote continua sendo escolhido por conta.
- **Grupos** filtram as contas na lateral e recuperam o par usado em cada grupo.
- **Credenciais da conta** guarda usuário e senha no cofre do sistema. A senha abre mascarada para consulta manual e fica fora do backup. O login continua sendo feito no jogo.
- **Exportar configurações** gera um JSON que funciona em Linux e Windows. **Importar configurações** mostra quantas contas serão adicionadas e quantas já existem. O arquivo leva cadastros e preferências. Cookies e sessões ficam nos perfis locais.
- **Segundo monitor** move uma conta aberta para a outra tela. Use **Voltar à janela principal** para reunir as contas.
- **Painel de consumo**, no rodapé da lateral, mostra CPU, RAM aproximada, processos e páginas abertas. Os números são do app e do navegador em conjunto.
- **Verificar atualização**, no mesmo rodapé, consulta o GitHub e oferece abrir a página de download se houver uma versão estável mais recente.

## Sessões e atualizações

Feche o IdleDock antes de atualizar. Seus perfis e preferências ficam no computador e são reaproveitados ao extrair uma nova versão. Se mudar a pasta do programa, rode novamente o instalador do atalho.

O login e os comandos do jogo são manuais. A opção de recuperar falhas apenas recarrega páginas. O aplicativo não inclui bot, macro ou telemetria.

[Guia Linux](navegador-linux/README.md) · [Guia Windows](navegador-windows/README.md) · [Validação Linux](navegador-linux/VALIDACAO.md) · [Validação Windows](navegador-windows/VALIDACAO.md) · [Créditos](THIRD_PARTY.md)
