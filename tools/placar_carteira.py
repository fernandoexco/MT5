"""Placar comparativo ao vivo da Carteira Nova (LIVE) desde 29/12/2026 11:10:48.

Suporta aportes por contabilizacao em cotas (separa 100% o que e deposito novo do
que e rendimento real).

Compara o patrimonio real da nova estrategia (CAX + Vol + 2 Andares + LFTB11) com:
- Estrategia Anterior (LEGACY PAPER)
- Renda Fixa (100% CDI liquido de 15% IR, via BCB SGS 12)
- Indice Geral IBOV (espelhado ao vivo via BOVA11 no MT5)
- Inflacao (IPCA oficial BCB SGS 433, pro-rata por dias corridos)

Uso:
    python tools/placar_carteira.py                 # imprime tabela Markdown
    python tools/placar_carteira.py --aporte 1860.01  # registra novo aporte por cotas
    python tools/placar_carteira.py --init          # recria marco inicial
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import urllib.request
from datetime import datetime
from typing import Any

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
ROOT_DIR = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from mt5_broker import MT5Broker, BrokerError
from swing_mt5_bot import (
    CASH_PARKING_SYMBOL,
    LEGACY_PAPER_PATH,
    LIVE_BUDGET,
    PaperStore,
    Portfolio,
    money,
)

BASELINE_PATH = ROOT_DIR / "state" / "placar_inicio.json"
HISTORY_PATH = ROOT_DIR / "state" / "placar_historico.jsonl"


def _fetch_json(url: str, timeout: int = 6) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _latest_cdi_daily_pct() -> float:
    try:
        data = _fetch_json("https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados/ultimos/5?formato=json")
        if data:
            return float(data[-1]["valor"]) / 100.0
    except Exception:
        pass
    return (1.1475 ** (1.0 / 252.0)) - 1.0


def _cdi_factor_since(start_date: str, today_date: str, fallback_daily: float) -> float:
    if today_date <= start_date:
        return 1.0
    d1 = datetime.strptime(start_date, "%Y-%m-%d").strftime("%d/%m/%Y")
    d2 = datetime.strptime(today_date, "%Y-%m-%d").strftime("%d/%m/%Y")
    try:
        url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial={d1}&dataFinal={d2}"
        rows = _fetch_json(url)
        factor = 1.0
        for r in rows:
            dd, mm, yyyy = r["data"].split("/")
            iso = f"{yyyy}-{mm}-{dd}"
            if iso > start_date:
                factor *= (1.0 + float(r["valor"]) / 100.0)
        return factor
    except Exception:
        days = max(0, (datetime.strptime(today_date, "%Y-%m-%d") - datetime.strptime(start_date, "%Y-%m-%d")).days)
        bdays = int(round(days * 252.0 / 365.0))
        return (1.0 + fallback_daily) ** bdays


def _latest_ipca_12m() -> float:
    try:
        data = _fetch_json("https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados/ultimos/12?formato=json")
        if len(data) >= 6:
            f = 1.0
            for r in data:
                f *= (1.0 + float(r["valor"]) / 100.0)
            return (f ** (12.0 / len(data))) - 1.0
    except Exception:
        pass
    return 0.049


def _live_price(broker: MT5Broker, sym: str) -> float:
    try:
        q = broker.quote(sym)
        return float(q.last or q.bid or q.ask)
    except BrokerError:
        bars = broker.candles(sym, 2)
        return float(bars[-1]["close"]) if bars else 0.0


def _record_history(res: dict[str, Any]) -> list[dict[str, Any]]:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    pts: list[dict[str, Any]] = []
    if HISTORY_PATH.exists():
        for line in HISTORY_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    pts.append(json.loads(line))
                except Exception:
                    pass
    if not pts:
        cap0 = float(res["base_capital"])
        pts.append({
            "ts": res["start_ts"],
            "nova": cap0, "legacy": cap0, "cdi": cap0, "ibov": cap0, "ipca": cap0,
            "nova_pct": 0.0, "legacy_pct": 0.0, "cdi_pct": 0.0, "ibov_pct": 0.0, "ipca_pct": 0.0,
        })
    r = res["rows"]
    snap = {
        "ts": res["now"],
        "nova": r[0][1], "legacy": r[1][1], "cdi": r[2][1], "ibov": r[3][1], "ipca": r[4][1],
        "nova_pct": round(r[0][3], 4), "legacy_pct": round(r[1][3], 4),
        "cdi_pct": round(r[2][3], 4), "ibov_pct": round(r[3][3], 4), "ipca_pct": round(r[4][3], 4),
    }
    if pts[-1]["ts"][:16] == snap["ts"][:16]:
        pts[-1] = snap
    else:
        pts.append(snap)
    HISTORY_PATH.write_text("\n".join(json.dumps(p, ensure_ascii=False) for p in pts) + "\n", encoding="utf-8")
    return pts


def init_baseline(force: bool = False) -> dict[str, Any]:
    if BASELINE_PATH.exists() and not force:
        base = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        base.setdefault("total_aportado", float(base["nova_equity_inicial"]))
        base.setdefault("cotas_nova", float(base["nova_equity_inicial"]))
        base.setdefault("cotas_legacy", float(base["legacy_equity_inicial"]))
        base.setdefault("aportes", [])
        return base
    with MT5Broker(dry_run=True) as broker:
        broker.connect()
        bova_px = _live_price(broker, "BOVA11")
        lftb_px = _live_price(broker, CASH_PARKING_SYMBOL)
        live_port = Portfolio(broker, live=True)
        leg_port = Portfolio(broker, live=False, paper_path=LEGACY_PAPER_PATH, paper_initial_cash=LIVE_BUDGET)
        eq0 = round(live_port.equity(), 2)
        leg0 = round(leg_port.equity(), 2)
        base = {
            "start_ts": "2026-12-29T11:10:48",
            "start_date": "2026-12-29",
            "nova_equity_inicial": eq0,
            "legacy_equity_inicial": leg0,
            "total_aportado": eq0,
            "cotas_nova": eq0,
            "cotas_legacy": leg0,
            "aportes": [],
            "bova11_inicial": round(bova_px, 2),
            "lftb11_inicial": round(lftb_px, 2),
            "cdi_daily_ref": round(_latest_cdi_daily_pct(), 8),
            "ipca_12m_ref": round(_latest_ipca_12m(), 6),
        }
    BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BASELINE_PATH.write_text(json.dumps(base, indent=2, ensure_ascii=False), encoding="utf-8")
    return base


def register_aporte(valor: float) -> dict[str, Any]:
    """Registra um novo aporte por cotas (em LIVE e tambem no LEGACY PAPER para comparacao justa)."""
    base = init_baseline(force=False)
    with MT5Broker(dry_run=True) as broker:
        broker.connect()
        # Patrimonio ANTES de somar o novo aporte ao LIVE_BUDGET (ou ajustado se ja somado)
        live_port = Portfolio(broker, live=True)
        leg_port = Portfolio(broker, live=False, paper_path=LEGACY_PAPER_PATH, paper_initial_cash=LIVE_BUDGET)
        bova_now = _live_price(broker, "BOVA11")

        # Atualiza caixa do LEGACY PAPER com o mesmo aporte
        pstore = PaperStore(path=LEGACY_PAPER_PATH, initial_cash=LIVE_BUDGET)
        pdata = pstore.load()
        leg_eq_before = leg_port.equity()
        nav_leg = leg_eq_before / float(base["cotas_legacy"]) if float(base["cotas_legacy"]) > 0 else 1.0
        pdata["cash"] = round(float(pdata["cash"]) + valor, 2)
        pstore.save(pdata)
        base["cotas_legacy"] = round(float(base["cotas_legacy"]) + valor / nav_leg, 6)

        # Para o LIVE: como LIVE_BUDGET ja inclui o aporte, eq_before = live_port.equity() - valor
        eq_now = live_port.equity()
        eq_before = max(1.0, eq_now - valor)
        nav_nova = eq_before / float(base["cotas_nova"]) if float(base["cotas_nova"]) > 0 else 1.0
        base["cotas_nova"] = round(float(base["cotas_nova"]) + valor / nav_nova, 6)
        base["total_aportado"] = round(float(base["total_aportado"]) + valor, 2)
        base["aportes"].append({
            "ts": datetime.now().isoformat(timespec="seconds"),
            "date": datetime.now().strftime("%Y-%m-%d"),
            "valor": round(valor, 2),
            "nav_nova": round(nav_nova, 6),
            "bova11": round(bova_now, 2),
        })
    BASELINE_PATH.write_text(json.dumps(base, indent=2, ensure_ascii=False), encoding="utf-8")
    return base


def compute_placar() -> dict[str, Any]:
    base = init_baseline(force=False)
    today = datetime.now().strftime("%Y-%m-%d")
    start_date = base["start_date"]
    total_aportado = float(base["total_aportado"])
    cotas_nova = float(base["cotas_nova"])
    cotas_legacy = float(base["cotas_legacy"])

    with MT5Broker(dry_run=True) as broker:
        broker.connect()
        live_port = Portfolio(broker, live=True)
        leg_port = Portfolio(broker, live=False, paper_path=LEGACY_PAPER_PATH, paper_initial_cash=LIVE_BUDGET)

        nova_eq = round(live_port.equity(), 2)
        nova_cash = round(live_port.cash(), 2)
        leg_eq = round(leg_port.equity(), 2)
        bova_now = _live_price(broker, "BOVA11")

        positions = broker.positions()
        eq_pos = [p for p in positions if p.root_symbol != CASH_PARKING_SYMBOL]
        cdi_pos = [p for p in positions if p.root_symbol == CASH_PARKING_SYMBOL]

    # Retorno real por cota (100% imune a distorcao de aportes!)
    nova_nav = nova_eq / cotas_nova if cotas_nova > 0 else 1.0
    leg_nav = leg_eq / cotas_legacy if cotas_legacy > 0 else 1.0
    nova_ret = (nova_nav - 1.0) * 100.0
    leg_ret = (leg_nav - 1.0) * 100.0
    nova_gain = round(nova_eq - total_aportado, 2)
    leg_gain = round(leg_eq - (total_aportado + (float(base["legacy_equity_inicial"]) - float(base["nova_equity_inicial"]))), 2)

    # Benchmarks aplicados sobre o mesmo fluxo de capital (inicial + aportes)
    ibov_ret = (bova_now / float(base["bova11_inicial"]) - 1.0) * 100.0 if base["bova11_inicial"] > 0 else 0.0
    cdi_gross_f = _cdi_factor_since(start_date, today, float(base["cdi_daily_ref"]))
    cdi_net_ret = (cdi_gross_f - 1.0) * 0.85 * 100.0
    cal_days = max(0, (datetime.strptime(today, "%Y-%m-%d") - datetime.strptime(start_date, "%Y-%m-%d")).days)
    ipca_ret = (((1.0 + float(base["ipca_12m_ref"])) ** (cal_days / 365.0)) - 1.0) * 100.0

    # Equivalente em R$ ponderado pelos aportes
    cap0 = float(base["nova_equity_inicial"])
    ibov_eq = cap0 * (bova_now / float(base["bova11_inicial"]))
    cdi_eq = cap0 * (1.0 + cdi_net_ret / 100.0)
    ipca_eq = cap0 * (1.0 + ipca_ret / 100.0)
    for ap in base.get("aportes", []):
        v = float(ap["valor"])
        ap_date = ap["date"]
        ibov_eq += v * (bova_now / float(ap.get("bova11") or bova_now))
        cdi_f_ap = _cdi_factor_since(ap_date, today, float(base["cdi_daily_ref"]))
        cdi_eq += v * (1.0 + (cdi_f_ap - 1.0) * 0.85)
        ap_days = max(0, (datetime.strptime(today, "%Y-%m-%d") - datetime.strptime(ap_date, "%Y-%m-%d")).days)
        ipca_eq += v * ((1.0 + float(base["ipca_12m_ref"])) ** (ap_days / 365.0))

    rows = [
        ("Carteira Nova (LIVE · CAX + LFTB11)", nova_eq, nova_gain, nova_ret),
        ("Estratégia Anterior (LEGACY PAPER)", leg_eq, leg_gain, leg_ret),
        ("Renda Fixa (100% CDI líq. IR)", round(cdi_eq, 2), round(cdi_eq - total_aportado, 2), cdi_net_ret),
        ("IBOV (via BOVA11 ao vivo)", round(ibov_eq, 2), round(ibov_eq - total_aportado, 2), ibov_ret),
        ("Inflação (IPCA BCB)", round(ipca_eq, 2), round(ipca_eq - total_aportado, 2), ipca_ret),
    ]
    out = {
        "start_ts": base["start_ts"],
        "now": datetime.now().isoformat(timespec="seconds"),
        "base_capital": total_aportado,
        "bova11_inicial": base["bova11_inicial"],
        "bova11_atual": round(bova_now, 2),
        "nova_cash": nova_cash,
        "eq_positions": len(eq_pos),
        "lftb11_qty": sum(p.quantity for p in cdi_pos),
        "rows": rows,
        "vs_cdi_pp": round(nova_ret - cdi_net_ret, 2),
        "vs_ibov_pp": round(nova_ret - ibov_ret, 2),
        "vs_ipca_pp": round(nova_ret - ipca_ret, 2),
    }
    out["history"] = _record_history(out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--aporte", type=float, default=0.0, help="Registra novo aporte em R$ por cotas")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.init:
        init_baseline(force=True)
    if args.aporte > 0.0:
        register_aporte(args.aporte)
    res = compute_placar()
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    print(f"### Placar da Carteira desde {res['start_ts'][:16].replace('T', ' ')} (total aportado {money(res['base_capital'])})")
    print("| Carteira / Índice | Valor Atual | Ganho (R$) | Retorno cota (%) |")
    print("|---|---:|---:|---:|")
    for name, val, diff, pct in res["rows"]:
        sign_r = "+" if diff >= 0 else "-"
        print(f"| **{name}** | {money(val)} | {sign_r}{money(abs(diff))} | {pct:+.2f}% |")
    print(f"\n*Diferença da Carteira Nova: {res['vs_cdi_pp']:+.2f} p.p. vs CDI líq. | "
          f"{res['vs_ibov_pp']:+.2f} p.p. vs IBOV | {res['vs_ipca_pp']:+.2f} p.p. vs IPCA*")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
