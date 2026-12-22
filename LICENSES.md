# Licenças / Licenses

## Português
O arquivo [LICENSE](LICENSE) (MIT, titular Jovinull) vale só para o código e a documentação originais deste repositório: `src/`, `tests/`, `launchers/`, `.github/`, `pyproject.toml`, os textos em `docs/` e na raiz e o banner `docs/assets/banner.svg`, que é arte original.

A MIT não cobre, e este repositório não dá direito nenhum sobre:
- o jogo DIABOLIK LOVERS LIMITED V EDITION e os arquivos, textos, imagens, áudio, vídeo, fontes e marcas dele;
- traduções feitas a partir do jogo, pacotes de patch, arquivos de diferença ou qualquer outro material derivado da obra;
- nomes e marcas dos titulares de direitos, usados só para identificar o jogo.

Nada disso faz parte deste repositório nem das releases. Veja também o [aviso legal](DISCLAIMER.md) e os [avisos de terceiros](THIRD_PARTY_NOTICES.md).

## English
[LICENSE](LICENSE) (MIT, holder Jovinull) covers only the original code and documentation in this repository: `src/`, `tests/`, `launchers/`, `.github/`, `pyproject.toml`, the texts in `docs/` and at the root, and the banner `docs/assets/banner.svg`, which is original art.

MIT does not cover, and this repository gives no rights over: the game and its files, text, images, audio, video, fonts and trademarks; translations made from the game, patch packages, diff files or any other material derived from the work; and the names and trademarks of rights holders, used only to identify the game. None of that is part of this repository or its releases.

## Dependências conferidas / Checked dependencies
O instalador não tem dependência de execução além da biblioteca padrão do Python (licença PSF). Nada de terceiros é distribuído aqui. The installer has no runtime dependency beyond the Python standard library (PSF license). Nothing from third parties is distributed here.

- setuptools, build e pytest: usados para construir e testar, licença MIT, não distribuídos.
- xdelta3: usado só em um teste opcional no Linux, não distribuído. A licença depende da versão (Apache-2.0 na 3.1.x, GPL-2.0 ou posterior na 3.0.x).
- GitHub Actions `actions/checkout` e `actions/setup-python`: usados na CI, licença MIT, não distribuídos.
- O decodificador VCDIFF (`src/dlptbr_installer/vcdiff.py`) foi escrito a partir da especificação pública RFC 3284, sem copiar código do xdelta.
