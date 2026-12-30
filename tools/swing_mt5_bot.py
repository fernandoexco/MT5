"""Robo swing autonomo da B3 no canal nativo do MetaTrader 5 (Genial Investimentos).

Estrategia ATIVA (champion — validada em 29/12/2026):
-----------------------------------------------------
- Tatica por Mercado (CAX no BOVA11/IBOV, SMA50 vs SMA50 de 10 pregoes atras):
  * C (Alta):   Continuacao (close >= 0.97*SMA20, RS60 > 0, pullback IFR2<25 em D-1
                com virada de alta). Saida: trailing -4%, time stop 12d ou -8%.
  * A (Neutro): IFR(2) de Wilder < 25, Close > SMA(20), RS60 > 0.
                Saida: Close > SMA(5), time stop 5d ou -8%.
  * X (Baixa):  Modo defesa — sem compras de acoes; caixa estacionado em LFTB11.
- Dimensionamento por Volatilidade (vol20 ativo 1.0%/d + vol20 mercado 1.2%/d,
  piso 30%) + Diversificacao (bloqueia 2a posicao no mesmo setor ou corr60 >= 0.70).
- Freio em 2 Andares com Treino Virtual ("Banco de Reservas"):
  * -6% reduz tamanho pela metade (0.5x).
  * -10% pausa compras reais (caixa fica em LFTB11) e acompanha recuperacao virtual
    para reentrada progressiva (0.5x -> 1.0x).
- Estacionamento automatico de caixa parado em LFTB11 (ETF Tesouro Selic, IR fixo 15%,
  spread ~0.008%, lote 1 cota).

Estrategia ANTERIOR (legacy — PAPER em paralelo):
-------------------------------------------------
- IFR2 puro + trava fixa 6%/10%, rodando exclusivamente em PAPER com arquivos
  isolados (state/swing_mt5_legacy_manifest.json e state/swing_mt5_legacy_paper.json).

Comandos
--------
    python tools/swing_mt5_bot.py scan [--live] [--strategy champion|legacy]
    python tools/swing_mt5_bot.py execute [--live] [--strategy champion|legacy]
    python tools/swing_mt5_bot.py status
    python tools/swing_mt5_bot.py report
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import math
import pathlib
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterator, Optional

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
ROOT_DIR = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from mt5_broker import MT5Broker, BrokerError, Position, OrderResult, root_symbol
from swing_champion_engine import (
    CASH_BUFFER_BRL,
    CASH_PARKING_SYMBOL,
    MAX_HOLD_A_DAYS,
    MAX_HOLD_C_DAYS,
    TRAIL_STOP_C_PCT,
    RiskStateStore,
    calc_vol20,
    compute_champion_qty,
    detect_cax_regime,
    eval_continuation_signal,
    has_conflict,
    next_b3_session_day,
)
from swing_smart_trader_engine import (
    B3_EMOLUMENTS_RATE,
    DISASTER_STOP_PCT,
    MAX_BOOK_SPREAD_PCT,
    MAX_HOLDING_DAYS,
    MAX_OPEN_GAP_DOWN,
    MAX_POSITIONS,
    RSI2_ENTRY_THRESHOLD,
    RS_LOOKBACK_DAYS,
    SMA_EXIT_PERIOD,
    SMA_TREND_PERIOD,
    TICK_SIZE,
    calc_sma,
    calc_wilder_rsi,
    compute_half_kelly_qty,
    detect_ibov_regime,
    is_tax_exempt_b3_equity,
)

STATE_DIR = ROOT_DIR / "state"
MANIFEST_PATH = STATE_DIR / "swing_mt5_manifest.json"
LEGACY_MANIFEST_PATH = STATE_DIR / "swing_mt5_legacy_manifest.json"
RISK_STATE_PATH = STATE_DIR / "swing_mt5_risk_state.json"
LEDGER_PATH = STATE_DIR / "swing_mt5_ledger.sqlite3"
PAPER_PATH = STATE_DIR / "swing_mt5_paper.json"
LEGACY_PAPER_PATH = STATE_DIR / "swing_mt5_legacy_paper.json"
LOG_DIR = STATE_DIR / "logs"

INITIAL_CAPITAL = 500.00
# Teto operacional da carteira REAL: R$ 2.856,00 + aporte PIX de 30/12/2026 (R$ 3.798,23) = R$ 6.654,00
LIVE_BUDGET = 6654.00

UNIVERSE_NAME = "CORE_HIBRIDO_500"
UNIVERSE = [
    "PETR4", "VALE3", "ITUB4", "BBDC4", "BBAS3",
    "WEGE3", "GGBR4", "ABEV3", "EGIE3", "SUZB3",
    "AMZO34", "AAPL34", "GOGL34", "NVDC34", "SMAL11", "BOVA11",
]
BENCHMARK = "IBOV"
MIN_BARS = max(RS_LOOKBACK_DAYS + 1, SMA_TREND_PERIOD + 1, 61)
MAX_BARS = 120


def execution_symbol(symbol: str, qty: int) -> str:
    """Roteia acoes B3 em lote fracionario (< 100) para sufixo F na Genial MT5."""
    root = root_symbol(symbol)
    if root == CASH_PARKING_SYMBOL:
        return root
    if is_tax_exempt_b3_equity(root) and 0 < qty < 100:
        return f"{root}F"
    return root


def split_b3_orders(symbol: str, qty: int) -> list[tuple[str, int]]:
    """Divide compras de acoes B3 >= 100 em lote padrao (multiplo de 100) + resto fracionario (*F)."""
    root = root_symbol(symbol)
    if qty <= 0:
        return []
    if root == CASH_PARKING_SYMBOL or not is_tax_exempt_b3_equity(root):
        return [(root, int(qty))]
    std_qty = (int(qty) // 100) * 100
    frac_qty = int(qty) % 100
    legs: list[tuple[str, int]] = []
    if std_qty > 0:
        legs.append((root, std_qty))
    if frac_qty > 0:
        legs.append((f"{root}F", frac_qty))
    return legs


def next_business_day(base: datetime) -> str:
    return next_b3_session_day(base)


def money(value: float) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def sha256_manifest(body: dict[str, Any]) -> str:
    payload = {k: v for k, v in body.items() if k != "manifest_sha256"}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# ledger SQLite
# --------------------------------------------------------------------------- #
class Ledger:
    def __init__(self, path: pathlib.Path = LEDGER_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    session_date TEXT NOT NULL,
                    live INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    detail TEXT
                );
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    session_date TEXT NOT NULL,
                    live INTEGER NOT NULL,
                    purpose TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    price REAL NOT NULL,
                    stop REAL,
                    retcode INTEGER,
                    status TEXT NOT NULL,
                    comment TEXT
                );
                CREATE TABLE IF NOT EXISTS equity (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    session_date TEXT NOT NULL,
                    live INTEGER NOT NULL,
                    equity REAL NOT NULL,
                    cash REAL NOT NULL,
                    hwm REAL NOT NULL
                );
                """
            )

    @contextlib.contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def record_run(self, mode: str, session_date: str, live: bool, status: str,
                   detail: dict[str, Any] | None = None) -> int:
        with self._conn() as c:
            cur = c.execute(
                "INSERT INTO runs (ts, mode, session_date, live, status, detail) VALUES (?,?,?,?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), mode, session_date, int(live),
                 status, json.dumps(detail or {}, ensure_ascii=False)),
            )
            return int(cur.lastrowid)

    def already_ran(self, mode: str, session_date: str, live: bool) -> bool:
        with self._conn() as c:
            row = c.execute(
                "SELECT 1 FROM runs WHERE mode=? AND session_date=? AND live=? AND status IN ('OK','PARTIAL')",
                (mode, session_date, int(live)),
            ).fetchone()
        return row is not None

    def record_order(self, *, session_date: str, live: bool, purpose: str, symbol: str,
                     side: str, quantity: int, price: float, stop: Optional[float],
                     retcode: Optional[int], status: str, comment: str) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT INTO orders (ts, session_date, live, purpose, symbol, side, quantity, price,"
                " stop, retcode, status, comment) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), session_date, int(live), purpose,
                 symbol, side, int(quantity), float(price), stop, retcode, status, comment[:200]),
            )

    def record_equity(self, session_date: str, live: bool, equity: float, cash: float, hwm: float) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT INTO equity (ts, session_date, live, equity, cash, hwm) VALUES (?,?,?,?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), session_date, int(live), equity, cash, hwm),
            )

    def high_water_mark(self, live: bool) -> float:
        with self._conn() as c:
            row = c.execute("SELECT MAX(hwm) AS hwm FROM equity WHERE live=?", (int(live),)).fetchone()
        return float(row["hwm"]) if row and row["hwm"] else 0.0

    def last_runs(self, limit: int = 8) -> list[dict[str, Any]]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def orders(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def equity_curve(self, live: bool) -> list[dict[str, Any]]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM equity WHERE live=? ORDER BY id ASC", (int(live),)
            ).fetchall()
        return [dict(r) for r in rows]


# --------------------------------------------------------------------------- #
# carteira (LIVE no MT5 / PAPER persistido em JSON)
# --------------------------------------------------------------------------- #
@dataclass
class Holding:
    ticket: int
    symbol: str
    root_symbol: str
    quantity: int
    average_price: float
    opened_date: str
    sl: float = 0.0


class PaperStore:
    def __init__(self, path: pathlib.Path = PAPER_PATH, initial_cash: float = INITIAL_CAPITAL) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text(
                json.dumps({"cash": initial_cash, "positions": [], "closed": []}, indent=2),
                encoding="utf-8",
            )

    def load(self) -> dict[str, Any]:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, data: dict[str, Any]) -> None:
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


class Portfolio:
    def __init__(
        self,
        broker: MT5Broker,
        live: bool,
        live_budget: float = LIVE_BUDGET,
        paper_path: pathlib.Path = PAPER_PATH,
        paper_initial_cash: float = INITIAL_CAPITAL,
    ) -> None:
        self.broker = broker
        self.live = live
        self.live_budget = float(live_budget)
        self.paper = PaperStore(path=paper_path, initial_cash=paper_initial_cash)

    def holdings(self) -> list[Holding]:
        if self.live:
            return [
                Holding(p.ticket, p.symbol, p.root_symbol, p.quantity, p.average_price, p.opened_date, p.sl)
                for p in self.broker.positions()
            ]
        data = self.paper.load()
        return [
            Holding(int(p["ticket"]), p["symbol"], root_symbol(p["symbol"]), int(p["quantity"]),
                    float(p["average_price"]), p["opened_date"], float(p.get("sl") or 0.0))
            for p in data["positions"]
        ]

    def _is_genial_pnl_only_account(self, acct: dict[str, Any]) -> bool:
        return abs(float(acct["balance"])) < (self.live_budget * 0.5) and abs(float(acct["equity"])) < (self.live_budget * 0.5)

    def cash(self) -> float:
        if self.live:
            acct = self.broker.account()
            if not self._is_genial_pnl_only_account(acct):
                return float(acct["cash"])
            invested = sum(p.quantity * p.average_price for p in self.broker.positions())
            return round(max(0.0, self.live_budget + float(acct["balance"]) - invested), 2)
        return float(self.paper.load()["cash"])

    def equity(self) -> float:
        if self.live:
            acct = self.broker.account()
            if not self._is_genial_pnl_only_account(acct):
                return float(acct["equity"])
            positions = self.broker.positions()
            invested = sum(p.quantity * p.average_price for p in positions)
            free_cash = max(0.0, self.live_budget + float(acct["balance"]) - invested)
            mkt_val = 0.0
            for p in positions:
                try:
                    q = self.broker.quote(p.symbol)
                    mkt_val += p.quantity * (q.bid or q.last)
                except BrokerError:
                    mkt_val += p.quantity * p.average_price
            return round(free_cash + mkt_val, 2)
        data = self.paper.load()
        total = float(data["cash"])
        for p in data["positions"]:
            try:
                q = self.broker.quote(p["symbol"])
                total += int(p["quantity"]) * (q.bid or q.last)
            except BrokerError:
                total += int(p["quantity"]) * float(p["average_price"])
        return round(total, 2)

    def apply_buy(self, symbol: str, qty: int, price: float, stop: Optional[float]) -> None:
        if self.live:
            return
        data = self.paper.load()
        cost = qty * price * (1.0 + B3_EMOLUMENTS_RATE)
        data["cash"] = round(float(data["cash"]) - cost, 2)
        # Consolida se ja existir (ex.: compras adicionais de LFTB11)
        for p in data["positions"]:
            if root_symbol(p["symbol"]) == root_symbol(symbol):
                old_q = int(p["quantity"])
                new_q = old_q + int(qty)
                p["average_price"] = round((old_q * float(p["average_price"]) + qty * price) / new_q, 2)
                p["quantity"] = new_q
                self.paper.save(data)
                return
        data["positions"].append(
            {
                "ticket": int(datetime.now().timestamp() * 1000) % 2_000_000_000,
                "symbol": symbol,
                "quantity": int(qty),
                "average_price": round(price, 2),
                "opened_date": datetime.now().strftime("%Y-%m-%d"),
                "sl": round(stop, 2) if stop else 0.0,
            }
        )
        self.paper.save(data)

    def apply_sell(self, holding: Holding, price: float, quantity: Optional[int] = None) -> float:
        if self.live:
            return 0.0
        vol = min(abs(int(quantity)) if quantity is not None else holding.quantity, holding.quantity)
        data = self.paper.load()
        proceeds = vol * price * (1.0 - B3_EMOLUMENTS_RATE)
        data["cash"] = round(float(data["cash"]) + proceeds, 2)
        new_positions = []
        for p in data["positions"]:
            if int(p["ticket"]) == holding.ticket:
                rem = int(p["quantity"]) - vol
                if rem > 0:
                    p["quantity"] = rem
                    new_positions.append(p)
            else:
                new_positions.append(p)
        data["positions"] = new_positions
        pnl = (price - holding.average_price) * vol
        data["closed"].append(
            {
                "symbol": holding.symbol,
                "quantity": vol,
                "entry": holding.average_price,
                "exit": round(price, 2),
                "opened_date": holding.opened_date,
                "closed_date": datetime.now().strftime("%Y-%m-%d"),
                "pnl": round(pnl, 2),
            }
        )
        self.paper.save(data)
        return pnl


# --------------------------------------------------------------------------- #
# robo
# --------------------------------------------------------------------------- #
class SwingBot:
    def __init__(self, *, live: bool = False, force: bool = False, strategy: str = "champion") -> None:
        if strategy not in ("champion", "legacy"):
            raise ValueError(f"Estrategia invalida: {strategy}")
        if strategy == "legacy" and live:
            raise RuntimeError("A estrategia 'legacy' foi inativada para LIVE; rode apenas em PAPER.")
        self.strategy = strategy
        self.live = live
        self.force = force
        self.ledger = Ledger()
        self.risk_store = RiskStateStore(RISK_STATE_PATH)
        self.manifest_path = MANIFEST_PATH if strategy == "champion" else LEGACY_MANIFEST_PATH
        self.paper_path = PAPER_PATH if strategy == "champion" else LEGACY_PAPER_PATH

    def _portfolio(self, broker: MT5Broker) -> Portfolio:
        init_cash = LIVE_BUDGET if self.strategy == "legacy" else INITIAL_CAPITAL
        return Portfolio(broker, live=self.live, paper_path=self.paper_path, paper_initial_cash=init_cash)

    # -- cintos de seguranca ------------------------------------------- #
    def _guard_session(self, manifest: dict[str, Any], broker: Optional[MT5Broker] = None) -> None:
        saved = manifest.get("manifest_sha256", "")
        if saved and saved != sha256_manifest(manifest):
            raise RuntimeError("Manifesto corrompido (SHA-256 divergente); execucao abortada.")
        today = datetime.now().strftime("%Y-%m-%d")
        valid = manifest.get("valid_for_session")
        session_date = manifest.get("session_date", "")
        if valid == today or self.force:
            return
        # Tolerancia a feriados da B3: se valid < today mas nenhum pregao ocorreu entre session_date e today
        if valid and valid < today and broker is not None:
            try:
                bars = broker.candles("BOVA11", 5)
                closed_dates = [b["time"] for b in bars if b["time"] < today]
                if closed_dates and closed_dates[-1] == session_date:
                    return
            except BrokerError:
                pass
        raise RuntimeError(
            f"Manifesto e de {valid}, hoje e {today}. Gere um novo scan (ou use --force)."
        )

    def _guard_market_open(self, broker: MT5Broker, symbols: list[str]) -> None:
        stale = []
        for sym in symbols:
            try:
                q = broker.quote(sym)
                if not q.is_fresh(20):
                    stale.append(f"{sym} ({q.time:%H:%M})")
            except BrokerError:
                stale.append(f"{sym} (sem cotacao)")
        if stale:
            raise RuntimeError(
                "Mercado fechado ou sem cotacao atualizada: " + ", ".join(stale)
            )

    def _load_benchmark(self, broker: MT5Broker) -> tuple[str, list[dict[str, Any]]]:
        bova_bars = broker.candles("BOVA11", MAX_BARS)
        try:
            ibov_bars = broker.candles("IBOV", MAX_BARS)
        except BrokerError:
            ibov_bars = []
        if len(bova_bars) >= RS_LOOKBACK_DAYS + 1 and (
            len(ibov_bars) < RS_LOOKBACK_DAYS + 1 or ibov_bars[-1]["time"] < bova_bars[-1]["time"]
        ):
            bench_symbol, bench_bars = "BOVA11", bova_bars
        else:
            bench_symbol, bench_bars = "IBOV", ibov_bars
        if len(bench_bars) < RS_LOOKBACK_DAYS + 1:
            raise RuntimeError(f"Benchmark {bench_symbol} com apenas {len(bench_bars)} barras D1")
        return bench_symbol, bench_bars

    # -- scan ------------------------------------------------------------ #
    def scan(self) -> dict[str, Any]:
        if self.strategy == "legacy":
            return self._scan_legacy()
        return self._scan_champion()

    def _scan_champion(self) -> dict[str, Any]:
        with MT5Broker(dry_run=True) as broker:
            broker.connect()
            port = self._portfolio(broker)
            equity = port.equity()
            cash = port.cash()
            hwm = max(self.ledger.high_water_mark(self.live), equity)

            bench_symbol, bench_bars = self._load_benchmark(broker)
            bench_closes = [b["close"] for b in bench_bars]
            ibov_ret60 = (bench_closes[-1] / bench_closes[-1 - RS_LOOKBACK_DAYS]) - 1.0
            vol_mkt = calc_vol20(bench_closes)

            regime = detect_ibov_regime(bench_bars)
            regime["benchmark_used"] = bench_symbol
            cax = detect_cax_regime(bench_closes)
            regime["cax_regime"] = cax
            session_date = bench_bars[-1]["time"]

            risk_mult, risk_status, _ = self.risk_store.evaluate_risk_mult(
                session_date, equity, hwm, bench_closes[-1]
            )

            # Separa custodia de acoes vs estacionamento de caixa (LFTB11)
            all_holdings = port.holdings()
            eq_holdings = [h for h in all_holdings if h.root_symbol != CASH_PARKING_SYMBOL]
            park_holding = next((h for h in all_holdings if h.root_symbol == CASH_PARKING_SYMBOL), None)

            # Preco de referencia do LFTB11
            lftb_close = 0.0
            try:
                lftb_bars = broker.candles(CASH_PARKING_SYMBOL, 5)
                if lftb_bars:
                    lftb_close = float(lftb_bars[-1]["close"])
            except BrokerError:
                pass
            if lftb_close <= 0.0:
                try:
                    q_l = broker.quote(CASH_PARKING_SYMBOL)
                    lftb_close = float(q_l.last or q_l.ask or q_l.bid)
                except BrokerError:
                    lftb_close = 0.0
            park_value = (park_holding.quantity * lftb_close) if (park_holding and lftb_close > 0) else 0.0

            # 1) Saidas de acoes (regras C ou A)
            planned_exits: list[dict[str, Any]] = []
            held_roots: set[str] = set()
            retained_roots: list[str] = []
            closes_map: dict[str, list[float]] = {}

            for h in eq_holdings:
                held_roots.add(h.root_symbol)
                bars = broker.candles(h.root_symbol, MAX_BARS)
                closes = [b["close"] for b in bars]
                closes_map[h.root_symbol] = closes
                last_close = closes[-1]
                sma5 = calc_sma(closes, SMA_EXIT_PERIOD) or last_close
                days_held = sum(1 for b in bars if b["time"] > h.opened_date)
                dd = (last_close / h.average_price) - 1.0 if h.average_price > 0 else 0.0
                meta = self.risk_store.update_position_meta(h.root_symbol, "A", last_close)
                style = meta.get("style", "A")
                peak_px = float(meta.get("peak_price", last_close))

                reason = None
                if dd <= -DISASTER_STOP_PCT:
                    reason = f"STOP_CATASTROFE ({dd * 100:.2f}%)"
                elif style == "C" and last_close <= peak_px * (1.0 - TRAIL_STOP_C_PCT):
                    reason = f"TRAILING_C_4% (close {last_close:.2f} <= {peak_px * (1.0 - TRAIL_STOP_C_PCT):.2f})"
                elif style != "C" and last_close > sma5:
                    reason = f"SAIDA_SMA5 (close {last_close:.2f} > SMA5 {sma5:.2f})"
                elif days_held >= (MAX_HOLD_C_DAYS if style == "C" else MAX_HOLD_A_DAYS):
                    reason = f"TIME_STOP_{style} ({days_held} pregoes)"

                if reason:
                    planned_exits.append(
                        {
                            "symbol": h.symbol,
                            "root_symbol": h.root_symbol,
                            "quantity": h.quantity,
                            "avg_entry_price": round(h.average_price, 2),
                            "ref_close": round(last_close, 2),
                            "sma5": round(sma5, 2),
                            "holding_days": days_held,
                            "reason": reason,
                            "kind": "EQUITY_EXIT",
                        }
                    )
                else:
                    retained_roots.append(h.root_symbol)

            # 2) Varredura do universo (respeitando regime CAX)
            slots = max(0, MAX_POSITIONS - len(retained_roots))
            scanned: list[dict[str, Any]] = []
            cax_code = cax["code"]

            # Poder de compra total considera caixa livre + valor estacionado em LFTB11 + saidas planejadas
            total_buying_power = cash + park_value + sum(
                e["quantity"] * e["ref_close"] * (1.0 - B3_EMOLUMENTS_RATE) for e in planned_exits
            )

            for sym in UNIVERSE:
                if sym in held_roots:
                    continue
                try:
                    bars = broker.candles(sym, MAX_BARS)
                except BrokerError:
                    continue
                if len(bars) < MIN_BARS:
                    continue
                closes = [b["close"] for b in bars]
                closes_map[sym] = closes
                last_c = closes[-1]
                sma20 = calc_sma(closes, SMA_TREND_PERIOD)
                sma5 = calc_sma(closes, SMA_EXIT_PERIOD)
                r2 = calc_wilder_rsi(closes, 2)[-1]
                vol_s = calc_vol20(closes)
                if sma20 is None or sma5 is None or r2 is None:
                    continue
                rs60 = ((last_c / closes[-1 - RS_LOOKBACK_DAYS]) - 1.0 - ibov_ret60) * 100.0
                tax_exempt = is_tax_exempt_b3_equity(sym)
                est_qty, sizing = compute_champion_qty(
                    equity, total_buying_power, last_c + TICK_SIZE, vol_s, vol_mkt, risk_mult
                )

                if cax_code == "X":
                    status = "REGIME_X_DEFESA_LFTB11"
                elif risk_mult <= 0.0:
                    status = "PAUSA_2ANDAR_VIRTUAL"
                elif cax_code == "C":
                    ok_c, _, _ = eval_continuation_signal(closes, rs60)
                    if not ok_c:
                        status = "AGUARDANDO_SINAL_C"
                    elif est_qty < 1:
                        status = f"SEM_CAIXA ({sizing})"
                    else:
                        status = "SINAL_COMPRA_C"
                else:
                    if last_c <= sma20:
                        status = "ABAIXO_SMA20"
                    elif rs60 <= 0.0:
                        status = "RS60_NEGATIVO"
                    elif r2 >= RSI2_ENTRY_THRESHOLD:
                        status = "AGUARDANDO_IFR2<25"
                    elif est_qty < 1:
                        status = f"SEM_CAIXA ({sizing})"
                    else:
                        status = "SINAL_COMPRA_A"

                scanned.append(
                    {
                        "symbol": sym,
                        "last_date": bars[-1]["time"],
                        "close": round(last_c, 2),
                        "sma20": round(sma20, 2),
                        "sma5": round(sma5, 2),
                        "rsi2": round(r2, 2),
                        "rs60_pct": round(rs60, 2),
                        "vol20_pct": round((vol_s or 0.0) * 100.0, 2),
                        "tax_exempt_20k": tax_exempt,
                        "qualifies": status in ("SINAL_COMPRA_A", "SINAL_COMPRA_C"),
                        "status": status,
                        "sizing_mode": sizing,
                        "score": round(r2 + (-1.5 if tax_exempt else 0.0) - rs60 * 0.05, 4),
                    }
                )

            qualified = sorted([s for s in scanned if s["qualifies"]], key=lambda x: (x["score"], x["rsi2"]))
            projected_bp = total_buying_power
            planned_entries: list[dict[str, Any]] = []
            selected_roots = list(retained_roots)

            for cand in qualified:
                if len(planned_entries) >= slots:
                    break
                sym = cand["symbol"]
                # Diversificacao: bloqueia mesmo setor ou correlacao 60d >= 0.70
                conflict_found = False
                for existing in selected_roots:
                    is_conf, conf_reason = has_conflict(sym, existing, closes_map)
                    if is_conf:
                        cand["status"] = f"CONFLITO_{conf_reason}"
                        cand["qualifies"] = False
                        conflict_found = True
                        break
                if conflict_found:
                    continue

                vol_s = calc_vol20(closes_map[sym])
                qty, sizing = compute_champion_qty(
                    equity, projected_bp, cand["close"] + TICK_SIZE, vol_s, vol_mkt, risk_mult
                )
                if qty < 1:
                    continue
                cost = qty * (cand["close"] + TICK_SIZE) * (1.0 + B3_EMOLUMENTS_RATE)
                projected_bp = max(0.0, projected_bp - cost)
                exec_sym = execution_symbol(sym, qty)
                selected_roots.append(sym)
                planned_entries.append(
                    {
                        "symbol": sym,
                        "execution_symbol": exec_sym,
                        "planned_qty": qty,
                        "style": cax_code,
                        "ref_close_d1": cand["close"],
                        "max_gap_down_open": round(cand["close"] * (1.0 + MAX_OPEN_GAP_DOWN), 2),
                        "rsi2": cand["rsi2"],
                        "rs60_pct": cand["rs60_pct"],
                        "sma20": cand["sma20"],
                        "sma5_target_ref": cand["sma5"],
                        "tax_exempt_20k": cand["tax_exempt_20k"],
                        "stop_catastrofe": round(cand["close"] * (1.0 - DISASTER_STOP_PCT), 2),
                        "estimated_cost_brl": round(cost, 2),
                        "sizing_mode": sizing,
                    }
                )

            # 3) Estacionamento automatico de caixa em LFTB11 (Tesouro Selic / CDI)
            planned_cash_parking: list[dict[str, Any]] = []
            cash_after_eq_exits = cash + sum(
                e["quantity"] * e["ref_close"] * (1.0 - B3_EMOLUMENTS_RATE)
                for e in planned_exits if e.get("kind") == "EQUITY_EXIT"
            )
            needed_for_entries = sum(e["estimated_cost_brl"] for e in planned_entries)

            if needed_for_entries > cash_after_eq_exits and park_holding and lftb_close > 0:
                shortfall = needed_for_entries - cash_after_eq_exits + 5.0
                sell_qty = min(park_holding.quantity, int(math.ceil(shortfall / (lftb_close * (1.0 - B3_EMOLUMENTS_RATE)))))
                if sell_qty > 0:
                    planned_exits.append(
                        {
                            "symbol": park_holding.symbol,
                            "root_symbol": CASH_PARKING_SYMBOL,
                            "quantity": sell_qty,
                            "avg_entry_price": round(park_holding.average_price, 2),
                            "ref_close": round(lftb_close, 2),
                            "sma5": round(lftb_close, 2),
                            "holding_days": 0,
                            "reason": f"RESGATE_CAIXA_CDI (liberar ~{money(shortfall)} para acoes)",
                            "kind": "CASH_PARK_SELL",
                        }
                    )
            elif lftb_close > 0:
                # Estaciona sobra de caixa livre em LFTB11 (respeitando buffer e teto de 97% do budget)
                free_for_park = cash_after_eq_exits - needed_for_entries - CASH_BUFFER_BRL
                max_order_cap = (self.live and LIVE_BUDGET or equity) * 0.97
                budget_park = min(free_for_park, max_order_cap)
                if budget_park >= lftb_close * (1.0 + B3_EMOLUMENTS_RATE):
                    park_qty = int(budget_park / ((lftb_close + TICK_SIZE) * (1.0 + B3_EMOLUMENTS_RATE)))
                    if park_qty >= 1:
                        est_cost = park_qty * (lftb_close + TICK_SIZE) * (1.0 + B3_EMOLUMENTS_RATE)
                        planned_cash_parking.append(
                            {
                                "symbol": CASH_PARKING_SYMBOL,
                                "execution_symbol": CASH_PARKING_SYMBOL,
                                "planned_qty": park_qty,
                                "ref_close_d1": round(lftb_close, 2),
                                "estimated_cost_brl": round(est_cost, 2),
                                "reason": f"ESTACIONAMENTO_CDI (regime {cax_code}, caixa ocioso)",
                            }
                        )

            body: dict[str, Any] = {
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "session_date": session_date,
                "valid_for_session": next_business_day(datetime.strptime(session_date, "%Y-%m-%d")),
                "mode": "LIVE" if self.live else "PAPER",
                "strategy": "CHAMPION_TM_VOL_2TIER_LFTB11",
                "channel": "MT5 nativo (Genial Swing Trade)",
                "universe": UNIVERSE_NAME,
                "equity_total": round(equity, 2),
                "cash_available": round(cash, 2),
                "cash_parked_lftb11": round(park_value, 2),
                "high_water_mark": round(hwm, 2),
                "risk_state": {"multiplier": risk_mult, "status": risk_status, "vol_mkt_pct": round((vol_mkt or 0.0) * 100.0, 2)},
                "ibov_regime": regime,
                "planned_exits": planned_exits,
                "planned_entries": planned_entries,
                "planned_cash_parking": planned_cash_parking,
                "scanned": sorted(scanned, key=lambda z: (z["rsi2"], -z["rs60_pct"])),
            }
            body["manifest_sha256"] = sha256_manifest(body)
            self.manifest_path.write_text(json.dumps(body, indent=2, ensure_ascii=False), encoding="utf-8")
            self.ledger.record_equity(session_date, self.live, equity, cash, hwm)
            self.ledger.record_run(
                "scan", session_date, self.live, "OK",
                {"strategy": "champion", "regime": cax_code, "exits": len(planned_exits),
                 "entries": len(planned_entries), "cash_park": len(planned_cash_parking)},
            )
            return body

    def _scan_legacy(self) -> dict[str, Any]:
        """Estrategia anterior (IFR2 puro + trava fixa 6%/10%) rodando apenas em PAPER."""
        with MT5Broker(dry_run=True) as broker:
            broker.connect()
            port = self._portfolio(broker)
            equity = port.equity()
            cash = port.cash()
            hwm = max(equity, INITIAL_CAPITAL)
            if self.manifest_path.exists():
                try:
                    prev_m = json.loads(self.manifest_path.read_text(encoding="utf-8"))
                    hwm = max(hwm, float(prev_m.get("high_water_mark", 0.0)))
                except Exception:
                    pass

            bench_symbol, bench_bars = self._load_benchmark(broker)
            ibov_closes = [b["close"] for b in bench_bars]
            ibov_ret60 = (ibov_closes[-1] / ibov_closes[-1 - RS_LOOKBACK_DAYS]) - 1.0
            regime = detect_ibov_regime(bench_bars)
            regime["benchmark_used"] = bench_symbol
            session_date = bench_bars[-1]["time"]

            planned_exits: list[dict[str, Any]] = []
            held_roots: set[str] = set()
            retained = 0
            for h in port.holdings():
                held_roots.add(h.root_symbol)
                bars = broker.candles(h.root_symbol, 45)
                closes = [b["close"] for b in bars]
                last_close = closes[-1]
                sma5 = calc_sma(closes, SMA_EXIT_PERIOD) or last_close
                days_held = sum(1 for b in bars if b["time"] > h.opened_date)
                dd = (last_close / h.average_price) - 1.0 if h.average_price > 0 else 0.0
                reason = None
                if dd <= -DISASTER_STOP_PCT:
                    reason = f"STOP_CATASTROFE ({dd * 100:.2f}%)"
                elif last_close > sma5:
                    reason = f"SAIDA_SMA5 (close {last_close:.2f} > SMA5 {sma5:.2f})"
                elif days_held >= MAX_HOLDING_DAYS:
                    reason = f"TIME_STOP ({days_held} pregoes)"
                if reason:
                    planned_exits.append({
                        "symbol": h.symbol, "root_symbol": h.root_symbol, "quantity": h.quantity,
                        "avg_entry_price": round(h.average_price, 2), "ref_close": round(last_close, 2),
                        "sma5": round(sma5, 2), "holding_days": days_held, "reason": reason, "kind": "EQUITY_EXIT",
                    })
                else:
                    retained += 1

            slots = max(0, MAX_POSITIONS - retained)
            scanned: list[dict[str, Any]] = []
            for sym in UNIVERSE:
                if sym in held_roots:
                    continue
                try:
                    bars = broker.candles(sym, MAX_BARS)
                except BrokerError:
                    continue
                if len(bars) < MIN_BARS:
                    continue
                closes = [b["close"] for b in bars]
                last_c = closes[-1]
                sma20 = calc_sma(closes, SMA_TREND_PERIOD)
                sma5 = calc_sma(closes, SMA_EXIT_PERIOD)
                r2 = calc_wilder_rsi(closes, 2)[-1]
                if sma20 is None or sma5 is None or r2 is None:
                    continue
                rs60 = ((last_c / closes[-1 - RS_LOOKBACK_DAYS]) - 1.0 - ibov_ret60) * 100.0
                tax_exempt = is_tax_exempt_b3_equity(sym)
                est_qty, sizing = compute_half_kelly_qty(equity, cash, last_c + TICK_SIZE, hwm)
                if last_c <= sma20:
                    status = "ABAIXO_SMA20"
                elif rs60 <= 0.0:
                    status = "RS60_NEGATIVO"
                elif r2 >= RSI2_ENTRY_THRESHOLD:
                    status = "AGUARDANDO_IFR2<25"
                elif est_qty < 1:
                    status = f"SEM_CAIXA_PARA_1_COTA ({sizing})"
                else:
                    status = "SINAL_COMPRA"
                scanned.append({
                    "symbol": sym, "last_date": bars[-1]["time"], "close": round(last_c, 2),
                    "sma20": round(sma20, 2), "sma5": round(sma5, 2), "rsi2": round(r2, 2),
                    "rs60_pct": round(rs60, 2), "tax_exempt_20k": tax_exempt,
                    "qualifies": status == "SINAL_COMPRA", "status": status, "sizing_mode": sizing,
                    "score": round(r2 + (-1.5 if tax_exempt else 0.0) - rs60 * 0.05, 4),
                })

            qualified = sorted([s for s in scanned if s["qualifies"]], key=lambda x: (x["score"], x["rsi2"]))
            projected_cash = cash + sum(e["quantity"] * e["ref_close"] * (1.0 - B3_EMOLUMENTS_RATE) for e in planned_exits)
            planned_entries: list[dict[str, Any]] = []
            for cand in qualified[:slots]:
                qty, sizing = compute_half_kelly_qty(equity, projected_cash, cand["close"] + TICK_SIZE, hwm)
                if qty < 1:
                    continue
                cost = qty * (cand["close"] + TICK_SIZE) * (1.0 + B3_EMOLUMENTS_RATE)
                projected_cash = max(0.0, projected_cash - cost)
                planned_entries.append({
                    "symbol": cand["symbol"], "execution_symbol": execution_symbol(cand["symbol"], qty),
                    "planned_qty": qty, "style": "A", "ref_close_d1": cand["close"],
                    "max_gap_down_open": round(cand["close"] * (1.0 + MAX_OPEN_GAP_DOWN), 2),
                    "rsi2": cand["rsi2"], "rs60_pct": cand["rs60_pct"], "sma20": cand["sma20"],
                    "sma5_target_ref": cand["sma5"], "tax_exempt_20k": cand["tax_exempt_20k"],
                    "stop_catastrofe": round(cand["close"] * (1.0 - DISASTER_STOP_PCT), 2),
                    "estimated_cost_brl": round(cost, 2), "sizing_mode": sizing,
                })

            body: dict[str, Any] = {
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "session_date": session_date,
                "valid_for_session": next_business_day(datetime.strptime(session_date, "%Y-%m-%d")),
                "mode": "PAPER",
                "strategy": "LEGACY_IFR2_HWM",
                "channel": "MT5 nativo (PAPER paralelo)",
                "universe": UNIVERSE_NAME,
                "equity_total": round(equity, 2),
                "cash_available": round(cash, 2),
                "high_water_mark": round(hwm, 2),
                "ibov_regime": regime,
                "planned_exits": planned_exits,
                "planned_entries": planned_entries,
                "planned_cash_parking": [],
                "scanned": sorted(scanned, key=lambda z: (z["rsi2"], -z["rs60_pct"])),
            }
            body["manifest_sha256"] = sha256_manifest(body)
            self.manifest_path.write_text(json.dumps(body, indent=2, ensure_ascii=False), encoding="utf-8")
            self.ledger.record_run(
                "scan_legacy", session_date, False, "OK",
                {"strategy": "legacy", "exits": len(planned_exits), "entries": len(planned_entries)},
            )
            return body

    # -- execute --------------------------------------------------------- #
    def execute(self) -> dict[str, Any]:
        if not self.manifest_path.exists():
            raise RuntimeError("Manifesto nao encontrado. Rode 'scan' depois do fechamento.")
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))

        run_mode = "execute" if self.strategy == "champion" else "execute_legacy"
        session = datetime.now().strftime("%Y-%m-%d")
        if self.ledger.already_ran(run_mode, session, self.live) and not self.force:
            raise RuntimeError(f"Execucao de {session} ({self.strategy}/{'LIVE' if self.live else 'PAPER'}) ja realizada.")

        with MT5Broker(dry_run=not self.live) as broker:
            broker.connect()
            self._guard_session(manifest, broker=broker)
            port = self._portfolio(broker)

            planned_exits = manifest.get("planned_exits", [])
            planned_entries = manifest.get("planned_entries", [])
            planned_park = manifest.get("planned_cash_parking", [])

            involved = (
                [e["symbol"] for e in planned_exits]
                + [e.get("execution_symbol") or execution_symbol(e["symbol"], int(e.get("planned_qty", 1))) for e in planned_entries]
                + [e["symbol"] for e in planned_park]
            )
            if not involved:
                self.ledger.record_run(run_mode, session, self.live, "OK", {"note": "sem ordens planejadas"})
                return {"session_date": session, "note": "manifesto sem saidas, entradas nem estacionamento",
                        "live": self.live, "strategy": self.strategy, "orders": []}

            self._guard_market_open(broker, sorted(set(involved)))

            orders: list[dict[str, Any]] = []
            skipped: list[dict[str, Any]] = []

            # PASSO 1 - Saidas (acoes + eventual resgate parcial de LFTB11)
            holdings = {h.root_symbol: h for h in port.holdings()}
            for ex in planned_exits:
                h = holdings.get(ex["root_symbol"])
                if h is None:
                    skipped.append({"symbol": ex["root_symbol"], "reason": "SEM_CUSTODIA"})
                    continue
                qty_to_sell = int(ex.get("quantity", h.quantity))
                result = self._sell(port, h, ex["reason"], quantity=qty_to_sell)
                orders.append(result)
                if result["ok"]:
                    if qty_to_sell >= h.quantity:
                        holdings.pop(ex["root_symbol"], None)
                        if self.strategy == "champion" and h.root_symbol != CASH_PARKING_SYMBOL:
                            self.risk_store.clear_position_meta(h.root_symbol)

            # PASSO 2 - Entradas em acoes
            current_eq = {h.root_symbol for h in port.holdings() if h.root_symbol != CASH_PARKING_SYMBOL}
            slots = max(0, MAX_POSITIONS - len(current_eq))
            hwm = max(self.ledger.high_water_mark(self.live), port.equity())
            risk_mult = float(manifest.get("risk_state", {}).get("multiplier", 1.0))

            for ent in planned_entries[:slots]:
                sym = ent["symbol"]
                if sym in current_eq:
                    skipped.append({"symbol": sym, "reason": "JA_EM_CUSTODIA"})
                    continue
                planned_exec = ent.get("execution_symbol") or execution_symbol(sym, int(ent.get("planned_qty", 1)))
                quote = broker.quote(planned_exec)
                ref_close = float(ent["ref_close_d1"])
                open_px = quote.open or quote.ask
                gap = (open_px / ref_close) - 1.0 if (open_px and ref_close) else 0.0
                if gap < MAX_OPEN_GAP_DOWN:
                    skipped.append({"symbol": planned_exec, "reason": f"GAP_DOWN {gap * 100:.2f}%"})
                    continue
                if not quote.is_book_healthy(MAX_BOOK_SPREAD_PCT):
                    skipped.append({"symbol": planned_exec, "reason": f"SPREAD {quote.spread_pct * 100:.2f}%"})
                    continue

                if self.strategy == "champion":
                    # Usa quantidade planejada limitada pelo caixa disponivel atual
                    max_by_cash = int(port.cash() / ((quote.ask + TICK_SIZE) * (1.0 + B3_EMOLUMENTS_RATE)))
                    qty = min(int(ent["planned_qty"]), max_by_cash)
                    sizing = ent.get("sizing_mode", "CHAMPION")
                else:
                    qty, sizing = compute_half_kelly_qty(port.equity(), port.cash(), quote.ask + TICK_SIZE, hwm)

                if qty < 1:
                    skipped.append({"symbol": planned_exec, "reason": f"SEM_CAIXA ({sizing})"})
                    continue
                stop_ref = round(quote.ask * (1.0 - DISASTER_STOP_PCT), 2)
                any_ok = False
                last_price = quote.ask
                for leg_sym, leg_qty in split_b3_orders(sym, qty):
                    result = self._buy(port, leg_sym, leg_qty, stop_ref, ent["rsi2"], gap, purpose="ENTRY")
                    orders.append(result)
                    if result["ok"]:
                        any_ok = True
                        last_price = result["price"]
                if any_ok:
                    current_eq.add(sym)
                    if self.strategy == "champion":
                        self.risk_store.set_position_style(sym, ent.get("style", "A"), last_price)

            # PASSO 3 - Estacionamento de caixa ocioso em LFTB11 (somente champion)
            if self.strategy == "champion":
                for pk in planned_park:
                    sym = pk["symbol"]
                    quote = broker.quote(sym)
                    if not quote.is_book_healthy(0.005):  # spread maximo 0.5% para ETF CDI
                        skipped.append({"symbol": sym, "reason": f"SPREAD_CDI {quote.spread_pct * 100:.3f}%"})
                        continue
                    avail = max(0.0, port.cash() - CASH_BUFFER_BRL)
                    cap = (LIVE_BUDGET if self.live else port.equity()) * 0.97
                    budget = min(avail, cap)
                    qty = min(int(pk["planned_qty"]), int(budget / ((quote.ask + TICK_SIZE) * (1.0 + B3_EMOLUMENTS_RATE))))
                    if qty < 1:
                        skipped.append({"symbol": sym, "reason": "SEM_CAIXA_PARA_LFTB11"})
                        continue
                    result = self._buy(port, sym, qty, None, 0.0, 0.0, purpose="CASH_PARK")
                    orders.append(result)

            status = "OK" if all(o["ok"] for o in orders) else "PARTIAL"
            report = {
                "executed_at": datetime.now().isoformat(timespec="seconds"),
                "session_date": session,
                "live": self.live,
                "strategy": self.strategy,
                "orders": orders,
                "skipped": skipped,
                "equity_after": round(port.equity(), 2),
                "cash_after": round(port.cash(), 2),
            }
            self.ledger.record_run(run_mode, session, self.live, status, report)
            suffix = "" if self.strategy == "champion" else "_legacy"
            (STATE_DIR / f"swing_mt5_exec{suffix}_{session}.json").write_text(
                json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            return report

    def _buy(self, port: Portfolio, symbol: str, qty: int, stop: Optional[float],
             rsi2: float, gap: float, purpose: str = "ENTRY") -> dict[str, Any]:
        comment = "CDI LFTB11" if purpose == "CASH_PARK" else f"SWING {rsi2:.0f}"
        try:
            res: OrderResult = port.broker.send(
                symbol, "BUY", qty, sl=None,
                comment=comment,
                max_notional_brl=port.live_budget,
            )
        except BrokerError as exc:
            self.ledger.record_order(session_date=datetime.now().strftime("%Y-%m-%d"),
                                     live=self.live, purpose=purpose, symbol=symbol, side="BUY",
                                     quantity=qty, price=0.0, stop=stop, retcode=None,
                                     status="ERROR", comment=str(exc))
            return {"ok": False, "symbol": symbol, "side": "BUY", "quantity": qty,
                    "error": str(exc), "simulated": port.broker.dry_run}
        if res.ok:
            port.apply_buy(symbol, qty, res.price, stop)
        self.ledger.record_order(session_date=datetime.now().strftime("%Y-%m-%d"),
                                 live=self.live, purpose=purpose, symbol=symbol, side="BUY",
                                 quantity=qty, price=res.price, stop=stop, retcode=res.retcode,
                                 status="FILLED" if res.ok else "REJECTED", comment=res.comment)
        out = res.as_dict()
        out["stop"] = stop
        out["gap_open_pct"] = round(gap * 100, 2)
        out["purpose"] = purpose
        return out

    def _sell(self, port: Portfolio, holding: Holding, reason: str,
              quantity: Optional[int] = None) -> dict[str, Any]:
        vol = min(abs(int(quantity)) if quantity is not None else holding.quantity, holding.quantity)
        purpose = "CASH_UNPARK" if holding.root_symbol == CASH_PARKING_SYMBOL else "EXIT"
        try:
            quote = port.broker.quote(holding.symbol)
            if port.broker.dry_run:
                res = OrderResult(True, 0, "SIMULADO (dry-run, nada enviado)", holding.symbol,
                                  "SELL", vol, quote.bid, simulated=True)
            else:
                pos = next((p for p in port.broker.positions() if p.ticket == holding.ticket), None)
                if pos is None:
                    return {"ok": False, "symbol": holding.symbol, "error": "posicao nao encontrada"}
                res = port.broker.close_position(pos, comment="swing exit", quantity=vol)
        except BrokerError as exc:
            self.ledger.record_order(session_date=datetime.now().strftime("%Y-%m-%d"),
                                     live=self.live, purpose=purpose, symbol=holding.symbol, side="SELL",
                                     quantity=vol, price=0.0, stop=None, retcode=None,
                                     status="ERROR", comment=str(exc))
            return {"ok": False, "symbol": holding.symbol, "side": "SELL", "error": str(exc)}
        pnl = port.apply_sell(holding, res.price, quantity=vol) if res.ok else 0.0
        self.ledger.record_order(session_date=datetime.now().strftime("%Y-%m-%d"),
                                 live=self.live, purpose=purpose, symbol=holding.symbol, side="SELL",
                                 quantity=vol, price=res.price, stop=None,
                                 retcode=res.retcode, status="FILLED" if res.ok else "REJECTED",
                                 comment=f"{reason} | {res.comment}")
        out = res.as_dict()
        out["reason"] = reason
        out["pnl"] = round(pnl, 2)
        out["purpose"] = purpose
        return out


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def print_status(bot: SwingBot) -> None:
    with MT5Broker(dry_run=True) as broker:
        info = broker.connect()
        legacy_port = Portfolio(broker, live=False, paper_path=LEGACY_PAPER_PATH, paper_initial_cash=LIVE_BUDGET)
        print("=" * 78)
        print("  ROBO SWING B3 - GENIAL MT5 (CHAMPION CAX + VOL + 2 ANDARES + LFTB11)")
        print("=" * 78)
        print(f"  Conta {info['account']} @ {info['server']} | saldo {money(info['balance'])} | "
              f"patrimonio {money(info['equity'])} | margem livre {money(info['margin_free'])}")
        print(f"  Algo Trading: terminal={info['terminal_trade_allowed']} "
              f"conta={info['trade_allowed']} expert={info['trade_expert']} "
              f"api_bloqueada={info['tradeapi_disabled']}")
        if info["balance"] <= 0.0 and info["equity"] <= 0.0:
            print(f"  [INFO] Genial MT5 Swing Trade usa limite automatico do OMS sobre o saldo")
            print(f"         em conta corrente (teto operacional configurado: {money(LIVE_BUDGET)}).")

        live_positions = broker.positions()
        eq_pos = [p for p in live_positions if p.root_symbol != CASH_PARKING_SYMBOL]
        cdi_pos = [p for p in live_positions if p.root_symbol == CASH_PARKING_SYMBOL]
        print(f"\n  Custodia real — Acoes ({len(eq_pos)}) | Caixa CDI {CASH_PARKING_SYMBOL} ({len(cdi_pos)}):")
        for p in live_positions:
            tag = "[CDI]" if p.root_symbol == CASH_PARKING_SYMBOL else "[ACOES]"
            print(f"    {tag:7s} #{p.ticket} {p.symbol:8s} {p.quantity:>5} @ {money(p.average_price)} "
                  f"| aberta {p.opened_date} | P&L {money(p.profit)}")
        if not live_positions:
            print("    (vazia)")

        ldata = legacy_port.paper.load()
        print(f"\n  Estrategia ANTERIOR (LEGACY PAPER): caixa {money(ldata['cash'])} | "
              f"posicoes {len(ldata['positions'])} | fechadas {len(ldata['closed'])}")
        for p in ldata["positions"]:
            print(f"    {p['symbol']:8s} {p['quantity']:>3} @ {money(p['average_price'])} "
                  f"| desde {p['opened_date']} | SL {p.get('sl')}")

        if MANIFEST_PATH.exists():
            m = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            cax = m.get("ibov_regime", {}).get("cax_regime", {})
            rs = m.get("risk_state", {})
            print(f"\n  Manifesto LIVE ({m.get('strategy', 'CHAMPION')}): "
                  f"sessao {m['session_date']} -> valido para {m['valid_for_session']}")
            if cax:
                print(f"    regime CAX : {cax.get('code')} ({cax.get('label')}) | "
                      f"dist SMA50 {cax.get('dist_sma50_pct', 0):+.2f}%")
            if rs:
                print(f"    freio 2and : {rs.get('status')} | vol mercado {rs.get('vol_mkt_pct', 0):.2f}%/d")
            print(f"    saidas planejadas       : {len(m.get('planned_exits', []))}")
            for e in m.get("planned_exits", []):
                print(f"      - {e['quantity']} {e['symbol']}: {e['reason']}")
            print(f"    entradas acoes          : {len(m.get('planned_entries', []))}")
            for e in m.get("planned_entries", []):
                print(f"      + {e['planned_qty']} {e.get('execution_symbol', e['symbol'])} "
                      f"~{money(e['estimated_cost_brl'])} | estilo {e.get('style')} | stop {money(e['stop_catastrofe'])}")
            print(f"    estacionamento {CASH_PARKING_SYMBOL:7s} : {len(m.get('planned_cash_parking', []))}")
            for pk in m.get("planned_cash_parking", []):
                print(f"      + {pk['planned_qty']} {pk['symbol']} ~{money(pk['estimated_cost_brl'])} | {pk['reason']}")
        else:
            print("\n  Manifesto: ainda nao gerado (rode 'scan')")

        runs = bot.ledger.last_runs(6)
        if runs:
            print("\n  Ultimas execucoes:")
            for r in runs:
                print(f"    {r['ts']} | {r['mode']:14s} {r['session_date']} | "
                      f"{'LIVE' if r['live'] else 'PAPER'} | {r['status']}")


def print_report(bot: SwingBot) -> None:
    curve = bot.ledger.equity_curve(live=True)
    print("=" * 78)
    print("  RELATORIO DO LEDGER")
    print("=" * 78)
    if curve:
        first, last = curve[0], curve[-1]
        print(f"  Equity LIVE: {money(last['equity'])} (inicio {money(first['equity'])}) "
              f"| HWM {money(last['hwm'])}")
    orders = bot.ledger.orders(15)
    print(f"\n  Ultimas ordens ({len(orders)}):")
    for o in orders:
        print(f"    {o['ts']} {o['purpose']:10s} {o['symbol']:8s} {o['side']:4s} {o['quantity']:>4} "
              f"@ {o['price']:>8.2f} | {o['status']} | {o['comment'][:40]}")


def _append_log(msg: str) -> None:
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with (LOG_DIR / "swing_mt5_bot.log").open("a", encoding="utf-8") as fh:
            fh.write(f"[{datetime.now().isoformat(timespec='seconds')}] {msg}\n")
    except Exception:
        pass


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Robo swing B3 — Genial MT5 (CHAMPION CAX + LFTB11)")
    ap.add_argument("command", choices=["scan", "execute", "status", "report"])
    ap.add_argument("--live", action="store_true", help="ordens reais (exige GENIAL_LIVE_AUTHORIZED=1)")
    ap.add_argument("--force", action="store_true", help="ignora checagem de data / execucao repetida")
    ap.add_argument("--strategy", choices=["champion", "legacy"], default="champion",
                    help="champion (nova validada, LIVE/PAPER) ou legacy (anterior, somente PAPER)")
    args = ap.parse_args(argv)

    bot = SwingBot(live=args.live, force=args.force, strategy=args.strategy)
    try:
        if args.command == "scan":
            body = bot.scan()
            cax_code = body.get("ibov_regime", {}).get("cax_regime", {}).get("code", "-")
            _append_log(
                f"SCAN {body['mode']} [{args.strategy}] reg={cax_code} "
                f"{body['session_date']}->{body['valid_for_session']} "
                f"eq={body['equity_total']:.2f} exits={len(body['planned_exits'])} "
                f"entries={len(body['planned_entries'])} park={len(body.get('planned_cash_parking', []))}"
            )
            print("=" * 78)
            print(f"  SCAN [{args.strategy.upper()}] {body['session_date']} -> valido para {body['valid_for_session']} "
                  f"| modo {body['mode']}")
            print("=" * 78)
            ib = body["ibov_regime"]
            cax = ib.get("cax_regime", {})
            print(f"  Benchmark {ib.get('benchmark_used')} {ib['ibov_close']:.2f} | ret60 {ib['ibov_ret60_pct']:+.2f}% | "
                  f"regime CAX={cax.get('code', '-')} ({cax.get('label', '-')})")
            print(f"  Patrimonio {money(body['equity_total'])} | caixa livre {money(body['cash_available'])} | "
                  f"parked {CASH_PARKING_SYMBOL} {money(body.get('cash_parked_lftb11', 0.0))}")
            print(f"  Saidas: {len(body['planned_exits'])} | Entradas acoes: {len(body['planned_entries'])} | "
                  f"Estacionamento CDI: {len(body.get('planned_cash_parking', []))}")
            for e in body["planned_exits"]:
                print(f"    - VENDER {e['quantity']} {e['symbol']} | {e['reason']}")
            for e in body["planned_entries"]:
                print(f"    + COMPRAR {e['planned_qty']} {e.get('execution_symbol', e['symbol'])} "
                      f"~{money(e['estimated_cost_brl'])} | estilo {e.get('style')} | stop {money(e['stop_catastrofe'])}")
            for pk in body.get("planned_cash_parking", []):
                print(f"    + ESTACIONAR {pk['planned_qty']} {pk['symbol']} "
                      f"~{money(pk['estimated_cost_brl'])} | {pk['reason']}")
            print(f"\n  Manifesto: {bot.manifest_path}")
        elif args.command == "execute":
            rep = bot.execute()
            _append_log(
                f"EXECUTE {'LIVE' if bot.live else 'PAPER'} [{args.strategy}] {rep.get('session_date')} "
                f"orders={len(rep.get('orders', []))} skipped={len(rep.get('skipped', []))} note={rep.get('note', '')}"
            )
            print(json.dumps(rep, indent=2, ensure_ascii=False))
        elif args.command == "status":
            print_status(bot)
        else:
            print_report(bot)
        return 0
    except (BrokerError, RuntimeError) as exc:
        _append_log(f"ERRO {args.command} [{args.strategy}] live={args.live}: {exc}")
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
