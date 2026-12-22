# Segurança / Security policy

Vale para a release mais recente. / Applies to the latest release.

Para vulnerabilidade, não abra issue pública. Use o relato privado do GitHub: na aba Security deste repositório, clique em "Report a vulnerability". / For vulnerabilities, do not open a public issue. Use GitHub's private reporting: Security tab, "Report a vulnerability".

Exemplos que interessam: o instalador escrever fora da pasta do jogo, seguir um manifesto com caminho malicioso, aceitar um delta que gere um arquivo diferente do declarado, sobrescrever dado do usuário sem avisar, perder o backup.

Eu respondo em alguns dias. É um projeto pessoal, sem prazo contratual. / I reply within a few days. This is a personal project with no contractual deadline.

Como o instalador se protege: valida o manifesto (caminhos relativos sem `..`, nomes de delta simples, SHA-256 de cada arquivo e de cada delta), só escreve nos arquivos listados no manifesto dentro da pasta do jogo, usa arquivos temporários e troca atômica, e não baixa nem executa nada de fora.

Pedidos de titulares de direitos estão no [aviso legal](DISCLAIMER.md).
