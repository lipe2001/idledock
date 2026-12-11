<div align="center">
  <img src="navegador-linux/assets/idleweb.png" width="96" alt="Ícone do Idle Web">
  <h1>Idle Web</h1>
  <p>Suas contas de jogos idle, lado a lado.</p>
  <p><strong>1.0.0 beta · Windows e Linux</strong></p>
  <p>
    <a href="https://github.com/lipe2001/idle-web/releases/download/windows-v1.0.0-beta.1/idleweb-1.0.0-windows-x64-setup.exe">Baixar instalador Windows x64</a>
    &nbsp; · &nbsp;
    <a href="https://github.com/lipe2001/idle-web/releases/download/linux-v1.0.0-beta.1/idleweb-1.0.0-linux.tar.gz">Baixar Linux</a>
  </p>
  <p><a href="https://github.com/lipe2001/idle-web/releases">Pacotes portáteis, versões anteriores e checksums</a></p>
</div>

Cadastre seus jogos, mantenha até duas contas à vista e alterne entre as outras pela lateral. Cada conta tem seu próprio perfil de navegação.

## Instalar

### Windows 10 ou 11 x64

Abra o instalador e siga as etapas. O Idle Web aparece no menu Iniciar e pode ser removido em **Aplicativos instalados**. O .NET acompanha o pacote. Se faltar o WebView2, o instalador prepara o runtime pela internet.

O instalador desta beta está sem assinatura Authenticode e pode exibir um aviso do SmartScreen. A assinatura de produção será incorporada quando o certificado estiver disponível.

Para conferir o download, compare o resultado do comando abaixo com o arquivo de checksums da release.

```powershell
Get-FileHash .\idleweb-1.0.0-windows-x64-setup.exe -Algorithm SHA256
```

### Linux

No Ubuntu ou Debian, instale as dependências.

```sh
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
```

Extraia o pacote e execute `./iniciar.sh`. Para criar o atalho no menu, rode `/usr/bin/python3 instalar_atalho.py` na pasta extraída.

O cofre de credenciais requer `gir1.2-secret-1` e um serviço como GNOME Keyring.

## Usar

Clique em **Adicionar conta**, escolha PokeSigma ou informe o endereço HTTPS de outro idle. Faça login na página do jogo.

| Controle | Função |
| --- | --- |
| Conta na lateral | Abre a conta e recupera a página que já estava carregada. |
| Ampliar | Foca uma conta. Clique novamente para restaurar o par anterior. |
| Ctrl + roda do mouse | Ajusta o zoom da conta sob o ponteiro. |
| Grupos | Filtra os cadastros e recupera o par usado em cada grupo. |
| Credenciais da conta | Guarda usuário e senha no cofre do sistema para consulta manual. |
| Segundo monitor | Move a conta para uma janela na outra tela. |
| Painel de consumo | Mostra CPU, memória e páginas abertas. |
| Recolher janela | Leva o aplicativo à bandeja quando o desktop oferece suporte. |

As contas abertas continuam carregadas em segundo plano, com as páginas ocultas silenciadas. O comportamento de cada jogo e o consumo dependem do site e da quantidade de páginas abertas. Para encerrar, use **Sair**.

**Tema do layout** oferece Preto, Claro, Café e Oceano. Os 13 mascotes são escolhidos por conta, com animação opcional.

## Backup e dados

**Exportar configurações** gera um JSON com cadastros, grupos e preferências. **Importar configurações** mostra uma prévia e adiciona os cadastros ausentes. Cookies, sessões e senhas ficam nos perfis e cofres locais.

Os caminhos históricos de dados são preservados para reaproveitar instalações existentes. No Windows, ficam em `%LOCALAPPDATA%\SigmaBrowser\`. No Linux, os perfis ficam em `~/.local/share/sigma-browser/` e as preferências em `~/.config/sigma-browser/`, respeitando o XDG.

## Atualizar

- **Windows** — encerre a versão anterior pelo menu **Sair** e execute o instalador desta beta. As próximas versões compatíveis podem ser baixadas no rodapé da lateral. Depois da conferência de tamanho e SHA-256, o botão muda para **Instalar e reiniciar**.
- **Linux** — encerre o aplicativo, extraia a nova versão em outra pasta e abra o `iniciar.sh` dela. Recrie o atalho pela nova pasta.

Esta é uma versão beta. A compilação e os testes de lógica foram executados no Linux. A validação no Wine cobre a interface e a migração do instalador. O uso com WebView2, jogos reais e múltiplos monitores ainda precisa de teste em Windows real.

O login e os comandos dos jogos são manuais. A recuperação de falhas apenas recarrega páginas.

## Licença

O [build verificável do Windows](docs/build-windows.md) registra o commit de origem, as ferramentas e os hashes dos pacotes em cada execução no GitHub Actions.

O código original do Idle Web é distribuído sob a [licença MIT](LICENSE), com copyright de Felipe Nascimento. Bibliotecas, artes e marcas de terceiros seguem suas próprias condições, descritas nos [créditos](THIRD_PARTY.md).

[Guia Windows](navegador-windows/README.md) · [Guia Linux](navegador-linux/README.md) · [Validação Windows](navegador-windows/VALIDACAO.md) · [Validação Linux](navegador-linux/VALIDACAO.md) · [Privacidade](docs/privacidade-windows.md) · [Créditos](THIRD_PARTY.md)
