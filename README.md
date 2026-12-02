# Pro Brawlhalla Career (v0.11.1-alpha)

Simulador local de carreira competitiva **"Be a Pro"** de **Brawlhalla Esports (1v1 e 2v2)** — jogue suas partidas ao vivo no Brawlhalla (com leitor nativo de `.replay` ou report manual completo) ou simule com estatísticas realistas para subir até o Valhallan e o BCX!

## Download Rápido (Versão `.exe` Standalone para Windows)

1. Baixe o arquivo **`ProBrawlhallaCareer_Alpha.zip`** na aba **[Releases](https://github.com/JVCod1ng/BrawlhallaProCarrer/releases)**.
2. **Extraia o `.zip`** para uma pasta normal no seu PC (não rode de dentro do WinRAR/ZIP).
3. Dê duplo clique em **`ProBrawlhallaCareer.exe`** — o jogo abre em `http://127.0.0.1:8000`.
4. **Atualizações sem perder seus saves:** na tela inicial do jogo, clique em **Verificar Atualizações → Atualizar Agora**. O atualizador cria backup automático em `data/backups/` e substitui apenas o executável, mantendo seu `data/valhalla_career.db` 100% intacto!

## Rodar a partir do Código-Fonte (Dev)

1. Dê duplo clique em **`start.bat`** (ou execute `.\start.ps1` no PowerShell).
2. Para gerar uma nova build `.exe` + `.zip` em `release/`: execute **`build_alpha.bat`**.

---

## Principais Recursos

- **Base Mundial Real (~45.000 Jogadores + ~2.250 Duplas 2v2):** 9 servidores oficiais (`BRZ`, `US-E`, `US-W`, `EU`, `SEA`, `AUS`, `JPN`, `SAF`, `MENA`), Overalls calibrados pelo PR 2026, Mains recentes e Níveis reais de Lendas (Nome Dourado no Nv. 100!).
- **Calendário Diário Real & Circuito Completo:** Community Cups, ORG Cups, Modos Especiais (Kung Foot, Brawlball, Triples, Crew Battle), Seasonals, Midseason LAN e BCX World Championship (até 1024 players / 2048 em 2v2 com Double Elimination + Bracket Reset).
- **Ranked 1v1 & 2v2 Completo:**
  - Reset Semestral automático (Pós-Midseason e Pós-BCX) com perda de ~60% do ELO + nova MD10 (1v1 e 2v2).
  - Limite diário de 20 jogos + botão **Spammar Ranked** com resumo em lista (`DMG`, `KOs`, variação de ELO).
  - Múltiplos parceiros na Ranked 2v2 com ELOs separados, MD10 real a partir do 1500 e **ELO Individual 2v2** (matchmaking pela média da dupla, exibido apenas no pós-partida).
  - Sistema de **Revanche**, **Meta de Armas 2v2 (Brawlchemist)**, **Treino de Comp** e **Legend XP**.
- **Perfis Completos (Você + todos os NPCs), Troféus, Títulos Oficiais & Amigos (FACEIT):**
  - Sala de Troféus, **Títulos Oficiais do Circuito** (equipáveis no seu perfil!) e painel de **Amigos Online/Offline** com bônus de sinergia e convites 2v2.
- **Gestão Completa de ORG Própria (`ORGs Increased`):** Sede, Staff, Marketing, Scouting, ROI por jogador, Metas, Renovações, Inscrição em Camps, Pedidos de Main, Duplas em Teste e Bootcamps internacionais.
- **Leitor Nativo de `.replay` + Report Manual Completo:** Report automático via SSE ou preenchimento manual de Vencedor, Mapa, Stocks, Duração, Lendas, DMG Dado/Sofrido, KOs e Quedas.

## Stack Técnica

- **Backend:** Python 3.14, FastAPI, SQLite (WAL), parser binário nativo de `.replay`, watchdog, PyInstaller.
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, Lucide Icons.
