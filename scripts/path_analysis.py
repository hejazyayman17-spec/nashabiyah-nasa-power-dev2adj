"""Path analysis (Wright 1921; Dewey & Lu 1959) of FAO-56 ET0.

A) Drivers of ET0: which weather input controls daily ET0 variability at Al-Nashabiyah.
   Direct effect P_i = standardized partial regression coefficient; indirect effect via x_j = r_ij * P_j;
   r_iY = P_i + sum_j r_ij P_j (decomposition checked numerically).
B) Drivers of the ET0 disagreement: path analysis of (ET0_NASA - ET0_station) on the input
   differences (NASA - station), raw and after correction. This links ET0 agreement to the
   agreement of each variable.

Run after run_phase1.py:  python scripts/path_analysis.py
Outputs: results/path_et0_drivers.csv, results/path_et0_error.csv
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C                                     # noqa: E402
from nashpower import io                                              # noqa: E402
from nashpower.correction import wind_factor_loyo                     # noqa: E402
from nashpower.fao56 import (clear_sky_radiation, ea_from_rh, es,     # noqa: E402
                             extraterrestrial_radiation, penman_monteith, wind_to_2m)

SEASON = {12: 'DJF', 1: 'DJF', 2: 'DJF', 3: 'MAM', 4: 'MAM', 5: 'MAM',
          6: 'JJA', 7: 'JJA', 8: 'JJA', 9: 'SON', 10: 'SON', 11: 'SON'}


def path(df, y, xs):
    """Direct/indirect effects. Returns (table, R2). Table rows = causes, columns = via-variable."""
    z = df[[y] + xs].dropna()
    z = (z - z.mean()) / z.std(ddof=0)
    R = z[xs].corr().values
    ry = z[xs].corrwith(z[y]).values
    P = np.linalg.solve(R, ry)                       # direct path coefficients
    eff = R * P[np.newaxis, :]                       # eff[i, j] = r_ij * P_j (diagonal = direct)
    t = pd.DataFrame(eff, index=xs, columns=[f'via {x}' for x in xs])
    t['direct'] = P
    t['total_indirect'] = eff.sum(axis=1) - P
    t['r_with_Y'] = ry
    t['check_sum'] = eff.sum(axis=1)                 # must equal r_with_Y
    R2 = float(P @ ry)
    t.attrs['R2'], t.attrs['n'] = R2, len(z)
    return t, R2


st = pd.read_csv(os.path.join(C.PROCESSED, 'nashabiyah_daily_corrected.csv'), index_col=0, parse_dates=True)
for c in ('flag_rs', 'flag_wind', 'flag_rain'):
    st[c] = st[c].fillna('')
F = pd.read_csv(os.path.join(C.RESULTS, 'correction_factors_monthly.csv'), index_col=0)
d = st.join(io.read_power_nashabiyah_recent(), how='inner')
mo = d.index.month
f = lambda c: F[c].reindex(mo).values                                  # noqa: E731
Ra, _ = extraterrestrial_radiation(d.index.dayofyear.values, C.LAT)
Rso = clear_sky_radiation(Ra, C.ELEV)
pm = lambda tx, tn, ea, rs, u2: penman_monteith(tx, tn, ea, rs, u2, Rso, C.ELEV)   # noqa: E731

d['ea'] = ea_from_rh(d.tmax, d.tmin, d.rhmax, d.rhmin)
d['u2'] = wind_to_2m(d.u10, C.WIND_HEIGHT)
d['ET0'] = pm(d.tmax, d.tmin, d.ea, d.rs_mj, d.u2)
ok = d[['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_mj']].notna().all(axis=1) & d.flag_rs.isin(['', 'slightly low'])
X = ['tmax', 'tmin', 'ea', 'rs_mj', 'u2']

rows = []
blocks = {'all': ok}
blocks.update({s: ok & (mo.map(SEASON) == s) for s in ['DJF', 'MAM', 'SON']})   # JJA: too few trusted-Rs days
for name, m in blocks.items():
    t, R2 = path(d[m], 'ET0', X)
    t.insert(0, 'block', name)
    t['R2'], t['n'] = R2, t.attrs['n']
    rows.append(t)

# long, complete record: NASA corrected 2000-2026 (all seasons, physical sensitivity of FAO-56 at this site)
P_all = pd.concat([io.read_power('power_airport_2000_2017.csv'), io.read_power_nashabiyah_recent()])
P_all = P_all[~P_all.index.duplicated()]
mm = P_all.index.month
g = lambda c: F[c].reindex(mm).values                                 # noqa: E731
_, k_all = wind_factor_loyo(d.u2, d.WS2M)
Ra2, _ = extraterrestrial_radiation(P_all.index.dayofyear.values, C.LAT)
L = pd.DataFrame({'tmax': P_all.T2M_MAX + g('Tmax'), 'tmin': P_all.T2M_MIN + g('Tmin'),
                  'ea': es(P_all.T2MDEW + g('Tdew')), 'rs_mj': P_all.ALLSKY_SFC_SW_DWN * g('Rs_ratio'),
                  'u2': P_all.WS2M * k_all.reindex(mm).values}, index=P_all.index)
L['ET0'] = penman_monteith(L.tmax, L.tmin, L.ea, L.rs_mj, L.u2, clear_sky_radiation(Ra2, C.ELEV), C.ELEV)
for name, m in {'NASA-corrected 2000-2026 all': np.ones(len(L), bool),
                **{f'NASA-corrected {s}': (mm.map(SEASON) == s) for s in ['DJF', 'MAM', 'JJA', 'SON']}}.items():
    t, R2 = path(L[m], 'ET0', X)
    t.insert(0, 'block', name)
    t['R2'], t['n'] = R2, t.attrs['n']
    rows.append(t)
drivers = pd.concat(rows)
drivers.round(3).to_csv(os.path.join(C.RESULTS, 'path_et0_drivers.csv'), index_label='variable')

# B ---------------------------------------------------------------- error path analysis
k, _ = wind_factor_loyo(d.u2, d.WS2M)
nas = {'raw': dict(tmax=d.T2M_MAX, tmin=d.T2M_MIN, ea=es(d.T2MDEW), rs_mj=d.ALLSKY_SFC_SW_DWN, u2=d.WS2M),
       'corrected': dict(tmax=d.T2M_MAX + f('Tmax'), tmin=d.T2M_MIN + f('Tmin'), ea=es(d.T2MDEW + f('Tdew')),
                         rs_mj=d.ALLSKY_SFC_SW_DWN * f('Rs_ratio'), u2=d.WS2M * k)}
err_rows = []
for lab, v in nas.items():
    E = pd.DataFrame({f'd_{x}': v[x] - d[x] for x in X})
    E['d_ET0'] = pm(v['tmax'], v['tmin'], v['ea'], v['rs_mj'], v['u2']) - d.ET0
    for name, m in blocks.items():
        t, R2 = path(E[m], 'd_ET0', [f'd_{x}' for x in X])
        t.insert(0, 'block', f'{lab} | {name}')
        t['R2'], t['n'] = R2, t.attrs['n']
        # share of ET0 error variance attributable to each input (direct*r): sums to R2
        t['share_of_R2'] = t.direct * t.r_with_Y / R2
        err_rows.append(t)
err = pd.concat(err_rows)
err.round(3).to_csv(os.path.join(C.RESULTS, 'path_et0_error.csv'), index_label='variable')

pd.set_option('display.width', 250)
show = ['direct', 'total_indirect', 'r_with_Y']
print('=== A. ET0 drivers (station, trusted days)')
print(drivers[drivers.block == 'all'][show + ['R2', 'n']].round(3).to_string())
for s in ['DJF', 'MAM', 'SON']:
    print(s, drivers[drivers.block == s].direct.round(2).to_dict())
print('=== A2. NASA-corrected 2000-2026')
for b in drivers.block.unique():
    if b.startswith('NASA'):
        x = drivers[drivers.block == b]
        print(b, 'direct', x.direct.round(2).to_dict(), 'R2', round(x.R2.iloc[0], 3))
print('=== B. ET0 error path')
for b in err.block.unique():
    x = err[err.block == b]
    print(b, 'n', x.n.iloc[0], 'R2', round(x.R2.iloc[0], 3), '| share', x.share_of_R2.round(2).to_dict())
