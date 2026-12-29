"""Motor Quantitativo e Orquestrador Autonomo de Swing Trade (Clear Smart Trader API).

Integra a literatura homologada do projeto MCP_MT5 para a banca de R$ 500,00 (R$ 498,95):
- Larry Connors & Fabio Figueiredo (Vlad):
    * Retorno a media em sobrevenda extrema: IFR(2) de Wilder < 25.
    * Filtro de tendencia primaria: Close > SMA(20).
    * Saida tecnica mecanica: Close > SMA(5) (sem stop curto nominal que degrada o PF).
    * Dimensionamento Half-Kelly: ate 2 posicoes simultaneas (47,5% do patrimonio por slot).
- Alexandre Wolwacz (Stormer) & Leandro Ruschel:
    * Forca Relativa de 60 pregoes vs IBOV: RS60 > 0.
    * Time Stop estrito: liquidacao na abertura apos 5 pregoes uteis em custodia.
    * Remuneracao de 100% do CDI sobre o caixa livre entre operacoes.
- Alan Farley ("30 Rules to Master Swing Trading") & Brian Pezim ("How to Swing Trade"):
    * Compra na exaustao vendedora com ordens LIMIT controladas (Ask + R$ 0,01; Bid - R$ 0,01).
    * Protecao contra Gap Estrutural (< -4,0% na abertura cancela a entrada).
    * Filtro de Microestrutura/Book (aborta ordem se spread Bid-Ask > 0,35%).

Modos de Operacao (Cron / Servico Windows Task Scheduler):
1. --mode close-scan  (16:50 / 17:15 BRT): Reconcilia custodia, avalia sinais D1 e grava
   manifesto assinado em state/swing_manifest.json.
2. --mode open-exec   (10:02 BRT): Reconcilia conta, executa PRIMEIRO as saidas obrigatorias,
   valida gaps/spreads ao vivo e dispara entradas LIMIT SWING_TRADE idempotentes.
3. --mode compare-universes: Executa estudo comparativo causal (Bruto e Liquido de IRPF + B3)
   dos universos elegiveis para banca de R$ 500,00 sobre os dados reais D1 do repositorio.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime
import hashlib
import json
import math
import pathlib
import sys
from typing import Any, Optional

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
ROOT_DIR = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from clear_smart_trader_client import (
    ClearSmartTraderClient,
    OrderRequest,
    SmartTraderConfig,
    canonical_root_symbol,
    normalize_b3_symbol_for_lot,
)


# --- PARAMETROS QUANTITATIVOS HOMOLOGADOS ---
INITIAL_CAPITAL_DEFAULT = 498.95  # Saldo real preservado em memory/bastao.md
MAX_POSITIONS = 2
SLOT_ALLOCATION_PCT = 0.475       # Half-Kelly (ate 95% alocado com 2 posicoes)
RSI2_ENTRY_THRESHOLD = 25.0       # IFR(2) < 25
SMA_TREND_PERIOD = 20             # Close > SMA(20)
SMA_EXIT_PERIOD = 5               # Saida tecnica: Close > SMA(5)
RS_LOOKBACK_DAYS = 60             # Forca Relativa 60 pregoes vs IBOV > 0
MAX_HOLDING_DAYS = 5              # Time Stop: 5 pregoes uteis
DISASTER_STOP_PCT = 0.08          # Stop catastrofico de seguranca (-8,0%)
MAX_OPEN_GAP_DOWN = -0.04         # Cancela compra se abertura tiver gap < -4,0%
MAX_BOOK_SPREAD_PCT = 0.0035      # Aborta se spread (Ask-Bid)/Ask > 0,35%
SLIPPAGE_TICKS = 1                # 1 tick = R$ 0,01
TICK_SIZE = 0.01
B3_EMOLUMENTS_RATE = 0.0005       # 0,05% emolumentos + liquidacao B3 (corretagem Clear = R$ 0,00)
HWM_SOFT_DRAWDOWN = 0.06          # -6% sobre High-Water Mark reduz lote pela metade
HWM_HARD_DRAWDOWN = 0.10          # -10% sobre High-Water Mark bloqueia novas compras

# --- UNIVERSOS MAPEADOS PARA BANCA DE R$ 500 ---
UNIVERSES: dict[str, list[str]] = {
    # 1. Acoes Blue Chips B3 operadas no Fracionario (*F via Smart Trader API) -> ISENTAS de IR ate R$ 20k/mes!
    "FRACIONARIO_B3": [
        "PETR4", "VALE3", "ITUB4", "BBDC4", "BBAS3",
        "WEGE3", "GGBR4", "ABEV3", "EGIE3", "SUZB3",
    ],
    # 2. BDRs Patrocinados/N1 + ETFs B3 (Lote padrao = 1 no mercado integral; 15% IR sobre lucro liquido)
    "UNITARIO_BDR_ETF": [
        "AMZO34", "AAPL34", "TSLA34", "MSFT34", "NVDC34",
        "GOGL34", "BOVA11", "SMAL11", "DIVO11",
    ],
    # 3. Universo Core Institucional R$ 500: Blue Chips Fracionarias (prioridade fiscal) + BDRs Unitarias acessiveis
    "CORE_HIBRIDO_500": [
        "PETR4", "VALE3", "ITUB4", "BBDC4", "BBAS3",
        "WEGE3", "GGBR4", "ABEV3", "EGIE3", "SUZB3",
        "AMZO34", "AAPL34", "GOGL34", "NVDC34", "SMAL11", "BOVA11",
    ],
}


def is_tax_exempt_b3_equity(symbol: str) -> bool:
    """Retorna True para acoes brasileiras a vista (isentas de IRPF ate R$ 20.000/mes em vendas Swing Trade).

    ETFs (*11) e BDRs (*34, *35, *39) NAO possuem isencao de R$ 20 mil e pagam 15% de IR sobre o lucro liquido.
    """
    root = canonical_root_symbol(symbol)
    return not root.endswith(("11", "31", "32", "33", "34", "35", "39"))


def calc_wilder_rsi(closes: list[float], period: int = 2) -> list[Optional[float]]:
    """Calcula o IFR classico de Welles Wilder (padrao Connors / Vlad)."""
    n = len(closes)
    out: list[Optional[float]] = [None] * n
    if n <= period:
        return out
    gains = [0.0] * n
    losses = [0.0] * n
    for i in range(1, n):
        diff = closes[i] - closes[i - 1]
        if diff > 0:
            gains[i] = diff
        else:
            losses[i] = -diff

    avg_gain = sum(gains[1 : period + 1]) / period
    avg_loss = sum(losses[1 : period + 1]) / period
    out[period] = 100.0 if avg_loss == 0.0 else 100.0 - (100.0 / (1.0 + avg_gain / avg_loss))
    for i in range(period + 1, n):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        out[i] = 100.0 if avg_loss == 0.0 else 100.0 - (100.0 / (1.0 + avg_gain / avg_loss))
    return out


def calc_sma(values: list[float], period: int) -> Optional[float]:
    if len(values) < period or period <= 0:
        return None
    return sum(values[-period:]) / period


def calc_ema_series(values: list[float], period: int) -> list[Optional[float]]:
    n = len(values)
    out: list[Optional[float]] = [None] * n
    if n < period or period <= 0:
        return out
    alpha = 2.0 / (period + 1.0)
    ema_val = sum(values[:period]) / period
    out[period - 1] = ema_val
    for i in range(period, n):
        ema_val = alpha * values[i] + (1.0 - alpha) * ema_val
        out[i] = ema_val
    return out


def compute_half_kelly_qty(
    equity_total: float,
    cash_available: float,
    ask_price: float,
    hwm_equity: float,
    slot_pct: float = SLOT_ALLOCATION_PCT,
    fee_rate: float = B3_EMOLUMENTS_RATE,
) -> tuple[int, str]:
    """Dimensiona quantidade inteira de acoes/cotas com governanca de Drawdown High-Water Mark."""
    if ask_price <= 0:
        return 0, "INVALID_PRICE"
    dd = (hwm_equity - equity_total) / hwm_equity if hwm_equity > 0 else 0.0
    if dd >= HWM_HARD_DRAWDOWN:
        return 0, f"CIRCUIT_BREAKER_HWM_DD_{dd * 100:.2f}%"

    effective_slot_pct = slot_pct * 0.5 if dd >= HWM_SOFT_DRAWDOWN else slot_pct
    slot_budget = min(cash_available, equity_total * effective_slot_pct)
    unit_gross_cost = ask_price * (1.0 + fee_rate)
    qty = int(math.floor(slot_budget / unit_gross_cost))
    regime_note = "HALF_SIZE_SOFT_DD" if dd >= HWM_SOFT_DRAWDOWN else "NORMAL_HALF_KELLY"
    return max(0, qty), regime_note


@dataclass
class AssetSignal:
    root_symbol: str
    exec_symbol_preview: str
    last_date: str
    close: float
    sma20: float
    sma5: float
    rsi2: float
    rs60_pct: float
    tax_exempt_20k: bool
    qualifies_entry: bool
    status_reason: str
    ranking_score: float


def detect_ibov_regime(ibov_bars: list[dict[str, Any]]) -> dict[str, Any]:
    """Identifica o regime macro do IBOV para orientar IFR2 vs Ponto Continuo (Stormer/Ruschel)."""
    closes = [float(b["close"]) for b in ibov_bars]
    last_close = closes[-1]
    sma50 = calc_sma(closes, 50) or last_close
    ema21_s = calc_ema_series(closes, 21)
    ema21_now = ema21_s[-1] or last_close
    ema21_prev = ema21_s[-2] or ema21_now
    ret60 = ((closes[-1] / closes[-61]) - 1.0) * 100.0 if len(closes) >= 61 else 0.0

    strong_bull = (last_close > sma50) and (ema21_now > ema21_prev) and (ret60 > 8.0)
    return {
        "last_date": ibov_bars[-1]["time"][:10],
        "ibov_close": round(last_close, 2),
        "ibov_sma50": round(sma50, 2),
        "ibov_ema21_rising": bool(ema21_now > ema21_prev),
        "ibov_ret60_pct": round(ret60, 2),
        "recommended_primary_skill": (
            "b3-swing-ifr2-alta-eficiencia (com monitoramento complementar Ponto Continuo)"
            if strong_bull
            else "b3-swing-ifr2-alta-eficiencia"
        ),
    }


class SwingSmartTraderEngine:
    """Orquestrador autonomo diario para fechamento (16:50/17:15) e abertura (10:00/10:02)."""

    def __init__(
        self,
        client: ClearSmartTraderClient,
        universe_name: str = "CORE_HIBRIDO_500",
        manifest_path: Optional[pathlib.Path] = None,
    ) -> None:
        self.client = client
        self.universe_name = universe_name if universe_name in UNIVERSES else "CORE_HIBRIDO_500"
        self.universe = UNIVERSES[self.universe_name]
        self.manifest_path = manifest_path or (ROOT_DIR / "state" / "swing_manifest.json")
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def count_business_days_held(opened_date: str, all_bar_dates: list[str]) -> int:
        if not opened_date or not all_bar_dates:
            return 0
        return sum(1 for d in all_bar_dates if d > opened_date)

    def scan_market_and_build_manifest(self) -> dict[str, Any]:
        """Executa o scan de fim de tarde (16:50/17:15 BRT) e gera o manifesto de ordens D+1."""
        self.client.authenticate()
        balance = self.client.get_balance()
        positions = self.client.get_positions()
        hwm = self.client.ledger.update_high_water_mark(balance.equity_total, balance.account_id)

        ibov_bars = self.client.get_candles("IBOV", resolution="1D", limit=90)
        if len(ibov_bars) < 61:
            raise RuntimeError("Historico do IBOV insuficiente (< 61 barras D1) para calcular RS60.")
        ibov_closes = [float(b["close"]) for b in ibov_bars]
        ibov_ret60 = (ibov_closes[-1] / ibov_closes[-61]) - 1.0
        regime = detect_ibov_regime(ibov_bars)

        # 1. Avaliar posicoes em custodia para Saida Tecnica (Close > SMA5) ou Time Stop (>= 5 pregoes)
        planned_exits: list[dict[str, Any]] = []
        retained_positions = 0
        held_roots = set()

        for pos in positions:
            held_roots.add(pos.root_symbol)
            bars = self.client.get_candles(pos.root_symbol, resolution="1D", limit=40)
            closes = [float(b["close"]) for b in bars]
            bar_dates = [b["time"][:10] for b in bars]
            last_close = closes[-1]
            sma5 = calc_sma(closes, SMA_EXIT_PERIOD) or last_close
            days_held = max(pos.holding_days, self.count_business_days_held(pos.opened_date, bar_dates))
            dd_from_entry = (last_close / pos.average_price) - 1.0 if pos.average_price > 0 else 0.0

            exit_reason = None
            if dd_from_entry <= -DISASTER_STOP_PCT:
                exit_reason = f"DISASTER_STOP ({dd_from_entry * 100:.2f}% <= -{DISASTER_STOP_PCT * 100:.1f}%)"
            elif last_close > sma5:
                exit_reason = f"SMA5_TECHNICAL_EXIT (Close {last_close:.2f} > SMA5 {sma5:.2f})"
            elif days_held >= MAX_HOLDING_DAYS:
                exit_reason = f"TIME_STOP ({days_held} pregoes >= {MAX_HOLDING_DAYS})"

            if exit_reason:
                planned_exits.append(
                    {
                        "symbol": pos.symbol,
                        "root_symbol": pos.root_symbol,
                        "quantity": pos.quantity,
                        "avg_entry_price": round(pos.average_price, 2),
                        "ref_close": round(last_close, 2),
                        "sma5": round(sma5, 2),
                        "holding_days": days_held,
                        "reason": exit_reason,
                    }
                )
            else:
                retained_positions += 1

        # 2. Escanear universo elegivel para vagas remanescentes (incluindo vagas que abrirao apos as vendas)
        projected_slots = max(0, MAX_POSITIONS - retained_positions)
        signals: list[AssetSignal] = []

        for sym in self.universe:
            root = canonical_root_symbol(sym)
            if root in held_roots:
                continue
            try:
                bars = self.client.get_candles(root, resolution="1D", limit=90)
            except Exception:
                continue
            if len(bars) < 61:
                continue

            closes = [float(b["close"]) for b in bars]
            last_c = closes[-1]
            sma20 = calc_sma(closes, SMA_TREND_PERIOD)
            sma5 = calc_sma(closes, SMA_EXIT_PERIOD)
            r2 = calc_wilder_rsi(closes, 2)[-1]
            if sma20 is None or sma5 is None or r2 is None:
                continue

            asset_ret60 = (last_c / closes[-61]) - 1.0
            rs60_pct = (asset_ret60 - ibov_ret60) * 100.0
            tax_exempt = is_tax_exempt_b3_equity(root)

            est_qty, _ = compute_half_kelly_qty(balance.equity_total, balance.equity_total, last_c, hwm)
            exec_preview = normalize_b3_symbol_for_lot(root, max(1, est_qty))

            qualifies = False
            if last_c <= sma20:
                reason = "ABAIXO_SMA20"
            elif rs60_pct <= 0.0:
                reason = "RS60_NEGATIVO"
            elif r2 >= RSI2_ENTRY_THRESHOLD:
                reason = "AGUARDANDO_IFR2<25"
            elif est_qty < 1:
                reason = f"COTA_ACIMA_DO_SLOT (R$ {last_c:.2f} > slot R$ {balance.equity_total * SLOT_ALLOCATION_PCT:.2f})"
            else:
                qualifies = True
                reason = "SINAL_COMPRA_IFR2"

            # Score de desempate institucional: menor IFR2 primeiro; bonus sutil para isencao fiscal B3
            tax_bonus = -1.5 if tax_exempt else 0.0
            score = round(r2 + tax_bonus - (rs60_pct * 0.05), 4)

            signals.append(
                AssetSignal(
                    root_symbol=root,
                    exec_symbol_preview=exec_preview,
                    last_date=bars[-1]["time"][:10],
                    close=round(last_c, 2),
                    sma20=round(sma20, 2),
                    sma5=round(sma5, 2),
                    rsi2=round(r2, 2),
                    rs60_pct=round(rs60_pct, 2),
                    tax_exempt_20k=tax_exempt,
                    qualifies_entry=qualifies,
                    status_reason=reason,
                    ranking_score=score,
                )
            )

        qualified = sorted(
            [s for s in signals if s.qualifies_entry],
            key=lambda x: (x.ranking_score, x.rsi2, -x.rs60_pct),
        )

        planned_entries: list[dict[str, Any]] = []
        # Simula caixa projetado (caixa livre atual + receita estimada das saidas planejadas)
        projected_cash = balance.cash_available + sum(
            e["quantity"] * e["ref_close"] * (1.0 - B3_EMOLUMENTS_RATE) for e in planned_exits
        )
        for cand in qualified[:projected_slots]:
            qty, sizing_mode = compute_half_kelly_qty(
                equity_total=balance.equity_total,
                cash_available=projected_cash,
                ask_price=cand.close + TICK_SIZE,
                hwm_equity=hwm,
            )
            if qty < 1:
                continue
            exec_sym = normalize_b3_symbol_for_lot(cand.root_symbol, qty)
            est_cost = round(qty * (cand.close + TICK_SIZE) * (1.0 + B3_EMOLUMENTS_RATE), 2)
            projected_cash = max(0.0, projected_cash - est_cost)
            planned_entries.append(
                {
                    "root_symbol": cand.root_symbol,
                    "symbol": exec_sym,
                    "planned_qty": qty,
                    "ref_close_d1": cand.close,
                    "max_gap_down_open": round(cand.close * (1.0 + MAX_OPEN_GAP_DOWN), 2),
                    "rsi2": cand.rsi2,
                    "rs60_pct": cand.rs60_pct,
                    "sma20": cand.sma20,
                    "sma5_target_ref": cand.sma5,
                    "tax_exempt_20k": cand.tax_exempt_20k,
                    "estimated_cost_brl": est_cost,
                    "sizing_mode": sizing_mode,
                }
            )

        manifest_body = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "account_id": balance.account_id,
            "mode": self.client.config.mode,
            "universe": self.universe_name,
            "equity_total": balance.equity_total,
            "cash_available": balance.cash_available,
            "high_water_mark": round(hwm, 2),
            "daytrade_guarantee_trap_detected": balance.has_daytrade_guarantee_trap,
            "ibov_regime": regime,
            "planned_exits": planned_exits,
            "planned_entries": planned_entries,
            "all_scanned_signals": [asdict(s) for s in sorted(signals, key=lambda z: (z.rsi2, -z.rs60_pct))],
        }
        canonical = json.dumps(manifest_body, sort_keys=True, ensure_ascii=False)
        manifest_body["manifest_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        self.manifest_path.write_text(json.dumps(manifest_body, indent=2, ensure_ascii=False), encoding="utf-8")
        return manifest_body

    def execute_opening_session(self, session_date: Optional[str] = None) -> dict[str, Any]:
        """Executa o plano na janela pos-leilao de abertura (10:02 BRT) com validacoes de book e gap."""
        if not self.manifest_path.exists():
            raise RuntimeError(f"Manifesto nao encontrado em {self.manifest_path}. Execute --mode close-scan antes.")

        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        saved_hash = manifest.pop("manifest_sha256", "")
        check_hash = hashlib.sha256(
            json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        if saved_hash != check_hash:
            raise RuntimeError("Integridade do manifesto violada (SHA-256 divergente)! Execucao abortada.")

        exec_date = session_date or datetime.now().strftime("%Y-%m-%d")
        self.client.authenticate()
        self.client.reconcile_unknown_orders()

        execution_report: dict[str, Any] = {
            "executed_at": datetime.now().isoformat(timespec="seconds"),
            "session_date": exec_date,
            "mode": self.client.config.mode,
            "exits_executed": [],
            "entries_executed": [],
            "entries_skipped": [],
        }

        # PASSO 1: Executar SAIDAS primeiro (libera vagas e poder de compra imediatamente)
        live_positions = {p.root_symbol: p for p in self.client.get_positions()}
        for ex in manifest.get("planned_exits", []):
            root = ex["root_symbol"]
            if root not in live_positions:
                continue
            pos = live_positions[root]
            quote = self.client.get_quote(pos.symbol)
            limit_sell_px = round(max(TICK_SIZE, quote.bid - SLIPPAGE_TICKS * TICK_SIZE), 2)
            req = OrderRequest(
                symbol=pos.symbol,
                side="SELL",
                quantity=pos.quantity,
                order_type="LIMIT",
                limit_price=limit_sell_px,
                time_in_force="DAY",
                modality="SWING_TRADE",
                strategy_tag="IFR2_EXIT",
                session_date=exec_date,
            )
            resp = self.client.place_order(req)
            execution_report["exits_executed"].append(asdict(resp))

        # PASSO 2: Reconciliar saldo/custodia atualizados e executar ENTRADAS
        balance = self.client.get_balance()
        current_positions = self.client.get_positions()
        hwm = self.client.ledger.update_high_water_mark(balance.equity_total, balance.account_id)
        open_slots = max(0, MAX_POSITIONS - len(current_positions))
        held_roots = {p.root_symbol for p in current_positions}

        for ent in manifest.get("planned_entries", [])[:open_slots]:
            root = ent["root_symbol"]
            if root in held_roots:
                execution_report["entries_skipped"].append({"symbol": root, "reason": "ALREADY_IN_CUSTODY"})
                continue

            preview_sym = ent["symbol"]
            quote = self.client.get_quote(preview_sym)
            ref_close = float(ent["ref_close_d1"])
            open_gap = (quote.open / ref_close) - 1.0 if ref_close > 0 else 0.0

            if open_gap < MAX_OPEN_GAP_DOWN:
                execution_report["entries_skipped"].append(
                    {
                        "symbol": preview_sym,
                        "reason": f"GAP_DOWN_GUARD ({open_gap * 100:.2f}% < {MAX_OPEN_GAP_DOWN * 100:.1f}%)",
                    }
                )
                continue

            if not quote.is_book_healthy(MAX_BOOK_SPREAD_PCT):
                execution_report["entries_skipped"].append(
                    {
                        "symbol": preview_sym,
                        "reason": f"WIDE_SPREAD_GUARD ({quote.spread_pct * 100:.2f}% > {MAX_BOOK_SPREAD_PCT * 100:.2f}%)",
                    }
                )
                continue

            limit_buy_px = round(quote.ask + SLIPPAGE_TICKS * TICK_SIZE, 2)
            balance = self.client.get_balance()
            qty, sizing_note = compute_half_kelly_qty(
                equity_total=balance.equity_total,
                cash_available=balance.cash_available,
                ask_price=limit_buy_px,
                hwm_equity=hwm,
            )
            if qty < 1:
                execution_report["entries_skipped"].append(
                    {"symbol": preview_sym, "reason": f"ZERO_QTY_AT_LIVE_ASK ({sizing_note})"}
                )
                continue

            routed_sym = normalize_b3_symbol_for_lot(root, qty)
            req = OrderRequest(
                symbol=routed_sym,
                side="BUY",
                quantity=qty,
                order_type="LIMIT",
                limit_price=limit_buy_px,
                time_in_force="DAY",
                modality="SWING_TRADE",
                strategy_tag="IFR2_ENTRY",
                session_date=exec_date,
            )
            resp = self.client.place_order(req)
            execution_report["entries_executed"].append(asdict(resp))

        return execution_report


def _load_ipca_monthly_map(data_dir: pathlib.Path) -> dict[str, float]:
    """Carrega serie mensal oficial do IPCA (SGS 433 BCB) em formato YYYY-MM -> taxa mensal decimal."""
    candidates = [
        data_dir / "sgs433_ipca.json",
        ROOT_DIR / "reports" / "backtest" / "data" / "sgs433.json",
    ]
    ipca_ym: dict[str, float] = {}
    for p in candidates:
        if p.exists():
            for row in json.loads(p.read_text(encoding="utf-8")):
                parts = row["data"].split("/")
                if len(parts) == 3:
                    ym = f"{parts[2]}-{parts[1]}"
                    ipca_ym[ym] = float(row["valor"]) / 100.0
            if ipca_ym:
                break
    return ipca_ym


def _bootstrap_ci_95(trade_pnls: list[float], n_iter: int = 2000, seed: int = 42) -> tuple[float, float]:
    """Calcula intervalo de confianca Bootstrap 95% da expectativa por operacao (R$/trade)."""
    if not trade_pnls:
        return 0.0, 0.0
    import random

    rng = random.Random(seed)
    n = len(trade_pnls)
    means = []
    for _ in range(n_iter):
        sample = [trade_pnls[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo = means[int(0.025 * n_iter)]
    hi = means[int(0.975 * n_iter)]
    return round(lo, 3), round(hi, 3)


def build_benchmark_curves(
    dates: list[str],
    initial_cash: float,
    ibov_raw: list[dict[str, Any]],
    cdi_map: dict[str, float],
    ipca_ym: dict[str, float],
) -> dict[str, Any]:
    """Gera curvas diarias alinhadas para B3 (Ibovespa), Renda Fixa (100% CDI Bruto e Liq.) e Inflacao (IPCA)."""
    if not dates:
        return {}
    ibov_close_map = {b["time"][:10]: float(b["close"]) for b in ibov_raw}
    ib_start = ibov_close_map.get(dates[0], float(ibov_raw[0]["close"]))
    last_ib = ib_start

    # Taxa diaria fallback do CDI caso o ultimo pregao D-1 ainda nao tenha sido publicado no SGS 12
    sorted_cdi_dates = sorted(cdi_map.keys())
    fallback_cdi = cdi_map[sorted_cdi_dates[-1]] if sorted_cdi_dates else 0.0005

    # Taxa mensal fallback do IPCA (media dos ultimos 12 meses publicados ou 0,39%/mes ~ 4,8% a.a.)
    recent_ipca_vals = [ipca_ym[k] for k in sorted(ipca_ym.keys())[-12:]]
    fallback_ipca_m = (sum(recent_ipca_vals) / len(recent_ipca_vals)) if recent_ipca_vals else 0.0039

    # Conta quantos pregoes existem em cada mes na janela para pro-ratear o IPCA mensal com precisao
    days_per_ym: dict[str, int] = {}
    for d in dates:
        ym = d[:7]
        days_per_ym[ym] = days_per_ym.get(ym, 0) + 1

    cdi_gross = float(initial_cash)
    ipca_eq = float(initial_cash)
    ibov_curve = []
    cdi_gross_curve = []
    cdi_net_curve = []
    ipca_curve = []

    # Aliquota regressiva de IR em Renda Fixa conforme dias corridos (22,5% ate 180d; 20% ate 360d; 17,5% ate 720d; 15% >720d)
    d0_dt = datetime.strptime(dates[0], "%Y-%m-%d")

    for d in dates:
        if d in ibov_close_map:
            last_ib = ibov_close_map[d]
        ib_val = float(initial_cash) * (last_ib / ib_start)
        ibov_curve.append({"date": d, "value": round(ib_val, 2)})

        r_cdi = cdi_map.get(d, fallback_cdi)
        cdi_gross *= 1.0 + r_cdi
        elapsed_days = (datetime.strptime(d, "%Y-%m-%d") - d0_dt).days
        ir_rf = 0.225 if elapsed_days <= 180 else (0.20 if elapsed_days <= 360 else (0.175 if elapsed_days <= 720 else 0.15))
        cdi_net_val = initial_cash + (cdi_gross - initial_cash) * (1.0 - ir_rf)

        cdi_gross_curve.append({"date": d, "value": round(cdi_gross, 2)})
        cdi_net_curve.append({"date": d, "value": round(cdi_net_val, 2)})

        ym = d[:7]
        m_rate = ipca_ym.get(ym, fallback_ipca_m)
        n_m_days = max(1, days_per_ym.get(ym, 21))
        daily_ipca = (1.0 + m_rate) ** (1.0 / n_m_days) - 1.0
        ipca_eq *= 1.0 + daily_ipca
        ipca_curve.append({"date": d, "value": round(ipca_eq, 2)})

    return {
        "IBOV": {
            "final_value": ibov_curve[-1]["value"],
            "return_pct": round(((ibov_curve[-1]["value"] / initial_cash) - 1.0) * 100.0, 2),
            "curve": ibov_curve,
        },
        "CDI_100_BRUTO": {
            "final_value": cdi_gross_curve[-1]["value"],
            "return_pct": round(((cdi_gross_curve[-1]["value"] / initial_cash) - 1.0) * 100.0, 2),
            "curve": cdi_gross_curve,
        },
        "CDI_100_LIQUIDO": {
            "final_value": cdi_net_curve[-1]["value"],
            "return_pct": round(((cdi_net_curve[-1]["value"] / initial_cash) - 1.0) * 100.0, 2),
            "curve": cdi_net_curve,
        },
        "IPCA": {
            "final_value": ipca_curve[-1]["value"],
            "return_pct": round(((ipca_curve[-1]["value"] / initial_cash) - 1.0) * 100.0, 2),
            "curve": ipca_curve,
        },
    }


def run_universe_comparison_backtest(
    data_dir: pathlib.Path,
    initial_cash: float = INITIAL_CAPITAL_DEFAULT,
    start_date: str = "2025-11-25",
    end_date: str = "2026-11-25",
) -> dict[str, Any]:
    """Compara empiricamente os 3 universos na banca de R$ 498,95 contra B3 (IBOV), Renda Fixa (CDI) e Inflacao (IPCA)."""
    ibov_raw = json.loads((data_dir / "IBOV.json").read_text(encoding="utf-8"))["history"]
    ibov_idx = {b["time"][:10]: i for i, b in enumerate(ibov_raw)}

    cdi_path = data_dir / "sgs12_cdi.json"
    cdi_map: dict[str, float] = {}
    if cdi_path.exists():
        for row in json.loads(cdi_path.read_text(encoding="utf-8")):
            d_parts = row["data"].split("/")
            iso_d = f"{d_parts[2]}-{d_parts[1]}-{d_parts[0]}"
            cdi_map[iso_d] = float(row["valor"]) / 100.0
    sorted_cdi = sorted(cdi_map.keys())
    fallback_cdi = cdi_map[sorted_cdi[-1]] if sorted_cdi else 0.0005
    ipca_ym = _load_ipca_monthly_map(data_dir)

    results: dict[str, Any] = {}
    master_dates: list[str] = []

    for u_name, symbols in UNIVERSES.items():
        bars_map: dict[str, list[dict[str, Any]]] = {}
        idx_map: dict[str, dict[str, int]] = {}
        rsi_map: dict[str, list[Optional[float]]] = {}
        for s in symbols:
            p = data_dir / f"{s}.json"
            if not p.exists():
                continue
            b_list = json.loads(p.read_text(encoding="utf-8"))["history"]
            bars_map[s] = b_list
            idx_map[s] = {b["time"][:10]: k for k, b in enumerate(b_list)}
            rsi_map[s] = calc_wilder_rsi([float(x["close"]) for x in b_list], 2)

        all_dates = sorted(
            {b["time"][:10] for s in bars_map for b in bars_map[s] if start_date <= b["time"][:10] <= end_date}
        )
        if len(all_dates) > len(master_dates):
            master_dates = all_dates

        cash = float(initial_cash)
        positions: dict[str, dict[str, Any]] = {}
        trades: list[dict[str, Any]] = []
        curve: list[dict[str, Any]] = []
        monthly_taxable_profit: dict[str, float] = {}
        carry_loss = 0.0
        cum_ir_accrued = 0.0
        current_ym = all_dates[0][:7] if all_dates else ""
        hwm = cash
        max_dd = 0.0
        utilization_samples: list[float] = []

        for d in all_dates:
            ym = d[:7]
            if ym != current_ym:
                m_res = monthly_taxable_profit.get(current_ym, 0.0) + carry_loss
                if m_res > 0:
                    ir_due = m_res * 0.15
                    cum_ir_accrued += ir_due
                    cash = max(0.0, cash - ir_due)
                    carry_loss = 0.0
                else:
                    carry_loss = m_res
                current_ym = ym

            # 1. CDI diario sobre caixa livre (retencao conservadora de 22,5% IR sobre renda fixa de giro curto)
            if cash > 1.0:
                cdi_r = cdi_map.get(d, fallback_cdi)
                cash *= 1.0 + (cdi_r * (1.0 - 0.225))

            # 2. Saidas na abertura de D0 com base no fechamento causal de D-1
            for s in list(positions.keys()):
                t = idx_map[s].get(d)
                if t is None or t < 5:
                    continue
                i = t - 1
                closes_prev = [float(x["close"]) for x in bars_map[s][i - 4 : i + 1]]
                sma5 = sum(closes_prev) / 5.0
                prev_close = float(bars_map[s][i]["close"])
                pos = positions[s]
                dd_entry = (prev_close / pos["entry_px"]) - 1.0
                should_exit = (
                    (dd_entry <= -DISASTER_STOP_PCT)
                    or (prev_close > sma5)
                    or (pos["days"] >= MAX_HOLDING_DAYS)
                )
                if should_exit:
                    exit_px = max(TICK_SIZE, float(bars_map[s][t]["open"]) - TICK_SIZE)
                    gross_rev = pos["qty"] * exit_px
                    net_rev = gross_rev * (1.0 - B3_EMOLUMENTS_RATE)
                    pnl = net_rev - pos["cost"]
                    if not is_tax_exempt_b3_equity(s):
                        monthly_taxable_profit[ym] = monthly_taxable_profit.get(ym, 0.0) + pnl
                    cash += net_rev
                    reason_tag = (
                        "DISASTER_STOP_8PCT"
                        if dd_entry <= -DISASTER_STOP_PCT
                        else ("SMA5_EXIT" if prev_close > sma5 else "TIME_STOP_5D")
                    )
                    trades.append(
                        {
                            "symbol": normalize_b3_symbol_for_lot(s, pos["qty"]),
                            "root": s,
                            "entry_date": pos["entry_date"],
                            "exit_date": d,
                            "qty": pos["qty"],
                            "entry_px": round(pos["entry_px"], 2),
                            "exit_px": round(exit_px, 2),
                            "pnl": round(pnl, 2),
                            "holding_days": pos["days"],
                            "reason": reason_tag,
                            "tax_exempt": is_tax_exempt_b3_equity(s),
                        }
                    )
                    del positions[s]
                else:
                    pos["days"] += 1

            # 3. Novas entradas na abertura de D0 usando apenas barras fechadas D-1
            slots = MAX_POSITIONS - len(positions)
            if slots > 0 and cash > 15.0:
                cands = []
                for s in bars_map:
                    if s in positions:
                        continue
                    t = idx_map[s].get(d)
                    if t is None or t < 61:
                        continue
                    i = t - 1
                    r2 = rsi_map[s][i]
                    if r2 is None or r2 >= RSI2_ENTRY_THRESHOLD:
                        continue
                    closes_20 = [float(x["close"]) for x in bars_map[s][i - 19 : i + 1]]
                    sma20 = sum(closes_20) / 20.0
                    c_prev = float(bars_map[s][i]["close"])
                    if c_prev <= sma20:
                        continue
                    ib_i = ibov_idx.get(bars_map[s][i]["time"][:10])
                    if ib_i is None or ib_i < 60:
                        continue
                    s_ret60 = (c_prev / float(bars_map[s][i - 60]["close"])) - 1.0
                    ib_ret60 = (float(ibov_raw[ib_i]["close"]) / float(ibov_raw[ib_i - 60]["close"])) - 1.0
                    rs60 = s_ret60 - ib_ret60
                    if rs60 <= 0:
                        continue
                    open_today = float(bars_map[s][t]["open"])
                    if (open_today / c_prev) - 1.0 < MAX_OPEN_GAP_DOWN:
                        continue
                    tax_bonus = -1.5 if is_tax_exempt_b3_equity(s) else 0.0
                    score = r2 + tax_bonus - (rs60 * 5.0)
                    cands.append((score, r2, -rs60, s, t))

                cands.sort()
                curr_eq = cash + sum(
                    p["qty"] * float(bars_map[sym][idx_map[sym].get(d, 0)]["open"]) for sym, p in positions.items()
                )
                for _, _, _, best_s, t in cands[:slots]:
                    ask = float(bars_map[best_s][t]["open"]) + TICK_SIZE
                    qty, _ = compute_half_kelly_qty(curr_eq, cash, ask, hwm)
                    if qty >= 1:
                        tot_cost = qty * ask * (1.0 + B3_EMOLUMENTS_RATE)
                        if tot_cost <= cash:
                            cash -= tot_cost
                            positions[best_s] = {
                                "qty": qty,
                                "entry_px": ask,
                                "cost": tot_cost,
                                "entry_date": d,
                                "days": 0,
                            }

            mkt_val = sum(
                p["qty"] * float(bars_map[sym][idx_map[sym][d]]["close"])
                for sym, p in positions.items()
                if d in idx_map[sym]
            )
            eq_day = cash + mkt_val
            if positions:
                utilization_samples.append((mkt_val / eq_day) * 100.0 if eq_day > 0 else 0.0)
            hwm = max(hwm, eq_day)
            dd = ((eq_day - hwm) / hwm) * 100.0 if hwm > 0 else 0.0
            max_dd = min(max_dd, dd)
            curve.append({"date": d, "equity_net_ir": round(eq_day, 2)})

        # Liquidacao mark-to-market no encerramento da janela
        last_d = all_dates[-1]
        for s, pos in list(positions.items()):
            px = float(bars_map[s][idx_map[s][last_d]]["close"])
            net_rev = pos["qty"] * px * (1.0 - B3_EMOLUMENTS_RATE)
            pnl = net_rev - pos["cost"]
            if not is_tax_exempt_b3_equity(s):
                monthly_taxable_profit[current_ym] = monthly_taxable_profit.get(current_ym, 0.0) + pnl
            cash += net_rev
            trades.append(
                {
                    "symbol": normalize_b3_symbol_for_lot(s, pos["qty"]),
                    "root": s,
                    "entry_date": pos["entry_date"],
                    "exit_date": last_d,
                    "qty": pos["qty"],
                    "entry_px": round(pos["entry_px"], 2),
                    "exit_px": round(px, 2),
                    "pnl": round(pnl, 2),
                    "holding_days": pos["days"],
                    "reason": "MARK_TO_MARKET_END",
                    "tax_exempt": is_tax_exempt_b3_equity(s),
                }
            )

        # Ajuste final de IR do ultimo mes corrente
        m_res_last = monthly_taxable_profit.get(current_ym, 0.0) + carry_loss
        if m_res_last > 0:
            ir_last = m_res_last * 0.15
            cum_ir_accrued += ir_last
            cash = max(0.0, cash - ir_last)
        if curve:
            curve[-1]["equity_net_ir"] = round(cash, 2)

        final_net_ir = round(cash, 2)
        final_pre_ir = round(cash + cum_ir_accrued, 2)
        wins = [tr for tr in trades if tr["pnl"] > 0]
        losses = [tr for tr in trades if tr["pnl"] <= 0]
        gross_win = sum(w["pnl"] for w in wins)
        gross_loss = abs(sum(l["pnl"] for l in losses))
        pf = round(gross_win / gross_loss, 2) if gross_loss > 0 else 99.0
        ci_lo, ci_hi = _bootstrap_ci_95([tr["pnl"] for tr in trades])

        results[u_name] = {
            "start_date": all_dates[0],
            "end_date": all_dates[-1],
            "trading_days": len(all_dates),
            "initial_capital": initial_cash,
            "final_pre_ir": final_pre_ir,
            "ir_paid_darf": round(cum_ir_accrued, 2),
            "final_net_ir": final_net_ir,
            "return_pre_ir_pct": round(((final_pre_ir / initial_cash) - 1.0) * 100.0, 2),
            "return_net_ir_pct": round(((final_net_ir / initial_cash) - 1.0) * 100.0, 2),
            "trades": len(trades),
            "win_rate_pct": round((len(wins) / len(trades)) * 100.0, 2) if trades else 0.0,
            "profit_factor": pf,
            "expectancy_brl": round(sum(tr["pnl"] for tr in trades) / len(trades), 3) if trades else 0.0,
            "bootstrap_95_ci": [ci_lo, ci_hi],
            "max_drawdown_pct": round(max_dd, 2),
            "avg_slot_utilization_pct": round(
                sum(utilization_samples) / len(utilization_samples), 2
            ) if utilization_samples else 0.0,
            "curve": curve,
            "sample_trades": trades[-10:],
        }

    results["BENCHMARKS"] = build_benchmark_curves(master_dates, initial_cash, ibov_raw, cdi_map, ipca_ym)
    return results


def run_multi_horizon_mt5_validation(
    data_dir: pathlib.Path,
    initial_cash: float = INITIAL_CAPITAL_DEFAULT,
) -> dict[str, Any]:
    """Executa bateria multi-horizonte com dados reais D1 coletados via MT5 MCP."""
    ibov_raw = json.loads((data_dir / "IBOV.json").read_text(encoding="utf-8"))["history"]
    last_closed_date = ibov_raw[-1]["time"][:10]
    horizons = {
        "1Y_RECENTE": ("2025-11-25", last_closed_date),
        "2Y_2025_2026": ("2025-01-02", last_closed_date),
        "3Y_2024_2026": ("2024-01-02", last_closed_date),
        "5Y_COMPLETO": ("2021-11-25", last_closed_date),
    }
    out: dict[str, Any] = {"last_closed_mt5_session": last_closed_date, "horizons": {}}
    for h_label, (s_dt, e_dt) in horizons.items():
        comp = run_universe_comparison_backtest(
            data_dir=data_dir,
            initial_cash=initial_cash,
            start_date=s_dt,
            end_date=e_dt,
        )
        # Guarda resumo enxuto por horizonte (mantendo curvas completas no arquivo de 1Y_RECENTE)
        summary_h: dict[str, Any] = {"start_date": s_dt, "end_date": e_dt, "universes": {}, "benchmarks": {}}
        for u in UNIVERSES:
            m = comp[u]
            summary_h["universes"][u] = {
                k: v for k, v in m.items() if k != "curve"
            }
        for b_name, b_val in comp["BENCHMARKS"].items():
            summary_h["benchmarks"][b_name] = {
                "final_value": b_val["final_value"],
                "return_pct": b_val["return_pct"],
            }
        out["horizons"][h_label] = summary_h
        if h_label == "1Y_RECENTE":
            (ROOT_DIR / "reports" / "smart_trader_universes_500.json").write_text(
                json.dumps(comp, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
    (ROOT_DIR / "reports" / "smart_trader_mt5_multihorizon.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return out


def _main() -> None:
    parser = argparse.ArgumentParser(description="Motor Quantitativo Swing Trade (Clear Smart Trader API)")
    parser.add_argument(
        "--mode",
        choices=["close-scan", "open-exec", "compare-universes", "mt5-multihorizon"],
        default="close-scan",
        help="Modo operacional do ciclo autonomo",
    )
    parser.add_argument(
        "--universe",
        choices=list(UNIVERSES.keys()),
        default="CORE_HIBRIDO_500",
        help="Universo de ativos para banca de R$ 500",
    )
    parser.add_argument("--live", action="store_true", help="Ativa envio LIVE (exige CLEAR_LIVE_AUTHORIZED=1)")
    args = parser.parse_args()

    cfg = SmartTraderConfig.from_env(mode="LIVE" if args.live else "PAPER")
    if args.mode in ("compare-universes", "mt5-multihorizon"):
        multi = run_multi_horizon_mt5_validation(cfg.local_data_dir)
        print("=" * 94)
        print(
            f"  VALIDACAO MULTI-HORIZONTE VIA MT5 MCP (BANCA R$ {INITIAL_CAPITAL_DEFAULT:.2f} | "
            f"Ultimo D1 Fechado: {multi['last_closed_mt5_session']})"
        )
        print("=" * 94)
        for h_name, h_data in multi["horizons"].items():
            b = h_data["benchmarks"]
            print(
                f"\n  [{h_name}: {h_data['start_date']} -> {h_data['end_date']}] "
                f"Benchmarks -> IBOV: {b['IBOV']['return_pct']:+.2f}% | "
                f"CDI Bruto: {b['CDI_100_BRUTO']['return_pct']:+.2f}% (Liq: {b['CDI_100_LIQUIDO']['return_pct']:+.2f}%) | "
                f"IPCA: {b['IPCA']['return_pct']:+.2f}%"
            )
            for u_name, m in h_data["universes"].items():
                ci_lo, ci_hi = m["bootstrap_95_ci"]
                print(
                    f"    * {u_name:17s} | Liq IR: R$ {m['final_net_ir']:7.2f} ({m['return_net_ir_pct']:+6.2f}%) | "
                    f"Trades: {m['trades']:3d} | WR: {m['win_rate_pct']:5.1f}% | PF: {m['profit_factor']:4.2f} | "
                    f"DD: {m['max_drawdown_pct']:6.2f}% | CI95: [{ci_lo:+.2f}; {ci_hi:+.2f}]"
                )
        return

    client = ClearSmartTraderClient(config=cfg, allow_live=args.live)
    engine = SwingSmartTraderEngine(client=client, universe_name=args.universe)

    if args.mode == "close-scan":
        manifest = engine.scan_market_and_build_manifest()
        print("=" * 80)
        print(
            f"  SCAN FECHAMENTO B3 | Modo: {manifest['mode']} | Universo: {manifest['universe']} | "
            f"Patrimonio: R$ {manifest['equity_total']:.2f}"
        )
        print("=" * 80)
        ib = manifest["ibov_regime"]
        print(
            f"  IBOV ({ib['last_date']}): {ib['ibov_close']:.0f} pts | Ret 60d: {ib['ibov_ret60_pct']:+.2f}% | "
            f"Skill Ativa: {ib['recommended_primary_skill']}"
        )
        print(f"  Saidas Planejadas D+1   : {len(manifest['planned_exits'])}")
        for ex in manifest["planned_exits"]:
            print(f"    - VENDER {ex['quantity']} {ex['symbol']} | Motivo: {ex['reason']}")
        print(f"  Entradas Planejadas D+1 : {len(manifest['planned_entries'])}")
        for ent in manifest["planned_entries"]:
            ir_tag = "ISENTO IR <20k" if ent["tax_exempt_20k"] else "15% IR DARF"
            print(
                f"    + COMPRAR {ent['planned_qty']} {ent['symbol']} (~R$ {ent['estimated_cost_brl']:.2f}) | "
                f"IFR2={ent['rsi2']:.1f} | RS60={ent['rs60_pct']:+.2f}% | [{ir_tag}]"
            )
        print("\n  Top 8 Ativos Monitorados (Ordenados por menor IFR2):")
        for sig in manifest["all_scanned_signals"][:8]:
            print(
                f"    {sig['exec_symbol_preview']:7s} | Close R$ {sig['close']:6.2f} | SMA20 R$ {sig['sma20']:6.2f} | "
                f"IFR2 {sig['rsi2']:5.1f} | RS60 {sig['rs60_pct']:+6.2f}% | {sig['status_reason']}"
            )
        print(f"\n  [OK] Manifesto assinado salvo em: {engine.manifest_path}")
    else:
        rep = engine.execute_opening_session()
        print(json.dumps(rep, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    _main()
