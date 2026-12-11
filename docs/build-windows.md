# Build verificável do Windows

O workflow **Build verificável do Windows** compila o Idle Web em um runner
Windows hospedado pelo GitHub. Cada execução usa o código do commit indicado,
executa os testes e gera o instalador e os dois ZIPs.

As Actions são fixadas por SHA. As versões do SDK .NET e do Python estão no
workflow. O compilador Inno Setup vem da imagem do runner. O bootstrapper do
WebView2 é baixado da Microsoft e sua assinatura Authenticode é conferida.

O artefato da execução contém os pacotes, o arquivo de checksums e
`BUILD-METADATA.json`, com o commit, as ferramentas, as dependências e o hash
do bootstrapper. Os metadados são acompanhados por uma atestação de origem
emitida pelo GitHub para os arquivos gerados.

## Conferir um download

Baixe o artefato da execução em **Actions → Build verificável do Windows**.
Confira os hashes dos pacotes com `SHA256SUMS-windows.txt`. Com a CLI do GitHub,
verifique a atestação de um dos arquivos extraídos:

```sh
gh attestation verify idleweb-1.0.0-windows-x64-setup.exe --repo lipe2001/idle-web
```

A verificação informa o repositório, o workflow e o commit responsáveis pelo
arquivo. Os artefatos ficam disponíveis por 30 dias.

## Integração com a SignPath

A SignPath verifica a origem a partir do artefato armazenado pelo GitHub e dos
metadados da execução em runners hospedados. Após a aprovação da candidatura,
a integração usará o ID desse artefato para solicitar a assinatura, com aprovação
manual de cada release e permissões definidas na conta da SignPath.

O workflow atual gera pacotes sem assinatura Authenticode. A atestação de origem
permite verificar a procedência dos arquivos. A assinatura para o Windows depende
da aprovação e da configuração da SignPath.

[Workflow](../.github/workflows/windows-build.yml) ·
[Integração oficial da SignPath](https://docs.signpath.io/trusted-build-systems/github)
