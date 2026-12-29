"""Grafico ao vivo da perspectiva de compra IFR2 (skill b3-ilustrar-entrada-ifr2). Uso: python tools/ilustrar_entrada_ifr2_live.py <saida.png>. Somente leitura no MT5."""
import sys, json, datetime as dt
sys.path.insert(0, "Y:/Claude/MCP_MT5/tools")
import MetaTrader5 as mt5
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from swing_smart_trader_engine import (calc_wilder_rsi, RSI2_ENTRY_THRESHOLD, SMA_TREND_PERIOD,
                                       SMA_EXIT_PERIOD, MAX_HOLDING_DAYS, DISASTER_STOP_PCT)
from swing_mt5_bot import UNIVERSE, RS_LOOKBACK_DAYS

OUT = sys.argv[1]
BENCH = "BOVA11"
mt5.initialize(path=r"Z:\MT5\Genial\terminal64.exe")
now = dt.datetime.now()
today = now.date()

def bars(sym, n=160):
    mt5.symbol_select(sym, True)
    r = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_D1, 0, n)
    out = []
    for x in r:
        d = dt.datetime.fromtimestamp(int(x["time"]), dt.timezone.utc).date()
        out.append({"d": d, "o": float(x["open"]), "c": float(x["close"])})
    return out

def sma(v, n, i):
    return sum(v[i - n + 1:i + 1]) / n if i >= n - 1 else None

bb = bars(BENCH)
bdates = [b["d"] for b in bb]; bcl = [b["c"] for b in bb]
intraday = bb[-1]["d"] == today and now.hour < 18  # pregao B3 encerra ~17h55
tick = mt5.symbol_info_tick(BENCH)
stamp = now.strftime("%d/%m/%Y %H:%M")

# ---------- painel 1 ----------
pts, missing = [], []
for s in UNIVERSE:
    b = bars(s)
    if not b or b[-1]["d"] != bb[-1]["d"]:
        missing.append(s); continue
    c = [x["c"] for x in b]
    i = len(c) - 1
    s20 = sma(c, SMA_TREND_PERIOD, i)
    r2 = calc_wilder_rsi(c, 2)[-1]
    rs = ((c[-1] / c[-1 - RS_LOOKBACK_DAYS]) - 1 - ((bcl[-1] / bcl[-1 - RS_LOOKBACK_DAYS]) - 1)) * 100
    pts.append(dict(s=s, dist=(c[-1] / s20 - 1) * 100, r2=r2, rs=rs, px=c[-1]))

man = json.load(open("Y:/Claude/MCP_MT5/state/swing_mt5_manifest.json", encoding="utf-8"))
planned = {e.get("symbol") for e in man.get("planned_entries", [])}

# ---------- painel 2: ativo em foco ----------
cands = [p for p in pts if p["rs"] > 0]
focus = min(cands, key=lambda p: ((p["dist"] <= 0) + (p["r2"] >= 25), -p["dist"]))
fb = bars(focus["s"], 160)
fbm = {x["d"]: x for x in fb}
dates = [d for d in bdates if d in fbm]
fc = [fbm[d]["c"] for d in dates]; fo = [fbm[d]["o"] for d in dates]
bc_al = [bcl[bdates.index(d)] for d in dates]
r2s = calc_wilder_rsi(fc, 2)
last_closed = len(dates) - (2 if intraday else 1)
sigs = []
for i in range(RS_LOOKBACK_DAYS, last_closed + 1):
    s20 = sma(fc, SMA_TREND_PERIOD, i)
    rs = (fc[i] / fc[i - RS_LOOKBACK_DAYS] - 1) - (bc_al[i] / bc_al[i - RS_LOOKBACK_DAYS] - 1)
    if s20 and fc[i] > s20 and r2s[i] is not None and r2s[i] < RSI2_ENTRY_THRESHOLD and rs > 0:
        sigs.append(i)
trade = None
k = 0
while k < len(sigs):
    si = sigs[k]; ei = si + 1
    if ei > last_closed: break
    ep = fo[ei]; done = None
    for j in range(ei, last_closed + 1):
        held = j - ei  # pregoes apos a data de entrada, como days_held no robo
        dd = fc[j] / ep - 1
        s5 = sma(fc, SMA_EXIT_PERIOD, j)
        why = ("STOP -8%" if dd <= -DISASTER_STOP_PCT else
               "fecha > SMA5" if fc[j] > s5 else
               f"time stop {MAX_HOLDING_DAYS}d" if held >= MAX_HOLDING_DAYS else None)
        if why and j + 1 <= last_closed:
            done = dict(si=si, ei=ei, xi=j, oi=j + 1, ep=ep, xp=fo[j + 1], why=why); break
    if not done: break
    trade = done
    k += 1
    while k < len(sigs) and sigs[k] < done["oi"]: k += 1

W = 75
st = len(dates) - W
fig, (a1, a2) = plt.subplots(2, 1, figsize=(13, 15), gridspec_kw={"height_ratios": [1.05, 1]})
tag = "PRÉVIA INTRADIÁRIA (D1 de hoje em aberto)" if intraday else "fechamento"

# painel 1
xmin = min(-14, min(p["dist"] for p in pts) - 1.5); xmax = max(6, max(p["dist"] for p in pts) + 1.5)
a1.add_patch(Rectangle((0, 0), xmax, 25, color="#2e9e4f", alpha=.13, zorder=0))
a1.text(xmax - .2, 12.5, "ZONA DE COMPRA\n(3 filtros juntos)\n1) preço > SMA20\n2) IFR2 < 25\n3) RS60 > 0",
        ha="right", va="center", fontsize=10, color="#1d6b35", fontweight="bold")
a1.axvline(0, color="#555", lw=1); a1.axhline(25, color="#555", lw=1, ls="--")
a1.text(xmin + .2, 26.5, "IFR2 = 25", fontsize=9, color="#555")
nz = 0; ng = {"blue": 0, "orange": 0, "gray": 0}
for k, p in enumerate(sorted(pts, key=lambda p: (p["dist"], p["r2"]))):
    ok = p["dist"] > 0 and p["r2"] < 25 and p["rs"] > 0
    col = "#2e9e4f" if ok else ("#888" if p["rs"] <= 0 else ("#1f6fd1" if p["dist"] > 0 else "#e8821e"))
    if not ok: ng[{"#888": "gray", "#1f6fd1": "blue", "#e8821e": "orange"}[col]] += 1
    nz += ok
    a1.scatter(p["dist"], p["r2"], s=170 if ok else 90, c=col, edgecolor="k" if p["s"] in planned or ok else "white",
               lw=2 if ok else .8, zorder=3, marker="*" if ok else "o")
    p["col"] = col
placed = []
for p in sorted(pts, key=lambda p: p["r2"]):
    free = lambda y: all(abs(y - yy) > 5.2 or abs(p["dist"] - x) > 1.15 for x, yy in placed)
    ly = p["r2"] + 4.5
    while not free(ly) and ly < 96: ly += 5.5
    if ly >= 96:
        ly = p["r2"] - 4.5
        while not free(ly) and ly > -4: ly -= 5.5
    placed.append((p["dist"], ly))
    a1.annotate(f"{p['s']} RS {p['rs']:+.1f}%", (p["dist"], p["r2"]), (p["dist"], ly),
                fontsize=8, ha="center", va="center", color="#222",
                bbox=dict(boxstyle="round,pad=.15", fc="white", ec="none", alpha=.8),
                arrowprops=dict(arrowstyle="-", color="#999", lw=.6))
a1.set_xlim(xmin, xmax); a1.set_ylim(-6, 100)
a1.set_xlabel("Distância do preço à SMA20 (%)"); a1.set_ylabel("IFR2 (0–100)")
a1.set_title(f"1) Onde os {len(pts)} ativos estão agora — {stamp} (leitura, horário local) — {tag}\n"
             f"Na zona: {nz} | acima da SMA20 aguardando IFR2: {ng['blue']} | RS+ abaixo da SMA20: {ng['orange']} | RS60 ≤ 0: {ng['gray']}"
             f" | entradas planejadas no manifesto ({man.get('valid_for_session', '?')}): {len(planned)}",
             fontsize=11, loc="left")
from matplotlib.lines import Line2D
leg = [Line2D([], [], marker="o", ls="", color=c, label=l, ms=9) for c, l in
       [("#1f6fd1", "acima da SMA20, RS60+ (aguarda sobrevenda)"), ("#e8821e", "RS60+, abaixo da SMA20"),
        ("#888", "RS60 zero ou negativo"), ("#2e9e4f", "cumpre os 3 filtros")]]
a1.legend(handles=leg, loc="upper left", fontsize=9, title=f"RS60 vs {BENCH} (IBOV da Genial defasado)", title_fontsize=9)
if missing:
    a1.text(xmin + .2, -4.5, "Sem dados atuais: " + ", ".join(missing), fontsize=8, color="#b00")
a1.grid(alpha=.25)

# painel 2
xs = list(range(W)); dd = dates[st:]
a2.plot(xs, fc[st:], color="#222", lw=1.6, label=f"{focus['s']} fechamento D1")
s20s = [sma(fc, 20, i) for i in range(st, len(fc))]; s5s = [sma(fc, 5, i) for i in range(st, len(fc))]
a2.plot(xs, s20s, color="#e8821e", ls="--", lw=1.5, label="SMA20")
a2.plot(xs, s5s, color="#1f6fd1", ls=":", lw=1.6, label="SMA5")
for i in sigs:
    if i >= st:
        a2.scatter(i - st, fc[i], marker="^", s=80, color="#2e9e4f", zorder=4)
if trade:
    t = trade
    a2.annotate(f"sinal (fech.)\n{dates[t['si']]:%d/%m} IFR2 {r2s[t['si']]:.0f}", (t["si"] - st, fc[t["si"]]),
                (0.42, 0.86), textcoords="axes fraction", fontsize=8.5, arrowprops=dict(arrowstyle="->"))
    a2.scatter(t["ei"] - st, t["ep"], marker="o", s=70, color="#2e9e4f", edgecolor="k", zorder=5)
    a2.annotate(f"compra na abertura\n{dates[t['ei']]:%d/%m} R$ {t['ep']:.2f}", (t["ei"] - st, t["ep"]),
                (0.50, 0.10), textcoords="axes fraction", fontsize=8.5, arrowprops=dict(arrowstyle="->"))
    a2.annotate(f"gatilho: {t['why']}\n{dates[t['xi']]:%d/%m}", (t["xi"] - st, fc[t["xi"]]),
                (0.70, 0.93), textcoords="axes fraction", fontsize=8.5, arrowprops=dict(arrowstyle="->"))
    a2.scatter(t["oi"] - st, t["xp"], marker="s", s=70, color="#c0392b", edgecolor="k", zorder=5)
    ret = (t["xp"] / t["ep"] - 1) * 100
    a2.annotate(f"venda na abertura\n{dates[t['oi']]:%d/%m} R$ {t['xp']:.2f}\nbruto {ret:+.2f}%", (t["oi"] - st, t["xp"]),
                (0.80, 0.22), textcoords="axes fraction", fontsize=8.5, arrowprops=dict(arrowstyle="->"))
last = len(fc) - 1
a2.scatter(last - st, fc[last], s=90, color="#e8821e", edgecolor="k", zorder=5)
gap = s20s[-1] / fc[last] - 1
miss = []
if focus["dist"] <= 0: miss.append(f"subir {gap*100:.1f}% até a SMA20 (R$ {s20s[-1]:.2f})")
if focus["r2"] >= 25: miss.append("queda curta até IFR2 < 25 sem perder a SMA20")
if focus["rs"] <= 0: miss.append("RS60 positivo")
a2.annotate(("AGORA " + ("(prévia)" if intraday else "") + f"\nR$ {fc[last]:.2f} | IFR2 {focus['r2']:.0f} | RS60 {focus['rs']:+.1f}%\n"
             + ("Falta: " + "; ".join(miss) if miss else "NA ZONA DE COMPRA")),
            (last - st, fc[last]), (0.50, 0.40), textcoords="axes fraction", fontsize=9, color="#a04000", fontweight="bold",
            arrowprops=dict(arrowstyle="->", color="#a04000"))
ticks = list(range(0, W, 7))
a2.set_xticks(ticks); a2.set_xticklabels([f"{dd[i]:%d/%m}" for i in ticks], rotation=0)
a2.set_ylabel("Preço (R$)"); a2.grid(alpha=.25)
sub = ("exemplo simulado com dados reais (sinal validado com SMA20, IFR2 e RS60 da época; execuções estimadas nas aberturas, retorno bruto sem custos)"
       if trade else "nenhum sinal completo validado na janela")
a2.set_title(f"2) {focus['s']} — ativo mais perto da zona: histórico D1 observado, ▲ = candles que cumpriram os 3 filtros\n{sub}",
             fontsize=11, loc="left")
a2.legend(loc="upper left", fontsize=9)
fig.text(0.01, 0.005, f"Fonte: Genial MT5 (terminal local), D1. Regras vigentes: SMA{SMA_TREND_PERIOD}, IFR2<{RSI2_ENTRY_THRESHOLD:.0f}, RS{RS_LOOKBACK_DAYS} vs {BENCH}; "
         f"saída: fechamento > SMA{SMA_EXIT_PERIOD}, time stop {MAX_HOLDING_DAYS} pregões ou stop -{DISASTER_STOP_PCT*100:.0f}%. Gerado {now:%d/%m/%Y %H:%M} (horário local).",
         fontsize=8, color="#555")
plt.tight_layout(rect=(0, 0.015, 1, 1))
plt.savefig(OUT, dpi=110)
mt5.shutdown()
print(json.dumps(dict(stamp=stamp, intraday=intraday, focus=focus, trade=trade and {k: (str(dates[v]) if k in ("si","ei","xi","oi") else v) for k, v in trade.items()},
                      nsigs=len(sigs), last_sig=str(dates[sigs[-1]]) if sigs else None, missing=missing, planned=list(planned),
                      pts=sorted([(p["s"], round(p["dist"],2), round(p["r2"],1), round(p["rs"],2)) for p in pts], key=lambda x: -x[1])), default=str, indent=1))
