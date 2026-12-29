"""Gera grafico didatico em 3 paineis da Estrategia Nova LIVE (sem siglas cripticas):
1) Semaforo da Bolsa (candles BOVA11 + Media de 50 dias): quando operar acoes vs proteger no CDI
2) Como o robo compra na queda curta e vende na alta (candles reais de acao lider + gatilhos + stop)
3) Placar em linhas sobrepostas desde 29/12/2026 11:10 (Nova LIVE vs Antiga PAPER vs CDI vs IBOV vs IPCA)

Uso:
    python tools/ilustrar_champion_live.py reports/champion-live-2026-12-29-1145.png
"""

from __future__ import annotations

import json
import pathlib
import sys
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle
import numpy as np

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
ROOT_DIR = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from mt5_broker import MT5Broker, BrokerError
from placar_carteira import compute_placar
from swing_champion_engine import CASH_PARKING_SYMBOL, detect_cax_regime
from swing_smart_trader_engine import calc_wilder_rsi


def draw_candles(ax, bars: list[dict], x_offset: int = 0) -> None:
    w = 0.62
    for idx, b in enumerate(bars):
        x = x_offset + idx
        o, h, l, c = float(b["open"]), float(b["high"]), float(b["low"]), float(b["close"])
        up = c >= o
        col = "#16a34a" if up else "#dc2626"
        ax.plot([x, x], [l, h], color=col, lw=1.0, zorder=2)
        body_low = min(o, c)
        body_h = max(abs(c - o), (h - l) * 0.04, 0.01)
        ax.add_patch(Rectangle((x - w / 2, body_low), w, body_h, facecolor=col, edgecolor=col, lw=0.6, zorder=3))


def pick_best_example(broker: MT5Broker, bova_closes: list[float]) -> tuple[str, list[dict], dict | None]:
    """Escolhe uma acao lider (forca relativa positiva) com exemplo recente claro de compra na queda curta -> venda na alta."""
    cands = ["AMZO34", "AAPL34", "GOGL34", "WEGE3", "ITUB4", "SUZB3", "GGBR4"]
    best = None
    for sym in cands:
        try:
            bars = broker.candles(sym, 120)
        except BrokerError:
            continue
        if len(bars) < 70:
            continue
        closes = [float(b["close"]) for b in bars]
        rsi2 = calc_wilder_rsi(closes, 2)
        # Procura trade recente nos ultimos 45 candles (regra A ou C: acima SMA20 + queda curta IFR2<25)
        n = len(bars)
        found = None
        for i in range(n - 8, max(25, n - 45), -1):
            sma20 = sum(closes[i - 19:i + 1]) / 20.0
            if closes[i] > sma20 and rsi2[i] is not None and rsi2[i] < 25.0:
                entry_i = i + 1
                entry_px = float(bars[entry_i]["open"])
                # Procura saida (fecha > SMA5 ou 5 dias)
                exit_i = min(n - 1, entry_i + 5)
                why = "Prazo 5 dias"
                for j in range(entry_i, min(n - 1, entry_i + 6)):
                    sma5 = sum(closes[j - 4:j + 1]) / 5.0
                    if closes[j] > sma5:
                        exit_i = min(n - 1, j + 1)
                        why = "Voltou a subir (> Média 5d)"
                        break
                exit_px = float(bars[exit_i]["open"])
                ret = (exit_px / entry_px - 1.0) * 100.0
                if ret > 0.5:
                    found = {
                        "sig_i": i, "entry_i": entry_i, "exit_i": exit_i,
                        "entry_px": entry_px, "exit_px": exit_px,
                        "stop_px": round(entry_px * 0.92, 2),
                        "ret": ret, "why": why,
                    }
                    break
        if found:
            best = (sym, bars, found)
            break
    if best is None:
        bars = broker.candles("AMZO34", 120)
        return "AMZO34", bars, None
    return best


def main() -> int:
    if len(sys.argv) < 2:
        out_path = ROOT_DIR / "reports" / f"champion-live-{datetime.now():%Y-%m-%d-%H%M}.png"
    else:
        out_path = pathlib.Path(sys.argv[1])
        if not out_path.is_absolute():
            out_path = ROOT_DIR / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    placar = compute_placar()

    with MT5Broker(dry_run=True) as broker:
        broker.connect()
        bova_bars = broker.candles("BOVA11", 125)
        try:
            q = broker.quote("BOVA11")
            live_px = float(q.last or q.bid or q.ask)
        except Exception:
            live_px = float(bova_bars[-1]["close"])

        today_str = datetime.now().strftime("%Y-%m-%d")
        is_intraday = datetime.now().hour < 18
        if bova_bars[-1]["time"] < today_str and live_px > 0:
            prev_c = float(bova_bars[-1]["close"])
            bova_bars.append({
                "time": today_str, "open": prev_c,
                "high": max(prev_c, live_px), "low": min(prev_c, live_px), "close": live_px,
            })
        elif bova_bars[-1]["time"] == today_str and live_px > 0:
            bova_bars[-1]["close"] = live_px
            bova_bars[-1]["high"] = max(float(bova_bars[-1]["high"]), live_px)
            bova_bars[-1]["low"] = min(float(bova_bars[-1]["low"]), live_px)

        bova_closes = [float(b["close"]) for b in bova_bars]
        ex_sym, ex_bars, ex_trade = pick_best_example(broker, bova_closes)

    cax = detect_cax_regime(bova_closes)
    sma50 = [np.mean(bova_closes[i - 49:i + 1]) if i >= 49 else np.nan for i in range(len(bova_closes))]

    fig, (ax1, ax2, ax3) = plt.subplots(
        3, 1, figsize=(11.8, 12.2), gridspec_kw={"height_ratios": [1.15, 1.25, 1.0]}, dpi=130
    )
    fig.patch.set_facecolor("#ffffff")

    stamp = datetime.now().strftime("%d/%m/%Y %H:%M")
    previa = " (prévia intradiária)" if is_intraday else " (fechamento)"

    # =========================================================================
    # PAINEL 1: Semaforo da Bolsa (Candles BOVA11 + Media de 50 dias)
    # =========================================================================
    n1 = min(60, len(bova_bars))
    b1 = bova_bars[-n1:]
    m1 = sma50[-n1:]
    x1 = np.arange(n1)

    ax1.set_facecolor("#fcfcfd")
    draw_candles(ax1, b1)
    ax1.plot(x1, m1, color="#ea580c", lw=2.0, ls="--", label="Média de 50 dias (linha divisória: acima = Ações | abaixo caindo = CDI)", zorder=4)
    c1 = [float(b["close"]) for b in b1]
    ax1.fill_between(x1, c1, m1, where=[c >= m for c, m in zip(c1, m1)], color="#22c55e", alpha=0.09, interpolate=True)
    ax1.fill_between(x1, c1, m1, where=[c < m for c, m in zip(c1, m1)], color="#f59e0b", alpha=0.11, interpolate=True)

    reg_code = cax["code"]
    reg_map = {
        "C": ("#15803d", "#dcfce7", "MARÉ DE ALTA → Liberado comprar ações (escorregões curtos na tendência)"),
        "A": ("#1d4ed8", "#dbeafe", "MARÉ NEUTRA → Liberado comprar ações (quedas exageradas de 2 dias)"),
        "X": ("#b45309", "#fef3c7", f"MODO PROTEÇÃO (maré de baixa) → Sem ações; caixa rendendo CDI em {CASH_PARKING_SYMBOL}"),
    }
    fg_c, bg_c, reg_txt = reg_map[reg_code]
    needed = ((cax["sma50"] / cax["close"]) - 1.0) * 100.0 if cax["close"] > 0 else 0.0
    box1 = (
        f"HOJE: Bolsa em R$ {cax['close']:.2f} | Média 50d em R$ {cax['sma50']:.2f}\n"
        + (f"Gatilho p/ sair do CDI e voltar a olhar ações: bolsa subir {needed:+.2f}% (cruzar linha laranja)"
           if reg_code == "X" else f"Sinal liberado: robô busca ações fortes dando recuo curto para comprar barato")
    )
    ax1.text(0.015, 0.06, box1, transform=ax1.transAxes, fontsize=9.0, fontweight="bold", color=fg_c,
             parse_math=False,
             bbox=dict(boxstyle="round,pad=0.4", facecolor=bg_c, edgecolor=fg_c, lw=1.1))
    ax1.set_title(f"1) Semáforo da Bolsa (BOVA11) — {stamp}{previa}\n{reg_txt}",
                  fontsize=11.0, fontweight="bold", loc="left", color="#0f172a", pad=8)
    ax1.set_ylabel("BOVA11 (R$)", fontsize=9.0)
    ti1 = np.linspace(0, n1 - 1, 8, dtype=int)
    ax1.set_xticks(ti1)
    ax1.set_xticklabels([f"{b1[i]['time'][8:10]}/{b1[i]['time'][5:7]}" for i in ti1], fontsize=8.5)
    ax1.grid(True, linestyle=":", alpha=0.4)
    h1, l1 = ax1.get_legend_handles_labels()
    candle_handles = [
        Patch(facecolor="#16a34a", edgecolor="#16a34a", label="Candle verde: dia de alta (fechou acima da abertura)"),
        Patch(facecolor="#dc2626", edgecolor="#dc2626", label="Candle vermelho: dia de baixa (fechou abaixo da abertura)"),
    ]
    ax1.legend(handles=candle_handles + h1, loc="upper left", fontsize=8.2, framealpha=0.93)

    # =========================================================================
    # PAINEL 2: Didatico — Como o robo COMPRA NA QUEDA CURTA e VENDE NA ALTA
    # =========================================================================
    n2 = min(55, len(ex_bars))
    start2 = len(ex_bars) - n2
    b2 = ex_bars[start2:]
    ex_c = [float(b["close"]) for b in ex_bars]
    sma20_ex = [np.mean(ex_c[i - 19:i + 1]) if i >= 19 else np.nan for i in range(len(ex_c))][start2:]
    sma5_ex = [np.mean(ex_c[i - 4:i + 1]) if i >= 4 else np.nan for i in range(len(ex_c))][start2:]
    x2 = np.arange(n2)

    ax2.set_facecolor("#fcfcfd")
    draw_candles(ax2, b2)
    ax2.plot(x2, sma20_ex, color="#f97316", lw=1.8, ls="--", label="Média 20 dias (piso de tendência saudável — só compra acima dela)", zorder=4)
    ax2.plot(x2, sma5_ex, color="#2563eb", lw=1.4, ls=":", label="Média 5 dias (alvo de venda: quando o preço volta acima dela)", zorder=4)

    lows2 = [float(b["low"]) for b in b2]
    highs2 = [float(b["high"]) for b in b2]
    y_lo2 = min(lows2)
    y_hi2 = max(highs2)
    span2 = max(y_hi2 - y_lo2, 1.0)
    y_bot2 = y_lo2 - span2 * 0.10
    y_top2 = y_hi2 + span2 * 0.18
    ax2.set_ylim(y_bot2, y_top2)

    if ex_trade and ex_trade["entry_i"] >= start2:
        ei = ex_trade["entry_i"] - start2
        xi = ex_trade["exit_i"] - start2
        ep = ex_trade["entry_px"]
        xp = ex_trade["exit_px"]
        sp = ex_trade["stop_px"]

        # Linha de stop de protecao (-8%) durante o trade
        ax2.hlines(sp, max(0, ei - 1), min(n2 - 1, xi + 2), colors="#dc2626", linestyles="--", lw=1.6, zorder=5)
        ax2.text(ei, sp - span2 * 0.03, f"STOP segurança (-8%): R$ {sp:.2f}",
                 fontsize=8.3, fontweight="bold", color="#dc2626", ha="left", va="top", parse_math=False)

        # Marcadores de COMPRA na queda curta e VENDA na alta
        ax2.scatter([ei], [ep], color="#16a34a", s=110, marker="^", zorder=6, edgecolors="white", lw=1.2)
        ax2.scatter([xi], [xp], color="#2563eb", s=100, marker="s", zorder=6, edgecolors="white", lw=1.2)
        ax2.plot([ei, xi], [ep, xp], color="#16a34a", lw=1.8, ls="-", alpha=0.75, zorder=5)

        buy_x = max(1, ei - 15)
        buy_y = max(y_bot2 + span2 * 0.12, ep - span2 * 0.15)
        ax2.annotate(
            f"COMPRA no escorregão curto\n{b2[ei]['time'][8:10]}/{b2[ei]['time'][5:7]} @ R$ {ep:.2f}",
            xy=(ei, ep), xytext=(buy_x, buy_y),
            fontsize=8.3, fontweight="bold", color="#15803d", parse_math=False,
            bbox=dict(boxstyle="round,pad=0.32", facecolor="#dcfce7", edgecolor="#16a34a"),
            arrowprops=dict(arrowstyle="->", color="#16a34a", lw=1.3),
        )
        sell_x = min(n2 - 15, xi + 5)
        sell_y = min(y_top2 - span2 * 0.14, xp - span2 * 0.02)
        ax2.annotate(
            f"VENDA na retomada (+{ex_trade['ret']:.1f}%)\n{b2[xi]['time'][8:10]}/{b2[xi]['time'][5:7]} @ R$ {xp:.2f}",
            xy=(xi, xp), xytext=(sell_x, sell_y),
            fontsize=8.3, fontweight="bold", color="#1d4ed8", parse_math=False,
            bbox=dict(boxstyle="round,pad=0.32", facecolor="#dbeafe", edgecolor="#2563eb"),
            arrowprops=dict(arrowstyle="->", color="#2563eb", lw=1.3),
        )

    ax2.set_title(
        f"2) Como o robô opera quando o semáforo abre — Exemplo real em {ex_sym} (COMPRA no recuo curto → VENDE na alta)",
        fontsize=10.8, fontweight="bold", loc="left", color="#0f172a", pad=10,
    )
    ax2.set_ylabel(f"{ex_sym} (R$)", fontsize=9.0)
    ti2 = np.linspace(0, n2 - 1, 8, dtype=int)
    ax2.set_xticks(ti2)
    ax2.set_xticklabels([f"{b2[i]['time'][8:10]}/{b2[i]['time'][5:7]}" for i in ti2], fontsize=8.5)
    ax2.grid(True, linestyle=":", alpha=0.4)
    h2, l2 = ax2.get_legend_handles_labels()
    candle_short = [
        Patch(facecolor="#16a34a", edgecolor="#16a34a", label="Candle verde = dia de alta | pavio = máx/mín"),
        Patch(facecolor="#dc2626", edgecolor="#dc2626", label="Candle vermelho = dia de baixa | pavio = máx/mín"),
    ]
    ax2.legend(handles=candle_short + h2, loc="upper left", fontsize=8.0, framealpha=0.93)

    # =========================================================================
    # PAINEL 3: Placar em LINHAS SOBREPOSTAS desde 29/12/2026 11:10
    # =========================================================================
    hist = placar.get("history", [])
    xh = np.arange(len(hist))
    ax3.set_facecolor("#fcfcfd")

    series_cfg = [
        ("nova_pct",   f"Carteira Nova LIVE ({placar['rows'][0][3]:+.2f}%)",   "#16a34a", 2.6, "-"),
        ("legacy_pct", f"Estratégia Antiga PAPER ({placar['rows'][1][3]:+.2f}%)", "#64748b", 1.7, "--"),
        ("cdi_pct",    f"Renda Fixa CDI líq. ({placar['rows'][2][3]:+.2f}%)",  "#2563eb", 1.9, "-"),
        ("ibov_pct",   f"Bolsa Geral IBOV ({placar['rows'][3][3]:+.2f}%)",     "#9333ea", 1.8, "-"),
        ("ipca_pct",   f"Inflação IPCA ({placar['rows'][4][3]:+.2f}%)",        "#ea580c", 1.7, ":"),
    ]
    all_y = [0.0]
    for key, label, col, lw, ls in series_cfg:
        ys = [float(p.get(key, 0.0)) for p in hist]
        all_y.extend(ys)
        ax3.plot(xh, ys, color=col, lw=lw, ls=ls, marker="o" if len(hist) <= 15 else None, markersize=4.5, label=label)

    ax3.axhline(0.0, color="#334155", lw=1.0, alpha=0.6)
    span = max(max(abs(y) for y in all_y), 0.35)
    ax3.set_ylim(-span * 1.45, span * 1.45)

    ti3 = np.linspace(0, max(0, len(hist) - 1), min(8, len(hist)), dtype=int) if len(hist) > 1 else [0]
    ax3.set_xticks(ti3)
    ax3.set_xticklabels([f"{hist[i]['ts'][8:10]}/{hist[i]['ts'][5:7]}\n{hist[i]['ts'][11:16]}" for i in ti3], fontsize=8.0)
    ax3.set_ylabel("Retorno desde 29/12 (%)", fontsize=9.0)
    ax3.set_title(
        f"3) Placar ao Vivo em Linhas Sobrepostas — desde 29/12/2026 11:10 (Base R$ {placar['base_capital']:.2f} | Custódia: {placar['eq_positions']} ações + {placar['lftb11_qty']} {CASH_PARKING_SYMBOL})",
        fontsize=10.8, fontweight="bold", loc="left", color="#0f172a", pad=8,
    )
    ax3.grid(True, linestyle=":", alpha=0.45)
    ax3.legend(loc="upper left", ncol=2, fontsize=8.4, framealpha=0.92)

    fig.text(
        0.01, 0.006,
        f"Fonte: Genial MT5 (candles D1 + {CASH_PARKING_SYMBOL}) e BCB (CDI SGS 12 líq. 15% IR, IPCA SGS 433). Gerado em {stamp}.",
        fontsize=7.8, color="#64748b",
    )
    plt.tight_layout(rect=[0, 0.02, 1, 1])
    fig.savefig(out_path, dpi=130)
    plt.close(fig)

    print(json.dumps({"path": str(out_path), "regime": reg_code, "example": ex_sym, "hist_pts": len(hist)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
