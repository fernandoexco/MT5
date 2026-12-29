"""Motor da estrategia campea validada (29/12/2026):
Tatica por Mercado (CAX) + Dimensionamento por Volatilidade + Diversificacao
+ Freio em 2 Andares com Treino Virtual + Estacionamento de Caixa em LFTB11.

Validado em research/solucao_gestao_risco_20261229/README.md:
- 2021-2026 (BOVA11): +146,3% (CDI 85% liq.) / +169,1% (CDI 100%), DD -11,6%,
  Placebo p97-p98 (>95%), 100% (81/81) estabilidade, sobrevive estresse 2x/3x.
"""

from __future__ import annotations

import json
import math
import pathlib
from datetime import datetime, timedelta
from typing import Any, Optional

from swing_smart_trader_engine import (
    B3_EMOLUMENTS_RATE,
    SLOT_ALLOCATION_PCT,
    calc_sma,
    calc_wilder_rsi,
)

CASH_PARKING_SYMBOL = "LFTB11"
CASH_BUFFER_BRL = 15.0

ASSET_VOL_TARGET = 0.010   # 1,0%/dia alvo de risco por ativo (vol20)
MKT_VOL_TARGET = 0.012     # 1,2%/dia alvo de volatilidade do indice (vol20)
MKT_VOL_FLOOR = 0.30       # piso de reducao pela volatilidade de mercado
CORR_THRESHOLD = 0.70      # bloqueia 2a posicao se correlacao 60d >= 0,70

SOFT_DD = 0.06
SOFT_MULT = 0.50
HARD_DD = 0.10
PROBE_MULT = 0.50
GRADUATE_GAIN = 0.025      # +2,5% desde a reentrada para voltar a 1,0x
VIRTUAL_WIN_LONG = 42
VIRTUAL_WIN_SHORT = 21
VIRTUAL_MIN_TRADES = 3

TRAIL_STOP_C_PCT = 0.04    # trailing stop de 4% na estrategia de continuacao (C)
MAX_HOLD_C_DAYS = 12       # time stop de 12 pregoes na continuacao (C)
MAX_HOLD_A_DAYS = 5        # time stop de 5 pregoes no IFR2 (A)

SECTOR_MAP: dict[str, str] = {
    "PETR4": "petroleo",
    "VALE3": "materiais",
    "ITUB4": "bancos",
    "BBDC4": "bancos",
    "BBAS3": "bancos",
    "WEGE3": "industria",
    "GGBR4": "materiais",
    "ABEV3": "consumo",
    "EGIE3": "energia",
    "SUZB3": "materiais",
    "AMZO34": "BDR",
    "AAPL34": "BDR",
    "GOGL34": "BDR",
    "NVDC34": "BDR",
    "SMAL11": "ETF",
    "BOVA11": "ETF",
}

# Feriados nacionais / B3 conhecidos (2026-2027) para evitar manifesto com data invalida
B3_HOLIDAYS: set[str] = {
    "2026-01-01", "2026-02-16", "2026-02-17", "2026-04-03", "2026-04-21",
    "2026-05-01", "2026-06-04", "2026-09-07", "2026-10-12", "2026-11-02",
    "2026-11-15", "2026-11-20", "2026-12-24", "2026-12-25", "2026-12-31",
    "2027-01-01", "2027-02-08", "2027-02-09", "2027-03-26", "2027-04-21",
    "2027-05-01", "2027-05-27", "2027-09-07", "2027-10-12", "2027-11-02",
    "2027-11-15", "2027-11-20", "2027-12-24", "2027-12-25", "2027-12-31",
}


def next_b3_session_day(base: datetime) -> str:
    d = base + timedelta(days=1)
    while d.weekday() >= 5 or d.strftime("%Y-%m-%d") in B3_HOLIDAYS:
        d += timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def detect_cax_regime(bench_closes: list[float]) -> dict[str, Any]:
    """Classifica o regime do indice pela SMA50 atual vs SMA50 de 10 pregoes atras.

    - C (Alta):   close > SMA50 > SMA50_10d -> Continuacao (C)
    - X (Baixa):  close < SMA50 < SMA50_10d -> Caixa / LFTB11 (X)
    - A (Neutro): demais casos              -> Reversao IFR2 (A)
    """
    if len(bench_closes) < 60:
        return {"code": "A", "label": "NEUTRO_IFR2", "sma50": 0.0, "sma50_10d_ago": 0.0}
    c_now = bench_closes[-1]
    sma50_now = sum(bench_closes[-50:]) / 50.0
    sma50_old = sum(bench_closes[-60:-10]) / 50.0
    if c_now > sma50_now > sma50_old:
        code, label = "C", "ALTA_CONTINUACAO"
    elif c_now < sma50_now < sma50_old:
        code, label = "X", "BAIXA_CAIXA_LFTB11"
    else:
        code, label = "A", "NEUTRO_IFR2"
    return {
        "code": code,
        "label": label,
        "close": round(c_now, 2),
        "sma50": round(sma50_now, 2),
        "sma50_10d_ago": round(sma50_old, 2),
        "dist_sma50_pct": round((c_now / sma50_now - 1.0) * 100.0, 2) if sma50_now else 0.0,
    }


def _daily_returns(closes: list[float]) -> list[float]:
    return [(closes[i] / closes[i - 1]) - 1.0 for i in range(1, len(closes)) if closes[i - 1] > 0]


def calc_vol20(closes: list[float]) -> Optional[float]:
    rets = _daily_returns(closes[-21:])
    if len(rets) < 20:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    return math.sqrt(var) if var > 0 else 0.0


def calc_corr60(closes_a: list[float], closes_b: list[float]) -> float:
    ra = _daily_returns(closes_a[-61:])
    rb = _daily_returns(closes_b[-61:])
    n = min(len(ra), len(rb))
    if n < 30:
        return 0.0
    ra, rb = ra[-n:], rb[-n:]
    ma = sum(ra) / n
    mb = sum(rb) / n
    cov = sum((a - ma) * (b - mb) for a, b in zip(ra, rb))
    va = sum((a - ma) ** 2 for a in ra)
    vb = sum((b - mb) ** 2 for b in rb)
    denom = math.sqrt(va * vb)
    return (cov / denom) if denom > 1e-12 else 0.0


def has_conflict(sym_a: str, sym_b: str, closes_map: dict[str, list[float]]) -> tuple[bool, str]:
    if sym_a == sym_b:
        return True, "MESMO_ATIVO"
    if SECTOR_MAP.get(sym_a) and SECTOR_MAP.get(sym_a) == SECTOR_MAP.get(sym_b):
        return True, f"MESMO_SETOR({SECTOR_MAP[sym_a]})"
    ca = closes_map.get(sym_a)
    cb = closes_map.get(sym_b)
    if ca and cb:
        corr = calc_corr60(ca, cb)
        if corr >= CORR_THRESHOLD:
            return True, f"CORR60({corr:.2f})"
    return False, ""


def eval_continuation_signal(closes: list[float], rs60_pct: float) -> tuple[bool, float, float]:
    """Regra 'C' (Continuacao em tendencia de alta):
    - Hoje: close >= 0.97 * SMA20, RS60 > 0, close > close[D-1]
    - Ontem (D-1): close >= 0.97 * SMA20_prev, RS60_prev > 0 (aproximado por RS60>0), IFR2(D-1) < 25.
    """
    if len(closes) < 25:
        return False, 100.0, 0.0
    sma20_now = calc_sma(closes, 20)
    sma20_prev = calc_sma(closes[:-1], 20)
    rsi_series = calc_wilder_rsi(closes, 2)
    if sma20_now is None or sma20_prev is None or len(rsi_series) < 2:
        return False, 100.0, 0.0
    r2_now = rsi_series[-1]
    r2_prev = rsi_series[-2]
    if r2_now is None or r2_prev is None:
        return False, 100.0, 0.0
    c_now = closes[-1]
    c_prev = closes[-2]
    flex_now = (c_now >= 0.97 * sma20_now) and (rs60_pct > 0.0)
    flex_prev = (c_prev >= 0.97 * sma20_prev) and (r2_prev < 25.0)
    ok = flex_now and flex_prev and (c_now > c_prev)
    return ok, float(r2_now), float(sma20_now)


def compute_champion_slot_weight(vol_asset: Optional[float], vol_mkt: Optional[float]) -> float:
    if vol_asset is None or vol_asset <= 1e-9:
        return 0.0
    w = min(SLOT_ALLOCATION_PCT, ASSET_VOL_TARGET / vol_asset)
    if vol_mkt is not None and vol_mkt > 1e-9:
        m_scale = min(1.0, max(MKT_VOL_FLOOR, MKT_VOL_TARGET / vol_mkt))
        w *= m_scale
    return w


def compute_champion_qty(
    equity: float,
    available_cash: float,
    price: float,
    vol_asset: Optional[float],
    vol_mkt: Optional[float],
    risk_mult: float,
) -> tuple[int, str]:
    if risk_mult <= 0.0 or price <= 0.0 or equity <= 0.0:
        return 0, "PAUSADO_2ANDAR"
    w = compute_champion_slot_weight(vol_asset, vol_mkt)
    if w <= 0.0:
        return 0, "SEM_VOL20"
    budget = min(available_cash, equity * w * risk_mult)
    if budget <= 0.0:
        return 0, "SEM_CAIXA"
    qty = int(budget / (price * (1.0 + B3_EMOLUMENTS_RATE)))
    tag = f"VOL_W={w*100:.1f}%_M={risk_mult:.2f}"
    return max(0, qty), tag


class RiskStateStore:
    """Persiste estado do Freio em 2 Andares, Treino Virtual e metadados de posicoes."""

    def __init__(self, path: pathlib.Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.save(self._default())

    @staticmethod
    def _default() -> dict[str, Any]:
        return {
            "in_pause": False,
            "recovery_stage": 0,      # 0=normal, 1=sonda (0.5x)
            "reentry_nav": None,
            "pause_count": 0,
            "reentry_count": 0,
            "positions_meta": {},     # root_symbol -> {"style": "C"|"A", "peak_price": float}
            "virtual_nav_history": [],  # [{"date": str, "nav": float}]
            "virtual_trades": [],       # [{"date": str, "ret": float}]
            "last_updated": None,
        }

    def load(self) -> dict[str, Any]:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        base = self._default()
        base.update(data)
        return base

    def save(self, data: dict[str, Any]) -> None:
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def update_position_meta(self, root_sym: str, style: str, price: float) -> dict[str, Any]:
        st = self.load()
        meta = st["positions_meta"].get(root_sym, {"style": style, "peak_price": price})
        meta["peak_price"] = max(float(meta.get("peak_price", price)), float(price))
        st["positions_meta"][root_sym] = meta
        self.save(st)
        return meta

    def set_position_style(self, root_sym: str, style: str, entry_price: float) -> None:
        st = self.load()
        st["positions_meta"][root_sym] = {"style": style, "peak_price": float(entry_price)}
        self.save(st)

    def clear_position_meta(self, root_sym: str) -> None:
        st = self.load()
        st["positions_meta"].pop(root_sym, None)
        self.save(st)

    def evaluate_risk_mult(
        self,
        session_date: str,
        equity: float,
        hwm: float,
        bench_close: float,
    ) -> tuple[float, str, dict[str, Any]]:
        """Atualiza o estado do freio em 2 andares e devolve (mult, status_str, state_dict)."""
        st = self.load()
        dd = (hwm - equity) / hwm if hwm > 0 else 0.0
        nav = equity / hwm if hwm > 0 else 1.0

        # Registra historico diario de referencia virtual (se ainda nao gravou a data)
        vhist: list[dict[str, Any]] = st["virtual_nav_history"]
        if not vhist or vhist[-1]["date"] != session_date:
            vhist.append({"date": session_date, "nav": round(bench_close, 4)})
            if len(vhist) > 120:
                del vhist[:-120]

        if not st["in_pause"] and dd >= HARD_DD:
            st["in_pause"] = True
            st["recovery_stage"] = 0
            st["reentry_nav"] = None
            st["pause_count"] = int(st.get("pause_count", 0)) + 1
        elif st["in_pause"]:
            # Verifica recuperacao objetiva da curva virtual
            can_reenter = False
            if len(vhist) > VIRTUAL_WIN_LONG:
                v_now = vhist[-1]["nav"]
                v_long = vhist[-1 - VIRTUAL_WIN_LONG]["nav"]
                v_short = vhist[-1 - VIRTUAL_WIN_SHORT]["nav"]
                vtrades = st.get("virtual_trades", [])
                trades_ok = True
                if len(vtrades) >= VIRTUAL_MIN_TRADES:
                    avg_t = sum(t["ret"] for t in vtrades[-VIRTUAL_MIN_TRADES:]) / VIRTUAL_MIN_TRADES
                    trades_ok = avg_t > 0.0
                if v_now > v_long and v_now > v_short and trades_ok:
                    can_reenter = True
            if can_reenter:
                st["in_pause"] = False
                st["recovery_stage"] = 1
                st["reentry_nav"] = nav
                st["reentry_count"] = int(st.get("reentry_count", 0)) + 1
        elif st["recovery_stage"] == 1:
            rnav = st.get("reentry_nav")
            if dd < SOFT_DD or (rnav and nav >= float(rnav) * (1.0 + GRADUATE_GAIN)):
                st["recovery_stage"] = 0
                st["reentry_nav"] = None

        st["last_updated"] = session_date
        self.save(st)

        if st["in_pause"]:
            return 0.0, f"PAUSA_2ANDAR_VIRTUAL (DD -{dd*100:.1f}%)", st
        if st["recovery_stage"] == 1:
            return PROBE_MULT, f"SONDA_RETOMADA_50% (DD -{dd*100:.1f}%)", st
        if dd >= SOFT_DD:
            return SOFT_MULT, f"ALERTA_1ANDAR_50% (DD -{dd*100:.1f}%)", st
        return 1.0, f"NORMAL_100% (DD -{dd*100:.1f}%)", st
