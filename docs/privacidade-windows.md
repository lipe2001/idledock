# Política de privacidade do Idle Web para Windows

O Idle Web organiza contas de jogos idle que você escolhe abrir. O aplicativo não exige cadastro próprio nem envia telemetria ao desenvolvedor.

## Dados no computador

- O Idle Web salva nomes das contas, endereços, grupos e preferências de visualização no perfil do seu usuário do Windows.
- O WebView2 guarda cookies e outros dados de navegação em perfis separados, para que cada conta possa manter a própria sessão.
- Quando você escolhe salvar usuário e senha em **Credenciais da conta**, o aplicativo guarda esses dados no Gerenciador de Credenciais do Windows. O login acontece na página do jogo. O aplicativo não preenche nem envia automaticamente a senha armazenada.
- **Exportar configurações** salva um JSON na pasta que você escolher. Esse arquivo contém os cadastros e preferências. Credenciais, cookies e sessões ficam no computador.

## Conexões com outros serviços

Ao abrir um jogo, o WebView2 conecta ao endereço escolhido e aos serviços que a página carrega. Esses sites recebem as informações normais de uma navegação e os dados que você fornecer neles. O uso desses dados é regido pelas políticas dos respectivos sites.

A edição instalada pelo GitHub consulta o GitHub para verificar e baixar atualizações. O Windows e o WebView2 seguem as políticas da Microsoft. [Privacidade da Microsoft](https://privacy.microsoft.com/pt-br/privacystatement) · [Privacidade do GitHub](https://docs.github.com/pt/site-policy/privacy-policies/github-general-privacy-statement)

## Controle dos dados

Use **Credenciais da conta → Apagar credenciais** para remover o usuário e a senha guardados. Remover um cadastro preserva o respectivo perfil de navegação. Para limpar todos os perfis e configurações locais, saia do Idle Web e remova a pasta de dados do aplicativo. Na instalação pelo GitHub, ela fica em `%LOCALAPPDATA%\SigmaBrowser\`. As credenciais guardadas podem ser removidas separadamente no Gerenciador de Credenciais.

Em caso de dúvida sobre a privacidade do aplicativo, entre em contato pelo GitHub sem anexar perfis, senhas ou cookies. [Suporte do Idle Web](https://github.com/lipe2001/idle-web/issues)
