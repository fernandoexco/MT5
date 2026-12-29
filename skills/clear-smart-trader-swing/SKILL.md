---
name: clear-smart-trader-swing
description: Opera e valida a estrategia institucional de Swing Trade IFR2 Hibrido na Clear Smart Trader API (devs.clear.com.br) para bancas a partir de R$ 500,00 sem risco de zeragem compulsoria intradiaria. Cobre autenticacao OAuth2/JWT, roteamento automatico fracionario B3 (*F isento de IR < R$ 20k/mes) + BDRs/ETFs unitarios, reconciliacao SQLite pos-timeout, sincronizacao historica D1 via MT5 MCP e execucao autonoma em 2 estagios (16:50 close-scan + 10:02 open-exec). Use ao operar Swing Trade via REST na Clear, sincronizar backtests D1 via MT5 MCP ou gerenciar a carteira CORE_HIBRIDO_500 / FRACIONARIO_B3.
---

# Clear Smart Trader API — Swing Trade Institucional (R$ 500+)

## Visão Geral e Segregação de Canais na Clear
Na Clear Corretora, o terminal **MetaTrader 5** é restrito por política institucional a **Day Trade** (risco de zeragem de mesa às 16:45 com taxa mínima de R$ 50/ordem). Para **Swing Trade** automatizado (custódia de múltiplos pregões com 100% de saldo à vista e corretagem zero), utilize exclusivamente esta skill e o conector REST/OpenAPI da **Smart Trader API** (`https://devs.clear.com.br/index.html`).

Desempenho validado sobre dados reais `D1` via MT5 MCP (`2021-11-25` a `2026-11-25`, base R$ 498,95, descontando emolumentos B3 de `0,05%`, 1 tick de *slippage* e IRPF de 15% em BDRs/ETFs):
- **`CORE_HIBRIDO_500`:** **+38,82% líquido de IR em 1 ano** (DD `-4,67%`, CI95 `[+R$ 0,79 ; +R$ 4,32]`), **+70,10% em 3 anos** e **+92,14% em 5 anos** (superando CDI Bruto `+82,28%`, CDI Líquido `+69,94%`, IBOV `+63,06%` e IPCA `+28,53%`).
- **`FRACIONARIO_B3` (`*F`):** **+31,59% em 1 ano** (Profit Factor **4,02**, DD `-3,81%`, **DARF R$ 0,00** por isenção de vendas < R$ 20 mil/mês).

---

## 1. Regras Quantitativas e Microestruturais

1. **Condições Causais de Entrada (Avaliadas após fechamento de $D-1$, usando apenas barras `D1` encerradas):**
   - Tendência Primária: $\text{Close}_{D-1} > \text{SMA}(20)_{D-1}$
   - Força Relativa 60d vs IBOV: $RS_{60} = (\frac{C_{t-1}}{C_{t-61}} - 1) - (\frac{\text{IBOV}_{t-1}}{\text{IBOV}_{t-61}} - 1) > 0$
   - Sobrevenda Extrema (Wilder): $\text{IFR}(2)_{D-1} < 25$
   - Desempate Fiscal: priorizar menor `IFR(2)` com bônus de `-1,5` ponto para ações brasileiras à vista (isentas de IRPF até R$ 20 mil/mês).
2. **Proteções de Execução na Abertura ($D_0$ às `10:02 BRT`, pós-leilão):**
   - Modalidade estrita: `modality="SWING_TRADE"` (o cliente bloqueia `DAY_TRADE` via `ModalityViolationError`).
   - Ordem `LIMIT` controlada: `Ask + R$ 0,01` na compra e `Bid - R$ 0,01` na venda (`timeInForce="DAY"`).
   - **Guarda de Gap:** abortar compra se $\text{Open}_{D_0} / \text{Close}_{D-1} - 1 < -4,0\%$.
   - **Guarda de Spread:** abortar compra se $(\text{Ask} - \text{Bid}) / \text{Ask} > 0,35\%$.
   - **Roteamento de Sufixo B3:** ações ON/PN com lote `1..99` recebem sufixo `F` automaticamente (`PETR4` &rarr; `PETR4F`); lotes múltiplos de `100` usam ticker integral; BDRs (`*34`) e ETFs (`*11`) nunca recebem `F`.
3. **Regras de Saída (Executadas na abertura de $D_0$ antes de novas compras):**
   - Saída Técnica: $\text{Close}_{D-1} > \text{SMA}(5)_{D-1}$
   - Stop Temporal (*Time Stop*): `holding_days >= 5` pregões úteis
   - *Disaster Stop* Causal: queda $\le -8,0\%$ no fechamento de $D-1$ em relação ao preço de entrada
4. **Dimensionamento Half-Kelly e Governança High-Water Mark:**
   - Capacidade máxima: `2` posições simultâneas (`47,5%` do patrimônio líquido por slot).
   - Drawdown sobre HWM $\ge 6\%$: corta lote pela metade (`23,75%`). Drawdown $\ge 10\%$: bloqueia novas compras (*circuit breaker*).

---

## 2. Comandos Operacionais Padronizados

1. **Sincronizar candles `D1` encerrados via MT5 MCP + séries BCB (CDI/IPCA):**
   ```powershell
   python tools/sync_mt5_mcp_swing.py
   ```
2. **Executar bateria de testes unitários e reconciliação SQLite (obrigatório antes de mudanças):**
   ```powershell
   python tools/test_clear_smart_trader.py
   ```
3. **Gerar manifesto assinado de fim de dia (`16:50` / `17:15 BRT` — Modo `PAPER` seguro por padrão):**
   ```powershell
   python tools/swing_smart_trader_engine.py --mode close-scan --universe CORE_HIBRIDO_500
   ```
4. **Executar sessão de abertura (`10:02 BRT` — lê `state/swing_manifest.json` e valida SHA-256):**
   ```powershell
   python tools/swing_smart_trader_engine.py --mode open-exec --universe CORE_HIBRIDO_500
   ```
5. **Rodar validação multi-horizonte (`1A, 2A, 3A, 5A`) e atualizar gráfico comparativo:**
   ```powershell
   python tools/swing_smart_trader_engine.py --mode mt5-multihorizon
   python tools/build_smart_trader_chart.py
   ```

---

## 3. Regras Inegociáveis de Segurança e Reconciliação
- **Proibição de Modo `LIVE` sem Dupla Trava:** Jamais envie ordens reais sem apresentação prévia ao usuário e autorização explícita (`--live` + variável `CLEAR_LIVE_AUTHORIZED=1`).
- **Segredos Fora do Código:** `CLEAR_API_CLIENT_ID`, `CLEAR_API_CLIENT_SECRET` e `CLEAR_SUBSCRIPTION_KEY` devem residir apenas em variáveis de ambiente seguras do sistema.
- **Reconciliação Obrigatória Pós-Timeout:** Se `POST /v1/orders` sofrer timeout de rede, nunca reenvie cegamente; execute `reconcile_unknown_orders()` (`GET /v1/orders?clientOrderId=...`). Enquanto restar qualquer intenção em estado `UNKNOWN` no SQLite (`state/smart_trader_ledger.sqlite3`), novas compras permanecem bloqueadas.
