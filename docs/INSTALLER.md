# Como o instalador funciona por dentro

Código em `src/dlptbr_installer/`: `core.py` (o motor), `vcdiff.py` (decodificador), `vita3k.py` (detecção), `cli.py`, `gui.py` e `synthetic.py` (dados de teste). Só biblioteca padrão. As mensagens são em português e os comandos têm nomes em inglês também.

## Estados
Cada arquivo do manifesto é classificado pelo SHA-256 (o tamanho vem antes, só como atalho): `original`, `patched`, `unknown` ou `missing`.

- `unknown` bloqueia a instalação.
- A restauração só mexe em `unknown` com `--restaurar-desconhecido`, e antes copia o arquivo para `<backup>/quarentena/<hora>/`.
- Um arquivo `patched` sem backup conferido não pode ser restaurado por este programa. O `status` avisa.

## Instalar
1. Confere o pacote: manifesto versão 2, caminhos seguros, SHA-256 de cada delta.
2. Pega a trava (`.ptbr.lock`, criada com O_EXCL). Trava de um processo morto na mesma máquina é assumida. Qualquer outra é recusada.
3. Recusa se existir diário de uma operação interrompida (rode `recuperar`).
4. Olha os estados. Tudo original: segue. Já traduzido: pula (com aviso se não houver backup). Desconhecido ou ausente: recusa e não toca em nada.
5. Pré-checagens: emulador aberto, arquivos graváveis e não abertos por outro processo (varredura de `/proc` no Linux), espaço livre no disco do jogo e no do backup (mais 64 MiB de folga).
6. Backup: copia para `*.ptbr-new`, dá fsync, confere o hash de novo e renomeia. O `backup.json` registra.
7. Grava o diário. Para cada arquivo, decodifica o delta em `*.ptbr-new` (o hash é calculado enquanto escreve, com fsync). Quando todos estão prontos, troca um por um com `os.replace`, atualizando o diário a cada troca. No fim, confere o hash de todos os destinos.
8. Qualquer exceção (inclusive KeyboardInterrupt e cancelar) apaga os temporários e restaura do backup conferido tudo que foi tocado. Se a própria reversão não terminar, o diário fica e o código de saída 9 avisa.

## Restaurar
Exige backup conferido de todos os arquivos a restaurar (checado antes da primeira troca). Copia o backup para `*.ptbr-new`, confere e troca. Restauração interrompida pode ser repetida sem problema: o `recuperar` termina o serviço.

## Recuperar
Diário de instalação: volta os arquivos listados ao original. Diário de restauração: termina de restaurar. Temporários esquecidos são apagados. Se o diário não puder ser lido, a recuperação confere todos os arquivos do manifesto.

## Formato do delta
VCDIFF (RFC 3284) gerado com `xdelta3 -e -S none`, sem compressão secundária. O xdelta3 só é necessário para quem cria um pacote, nunca para quem instala. O `vcdiff.py` aceita a tabela de códigos padrão, janelas de origem, o cabeçalho de aplicação do xdelta3 e o checksum Adler-32. Recusa compressão secundária, tabelas customizadas e janelas de destino, com mensagem clara.

## Injeção de falhas nos testes
`PTBR_FAULT=<ponto>[:raise|exit|enospc|interrupt]`, uma vez só. Pontos: `after_backup`, `decode`, `copy_verify`, `before_commit`, `after_first_replace`, `before_verify`. O `exit` é um `os._exit` (queda brusca) em um subprocesso, seguido de `recuperar`. Veja `tests/test_installer_faults.py`.

## Plataformas
Linux e Windows: testes sintéticos na CI (Python 3.9 a 3.13) e execuções manuais do mantenedor nos dois. O código evita chamadas só de POSIX no Windows (sem `os.kill` para sondar processo, verificação por `ctypes`, sem fsync de diretório). macOS não foi considerado.
