# Validação do IdleDock para Linux

## Versão 0.8.0

- Passaram 20 testes unitários, incluindo normalização de endereços no backup e leitura de PSS. A integração GTK/WebKit em dois processos preservou sessões e confirmou que só uma seção do menu lateral abre por vez.
- Em uma tela virtual, a captura mostrou a lateral recolhida por seção com os dois atalhos no rodapé. O painel exibiu PSS lida de `/proc` com três páginas de teste. A janela permaneceu aberta quando o serviço de bandeja estava ausente.
- No GNOME/Wayland, passaram registro, menu, ocultação e restauração da janela. O teste simulou a perda da bandeja após ocultar.
- A integração simulou remoção de monitor e confirmou que a mesma WebView voltou à janela principal. O teste também conferiu o tamanho limitado à área útil. A desconexão de um monitor físico ainda precisa de teste.

## Versão 0.7.0

- Os 18 testes unitários passaram, incluindo grupos, backup e seleção de versões.
- Na integração GTK/WebKit, a conta voltou da janela separada com a mesma WebView e o marcador JavaScript intacto. Passaram também os testes da bandeja Wayland e da animação dos mascotes na área visível.
- Em uma janela de 900 × 560, **Painel de consumo** e **Verificar atualização** ficaram visíveis no rodapé da lateral. A consulta pelo app respondeu com a versão pública 0.6.3.
- O painel mediu 2, 5 e 10 páginas de um servidor local. A RAM exibida foi a soma estimada, com 718, 1.390 e 2.504 MiB nessa rodada. São páginas de teste e a memória compartilhada pode entrar mais de uma vez na soma.
- O fluxo do backup usou um caminho de teste e a confirmação gráfica. Cancelar preservou o estado. Confirmar adicionou só o cadastro novo, manteve a WebView existente e aplicou a paleta do arquivo.
- Em um cofre Secret Service descartável, o app gravou, releu, isolou por conta e apagou credenciais fictícias. As credenciais ficaram fora das preferências e do JSON exportado.
- A janela separada foi testada em uma máquina com um monitor. O posicionamento em um segundo monitor físico ainda precisa de teste.

## Versão 0.6.3

Data: 03/12/2026. Ubuntu 26.04 x64, GTK 3.24, WebKitGTK 2.52.6.

## Confirmado

- 15 testes unitários: recuperação, URLs HTTPS de diferentes idles, bloqueio de
  esquemas locais/credenciais/portas inválidas, configuração vazia, migração dos
  perfis antigos, entradas inválidas, gravação atômica com permissão 0600,
  persistência de 30 cadastros sem limite de dois, seleção/grade/foco/remoção,
  isolamento de identificadores, atalho em caminhos especiais e catálogo de artes.
- Integração GTK/WebKit real, em dois processos sucessivos, com servidor HTTP local
  e diretórios XDG temporários:
  - primeira abertura sem contas e sem WebViews;
  - formulário com PokeSigma sugerido e URL HTTPS personalizada;
  - três contas cadastradas, com cookies e localStorage independentes e persistentes;
  - reinício restaura apenas as duas páginas visíveis; a terceira abre sob demanda;
  - no máximo duas páginas mapeadas; troca preserva objeto WebView e marcador JS,
    sem recarregar o documento;
  - timer JavaScript continua executando em uma página oculta;
  - páginas ocultas ficam sem som e recuperam a preferência de áudio ao voltar;
  - Ctrl+scroll vertical e suave alteram zoom individual; rolagem comum não é
    interceptada; limites de 50% e 200%; emissão do sinal nativo de scroll testada;
  - clique real do botão de ampliar e segundo clique restauram o mesmo par e ordem,
    com tooltip correto, sem mudar o percentual de zoom ou recriar WebViews;
  - a preferência do par anterior persiste na normalização após reinício;
  - foco/grade, seleção pelos cadastros, painéis recolhidos/restaurados e lista lateral;
  - alteração de tema não recria/recarrega a página; cancelar preserva a seleção;
  - todos os 13 mascotes têm entre 12 e 32 quadros amostrados, com pelo menos
    oito quadros renderizados distintos;
    os dois visíveis mudam de pixels durante o ciclo; o oculto não avança;
  - ícones da lateral realmente alteram seus pixels, inclusive para uma conta cujo
    cabeçalho está oculto em segundo plano;
  - ocultar cabeçalhos mantém o temporizador para os ícones da lateral recolhida;
  - desligar animações e ocultar a janela remove o temporizador;
  - remoção de cadastro encerra a página e mantém o limite de duas visíveis.
- Cinco prévias nativas revisadas: instalação vazia, cadastro, contas, temas e
  interface recolhida. Usam páginas locais, sem logins reais.
- Teste GTK de clipping com 20 mascotes: ícones mapeados mas fora do viewport não
  avançam; rolar a lista pausa os anteriores e anima os que entraram na área visível.
- 26 PNG/GIF somam 2.069.592 bytes. As ilustrações oficiais têm 475×475 pixels; os
  modelos animados têm resolução nativa menor. O runtime usa interpolação suave,
  até 16 FPS e até 32 quadros pequenos por combinação de tema/tamanho, sem
  decodificar continuamente o GIF completo. Arquivos e hashes foram verificados.
- Pacotes TAR.GZ/ZIP construídos por lista explícita, sem perfis, cookies ou caches.
  Integridade dos arquivos compactados e dependências do pacote extraído verificadas.

- Bandeja StatusNotifier no GNOME/Wayland real: registro do ícone e leitura do menu;
  botão recolhe sem minimizar, janela fica desmapeada e o timer JavaScript continua;
  Activate e menu Abrir restauram a mesma WebView; Sair despacha a ação correta;
  indisponibilidade da bandeja simulada no adapter restaura a janela; nesse estado,
  o botão mantém a janela aberta. O shell não foi interrompido durante o teste.
  Teste feito com perfil temporário e página HTTP local.

## Alcance e pendências

Esses testes não comprovam login, caça, conexão ou progresso em idles reais.
A continuidade em segundo plano depende também do jogo e de limitações do WebKit.
Não foi medido consumo de CPU/RAM com contas reais; manter muitos jogos carregados
pode consumir bastante, mesmo sem desenho da página ou áudio.

A migração dos diretórios antigos foi validada no modelo de preferências e o
isolamento/persistência em perfis temporários. Não foram usados nem alterados
cookies de contas reais durante os testes.

Notificações e inibição de suspensão em outros desktops, minimização em
outros gerenciadores de janela, múltiplas escalas de tela, crash do motor e TLS
inválido não foram exercitados nesta versão. A recuperação tem testes unitários;
não foi repetido o cenário HTTP 503/403 de integração das versões anteriores.

O pacote Linux usa as bibliotecas do sistema. A validação foi feita no Ubuntu x64.
