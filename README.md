<p align="center"><img src="docs/assets/banner.svg" alt="Diabolik Lovers PT-BR" width="100%"></p>

<p align="center">
  <a href="https://github.com/Jovinull/diabolik-lovers-ptbr/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Jovinull/diabolik-lovers-ptbr/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Licença MIT" src="https://img.shields.io/github/license/Jovinull/diabolik-lovers-ptbr"></a>
  <a href="https://github.com/Jovinull/diabolik-lovers-ptbr/releases"><img alt="Release" src="https://img.shields.io/github/v/release/Jovinull/diabolik-lovers-ptbr?include_prereleases&label=release"></a>
</p>

# Diabolik Lovers PT-BR

Tradução em português do Brasil de **DIABOLIK LOVERS LIMITED V EDITION** (PS Vita, `PCSG00272`) e o instalador que aplica ela no seu jogo sem você precisar se preocupar em quebrar nada.

[English version](README.en.md)

Projeto de fã, sem nenhuma ligação com a Rejet, a Idea Factory, a Otomate ou a Sony. Este repositório tem só o instalador, os testes e a documentação. O jogo, os arquivos dele e o pacote com a tradução não estão aqui. Detalhes no [aviso legal](DISCLAIMER.md).

## Por que isso existe

Fiz isso pra minha namorada. Ela queria jogar Diabolik Lovers, que só tem em japonês, e eu queria que ela jogasse do começo ao fim entendendo cada fala. Então montei a tradução do jogo inteiro (texto, escolhas, menus, imagens com texto) e fiz um instalador pra ela não ter que mexer em arquivo de jogo na mão.

A conversa foi mais ou menos assim (ilustrativa, só pra dar o clima):

> Eu: Pronto, instalei. Abre aí.
> Ela: Já? E se eu quebrar o jogo?
> Eu: Não quebra. Ele faz backup antes, confere tudo e desfaz sozinho se der erro.
> Ela: E se a luz cair no meio da instalação?
> Eu: Tem um botão de recuperar. Abre de novo e ele arruma.
> Ela: Tá bom, então me deixa jogar.

Se você também quer fazer isso por alguém, seja namorada, namorado, amiga ou irmão, esse é o ponto do projeto. Traduzir um jogo para uma pessoa que você gosta é uma das coisas mais legais que dá pra fazer com um fim de semana livre e um pouco de teimosia. O instalador é código aberto e foi feito pra ser usado com outros pacotes de patch: se você tem um jogo, um manifesto e os arquivos de diferença, ele cuida da parte chata e arriscada. E se mais gente fizer isso pelas pessoas que ama, a gente tem mais jogo em português pra todo mundo.

## Onde a tradução está

A tradução tem 26.283 unidades de texto, feita a partir do japonês e revisada por mim. Ela **não** está neste repositório nem na release, e não tem data pra sair: distribuir a tradução depende de autorização de quem tem os direitos do jogo, e eu não quero fazer isso do jeito errado. O que está aqui é a ferramenta. Se um dia o pacote puder ser distribuído, ele vai ser avisado aqui.

## O que o instalador faz

- Confere o SHA-256 de cada arquivo e só mexe na versão exata do jogo que o pacote descreve.
- Faz backup dos originais e confere o backup antes de trocar qualquer coisa.
- Troca um arquivo por vez e desfaz tudo sozinho se algo falhar, seja erro, Ctrl+C ou cancelamento.
- Se o computador cair no meio, o comando `recover` volta ao original ou termina a restauração.
- Restaurar nunca sobrescreve um arquivo desconhecido sem você autorizar (e guarda uma cópia antes), e só restaura com backup conferido.
- Avisa quando a tradução já está instalada sem backup, quando a instalação ficou pela metade, quando falta espaço, quando um arquivo está travado e quando o Vita3K está aberto.
- Tem janela em português e linha de comando. Acha o Vita3K sozinho e, se não achar, você escolhe a pasta.
- Não precisa de xdelta nem de biblioteca nenhuma: só Python. O decodificador de patch (VCDIFF, RFC 3284) é do próprio projeto.
- Troféus são opcionais e vêm desmarcados. O arquivo de troféus traduzido não tem a assinatura da Sony. O Vita3K não liga pra isso, mas eu não testei em Vita de verdade, então não marque se for usar em console.

## Requisitos

- Python 3.9 ou mais novo, com tkinter se você quer a janela (Linux: `python3-tk` ou `python3-tkinter`; Windows: o instalador oficial do Python já traz).
- Uma cópia sua do jogo, instalada no Vita3K, na versão exata do pacote.
- O pacote de tradução (uma pasta com `manifest.json` e arquivos `.vcdiff`), obtido de fonte autorizada. Sem ele, só roda a demonstração abaixo.
- Uns 3,5 GB livres na pasta do jogo e 3,1 GB pro backup. Feche o Vita3K antes.

Testei no Windows e no Linux. Vita3K é o que eu uso. Vita físico eu não testei. A CI roda os testes com dados de mentira em Linux e Windows, Python 3.9 a 3.13.

## Instalando o instalador

```sh
pip install "git+https://github.com/Jovinull/diabolik-lovers-ptbr.git"
```

Ou baixe o zip portátil na [página de releases](https://github.com/Jovinull/diabolik-lovers-ptbr/releases), confira o `SHA256SUMS` e use os atalhos da pasta `launchers/`.

## Usando

Com janela:

```sh
dlptbr-installer-gui
```

Ela pede a pasta do pacote, procura o Vita3K, mostra o estado de cada arquivo e tem os botões de instalar, restaurar e recuperar.

Pela linha de comando:

```sh
dlptbr-installer find     --package ./pacote
dlptbr-installer status   --package ./pacote --game <pasta PCSG00272>
dlptbr-installer install  --package ./pacote --game <pasta PCSG00272> [--trophies]
dlptbr-installer restore  --package ./pacote --game <pasta PCSG00272>
dlptbr-installer recover  --package ./pacote --game <pasta PCSG00272>
```

A pasta do jogo é a que tem a pasta `data/` dentro, normalmente `.../ux0/app/PCSG00272`. Os nomes em português (`instalar`, `restaurar`, `--jogo`, `--pacote`) também funcionam. Mais detalhes em [docs/USO.pt-BR.md](docs/USO.pt-BR.md).

### Testar sem o jogo

```sh
dlptbr-installer demo
```

Cria um jogo de mentira (bytes aleatórios), instala um patch de mentira, restaura e confere se tudo voltou igualzinho. Serve pra ver se o Python e o instalador estão funcionando na sua máquina.

## Backup

O backup fica fora da pasta do jogo: `~/.local/share/dlptbr-installer/backups` no Linux e `%LOCALAPPDATA%\dlptbr-installer\backups` no Windows, ou onde você indicar com `--backup-dir`. Não apague se quiser poder voltar ao original. Seus saves nunca são tocados.

## Limitações

Só funciona com a versão exata do jogo que o pacote descreve. Qualquer outra é recusada sem mudar nada. Vídeos, manual e o `eboot` continuam em japonês. Flatpak e Vita3K portátil eu não testei (escolher a pasta na mão funciona).

## Documentação

[Uso](docs/USO.pt-BR.md), [Usage (EN)](docs/USAGE.en.md), [como o instalador funciona por dentro](docs/INSTALLER.md), [modelos de pedido de autorização](docs/authorization-requests/README.md), [changelog](CHANGELOG.md), [como contribuir](CONTRIBUTING.md), [segurança](SECURITY.md). Bug ou dúvida: [issues](https://github.com/Jovinull/diabolik-lovers-ptbr/issues).

## Licença e créditos

O código e a documentação são MIT ([LICENSE](LICENSE)). A licença cobre só o que está neste repositório, não o jogo, não a tradução, não marcas: veja [LICENSES.md](LICENSES.md). Créditos em [CREDITS.md](CREDITS.md), incluindo a Otogetranslations, que foi a fonte indireta em inglês de 396 escolhas de menu. Avisos de terceiros em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
