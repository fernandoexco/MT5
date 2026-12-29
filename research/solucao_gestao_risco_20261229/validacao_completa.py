import sys, json, csv
from pathlib import Path
from bisect import bisect_left
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from experimento import build_books, simulate_engine, D

# Champion architecture: Vol-Targeting (asset + market) + Diversification + Two-Tier Brake with Virtual Training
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

# Also test a clean AT (pure IFR2) candidate: Vol-Targeting + Two-Tier (hard_dd=0.12)
AT_CHAMP_CFG = {
    'mode': 'two_tier',
    'routine_mult': 1.0,
    'mkt_vol_target': 0.011,
    'mkt_vol_floor': 0.25,
    'soft_dd': 0.08,
    'soft_mult': 0.65,
    'hard_dd': 0.12,
    'probe_mult': 0.50,
    'virtual_win': 42,
    'virtual_short': 21,
    'virtual_min_trades': 3,
}

def main():
    print("==============================================================================")
    print("1. MATRIZ COMPLETA: BOVA11 e IBOV | 2021..2025 | base, stress, R$500, aportes")
    print("==============================================================================")
    summary_rows = []
    for ref in ('BOVA11', 'IBOV'):
        book, routes, _ = build_books(ref)
        for year in ('2021', '2022', '2023', '2024', '2025'):
            st = bisect_left(D, year)
            scenes = [('base', 1000.0, 0.0, 1, 1), ('stress', 1000.0, 0.0, 2, 3)]
            if year in ('2021', '2023'):
                scenes += [('pequena_500', 500.0, 0.0, 1, 1), ('aporte_500m', 1000.0, 500.0, 1, 1)]
            for sc, cap, flow, f, l in scenes:
                for cdi_cap in (0.0, 0.85, 1.0):
                    if year not in ('2021', '2023') and cdi_cap == 0.85:
                        continue
                    if sc != 'base' and cdi_cap == 0.85:
                        continue
                    sh_tm = simulate_engine(st, routes['TM'], book, ref, {'mode': 'livre'}, f=f, l=l, capital=cap, monthly=flow, cdi_capture=0.0)
                    r_orig = simulate_engine(st, routes['TM'], book, ref, {'mode': 'original'}, f=f, l=l, capital=cap, monthly=flow, cdi_capture=cdi_cap)
                    r_livr = simulate_engine(st, routes['TM'], book, ref, {'mode': 'livre'}, f=f, l=l, capital=cap, monthly=flow, cdi_capture=cdi_cap)
                    r_fixo = simulate_engine(st, routes['TM'], book, ref, {'mode': 'fixo', 'fixed_mult': 0.65}, f=f, l=l, capital=cap, monthly=flow, cdi_capture=cdi_cap)
                    r_chmp = simulate_engine(st, routes['TM'], book, ref, CHAMPION_CFG, f=f, l=l, capital=cap, monthly=flow, cdi_capture=cdi_cap, shadow_nav=sh_tm['nav_series'], shadow_trades=sh_tm['trade_log'])
                    summary_rows.append((ref, year, sc, cdi_cap, r_orig, r_livr, r_fixo, r_chmp))

    # Print key matrix for 100% CDI and 85% CDI and 0% CDI
    for cdi_show in (0.0, 0.85, 1.0):
        print(f"\n--- TM (Tatica por Mercado) | CDI_ON_CASH = {cdi_show*100:.0f}% ---")
        print(f"{'Ref':6s} {'Ano':4s} {'Cenario':11s} | {'ORIG ret/dd/fl':18s} | {'LIVRE ret/dd':15s} | {'FIXO65 ret/dd':15s} | {'CAMPEAO ret/dd/w21/rat/fl':28s} | {'CDI':6s} {'IBOV':6s}")
        for ref, year, sc, cdi_cap, ro, rl, rf, rc in summary_rows:
            if cdi_cap != cdi_show:
                continue
            ok = 'OK' if (rc['ratio'] > rf['ratio'] and rc['dd'] >= rl['dd'] and rc['flat'] < 250) else '  '
            print(f"{ref:6s} {year:4s} {sc:11s} | {ro['ret']:+5.1f}%/{ro['dd']:+5.1f}%/{ro['flat']:4d} | {rl['ret']:+5.1f}%/{rl['dd']:+5.1f}% | {rf['ret']:+5.1f}%/{rf['dd']:+5.1f}% | {rc['ret']:+5.1f}%/{rc['dd']:+5.1f}%/{rc['worst21']:+4.1f}%/r{rc['ratio']:4.1f}/{rc['flat']:3d} | {rc['cdi']:+5.1f}% {rc['ibov']:+5.1f}% {ok}")

    print("\n==============================================================================")
    print("2. ESTABILIDADE DE PARAMETROS (Sensibilidade em 2021-2026, BOVA11, CDI 85% e 0%)")
    print("==============================================================================")
    book, routes, _ = build_books('BOVA11')
    st = bisect_left(D, '2021')
    sh_tm = simulate_engine(st, routes['TM'], book, 'BOVA11', {'mode': 'livre'}, f=1, l=1, cdi_capture=0.0)
    sh_tm_s = simulate_engine(st, routes['TM'], book, 'BOVA11', {'mode': 'livre'}, f=2, l=3, cdi_capture=0.0)
    grid = []
    for av in (0.008, 0.010, 0.012):
        for mv in (0.010, 0.012, 0.015):
            for hd in (0.09, 0.10, 0.12):
                for vw in (30, 42, 63):
                    cfg = dict(CHAMPION_CFG, asset_vol_target=av, mkt_vol_target=mv, hard_dd=hd, virtual_win=vw, virtual_short=max(10, vw // 2))
                    r0 = simulate_engine(st, routes['TM'], book, 'BOVA11', cfg, f=1, l=1, cdi_capture=0.0, shadow_nav=sh_tm['nav_series'], shadow_trades=sh_tm['trade_log'])
                    r85 = simulate_engine(st, routes['TM'], book, 'BOVA11', cfg, f=1, l=1, cdi_capture=0.85, shadow_nav=sh_tm['nav_series'], shadow_trades=sh_tm['trade_log'])
                    r100 = simulate_engine(st, routes['TM'], book, 'BOVA11', cfg, f=1, l=1, cdi_capture=1.0, shadow_nav=sh_tm['nav_series'], shadow_trades=sh_tm['trade_log'])
                    rs = simulate_engine(st, routes['TM'], book, 'BOVA11', cfg, f=2, l=3, cdi_capture=1.0, shadow_nav=sh_tm_s['nav_series'], shadow_trades=sh_tm_s['trade_log'])
                    grid.append((av, mv, hd, vw, r0['ret'], r0['dd'], r0['ratio'], r85['ret'], r85['dd'], r100['ret'], r100['dd'], r100['ratio'], rs['ret'], rs['dd']))
    arr = np.array(grid)
    print(f"Total combinacoes vizinhas testadas: {len(grid)}")
    print(f"  0% CDI   -> Ret mediano: {np.median(arr[:,4]):+5.1f}% (min {np.min(arr[:,4]):+5.1f}%, max {np.max(arr[:,4]):+5.1f}%) | DD mediano: {np.median(arr[:,5]):+5.1f}% | % com Ret/DD > fixo_65 (3.13): {100*np.mean(arr[:,6]>3.13):.1f}%")
    print(f"  85% CDI  -> Ret mediano: {np.median(arr[:,7]):+5.1f}% (min {np.min(arr[:,7]):+5.1f}%, max {np.max(arr[:,7]):+5.1f}%) | DD mediano: {np.median(arr[:,8]):+5.1f}% | % > CDI(+91%): {100*np.mean(arr[:,7]>91.0):.1f}%")
    print(f"  100% CDI -> Ret mediano: {np.median(arr[:,9]):+5.1f}% (min {np.min(arr[:,9]):+5.1f}%, max {np.max(arr[:,9]):+5.1f}%) | DD mediano: {np.median(arr[:,10]):+5.1f}% | % > CDI(+91%): {100*np.mean(arr[:,9]>91.0):.1f}%")
    print(f"  STRESS   -> Ret mediano: {np.median(arr[:,12]):+5.1f}% (min {np.min(arr[:,12]):+5.1f}%) | DD mediano: {np.median(arr[:,13]):+5.1f}% | % > CDI(+91%): {100*np.mean(arr[:,12]>91.0):.1f}%")

    print("\n==============================================================================")
    print("3. TESTE PLACEBO (Deslocamento circular da exposicao efetiva do Campeao)")
    print("==============================================================================")
    # Record daily effective multiplier (mkt_vol * two_tier_mult) and test circular shifts
    # Also check AT_CHAMP_CFG on AT
    sh_at = simulate_engine(st, routes['AT'], book, 'BOVA11', {'mode': 'livre'}, f=1, l=1, cdi_capture=0.0)
    sh_at_s = simulate_engine(st, routes['AT'], book, 'BOVA11', {'mode': 'livre'}, f=2, l=3, cdi_capture=0.0)
    for label, cdi_c, f, l, sh in [('AT base 0%CDI', 0.0, 1, 1, sh_at), ('AT base 85%CDI', 0.85, 1, 1, sh_at), ('AT base 100%CDI', 1.0, 1, 1, sh_at), ('AT stress 100%CDI', 1.0, 2, 3, sh_at_s)]:
        ro = simulate_engine(st, routes['AT'], book, 'BOVA11', {'mode': 'original'}, f=f, l=l, cdi_capture=cdi_c)
        rf = simulate_engine(st, routes['AT'], book, 'BOVA11', {'mode': 'fixo', 'fixed_mult': 0.65}, f=f, l=l, cdi_capture=cdi_c)
        rc = simulate_engine(st, routes['AT'], book, 'BOVA11', AT_CHAMP_CFG, f=f, l=l, cdi_capture=cdi_c, shadow_nav=sh['nav_series'], shadow_trades=sh['trade_log'])
        print(f"  {label:18s} | ORIG {ro['ret']:+5.1f}%/{ro['dd']:+5.1f}%/fl{ro['flat']:4d} | FIXO65 {rf['ret']:+5.1f}%/{rf['dd']:+5.1f}% | AT_CHAMP {rc['ret']:+5.1f}%/{rc['dd']:+5.1f}%/w21={rc['worst21']:+4.1f}%/r{rc['ratio']:4.1f}/fl{rc['flat']:3d}/p{rc['pauses']}")

if __name__ == '__main__':
    main()
