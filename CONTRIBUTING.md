# Como contribuir / Contributing

Valeu pelo interesse. / Thanks for your interest.

## O que não pode
Não mande, em issue, PR, anexo ou commit: arquivos do jogo, dumps, ROMs, firmware, chaves, saves, capturas de tela do jogo, roteiro ou texto do jogo, nem o pacote de tradução. O que vier assim será removido. / Do not post game files, dumps, ROMs, firmware, keys, saves, game screenshots, game script or text, or the translation package. It will be removed.

Contribuições de código entram sob a licença [MIT](LICENSE) do repositório. Mande só código seu, ou de licença compatível e com a atribuição certa. Não coloque segredos, dados pessoais nem caminhos com o seu nome de usuário em commits ou logs.

## Rodando local
```sh
git clone https://github.com/Jovinull/diabolik-lovers-ptbr.git
cd diabolik-lovers-ptbr
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[test]"
python -m pytest -q
python -m dlptbr_installer demo
```
Python 3.9 ou mais novo. O instalador não tem dependência de execução e eu quero que continue assim.

## Estrutura
```
src/dlptbr_installer/   core.py (motor), vcdiff.py (decodificador), vita3k.py, cli.py, gui.py, synthetic.py (dados de teste)
tests/                  testes com dados sintéticos
docs/                   uso, como o instalador funciona, modelos de pedido de autorização
launchers/              atalhos .sh e .bat do zip portátil
.github/                CI e modelos de issue
```

## Pull requests
- Mudança no motor (`core.py`) precisa de teste, de preferência de injeção de falha (`PTBR_FAULT`, veja `docs/INSTALLER.md`).
- Rode `python -m pytest -q` antes de abrir o PR. A CI roda em Linux e Windows, Python 3.9 a 3.13.
- Um PR por assunto, dizendo o que mudou e como você testou.
- Não diga que algo funciona em um ambiente que você não testou.

## Problemas na tradução
Use o modelo "Problema de tradução" nas issues. Diga só o lugar (rota, capítulo, cena) e explique o problema com as suas palavras, sem colar trechos longos do roteiro.
