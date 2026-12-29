import sys, json
from pathlib import Path
from bisect import bisect_left
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from experimento import build_books, simulate_engine, D, vol20, V, C, O, daily_cdi, rates, conflict

CHAMPION_CFG = {
    'mode': 'two_tier',
    'routine_mult': 1.0,
    'asset_vol_target': 0.010,
    'mkt_vol_target': 0.012,
    'mkt_vol_floor': 0.30,
    'diversify': True,
    'soft_dd': 0.06,
    'soft_mult': 0.50,
    'hard_dd': 0.10,
    'probe_mult': 0.50,
    'virtual_win': 42,
    'virtual_short': 21,
    'virtual_min_trades': 3,
}

def sim_with_external_mult(start, route, book, ref, ext_mult, f=1, l=1, capital=1000.0, cdi_capture=0.85, diversify=True, asset_vol_target=0.010):
    end = len(D)
    cash = h = units = capital
    pos, sells, buys = {}, {}, []
    values = [1.0]
    for i in range(start - 1, end):
        k = i - start + 1
        if i >= start:
            day_cdi_factor = daily_cdi[i] if i > start else (1.0 + rates.get(D[i], 0.0))
            if cdi_capture > 0.0 and cash > 0.0:
                cash *= (1.0 + (day_cdi_factor - 1.0) * cdi_capture)
            for s, why in sells.items():
                q, j, cost, buy, top, style = pos.pop(s)
                x = O[s][i] - 0.01 * l * (2 if why == 'disaster' else 1)
                fee = (q * x * 0.0005 + 0.05) * f
                cash += q * x - fee
            for s in buys:
                x = O[s][i]
                eq_open = cash + sum(a[0] * O[t][i] for t, a in pos.items())
                vs = vol20[s][i - 1]
                w = min(0.475, asset_vol_target / vs) if (np.isfinite(vs) and vs > 1e-9) else 0.0
                m = ext_mult[min(k - 1, len(ext_mult) - 1)]
                budget = min(cash, eq_open * w * m) - 0.05 * f
                q = max(0, int(budget / ((x + 0.01 * l) * (1.0 + 0.0005 * f)))) if budget > 0 else 0
                if x / C[s][i - 1] < 0.96 or not q:
                    continue
                x += 0.01 * l
                fee = (q * x * 0.0005 + 0.05) * f
                cash -= q * x + fee
                pos[s] = [q, i, q * x + fee, x, 0.0, route[i - 1]]
        eq = cash + sum(a[0] * C[s][i] for s, a in pos.items())
        nav = eq / units
        if i >= start:
            values.append(nav)
        sells = {}
        for s, a in pos.items():
            long_mode = (a[5] == 'C')
            x = C[s][i]
            a[4] = max(a[4], x)
            if x / a[3] - 1.0 <= -0.08: sells[s] = 'disaster'
            elif long_mode and x <= a[4] * 0.96: sells[s] = 'trail'
            elif (not long_mode) and x > sum(C[s][i - 4:i + 1]) / 5.0: sells[s] = 'sma5'
            elif i - a[1] >= (12 if long_mode else 5): sells[s] = 'time'
        buys = []
        proj = cash + sum(pos[s][0] * C[s][i] * (1.0 - 0.0005 * f) - 0.05 * f for s in sells)
        m_now = ext_mult[min(k, len(ext_mult) - 1)]
        if m_now > 0:
            for _, _, s in sorted(book[route[i]][i]):
                x = C[s][i] + 0.01 * l
                if s in pos or len(buys) >= 2 - len(pos) + len(sells): continue
                if diversify and any(conflict(s, t, i) for t in [t for t in pos if t not in sells] + buys): continue
                vs = vol20[s][i]
                w = min(0.475, asset_vol_target / vs) if (np.isfinite(vs) and vs > 1e-9) else 0.0
                b1 = min(cash, eq * w * m_now) - 0.05 * f
                if b1 <= 0 or int(b1 / (x * (1.0 + 0.0005 * f))) <= 0: continue
                b2 = min(proj, eq * w * m_now) - 0.05 * f
                q = max(0, int(b2 / (x * (1.0 + 0.0005 * f)))) if b2 > 0 else 0
                if q:
                    buys.append(s)
                    proj -= q * x * (1.0 + 0.0005 * f) + 0.05 * f
    v = np.asarray(values)
    ret = 100.0 * (v[-1] - 1.0)
    peaks = np.maximum.accumulate(v)
    dd = 100.0 * float(np.min((v - peaks) / peaks))
    return ret, dd, ret / abs(dd) if dd < -1e-9 else 99.0

def extract_mkt_vol_series(start, ref):
    n = len(D) - start + 1
    out = []
    for k in range(n):
        i = start - 1 + k
        vm = vol20[ref][i]
        m = min(1.0, max(0.30, 0.012 / vm)) if (np.isfinite(vm) and vm > 1e-9) else 1.0
        out.append(m)
    return out

def main():
    book, routes, _ = build_books('BOVA11')
    st = bisect_left(D, '2021')
    dates = D[st:]

    # 1. Walk-forward split: 2021-2023 vs 2024-2026
    print("=== WALK-FORWARD SPLIT (BOVA11) ===")
    for label, s_yr, e_yr in [('Crise/Alta Juros (2021-2023)', '2021', '2024'), ('Recente/OOS (2024-2026)', '2024', None)]:
        s_idx = bisect_left(D, s_yr)
        e_idx = bisect_left(D, e_yr) if e_yr else len(D)
        sh = simulate_engine(s_idx, routes['TM'], book, 'BOVA11', {'mode': 'livre'}, f=1, l=1, cdi_capture=0.0, stop=e_idx)
        for cdi_c in (0.0, 0.85, 1.0):
            ro = simulate_engine(s_idx, routes['TM'], book, 'BOVA11', {'mode': 'original'}, f=1, l=1, cdi_capture=cdi_c, stop=e_idx)
            rf = simulate_engine(s_idx, routes['TM'], book, 'BOVA11', {'mode': 'fixo', 'fixed_mult': 0.65}, f=1, l=1, cdi_capture=cdi_c, stop=e_idx)
            rc = simulate_engine(s_idx, routes['TM'], book, 'BOVA11', CHAMPION_CFG, f=1, l=1, cdi_capture=cdi_c, shadow_nav=sh['nav_series'], shadow_trades=sh['trade_log'], stop=e_idx)
            print(f"  {label:28s} | CDI={cdi_c*100:3.0f}% | ORIG {ro['ret']:+5.1f}%/{ro['dd']:+5.1f}% | FIXO65 {rf['ret']:+5.1f}%/{rf['dd']:+5.1f}% | CAMPEAO {rc['ret']:+5.1f}%/{rc['dd']:+5.1f}%/r{rc['ratio']:4.1f} | CDI={rc['cdi']:+5.1f}% IBOV={rc['ibov']:+5.1f}%")

    # 2. Circular-shift placebo on market-vol timing + 2-tier (2021-2026, BOVA11, 85% CDI and 0% CDI)
    print("\n=== PLACEBO CIRCULAR (100 deslocamentos da serie de vol-targeting, 2021-2026) ===")
    mv_series = extract_mkt_vol_series(st, 'BOVA11')
    n = len(mv_series)
    shifts = [int(round(k * n / 101)) for k in range(1, 101)]
    for cdi_c in (0.0, 0.85, 1.0):
        sh = simulate_engine(st, routes['TM'], book, 'BOVA11', {'mode': 'livre'}, f=1, l=1, cdi_capture=0.0)
        rc = simulate_engine(st, routes['TM'], book, 'BOVA11', CHAMPION_CFG, f=1, l=1, cdi_capture=cdi_c, shadow_nav=sh['nav_series'], shadow_trades=sh['trade_log'])
        pl = [sim_with_external_mult(st, routes['TM'], book, 'BOVA11', mv_series[s:] + mv_series[:s], cdi_capture=cdi_c) for s in shifts]
        pct_ret = 100.0 * np.mean([x[0] < rc['ret'] for x in pl])
        pct_dd = 100.0 * np.mean([x[1] < rc['dd'] for x in pl])
        pct_rat = 100.0 * np.mean([x[2] < rc['ratio'] for x in pl])
        print(f"  CDI={cdi_c*100:3.0f}% | Campeao ret={rc['ret']:+5.1f}% dd={rc['dd']:+5.1f}% rat={rc['ratio']:5.2f} | Percentis vs Placebo: ret={pct_ret:5.1f}% dd={pct_dd:5.1f}% razao={pct_rat:5.1f}% (mediana placebo: ret={np.median([x[0] for x in pl]):+5.1f}%, dd={np.median([x[1] for x in pl]):+5.1f}%)")

    # 3. Export curves for chart (weekly sampled for crisp lightweight chart)
    sh = simulate_engine(st, routes['TM'], book, 'BOVA11', {'mode': 'livre'}, f=1, l=1, cdi_capture=0.0)
    sh_s = simulate_engine(st, routes['TM'], book, 'BOVA11', {'mode': 'livre'}, f=2, l=3, cdi_capture=0.0)
    c_champ_85 = simulate_engine(st, routes['TM'], book, 'BOVA11', CHAMPION_CFG, f=1, l=1, cdi_capture=0.85, shadow_nav=sh['nav_series'], shadow_trades=sh['trade_log'])
    c_champ_100 = simulate_engine(st, routes['TM'], book, 'BOVA11', CHAMPION_CFG, f=1, l=1, cdi_capture=1.0, shadow_nav=sh['nav_series'], shadow_trades=sh['trade_log'])
    c_champ_stress = simulate_engine(st, routes['TM'], book, 'BOVA11', CHAMPION_CFG, f=2, l=3, cdi_capture=1.0, shadow_nav=sh_s['nav_series'], shadow_trades=sh_s['trade_log'])
    c_fixo_85 = simulate_engine(st, routes['TM'], book, 'BOVA11', {'mode': 'fixo', 'fixed_mult': 0.65}, f=1, l=1, cdi_capture=0.85)
    c_orig_0 = simulate_engine(st, routes['TM'], book, 'BOVA11', {'mode': 'original'}, f=1, l=1, cdi_capture=0.0)

    # Build CDI and IBOV NAV series aligned with values[1:]
    cdi_nav = [1.0]
    ibov_nav = [1.0]
    for i in range(st, len(D)):
        day_cdi_f = daily_cdi[i] if i > st else (1.0 + rates.get(D[i], 0.0))
        cdi_nav.append(cdi_nav[-1] * day_cdi_f)
        ibov_nav.append(ibov_nav[-1] * (C['IBOV'][i] / C['IBOV'][i - 1]))

    step = 5
    idxs = list(range(0, len(dates), step))
    if idxs[-1] != len(dates) - 1:
        idxs.append(len(dates) - 1)

    def to_pct(nav_arr):
        return [round((float(nav_arr[i + 1]) - 1.0) * 100.0, 2) for i in idxs]

    def to_dd(nav_arr):
        v = np.asarray(nav_arr[1:], dtype=float)
        pk = np.maximum.accumulate(v)
        dd = (v - pk) / pk * 100.0
        return [round(float(dd[i]), 2) for i in idxs]

    payload = {
        'dates': [dates[i] for i in idxs],
        'champ_100': to_pct(c_champ_100['nav_series']),
        'champ_85': to_pct(c_champ_85['nav_series']),
        'champ_stress': to_pct(c_champ_stress['nav_series']),
        'fixo_85': to_pct(c_fixo_85['nav_series']),
        'orig_0': to_pct(c_orig_0['nav_series']),
        'cdi': to_pct(cdi_nav),
        'ibov': to_pct(ibov_nav),
        'dd_champ_85': to_dd(c_champ_85['nav_series']),
        'dd_fixo_85': to_dd(c_fixo_85['nav_series']),
        'dd_ibov': to_dd(ibov_nav),
    }
    (AQUI / 'chart_data.json').write_text(json.dumps(payload), encoding='utf8')
    print("\nSaved chart_data.json with", len(idxs), "points.")

if __name__ == '__main__':
    main()
