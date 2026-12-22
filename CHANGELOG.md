# Changelog

Formato baseado no [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), com versionamento semântico.

## 1.0.0-rc.1 (2026-12-22, pré-lançamento)
Primeira publicação do instalador e das ferramentas públicas. Não inclui a tradução nem patches.

Adicionado:
- Instalador com janela em português e linha de comando: estados por SHA-256, backup conferido antes de qualquer troca, diário e trava, reversão automática, comando `recover`, restauração que nunca sobrescreve arquivo desconhecido sem autorização.
- Detecção de tradução instalada sem backup, instalação pela metade, duas instalações ao mesmo tempo, falta de espaço, arquivo bloqueado ou aberto e Vita3K em execução.
- Decodificador VCDIFF (RFC 3284) próprio, sem xdelta e sem dependências.
- Detecção do Vita3K e escolha manual da pasta.
- Troféus opcionais, com aviso sobre Vita físico.
- Comando `demo`, que testa tudo com dados de mentira, e nomes de comandos e opções em inglês e em português.
- Testes (unidade, integração e injeção de falhas), CI em Linux e Windows, pacote Python, atalhos, modelos de issue e documentação em português e inglês.
