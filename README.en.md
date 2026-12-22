<p align="center"><img src="docs/assets/banner.svg" alt="Diabolik Lovers PT-BR" width="100%"></p>

<p align="center">
  <a href="https://github.com/Jovinull/diabolik-lovers-ptbr/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Jovinull/diabolik-lovers-ptbr/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/github/license/Jovinull/diabolik-lovers-ptbr"></a>
  <a href="https://github.com/Jovinull/diabolik-lovers-ptbr/releases"><img alt="Release" src="https://img.shields.io/github/v/release/Jovinull/diabolik-lovers-ptbr?include_prereleases&label=release"></a>
</p>

# Diabolik Lovers PT-BR

A Brazilian Portuguese translation of **DIABOLIK LOVERS LIMITED V EDITION** (PS Vita, `PCSG00272`), and the installer that applies it to your game without you having to worry about breaking anything.

[Versão em português](README.md)

This is a fan project with no connection to Rejet, Idea Factory, Otomate or Sony. This repository only has the installer, its tests and the documentation. The game, its files and the translation package are not here. More in the [disclaimer](DISCLAIMER.md).

## Why this exists

I made this for my girlfriend. She wanted to play Diabolik Lovers, which only exists in Japanese, and I wanted her to play it start to finish understanding every line. So I put together the translation of the whole game (text, choices, menus, images with text) and built an installer so she would not have to touch game files by hand.

The conversation went roughly like this (illustrative, just for the mood):

> Me: Done, it's installed. Open it.
> Her: Already? What if I break the game?
> Me: You won't. It makes a backup first, checks everything, and undoes itself if something goes wrong.
> Her: What if the power goes out halfway?
> Me: There's a recover button. Open it again and it fixes things.
> Her: Okay then, let me play.

If you want to do this for someone too, a girlfriend, a boyfriend, a friend, a sibling, that is the whole point of the project. Translating a game for someone you care about is one of the best things you can do with a free weekend and a bit of stubbornness. The installer is open source and meant to work with other patch packages: if you have a game, a manifest and the diff files, it handles the boring and risky part. And if more people do this for the ones they love, we all end up with more games in our own language.

## Where the translation is

The translation has 26,283 text units, made from the Japanese and reviewed by me. It is **not** in this repository or in the release, and it has no release date: distributing it depends on permission from the rights holders, and I do not want to do that the wrong way. What is here is the tool. If the package can be distributed someday, it will be announced here.

## What the installer does

- Checks the SHA-256 of every file and only touches the exact game version the package describes.
- Backs up the originals and verifies the backup before changing anything.
- Replaces one file at a time and undoes everything by itself if something fails: error, Ctrl+C or cancel.
- If the computer dies midway, `recover` goes back to the original or finishes the restore.
- Restore never overwrites an unknown file without your permission (and keeps a copy first), and only restores from a verified backup.
- Warns when the translation is already installed without a backup, when an install was left half done, when there is not enough space, when a file is locked and when Vita3K is open.
- Has a window (in Portuguese) and a command line. Finds Vita3K by itself, or you pick the folder.
- Needs no xdelta and no libraries, just Python. The patch decoder (VCDIFF, RFC 3284) is the project's own.
- Trophies are optional and unchecked. The translated trophy file has no Sony signature. Vita3K does not care, but I did not test on a real Vita, so leave it off for a console.

## Requirements

- Python 3.9 or newer, with tkinter if you want the window (Linux: `python3-tk` or `python3-tkinter`; Windows: the official Python installer includes it).
- Your own copy of the game, installed in Vita3K, in the exact version of the package.
- The translation package (a folder with `manifest.json` and `.vcdiff` files), from an authorized source. Without it only the demo below runs.
- About 3.5 GB free in the game folder and 3.1 GB for the backup. Close Vita3K first.

I tested on Windows and Linux. Vita3K is what I use. I did not test on a physical Vita. CI runs the tests with fake data on Linux and Windows, Python 3.9 to 3.13.

## Installing the installer

```sh
pip install "git+https://github.com/Jovinull/diabolik-lovers-ptbr.git"
```

Or download the portable zip from the [releases page](https://github.com/Jovinull/diabolik-lovers-ptbr/releases), check `SHA256SUMS` and use the shortcuts in the `launchers/` folder.

## Using it

With the window:

```sh
dlptbr-installer-gui
```

It asks for the package folder, looks for Vita3K, shows the state of each file and has install, restore and recover buttons. The interface is in Portuguese.

From the command line:

```sh
dlptbr-installer find     --package ./package
dlptbr-installer status   --package ./package --game <PCSG00272 folder>
dlptbr-installer install  --package ./package --game <PCSG00272 folder> [--trophies]
dlptbr-installer restore  --package ./package --game <PCSG00272 folder>
dlptbr-installer recover  --package ./package --game <PCSG00272 folder>
```

The game folder is the one with a `data/` folder inside, usually `.../ux0/app/PCSG00272`. More in [docs/USAGE.en.md](docs/USAGE.en.md). Installer messages are in Portuguese.

### Try it without the game

```sh
dlptbr-installer demo
```

It creates a fake game (random bytes), installs a fake patch, restores it and checks that everything came back identical. It is a way to see that Python and the installer work on your machine.

## Backup

The backup lives outside the game folder: `~/.local/share/dlptbr-installer/backups` on Linux and `%LOCALAPPDATA%\dlptbr-installer\backups` on Windows, or wherever you point `--backup-dir`. Do not delete it if you want to be able to go back to the original. Your saves are never touched.

## Limitations

It only works with the exact game version the package describes. Anything else is refused and nothing changes. Videos, the manual and the `eboot` stay in Japanese. I did not test Flatpak or portable Vita3K (picking the folder by hand works).

## Documentation

[Usage](docs/USAGE.en.md), [Uso (PT-BR)](docs/USO.pt-BR.md), [how the installer works inside](docs/INSTALLER.md), [authorization request templates](docs/authorization-requests/README.md), [changelog](CHANGELOG.md), [contributing](CONTRIBUTING.md), [security](SECURITY.md). Bugs and questions: [issues](https://github.com/Jovinull/diabolik-lovers-ptbr/issues).

## License and credits

The code and documentation are MIT ([LICENSE](LICENSE)). The license only covers what is in this repository, not the game, not the translation, not trademarks: see [LICENSES.md](LICENSES.md). Credits are in [CREDITS.md](CREDITS.md), including Otogetranslations, the indirect English source for 396 menu choices. Third-party notices in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
