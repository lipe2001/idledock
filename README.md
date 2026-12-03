# IdleDock

![Ícone do IdleDock](navegador-linux/assets/idledock.png)

Abra seus jogos idle numa janela, com um perfil separado para cada conta. No Linux, dá para ver duas contas lado a lado, alternar entre jogos e recolher tudo para a bandeja.

![IdleDock com duas páginas de demonstração](docs/interface.png)

## Download

| Sistema | Versão | Pacote |
| --- | --- | --- |
| Linux x64 | 0.6.3 | [Baixar TAR.GZ](https://github.com/lipe2001/idledock/releases/download/linux-v0.6.3/idledock-0.6.3-linux.tar.gz) |
| Windows 10/11 x64 | 0.3.1 | [Baixar ZIP portable](https://github.com/lipe2001/idledock/releases/download/windows-v0.3.1/idledock-0.3.1-windows-x64-portable.zip) |

As [releases](https://github.com/lipe2001/idledock/releases) incluem pacotes alternativos e checksums SHA-256.

### Linux

No Ubuntu ou Debian, instale as dependências do sistema:

```sh
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
```

Extraia o pacote e rode `./iniciar.sh` na pasta extraída. Para colocar o IdleDock no menu do sistema, rode `/usr/bin/python3 instalar_atalho.py` e mantenha a pasta no mesmo lugar.

Comece em **Adicionar conta**. PokeSigma aparece como sugestão. Para cadastrar outro jogo, informe seu endereço HTTPS e faça login na página do jogo.

- Clique na conta na lateral para alternar. O botão de ampliar ocupa a área dos jogos com uma conta e, no segundo clique, restaura o mesmo par.
- Use **Ctrl + roda do mouse** para ajustar o zoom de uma conta. Os 13 temas ficam em **Aparência**.
- **Recolher janela** mantém o app na bandeja em desktops compatíveis. No menu do ícone, escolha **Abrir IdleDock** ou **Sair e encerrar contas**.

As páginas abertas continuam carregadas em segundo plano e ficam sem som quando saem da área de jogo. Cada site define como se comporta em segundo plano. Ao reabrir o IdleDock, as contas que estavam visíveis carregam primeiro.

### Windows

Extraia o ZIP inteiro e abra `IdleDock.exe`. O pacote portable inclui o .NET e precisa do [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). `Instalar-atalho.cmd` cria um atalho no menu Iniciar.

A edição Windows abre duas contas do PokeSigma. Cadastro de outros jogos, temas e zoom pela roda do mouse estão na edição Linux. A compilação e os testes de lógica foram executados no Linux. A interface Windows ainda precisa de validação nativa e o executável não tem assinatura digital.

## Atualização e dados

O IdleDock era distribuído como Sigma Deck. Feche a versão anterior antes de extrair e abrir a nova. Os perfis, logins e configurações usam os mesmos diretórios de antes. Rode novamente o instalador do atalho se mudar a pasta do aplicativo.

Os dados ficam no computador. No Linux, o app respeita os diretórios XDG e usa `~/.local/share/sigma-browser/` e `~/.config/sigma-browser/` por padrão. No Windows, usa `%LOCALAPPDATA%\SigmaBrowser\`. Mantenha essas pastas privadas, pois contêm dados das sessões.

O login e os comandos do jogo são manuais. A recuperação de falhas pode recarregar uma página, sem monitorar o estado do jogo. O aplicativo não inclui bot, macro ou telemetria.

## Código e créditos

As pastas [Linux](navegador-linux/) e [Windows](navegador-windows/) incluem as instruções de desenvolvimento de cada edição. As fontes das artes e as bibliotecas usadas estão em [Créditos](THIRD_PARTY.md). O IdleDock é um projeto independente do PokeSigma e do IdleDeck.
