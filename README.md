# MCP_MT5 — Robô Swing Trade B3 (Genial MT5) & Ecossistema Multi-IA

Repositório completo do robô quantitativo de Swing Trade na B3 integrado ao **MetaTrader 5 da Genial Investimentos** (API Python nativa + Servidor MCP local) e padronizado para operação assistida por **qualquer motor de IA** (T3 Code, Claude, Codex/GPT, Gemini, Antigravity, Grok, Cursor, Copilot, OpenCode).

> **Vai rodar em outra máquina?** Siga o guia passo a passo em **[GUIA_MIGRACAO_NOVA_MAQUINA.md](GUIA_MIGRACAO_NOVA_MAQUINA.md)**.

---

## Estratégia Ativa em Produção (`CHAMPION_TM_VOL_2TIER_LFTB11`)

Validada em [`research/solucao_gestao_risco_20261229/README.md`](research/solucao_gestao_risco_20261229/README.md) (2021–2026, BOVA11): **`+146,3%`** (CDI 85% líq.) / **`+169,1%`** (CDI 100%), pior queda **`-11,6%`**, **Placebo p97–p98 (>95%)**, **81/81 (100%)** variações vizinhas acima do CDI, e **`+118,8%`** sob estresse de custos 2×/3×.

1. **Tática por Mercado (`CAX` na SMA50):**
   - **Alta (`C`):** continuação em ações líderes (saída por trailing -4%, 12 pregões ou stop -8%).
   - **Neutro (`A`):** reversão à média IFR(2) < 25 acima da SMA20 e RS60 > 0 (saída > SMA5, 5 pregões ou stop -8%).
   - **Baixa (`X`):** modo defesa — sem novas compras de ações, caixa rendendo CDI em **`LFTB11`**.
2. **Dimensionamento por Volatilidade + Diversificação:** risco alvo 1,0%/dia por ativo (`vol20`), redutor pela volatilidade do índice (`1,2%/vol20`, piso 30%) e bloqueio de 2 posições simultâneas no mesmo setor ou com correlação 60d ≥ 0,70.
3. **Freio em 2 Andares com Treino Virtual:** `-6%` reduz exposição para `0,5×`; `-10%` pausa compras reais mantendo acompanhamento virtual para retomada progressiva (`0,5× → 1,0×`), eliminando a paralisação permanente.
4. **Estacionamento Automático de Caixa em `LFTB11`:** ETF de Tesouro Selic com IR fixo de 15% na fonte, sem IOF, lote mínimo 1 cota e spread ~0,008%. Resgate automático parcial/total às 10h02 antes de comprar ações.
5. **Estratégia Anterior (`legacy`) em PAPER paralelo:** IFR2 puro + trava fixa 6%/10%, bloqueada para LIVE e acompanhada lado a lado em `state/swing_mt5_legacy_paper.json`.

---

## Principais Arquivos

| Componente | Arquivo | Função |
|---|---|---|
| **Guia de Migração** | [`GUIA_MIGRACAO_NOVA_MAQUINA.md`](GUIA_MIGRACAO_NOVA_MAQUINA.md) | Passo a passo completo para rodar em outro PC com T3 Code / qualquer IA |
| **Conexão MCP MT5** | [`tools/README_MT5_MCP.md`](tools/README_MT5_MCP.md) + [`.mcp.example.json`](.mcp.example.json) + [`tools/mt5mcp.py`](tools/mt5mcp.py) | Configuração e teste do Servidor MCP do MT5/MetaEditor |
| **Ponte Python MT5** | [`tools/mt5_broker.py`](tools/mt5_broker.py) | Conexão IPC nativa, travas de segurança, `order_check`, envio e fechamento parcial |
| **Motor Campeão** | [`tools/swing_champion_engine.py`](tools/swing_champion_engine.py) | Regime CAX, volatilidade, correlação, freio 2 andares, feriados B3 |
| **Robô Autônomo** | [`tools/swing_mt5_bot.py`](tools/swing_mt5_bot.py) | CLI `scan`, `execute`, `status`, `report` (`--strategy champion\|legacy`) |
| **Placar por Cotas** | [`tools/placar_carteira.py`](tools/placar_carteira.py) | Comparativo ao vivo: Nova LIVE vs. Antiga PAPER vs. CDI líq. vs. IBOV vs. IPCA |
| **Gráfico Padrão** | [`tools/ilustrar_champion_live.py`](tools/ilustrar_champion_live.py) | Gráfico 3 painéis (candles BOVA11, exemplo didático c/ stop e placar em linhas) |
| **Agendamento Windows** | [`tools/setup_genial_swing_schedule.ps1`](tools/setup_genial_swing_schedule.ps1) | Instala/verifica/remove as 4 tarefas silenciosas (`pythonw.exe`) |
| **Memória Multi-IA** | [`AGENTS.md`](AGENTS.md), [`memory/bastao.md`](memory/bastao.md), [`memory/aprendizados.md`](memory/aprendizados.md) | Passagem de bastão e aprendizados para qualquer IA |
| **Skills Padronizadas** | `.agents/skills/` (espelhadas em `.claude/skills/` e `skills/`) | `algo-trading`, `registrar`, `mql5-b3-quant-tester`, `b3-swing-*`, etc. |

---

## Comandos Rápidos

```powershell
# Instalar dependências
pip install -r requirements.txt

# Verificar conexão MT5 e estado do robô (somente leitura)
python tools/swing_mt5_bot.py status
python tools/mt5mcp.py

# Ver placar comparativo e gerar gráfico padrão
python tools/placar_carteira.py
python tools/ilustrar_champion_live.py reports/champion_live.png

# Registrar novo aporte (por cotas)
python tools/placar_carteira.py --aporte 1000.00
```

> **Segurança:** Credenciais e tokens locais (`.mcp.json`, `.agents/mcp_config.json`, `state/secrets/`) estão bloqueados no `.gitignore` e nunca são enviados ao GitHub. O modo padrão do robô é PAPER (`dry_run=True`); ordens reais exigem `--live` + `GENIAL_LIVE_AUTHORIZED=1`.
