# Idle Web · Linux 1.0.0 beta

Seu espaço para vários idles, com sessões separadas e **até duas contas na tela**.
O layout 7 mantém as configurações na esquerda e só recarregar, som e foco junto
a cada jogo. As outras contas abertas continuam carregadas em segundo plano.

## Instalar e abrir

Requer Python 3, GTK 3 e WebKitGTK 4.1. Testado no Ubuntu 26.04 x64.
No Ubuntu/Debian, instale as dependências se necessário:

```sh
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
```

Extraia `idleweb-1.0.0 beta-linux.tar.gz` para uma pasta permanente. Dentro dela, execute:

```sh
./iniciar.sh
```

Se o extrator perdeu a permissão de execução, use `sh iniciar.sh`.
Para criar ou atualizar o atalho no menu, sem administrador:

```sh
/usr/bin/python3 instalar_atalho.py
```

Mantenha a pasta no mesmo local depois de instalar o atalho.

## Cadastrar e alternar contas

Instalações novas começam **vazias**. Clique em **Adicionar conta**, dê um nome,
escolha o idle e o mascote. PokeSigma vem sugerido; **Outro idle · informar link**
permite cadastrar outro endereço HTTPS. Faça login manualmente na página do jogo.
Não existe limite fixo de cadastros; a capacidade de rodar jogos simultâneos depende
do computador e de cada idle.

Clique no ícone ou nome da conta na esquerda para abrir. Em modo de duas contas,
se as duas vagas estiverem ocupadas, entra no lugar da conta visível usada há mais
tempo. A outra continua na tela. Em modo foco, substitui a única conta visível.
As contas já abertas mantêm a mesma WebView ao alternar, sem recarregar o jogo.

O ícone de ampliar no cabeçalho funciona como alternância: clique uma vez para
ocupar a área dos jogos com aquela conta; clique novamente para **voltar ao mesmo
par lado a lado**, na mesma ordem. O tooltip muda para **Voltar às duas contas**.
Isso não altera o percentual de zoom nem recarrega as páginas. Se uma conta do par
foi removida, o aplicativo usa outra conta disponível.

**Editar conta / idle** muda nome, link, grupo e mascote. Um novo endereço abre a página correspondente. **Remover conta** encerra a página e
remove o cadastro após confirmação; preserva os arquivos locais daquele perfil.

## Contas em segundo plano

A escolha desta versão é **manter os jogos abertos**, aceitando maior consumo.
Contas fora da tela ficam ocultas, com áudio silenciado e mascotes pausados.
Ao voltar, o áudio segue a preferência individual daquela conta.

As páginas não são congeladas ou descarregadas ao alternar. Seus scripts e
conexões podem continuar consumindo CPU/RAM/rede. O teste local confirmou um timer
executando na página oculta; isso não garante que cada idle mantenha caça, login
ou conexão em segundo plano, pois também depende do jogo e do motor WebKit.

Ao reiniciar o aplicativo, apenas as contas que estavam visíveis são carregadas.
As outras aparecem como **Clique para abrir** e só iniciam quando selecionadas.
Depois de abertas, permanecem carregadas até remover a conta ou sair do aplicativo.

## Menu lateral

A lateral abre com a lista de contas e o filtro de grupos. **Opções da conta** reúne edição, senha, mascote, som e zoom. **Visualização** reúne foco, duas contas, segundo monitor, cabeçalhos e tela cheia. Abra **Preferências** para trocar a paleta, importar ou exportar configurações, recolher a janela ou sair.

- **Grupos:** preencha **Grupo** ao cadastrar ou editar a conta. O seletor na lateral filtra as contas e recupera o par de cada grupo. As páginas já abertas nos outros grupos ficam em segundo plano.
- **Credenciais da conta:** selecione a conta e salve usuário e senha no cofre do sistema. Use **Mostrar senha** para consultar ou **Apagar credenciais** para remover o registro do cofre. O login continua manual. A opção usa Secret Service e requer `gir1.2-secret-1` no Ubuntu/Debian. As credenciais ficam fora do JSON de backup.
- **Exportar e importar:** transfira cadastros, grupos, mascotes, zoom, som e tema do layout em um JSON entre Linux e Windows. A prévia mostra novas contas, cadastros repetidos e paleta. A importação compara nome, grupo e endereço normalizado para preservar os cadastros existentes. Cookies, sessões e credenciais ficam no computador.
- **Segundo monitor:** selecione uma conta aberta e clique em **Segundo monitor**. A página vai para outra janela. Use **Voltar à janela principal** para reunir as duas.
- **Painel de consumo:** no rodapé da lateral. Mostra CPU, RAM proporcional (PSS), processos e páginas abertas. A RAM compartilhada é dividida proporcionalmente entre os processos. Se algum processo ficar fora da medição, o painel mostra quantos foram lidos.
- **Verificar atualização:** no mesmo rodapé. Consulta as versões estáveis da plataforma no GitHub quando você clica. Se houver uma mais recente, o app oferece abrir a página de download.
- **Tema do layout:** escolha **Preto**, **Claro**, **Café** ou **Oceano**. A cor da interface e o mascote de cada conta são ajustes separados.

## Mascotes

Cada conta escolhe seu mascote no cadastro ou em **Escolher mascote**.
O catálogo tem os 12 iniciais de Kanto, Johto, Hoenn e Sinnoh, mais Pikachu.
Pode repetir o mesmo Pokémon em várias contas. Cancelar a escolha preserva o mascote.

As ilustrações oficiais do seletor têm **475×475 pixels** e substituem as imagens
pixeladas anteriores. Os mascotes usam animações dos modelos do catálogo Showdown,
com movimentos de corpo, orelhas e cauda próprios de cada Pokémon. São arquivos
diferentes das ilustrações: os modelos têm resolução nativa menor e ficam pequenos
na interface, com redimensionamento suave. Não são sprites gerados por IA.

As 13 artes e 13 animações somam **2.069.592 bytes**, aproximadamente 1,97 MiB.
Um único temporizador apresenta os ciclos a até **16 FPS**, respeitando a duração
original. O cache guarda até 32 quadros pequenos por tema/tamanho, compartilhados
entre contas iguais. A decodificação do GIF acontece ao carregar o mascote, não a cada
atualização da tela.

Os mascotes animam nos cabeçalhos e **na lateral esquerda**, inclusive na faixa
recolhida. Contas com o jogo em segundo plano também podem ter seu ícone animado
quando ele estiver visível na lista. Os cabeçalhos fora da tela e os ícones cortados
pela rolagem ficam pausados. Ocultar cabeçalhos mantém a animação da lateral.

Desmarcar **Animar mascotes** ou ocultar a janela para tudo e remove o temporizador.
Minimização depende do estado informado pelo desktop. Nenhum efeito é aplicado às
páginas do jogo; o consumo de vários jogos abertos continua dependendo dos sites.

## Controles

- **Ctrl + roda do mouse:** aumenta/diminui o zoom da conta sob o ponteiro, entre 50% e 200%.
- **Ctrl++ / Ctrl+-:** zoom da conta selecionada. O zoom é salvo por conta.
- **Ctrl+N:** cadastrar conta.
- **Ctrl+1 a Ctrl+9:** selecionar as primeiras nove contas cadastradas.
- **Ctrl+, / Ctrl+Shift+L:** recolher ou restaurar configurações.
- **Ctrl+Shift+H:** ocultar ou mostrar cabeçalhos.
- **Ctrl+Shift+T:** escolher o mascote da conta selecionada.
- **F5 / Ctrl+R:** recarregar a conta selecionada.
- **F11:** tela cheia. **Ctrl+Q:** confirmar saída.

A lateral tem rolagem; com ela recolhida, os ícones das contas e o botão de cadastro
continuam acessíveis. O divisor das páginas pode ser arrastado. A grade se equilibra
ao redimensionar a janela ou mudar as contas visíveis.

**Recolher janela** oculta a janela e mantém apenas o ícone na bandeja, inclusive
no Wayland. Use o menu do ícone para **Abrir Idle Web** ou **Sair e encerrar contas**.
O X também recolhe enquanto a bandeja estiver disponível. As páginas continuam
abertas e as animações do aplicativo param enquanto ele está oculto.

A integração usa o serviço StatusNotifier do desktop, sem instalar bibliotecas
extras. Se a bandeja não estiver disponível, o botão mantém a janela aberta e
mostra um aviso; o X pede confirmação para encerrar. Se o serviço desaparecer
com a janela oculta, o aplicativo restaura a janela automaticamente.

## Atualização, sessões e privacidade

Escolha **Sair** para encerrar a versão antiga, extraia a nova em uma pasta separada e abra o aplicativo por ela. As sessões e preferências ficam fora da pasta do programa e são reaproveitadas. Se você usa um atalho, recrie-o pela nova pasta.

Para conferir o download, coloque o pacote e `SHA256SUMS-linux.txt` na mesma pasta e execute `sha256sum -c --ignore-missing SHA256SUMS-linux.txt`.

As duas contas antigas são migradas preservando nomes, mascotes, zoom e som. Os
nomes históricos `sigma-browser` são mantidos para preservar os perfis e logins.

```text
~/.local/share/sigma-browser/conta-1/
~/.local/share/sigma-browser/conta-2/
~/.local/share/sigma-browser/conta-<identificador>/  # contas novas
~/.cache/sigma-browser/
~/.config/sigma-browser/preferences.json
```

Respeita `XDG_DATA_HOME`, `XDG_CACHE_HOME` e `XDG_CONFIG_HOME`. Instalações novas não
criam as duas contas antigas. Não execute versões antigas e novas simultaneamente.
Não compartilhe diretórios de perfil: contêm dados de sessão dos sites.

Não há bot de jogo, macro, clique automático, proxy ou telemetria do app.
A navegação principal permite HTTPS, inclusive redirecionamentos de login para
outros domínios; isso não certifica a confiabilidade do endereço cadastrado.
Downloads são bloqueados, permissões de página negadas e erros TLS não são ignorados.

## Recuperação e limites

A recuperação opcional recarrega após falhas de página/renderização, esperando
10, 20, 40, 80 e 120 segundos. Depois de cinco falhas seguidas, exige ação manual.
HTTP 401/403/429 e erros de certificado não geram repetição automática.

**Página carregada não confirma login, conexão interna ou atividade de caça.**
Não há monitoramento do WebSocket ou do estado interno do jogo.
**Manter PC acordado** depende do desktop, não impede suspensão manual e precisa ser
ativado a cada execução. Veja o alcance dos testes em [VALIDACAO.md](VALIDACAO.md).

## Desenvolvimento e artes

```sh
./iniciar.sh --check
/usr/bin/python3 -m unittest discover -s tests -p 'test_*.py' -v
/usr/bin/python3 tests/integration.py
/usr/bin/python3 tests/animation_visibility.py
/usr/bin/python3 tests/tray_integration.py
/usr/bin/python3 scripts/package_linux.py
```

Os testes gráficos usam páginas locais e perfis temporários. Não usam suas contas.
O pacote depende das bibliotecas do sistema. Não exige Cairo/Pillow para abrir;
Cairo foi usado apenas para renderizar as prévias no ambiente de desenvolvimento.

Ilustrações oficiais e animações: [PokéAPI/sprites](https://github.com/PokeAPI/sprites),
coleções `official-artwork` e `showdown`. Os arquivos foram preservados; URLs e hashes
estão em `assets/mascots/sources.json`; duração e número de quadros, em
`assets/mascots/animations.json`. O script de download regenera esses metadados sem
alterar as imagens ou exigir Pillow. Projeto independente do PokeSigma e do IdleDeck.
