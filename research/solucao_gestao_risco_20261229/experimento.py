import sys, json, csv, math
from pathlib import Path
from bisect import bisect_left
import numpy as np

AQUI = Path(__file__).resolve().parent
FONTE = AQUI.parent / 'ifr2_prevencao_20261222'
sys.path.insert(0, str(FONTE))

from base import U, O, C, D, signals, regime, rates

# Daily CDI factor aligned with D
daily_cdi = [1.0] * len(D)
for day, rate in rates.items():
    if D[0] <= day <= D[-1]:
        daily_cdi[bisect_left(D, day)] *= (1.0 + rate)

# Precompute arrays
V = {s: np.array(v, dtype=float) for s, v in C.items()}
R = {s: np.r_[np.nan, v[1:] / v[:-1] - 1.0] for s, v in V.items()}

def rolling(v, n, fn):
    return np.r_[np.full(n - 1, np.nan), fn(np.lib.stride_tricks.sliding_window_view(v, n), axis=1)]

def sd(x, axis):
    return np.std(x, axis=axis, ddof=1)

vol20 = {s: rolling(v, 20, sd) for s, v in R.items()}
vol60 = {s: rolling(v, 60, sd) for s, v in R.items()}
vol120 = {s: rolling(v, 120, sd) for s, v in R.items()}
sma50 = {s: rolling(v, 50, np.mean) for s, v in V.items()}
breadth = np.mean([V[s] > rolling(V[s], 20, np.mean) for s in U], axis=0)

groups = dict(zip(U, 'petroleo materiais bancos bancos bancos industria materiais consumo energia materiais BDR BDR BDR BDR ETF ETF'.split()))

def corr60(s, t, i):
    return float(np.corrcoef(R[s][i - 59:i + 1], R[t][i - 59:i + 1])[0, 1])

def conflict(s, t, i):
    return groups[s] == groups[t] or corr60(s, t, i) >= 0.70

def build_books(ref):
    raw = signals(dict(C, IBOV=C[ref]))
    book = {'A': raw[0], 'C': raw[2], 'X': [[] for _ in D]}
    reg = regime(C[ref], 'media')
    routes = {
        'AT': ['A'] * len(D),
        'TM': ['CAX'[x] for x in reg],
    }
    return book, routes, reg

def simulate_engine(
    start, route, book, ref,
    cfg,
    f=1, l=1, capital=1000.0, monthly=0.0,
    cdi_capture=0.0,  # 0.0 = no CDI on cash, 0.85 = net CDI (after 15% IR), 1.0 = gross CDI
    shadow_nav=None,  # precomputed virtual shadow NAV array (length = len(D) - start + 1)
    shadow_trades=None,  # list of (idx, ret) from virtual shadow
    stop=None
):
    end = stop if stop is not None else len(D)
    cash = h = units = capital
    pos, sells, buys = {}, {}, []
    values = [1.0]
    cdi_bm = ibov_bm = capital
    total_invested = capital
    flat = longest_flat = 0
    history = []
    exposures = []
    paused_days = 0
    mode = cfg['mode']

    # State for 2-tier virtual brake
    in_pause = False
    recovery_stage = 0  # 0 = normal, 1 = probe (re-entered reduced)
    reentry_nav = None
    pause_count = 0
    reentry_count = 0

    # Pre-index shadow trades by day index for O(1) lookup
    st_by_day = {}
    if shadow_trades:
        for idx, tr_ret in shadow_trades:
            st_by_day.setdefault(idx, []).append(tr_ret)
    shadow_recent = []

    def get_slot_weight(s, i):
        w = cfg.get('base_w', 0.475)
        if cfg.get('asset_vol_target'):
            vs = vol20[s][i]
            if not np.isfinite(vs) or vs <= 1e-9:
                return 0.0
            w = min(w, cfg['asset_vol_target'] / vs)
        if cfg.get('mkt_vol_target'):
            vm = vol20[ref][i]
            if np.isfinite(vm) and vm > 1e-9:
                m_scale = min(1.0, max(cfg.get('mkt_vol_floor', 0.25), cfg['mkt_vol_target'] / vm))
                w *= m_scale
        if cfg.get('macro_guard'):
            vm = vol20[ref][i]
            v120 = vol120[ref][i]
            is_stress = (
                (V[ref][i] < sma50[ref][i] and breadth[i] < 0.45)
                or (np.isfinite(vm) and np.isfinite(v120) and vm > 1.45 * v120)
            )
            if is_stress:
                w *= cfg.get('macro_mult', 0.5)
        return w

    def get_mult(dd, k):
        if mode == 'original':
            return 0.0 if dd >= 0.10 else (0.5 if dd >= 0.06 else 1.0)
        if mode == 'livre':
            return 1.0
        if mode == 'fixo':
            return cfg['fixed_mult']
        if mode == 'vol_only':
            return cfg.get('routine_mult', 1.0)
        if mode == 'two_tier':
            if in_pause:
                return 0.0
            base_m = cfg.get('routine_mult', 1.0)
            if recovery_stage == 1:
                return base_m * cfg.get('probe_mult', 0.5)
            soft_dd = cfg.get('soft_dd', 0.07)
            if dd >= soft_dd:
                return base_m * cfg.get('soft_mult', 0.5)
            return base_m
        raise ValueError(mode)

    def qty(s, i_sig, eq, available, high, price, k):
        m = get_mult((high - eq) / high, k)
        w = get_slot_weight(s, i_sig)
        budget = min(available, eq * w * m) - 0.05 * f
        if budget <= 0:
            return 0
        return max(0, int(budget / (price * (1.0 + 0.0005 * f))))

    shadow_trade_log = []
    diversify = cfg.get('diversify', False)

    for i in range(start - 1, end):
        k = i - start + 1
        if i >= start:
            # Benchmark updates
            day_cdi_factor = daily_cdi[i] if i > start else (1.0 + rates.get(D[i], 0.0))
            cdi_bm *= day_cdi_factor
            ibov_bm *= C['IBOV'][i] / C['IBOV'][i - 1]

            # Remunerate idle cash overnight at cdi_capture * daily CDI rate
            if cdi_capture > 0.0 and cash > 0.0:
                r_day = day_cdi_factor - 1.0
                cash *= (1.0 + r_day * cdi_capture)

            # Execute sells at open
            for s, why in sells.items():
                q, j, cost, buy, top, style = pos.pop(s)
                x = O[s][i] - 0.01 * l * (2 if why == 'disaster' else 1)
                fee = (q * x * 0.0005 + 0.05) * f
                cash += q * x - fee
                tr_ret = (q * x - fee) / cost - 1.0
                history.append(tr_ret)
                shadow_trade_log.append((i, tr_ret))

            # Execute buys at open
            ho = max(h, cash + sum(a[0] * O[s][i] for s, a in pos.items()))
            for s in buys:
                x = O[s][i]
                eq_open = cash + sum(a[0] * O[t][i] for t, a in pos.items())
                q = qty(s, i - 1, eq_open, cash, ho, x + 0.01 * l, k - 1)
                if x / C[s][i - 1] < 0.96 or not q:
                    continue
                x += 0.01 * l
                fee = (q * x * 0.0005 + 0.05) * f
                cash -= q * x + fee
                pos[s] = [q, i, q * x + fee, x, 0.0, route[i - 1]]

            flat = flat + 1 if not pos else 0
            longest_flat = max(longest_flat, flat)

        # End of day valuation
        eq = cash + sum(a[0] * C[s][i] for s, a in pos.items())
        h = max(eq, h)
        dd = (h - eq) / h
        nav = eq / units

        # Monthly contribution (cotas accounting)
        flow = monthly if (i > start and D[i][:7] != D[i - 1][:7]) else 0.0
        if flow:
            units += flow / nav
            h *= units / (units - flow / nav)
            eq += flow
            cash += flow
            total_invested += flow
            cdi_bm += flow
            ibov_bm += flow

        if i >= start:
            values.append(nav)
            exposures.append(100.0 * (1.0 - cash / eq))

        # Update virtual training state for two_tier
        if i in st_by_day:
            shadow_recent.extend(st_by_day[i])

        if mode == 'two_tier':
            hard_dd = cfg.get('hard_dd', 0.12)
            if not in_pause and dd >= hard_dd:
                in_pause = True
                recovery_stage = 0
                reentry_nav = None
                pause_count += 1
            elif in_pause:
                paused_days += 1
                # Check virtual shadow proof of recovery
                win_len = cfg.get('virtual_win', 42)
                short_len = cfg.get('virtual_short', 21)
                min_tr = cfg.get('virtual_min_trades', 3)
                can_reenter = False
                if shadow_nav is not None and k >= win_len:
                    # Virtual shadow portfolio is trending up over both medium and short window
                    v_now = shadow_nav[k]
                    v_med = shadow_nav[k - win_len]
                    v_sho = shadow_nav[k - short_len]
                    # Also check recent shadow trades average > 0 if available
                    recent_ok = True
                    if min_tr > 0 and len(shadow_recent) >= min_tr:
                        recent_ok = (sum(shadow_recent[-min_tr:]) / min_tr) > 0.0
                    if v_now > v_med and v_now > v_sho and recent_ok:
                        can_reenter = True
                if can_reenter:
                    in_pause = False
                    recovery_stage = 1
                    reentry_nav = nav
                    reentry_count += 1
            elif recovery_stage == 1:
                # Graduate from probe back to full routine once real NAV improves by +2.5% or DD < soft_dd
                if dd < cfg.get('soft_dd', 0.07) or (reentry_nav and nav >= reentry_nav * 1.025):
                    recovery_stage = 0

        # Generate close exits
        sells = {}
        for s, a in pos.items():
            long_mode = (a[5] == 'C')
            x = C[s][i]
            a[4] = max(a[4], x)
            if x / a[3] - 1.0 <= -0.08:
                sells[s] = 'disaster'
            elif long_mode and x <= a[4] * 0.96:
                sells[s] = 'trail'
            elif (not long_mode) and x > sum(C[s][i - 4:i + 1]) / 5.0:
                sells[s] = 'sma5'
            elif i - a[1] >= (12 if long_mode else 5):
                sells[s] = 'time'

        # Generate close buys
        buys = []
        proj = cash + sum(pos[s][0] * C[s][i] * (1.0 - 0.0005 * f) - 0.05 * f for s in sells)
        signals_today = sorted(book[route[i]][i])
        for _, _, s in signals_today:
            x = C[s][i] + 0.01 * l
            if s in pos:
                continue
            if get_mult(dd, k) <= 0.0:
                continue
            if len(buys) >= 2 - len(pos) + len(sells):
                continue
            if diversify and any(conflict(s, t, i) for t in [t for t in pos if t not in sells] + buys):
                continue
            if not qty(s, i, eq, cash, h, x, k):
                continue
            q = qty(s, i, eq, proj, h, x, k)
            if q:
                buys.append(s)
                proj -= q * x * (1.0 + 0.0005 * f) + 0.05 * f

    v = np.asarray(values)
    ret_pct = 100.0 * (v[-1] - 1.0)
    peaks = np.maximum.accumulate(v)
    dds = (v - peaks) / peaks
    max_dd = 100.0 * float(np.min(dds))
    worst21 = 100.0 * float(np.min(v[21:] / v[:-21] - 1.0)) if len(v) > 21 else 0.0
    cdi_ret = 100.0 * (cdi_bm / total_invested - 1.0) if monthly == 0 else 100.0 * (cdi_bm / capital - 1.0)
    ibov_ret = 100.0 * (ibov_bm / total_invested - 1.0) if monthly == 0 else 100.0 * (ibov_bm / capital - 1.0)
    ratio = ret_pct / abs(max_dd) if max_dd < -1e-9 else 99.0
    return {
        'ret': ret_pct,
        'dd': max_dd,
        'worst21': worst21,
        'ratio': ratio,
        'flat': longest_flat,
        'endflat': flat,
        'exp': float(np.mean(exposures)) if exposures else 0.0,
        'trades': len(history),
        'winrate': 100.0 * sum(1 for x in history if x > 0) / len(history) if history else 0.0,
        'cdi': cdi_ret,
        'ibov': ibov_ret,
        'pauses': pause_count,
        'reentries': reentry_count,
        'paused_days': paused_days,
        'nav_series': v,
        'trade_log': shadow_trade_log,
    }


def run_all():
    configs = {
        'original': {'mode': 'original'},
        'livre': {'mode': 'livre'},
        'fixo_65': {'mode': 'fixo', 'fixed_mult': 0.65},
        'vol_mkt': {'mode': 'vol_only', 'mkt_vol_target': 0.011, 'mkt_vol_floor': 0.25},
        'vol_asset_08': {'mode': 'vol_only', 'asset_vol_target': 0.008},
        'vol_both': {'mode': 'vol_only', 'asset_vol_target': 0.010, 'mkt_vol_target': 0.012, 'mkt_vol_floor': 0.30, 'diversify': True},
        'two_tier_10': {'mode': 'two_tier', 'routine_mult': 0.75, 'soft_dd': 0.06, 'soft_mult': 0.50, 'hard_dd': 0.10, 'probe_mult': 0.50, 'virtual_win': 42, 'virtual_short': 21, 'virtual_min_trades': 3},
        'two_tier_12': {'mode': 'two_tier', 'routine_mult': 0.80, 'soft_dd': 0.07, 'soft_mult': 0.50, 'hard_dd': 0.12, 'probe_mult': 0.50, 'virtual_win': 42, 'virtual_short': 21, 'virtual_min_trades': 3},
        'combo_vol_2tier': {'mode': 'two_tier', 'routine_mult': 1.0, 'asset_vol_target': 0.010, 'mkt_vol_target': 0.012, 'mkt_vol_floor': 0.30, 'diversify': True, 'soft_dd': 0.06, 'soft_mult': 0.50, 'hard_dd': 0.10, 'probe_mult': 0.50, 'virtual_win': 42, 'virtual_short': 21, 'virtual_min_trades': 3},
        'combo_macro_2tier': {'mode': 'two_tier', 'routine_mult': 1.0, 'asset_vol_target': 0.010, 'macro_guard': True, 'macro_mult': 0.50, 'diversify': True, 'soft_dd': 0.06, 'soft_mult': 0.50, 'hard_dd': 0.10, 'probe_mult': 0.50, 'virtual_win': 42, 'virtual_short': 21, 'virtual_min_trades': 3},
    }

    for ref in ('BOVA11',):
        book, routes, _ = build_books(ref)
        for cdi_cap in (0.0, 0.85, 1.0):
            print(f"\n================ REF={ref} | CDI_ON_CASH={cdi_cap*100:.0f}% ================")
            for year in ('2021', '2023', '2025'):
                st = bisect_left(D, year)
                for sc, (f, l) in (('base', (1, 1)), ('stress', (2, 3))):
                    if year != '2021' and sc == 'stress':
                        continue
                    print(f"\n--- Inicio {year} | {sc} (f={f}, l={l}) ---")
                    for tact in ('AT', 'TM'):
                        # Precompute virtual shadow (livre, 0% CDI so shadow measures pure strategy edge!)
                        sh = simulate_engine(st, routes[tact], book, ref, {'mode': 'livre'}, f=f, l=l, cdi_capture=0.0)
                        for name, cfg in configs.items():
                            r = simulate_engine(
                                st, routes[tact], book, ref, cfg,
                                f=f, l=l, cdi_capture=cdi_cap,
                                shadow_nav=sh['nav_series'],
                                shadow_trades=sh['trade_log']
                            )
                            mark = ''
                            if r['ret'] > r['cdi'] and r['ret'] > r['ibov'] and r['flat'] < 200:
                                mark = ' <== BEATS CDI+IBOV'
                            print(f"  {tact} {name:18s} | ret={r['ret']:+6.1f}% dd={r['dd']:+6.1f}% w21={r['worst21']:+5.1f}% rat={r['ratio']:4.2f} flat={r['flat']:4d} exp={r['exp']:4.1f}% tr={r['trades']:3d} p/r={r['pauses']}/{r['reentries']} | cdi={r['cdi']:+5.1f}% ibov={r['ibov']:+5.1f}%{mark}")

if __name__ == '__main__':
    run_all()
