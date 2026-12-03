# Regras de Negócio — Pro Brawlhalla Career

Este arquivo define regras permanentes do projeto que devem ser seguidas em todas as alterações e publicações de versão.

## 1. Regras de Versionamento

Formato padrão: `MAJOR.MINOR.PATCH` (com sufixo `-alpha` ou `-beta` enquanto estiver em `0.x.x`).

- **`0.x.x` (`0.`)** — Versão **Alpha / Beta** (ex.: `0.12.0-alpha`, `0.12.1-alpha`, `0.13.0-alpha`). Só avança para `1.0.0` quando o projeto sair oficialmente de Alpha/Beta.
- **`x.+1.0` (`x.1.`)** — **Mudança de Features** do projeto (adição, remoção ou modificação de funcionalidades). Ao incrementar o segundo dígito, o terceiro volta para `0` (ex.: `0.12.1-alpha` → `0.13.0-alpha`). Se o release combinar features e correções de bugs, incrementar o dígito de feature (`x.+1.0`).
- **`x.x.+1` (`x.x.1`)** — **Correção de Bugs** apenas. Incrementa somente o último dígito (ex.: `0.12.0-alpha` → `0.12.1-alpha`).

Antes de publicar um release, manter a versão sincronizada em:
- `backend/app/version.py` (`APP_VERSION`)
- Tag Git (`v<APP_VERSION>`)
- GitHub Release (`JVCod1ng/BrawlhallaProCarrer`) com o pacote `release/ProBrawlhallaCareer_Alpha.zip` anexado (gerado por `python build_alpha.py`).

## 2. Notas de Release (GitHub Releases)

As notas do release são exibidas diretamente na caixa compacta de atualização dentro do jogo (`CareerSelectPage.tsx`). Por isso:

- Escrever **apenas informações básicas, curtas e simplificadas**.
- **Não** incluir tutoriais de instalação ("Como Jogar", "Como Atualizar", SmartScreen), listas de arquivos internos, detalhes técnicos extensos ou textos longos.
- Incluir apenas as seções aplicáveis ao release (`### Correções de Bugs`, `### Novas Features Adicionadas` e/ou `### Mudanças`), com tópicos curtos de 1 linha.
- Ao publicar via `gh release create`, passar as notas por arquivo UTF-8 (`--notes-file`) para preservar acentuação e formatação no Windows/PowerShell.

Modelo base:

```markdown
## Pro Brawlhalla Career — vX.Y.Z-alpha

### Correções de Bugs
- Descrição curta e direta da correção

### Novas Features Adicionadas
- Descrição curta e direta da feature
```

## 3. Regras Gerais do Projeto

- **Idioma:** interface do jogo e mensagens em Português do Brasil (PT-BR).
- **Preservação de Saves:** nunca apagar ou corromper `data/valhalla_career.db`. Qualquer alteração de schema (tabelas, colunas ou índices em tabelas existentes) deve rodar de forma retrocompatível em `_run_migrations` (`backend/app/database.py`).
- **Nomenclatura de Campeonatos:** nunca usar `"Open Cup"` no nome de torneios.
- **ELO Individual 2v2:** usado internamente para matchmaking 2v2 e exibido ao jogador somente no pós-partida.
- **Títulos Oficiais:** apenas campeonatos oficiais (Seasonals, Midseason e BCX) concedem títulos oficiais equipáveis no perfil.
