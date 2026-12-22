# How to use the installer

Version 1.0.0-rc.1. This repository only has the installer. The translation package (a folder with `manifest.json` and `.vcdiff` files) is separate and has to come from an authorized source. Read the [disclaimer](../DISCLAIMER.md).

The installer only touches the exact files the manifest lists, after checking each one's SHA-256. It does not prove your copy of the game is legitimate.

## What you need
- The game (`PCSG00272`) installed in Vita3K, in the exact version of the package.
- Python 3.9 or newer. For the window you need tkinter: `python3-tkinter` on Fedora, `python3-tk` on Debian and Ubuntu, and on Windows the official Python installer (keep "tcl/tk" ticked).
- About 3.5 GB free in the game folder and 3.1 GB where the backup goes (they can be different disks).
- Vita3K closed.

## Installing the installer
With pip: `pip install "git+https://github.com/Jovinull/diabolik-lovers-ptbr.git"`. This gives you the `dlptbr-installer` and `dlptbr-installer-gui` commands.

Or the portable zip from the [releases page](https://github.com/Jovinull/diabolik-lovers-ptbr/releases): check `SHA256SUMS`, extract it and use the shortcuts in `launchers/` (`.sh` on Linux, `.bat` on Windows).

To check everything works without the game, run `dlptbr-installer demo`. It uses fake data and ends with `RESULTADO: OK` (Portuguese for "result: OK").

## With the window
Run `dlptbr-installer-gui`. The interface is in Portuguese.
1. If the translation package is not next to the program, the window asks for its folder.
2. The installer looks for Vita3K. If it does not find it, click "Escolher pasta" (choose folder) and point to the `PCSG00272` folder (the one with `data/` inside), usually `.../ux0/app/PCSG00272`.
3. The table shows each file as original, traduzido (translated), desconhecido (unknown) or ausente (missing), and whether a verified backup exists.
4. "Instalar tradução" (install) copies and verifies the originals before changing anything. You can cancel at any time and everything is rolled back.
5. "Restaurar original" (restore) puts the files back from the backup.
6. If the computer shut down midway, open it again and use "Recuperar operação interrompida" (recover).

Trophies are optional and unchecked. The translated trophy file has no Sony signature. Vita3K does not check it, but I did not test on a physical Vita: leave it off for a console.

## From the command line
```sh
dlptbr-installer find     --package <package>
dlptbr-installer status   --package <package> --game <PCSG00272 folder>
dlptbr-installer install  --package <package> --game <PCSG00272 folder> [--trophies]
dlptbr-installer restore  --package <package> --game <PCSG00272 folder>
dlptbr-installer recover  --package <package> --game <PCSG00272 folder>
```
The Portuguese names (`achar`, `instalar`, `restaurar`, `recuperar`, `--jogo`, `--pacote`, `--trofeus`) work too. Other options: `--backup-dir`, `--restore-unknown`, `--delete-backup`, `--force-lock`, `--ignore-emulator`. Messages are printed in Portuguese.

The backup goes by default to `~/.local/share/dlptbr-installer/backups` (Linux) or `%LOCALAPPDATA%\dlptbr-installer\backups` (Windows).

Exit codes: 0 worked. 2 invalid package or folder. 3 an interrupted operation is pending (run `recover`). 4 unknown file or no verified backup (nothing was changed). 5 another installer is running. 6 locked file or emulator open. 7 no space. 8 verification failed (rolled back). 9 rollback failed (run `recover`). 10 disk error. 130 cancelled.

## Common questions
- "Unknown file": the folder has another game version, another patch or a corrupted file. Nothing is changed. Restore the original from your dump and try again.
- "Translation installed without a backup": the translation got there some other way. The installer only restores from a backup it can verify. Without one, reinstall the original game.
- Saves are never touched. Only the manifest files are written.
- The window does not open with `No module named tkinter`: install your system's tkinter package or use the command line.
- Another problem? Open an [issue](https://github.com/Jovinull/diabolik-lovers-ptbr/issues/new/choose) without attaching anything from the game.
