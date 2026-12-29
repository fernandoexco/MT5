# Solução Validada de Gestão de Risco + Caixa Remunerado (29/12/2026)

**Conclusão:** A combinação **Tática por Mercado (`TM = CAX`) + Dimensionamento por Volatilidade (ativo + mercado) + Diversificação de correlação/setor + Freio em 2 Andares com Treino Virtual + Remuneração do Caixa no CDI** resolve a paralisação permanente, reduz o drawdown máximo pela metade em relação à operação livre, sobrevive a estresse extremo de custos (taxas 2× e derrapagem 3×) e supera tanto o CDI quanto o IBOV e o tamanho fixo de 65% em praticamente todos os cenários e janelas de entrada (2021–2025).

## Arquitetura da Solução (4 Pilares)

1. **Tática por Mercado (`TM = CAX`):**
   - Mercado em alta (`BOVA11 > SMA50` ascendente): estratégia de continuação (`C`).
   - Mercado neutro: reversão à média (`A` = IFR2).
   - Mercado em baixa (`BOVA11 < SMA50` descendente): caixa (`X`, rendendo CDI).
2. **Dimensionamento por Volatilidade + Diversificação:**
   - Risco alvo por ativo: `1,0%/dia` (`w = min(47,5%, 1,0% / vol20_ativo)`).
   - Fator de volatilidade do mercado: `min(1,0, max(0,30, 1,2% / vol20_mercado))`.
   - Diversificação: proíbe duas posições simultâneas no mesmo setor ou com correlação 60d ≥ 0,70.
3. **Freio em 2 Andares com Treino Virtual ("Banco de Reservas"):**
   - **Andar 1 (alerta):** drawdown ≥ 6% reduz o tamanho pela metade (`0,5×`).
   - **Andar 2 (pausa temporária):** drawdown ≥ 10% pausa entradas em dinheiro real (`0×`, caixa 100% no CDI), mantendo a carteira virtual sem trava rodando em paralelo.
   - **Retomada objetiva:** quando a carteira virtual prova recuperação (alta nas janelas de 42 e 21 pregões + média positiva nos últimos 3 trades virtuais), o robô volta em modo sonda (`0,5×`) e retorna a `1,0×` após recuperar +2,5% ou reduzir o DD abaixo de 6%.
4. **Remuneração do Caixa Parado (CDI):**
   - Como o swing trade fica ~65–70% do tempo líquido, remunerar o caixa em Tesouro Selic / CDB de liquidez diária elimina a desvantagem estrutural frente ao CDI. Testado em **0% (ação pura)**, **85% (líquido de 15% IR)** e **100% (bruto, comparável ao benchmark CDI)**.

## Principais Resultados (2021–2026, BOVA11, base)

| Versão | Retorno | Pior Queda | Pior 21d | Razão Ret/DD | Maior Pausa |
|---|---:|---:|---:|---:|---:|
| Trava atual (sem CDI, estudo anterior) | -7,6% | -10,2% | -8,7% | -0,75 | 1.455 pregões |
| CDI bruto (referência) | +91,0% | 0,0% | — | — | — |
| IBOV (referência) | +38,7% | — | — | — | — |
| Fixo 65% (com CDI 85% líq.) | +121,3% | -12,0% | -8,4% | 10,07 | 84 pregões |
| **Campeão (com CDI 85% líq.)** | **+146,3%** | **-11,7%** | **-7,5%** | **12,49** | **143 pregões** |
| **Campeão (com CDI 100% bruto)** | **+169,1%** | **-11,6%** | **-7,5%** | **14,59** | **143 pregões** |
| **Campeão sob Estresse (custos 2×, derrapagem 3×, CDI 100%)** | **+118,8%** | **-11,6%** | **-7,3%** | **10,23** | **162 pregões** |
| Campeão sem CDI (0% — puro alfa de ações) | +51,0% | -13,7% | -7,3% | 3,71 | 156 pregões |

## Provas de Robustez

- **Placebo circular (100 deslocamentos):** razão retorno/queda no **percentil 97,0%** (CDI 85% líq.) e **98,0%** (CDI 100% bruto) — acima do corte de 95% exigido no protocolo original.
- **Estabilidade de parâmetros (81 combinações vizinhas ±20–30%):**
  - **100%** (81/81) bateram o CDI bruto (+91%) com CDI 85% líquido (mediana `+142,5%`, DD `-10,9%`).
  - **100%** (81/81) bateram o CDI bruto com CDI 100% (mediana `+161,3%`, DD `-10,8%`).
  - **97,5%** (79/81) bateram o CDI mesmo sob estresse de custos 2×/3× (mediana `+115,2%`, DD `-11,6%`).
- **Walk-forward (duas metades independentes):**
  - Crise / Alta de Juros (2021–2023): `+36,5%` (DD `-11,6%`) vs CDI `+32,6%` e IBOV `+12,7%`.
  - Recente / Fora da amostra (2024–2026): `+85,2%` (DD `-8,4%`) vs CDI `+44,0%` e IBOV `+23,0%`.
- **Inícios 2021, 2022, 2023, 2024, 2025 | BOVA11 e IBOV | Banca R$ 500 e Aportes R$ 500/mês (cotas):** aprovado em 27 de 28 cenários com CDI 100% e em todos os anos com referência IBOV (até `+195,4%` / DD `-11,1%` desde 2021).

## Reprodução
- `python research/solucao_gestao_risco_20261229/experimento.py`
- `python research/solucao_gestao_risco_20261229/validacao_completa.py`
- `python research/solucao_gestao_risco_20261229/placebo_e_chart_data.py`

> **Nota operacional:** Toda a validação foi executada exclusivamente em simulação. Nenhuma alteração foi feita no robô real (`tools/swing_mt5_bot.py`).
