# Como usar o instalador

Versão 1.0.0-rc.1. Este repositório tem só o instalador. O pacote de tradução (uma pasta com `manifest.json` e arquivos `.vcdiff`) é separado e precisa vir de uma fonte autorizada. Leia o [aviso legal](../DISCLAIMER.md).

O instalador só mexe nos arquivos exatos que o manifesto lista, depois de conferir o SHA-256 de cada um. Ele não prova que a sua cópia do jogo é legítima.

## O que você precisa
- O jogo (`PCSG00272`) instalado no Vita3K, na versão exata do pacote.
- Python 3.9 ou mais novo. Pra janela, tkinter: `python3-tkinter` no Fedora, `python3-tk` no Debian e Ubuntu, e no Windows o instalador oficial do Python (deixe o "tcl/tk" marcado).
- Uns 3,5 GB livres na pasta do jogo e 3,1 GB onde ficar o backup (podem ser discos diferentes).
- O Vita3K fechado.

## Instalando o instalador
Com pip: `pip install "git+https://github.com/Jovinull/diabolik-lovers-ptbr.git"`. Isso cria os comandos `dlptbr-installer` e `dlptbr-installer-gui`.

Ou pelo zip portátil da [página de releases](https://github.com/Jovinull/diabolik-lovers-ptbr/releases): confira o `SHA256SUMS`, extraia e use os atalhos da pasta `launchers/` (`.sh` no Linux, `.bat` no Windows).

Pra ver se está tudo certo sem precisar do jogo, rode `dlptbr-installer demo`. Ele usa dados de mentira e termina com `RESULTADO: OK`.

## Pela janela
Rode `dlptbr-installer-gui`.
1. Se o pacote de tradução não estiver ao lado do programa, a janela pede a pasta dele.
2. O instalador procura o Vita3K. Se não achar, clique em "Escolher pasta" e aponte a pasta `PCSG00272` (a que tem `data/` dentro), normalmente `.../ux0/app/PCSG00272`.
3. A tabela mostra cada arquivo como original, traduzido, desconhecido ou ausente, e se existe backup conferido.
4. "Instalar tradução" copia e confere os originais antes de trocar qualquer coisa. Dá pra cancelar a qualquer momento: tudo volta.
5. "Restaurar original" devolve os arquivos usando o backup.
6. Se o computador desligou no meio, abra de novo e use "Recuperar operação interrompida".

Troféus são opcionais e vêm desmarcados. O arquivo de troféus traduzido não tem a assinatura da Sony. O Vita3K não confere, mas em Vita físico não testei: não marque se for usar em console.

## Pela linha de comando
```sh
dlptbr-installer find     --package <pacote>
dlptbr-installer status   --package <pacote> --game <pasta PCSG00272>
dlptbr-installer install  --package <pacote> --game <pasta PCSG00272> [--trophies]
dlptbr-installer restore  --package <pacote> --game <pasta PCSG00272>
dlptbr-installer recover  --package <pacote> --game <pasta PCSG00272>
```
Os nomes em português (`achar`, `instalar`, `restaurar`, `recuperar`, `--jogo`, `--pacote`, `--trofeus`) também funcionam. Outras opções: `--backup-dir`, `--restore-unknown`, `--delete-backup`, `--force-lock`, `--ignore-emulator`.

O backup fica por padrão em `~/.local/share/dlptbr-installer/backups` (Linux) ou `%LOCALAPPDATA%\dlptbr-installer\backups` (Windows).

Códigos de saída: 0 deu certo. 2 pacote ou pasta inválidos. 3 tem operação interrompida pendente (rode `recover`). 4 arquivo desconhecido ou sem backup (nada foi alterado). 5 outra instalação em andamento. 6 arquivo bloqueado ou emulador aberto. 7 sem espaço. 8 a verificação falhou (foi revertido). 9 a reversão falhou (rode `recover`). 10 erro de disco. 130 cancelado.

## Dúvidas comuns
- "Arquivo desconhecido": a pasta tem outra versão do jogo, outro patch ou um arquivo corrompido. Nada é alterado. Restaure o original do seu dump e tente de novo.
- "Tradução instalada sem backup": a tradução entrou por outro caminho. O instalador só restaura com backup que consegue conferir. Sem isso, reinstale o jogo original.
- Os saves nunca são tocados. Só os arquivos do manifesto são escritos.
- A janela não abre com `No module named tkinter`: instale o pacote tkinter do seu sistema ou use a linha de comando.
- Deu outro problema? Abra uma [issue](https://github.com/Jovinull/diabolik-lovers-ptbr/issues/new/choose) sem anexar nada do jogo.
