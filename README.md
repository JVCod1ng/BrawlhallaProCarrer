<div align="center">

# 🏆 BPC — Esports Manager
### *Pro Brawlhalla Career*

Simulador desktop completo de carreira competitiva **"Be a Pro"** e gestão de Esports focado no cenário de **Brawlhalla** (1v1, 2v2 e 3v3 Crew Battle).  
Jogue suas partidas ao vivo com leitor nativo de `.replay` ou simule temporadas inteiras com estatísticas realistas até o **Valhallan**, o **Top 20 HLTV** e o título do **BCX**.

[![Latest Release](https://img.shields.io/github/v/release/JVCod1ng/BrawlhallaProCarrer?include_prereleases&style=for-the-badge&color=8b5cf6&label=Vers%C3%A3o)](https://github.com/JVCod1ng/BrawlhallaProCarrer/releases/latest)
[![Platform](https://img.shields.io/badge/Windows-App%20Desktop-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/JVCod1ng/BrawlhallaProCarrer/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React_19-TypeScript-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)

**[⬇️ Baixar Última Versão (Windows)](https://github.com/JVCod1ng/BrawlhallaProCarrer/releases/latest)**

</div>

---

## ✨ Principais Recursos

### 🌍 Mundo Vivo & Base Real (~45.000 Jogadores)
* **9 Servidores Oficiais:** BRZ, US-E, US-W, EU, SEA, AUS, JPN, SAF e MENA, com Overalls calibrados pelo PR 2026, ~2.250 duplas 2v2, Mains recentes e Maestria de Lendas (Nome Dourado no Nv. 100).
* **Longevidade & Eras:** Aposentadorias de veteranos, Hall da Fama (*Legends* 95+ OVR), surgimento de *newgens* por região, Roster Shuffle pós-BCX, fases de carreira (*Prime/Slump*) e Fator LAN.
* **Meta Sazonal Dinâmico:** Armas e lendas mudam de tier a cada reset e os NPCs adaptam seus mains conforme o meta.

### ⚔️ Circuito Competitivo & Ranked
* **Calendário Oficial Completo:** Community Cups, ORG Cups, Modos Especiais, Seasonals, Midseason LAN, **Brawl World Cup** (32 trios em modo Crew Battle / Sobrevivência) e **BCX World Championship** no formato real de 3 dias (Sexta Doubles, Sábado Singles, Domingo Finais).
* **Ranked 1v1 & 2v2:** Reset semestral automático com MD10, limite diário com botão **Spammar 10 / Spammar Ranked**, múltiplos parceiros 2v2 com ELO de dupla + ELO Individual 2v2, sistema de Revanche e Box Score detalhado (DMG, KOs, Quedas).
* **Top 20 Semestral (estilo HLTV):** Ranking ao vivo durante o split e premiação oficial com Top 20 jogadores, Revelação e Melhor Duo 2v2.

### 🎙️ Carreira, ORG & Criação de Conteúdo
* **Carreira Paralela de Conteúdo:** Cresça como Streamer/YouTuber com vídeos (AdSense), lives (views, subs e donates), servidor no Discord, upgrades de setup e patrocínios reais do cenário.
* **Rivalidades & Coletivas Pós-Camp:** Entrevistas de palco após Top 4, títulos ou vitórias sobre rivais, com escolhas de *Trash Talk* que impactam fanbase, reputação e histórico H2H.
* **Gestão de ORG Própria & Economia Viva:** Gerencie sede, staff, scouting, ROI, contratos e bootcamps internacionais — enquanto ORGs NPC também sobem de tier, montam supertimes ou encerram atividades.
* **Personalização Completa:** Seletor visual de Main/Counterpick, Sala de Troféus, Títulos Oficiais equipáveis, painel de Amigos estilo FACEIT e loja com **155+ skins** (incluindo todas as **12 Metadevs oficiais**).

### 🔌 Imersão & Integrações
* **Leitor Nativo de `.replay` + Report Manual:** Importação automática de partidas reais do Brawlhalla ou preenchimento manual completo de estatísticas.
* **Discord Rich Presence:** Exibe no seu perfil do Discord o status da carreira, rank/ELO, main e tela atual.
* **Integração com Google Gemini AI:** Contexto vivo da carreira e memória persistente nas interações com IA.

---

## 🚀 Como Baixar e Jogar (Windows)

1. Acesse a aba **[Releases](https://github.com/JVCod1ng/BrawlhallaProCarrer/releases/latest)** e baixe o arquivo `ProBrawlhallaCareer_Alpha.zip`.
2. **Extraia o `.zip`** para uma pasta normal no seu PC (não execute diretamente de dentro do WinRAR/ZIP).
3. Dê duplo clique em **`ProBrawlhallaCareer.exe`** — o jogo abre em janela própria dedicada.
   > **Nota sobre o Windows SmartScreen:** Por ser um projeto independente ainda sem certificado pago de assinatura, o Windows pode exibir a tela azul *"O Windows protegeu o computador"*. Basta clicar em **Mais informações** → **Executar assim mesmo**.
4. **Atualizações sem perder seus saves:** Na tela inicial do jogo, clique em **Verificar Atualizações → Atualizar Agora**. O auto-updater faz backup automático em `data/backups/` e preserva o seu `data/valhalla_career.db`.

---

## 🛠️ Rodar a partir do Código-Fonte (Dev)

```bash
# Iniciar em modo desenvolvimento
start.bat        # ou .\start.ps1 no PowerShell

# Gerar nova build .exe + .zip em release/
build_alpha.bat
