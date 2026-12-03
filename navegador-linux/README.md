# IdleDock 0.6.3 para Linux

## Abrir

Requer Python 3, GTK 3 e WebKitGTK 4.1. No Ubuntu/Debian:

```sh
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
```

Extraia o pacote para uma pasta permanente e execute `./iniciar.sh`.
Se necessário, use `sh iniciar.sh`. O comando `/usr/bin/python3 instalar_atalho.py`
adiciona o aplicativo ao menu do usuário.

## Contas

Clique em **Adicionar conta**, escolha o idle, nome e tema. PokeSigma vem sugerido;
para outro jogo, informe o endereço HTTPS. Faça login na própria página.

Até duas contas ficam visíveis. As outras páginas já abertas continuam carregadas,
sem som. Clicar no ícone de uma conta retorna à mesma página. O botão de ampliar
alterna entre uma conta e o mesmo par lado a lado.

Segure Ctrl e gire a roda do mouse para ajustar o zoom. A lateral reúne as demais
configurações. Animações podem ser desligadas em **Animar mascotes**.

## Atualizar

Feche a versão anterior e extraia a nova. Os dados ficam fora da pasta do programa,
em `~/.local/share/sigma-browser/` e `~/.config/sigma-browser/`. Também são respeitados
os diretórios XDG. O atalho precisa ser atualizado se você mudar a pasta do app.

O aplicativo não joga por você. A recuperação de falhas recarrega páginas, sem
monitorar a conexão interna do jogo. A atividade em segundo plano depende do idle.
Muitas contas abertas podem consumir bastante memória.

## Bandeja

**Recolher janela** deixa o app apenas na bandeja, sem ocupar a barra de tarefas.
As contas continuam abertas. No menu do ícone, escolha **Abrir IdleDock** para
voltar ou **Sair e encerrar contas** para fechar o aplicativo.

Funciona com o serviço de bandeja do desktop, inclusive no Wayland, sem instalar
bibliotecas extras. Se a bandeja não estiver disponível, a janela permanece
aberta. Se o serviço desaparecer enquanto o app estiver oculto, a janela volta.

## Desenvolvimento

Na pasta `navegador-linux/`:

```sh
/usr/bin/python3 -m unittest discover -s tests -p 'test_*.py'
/usr/bin/python3 tests/integration.py
/usr/bin/python3 tests/tray_integration.py
/usr/bin/python3 scripts/package_linux.py
```

Os testes gráficos usam páginas locais e perfis temporários. O teste da bandeja
precisa de uma sessão gráfica com suporte a StatusNotifier. Os pacotes são
criados em `entregas/`.
