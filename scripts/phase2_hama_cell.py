"""Hama NASA cell (centre 35.0N, 36.875E; mean elevation 483.5 m): two stations, ~9 km apart.

  Tizin (Met Directorate, 1999-2009): Tmax, Tmin, RHmax, RHmin (-> Tdew, FAO-56 Eq.17), sunshine (-> Rs, Angstrom)
  Hama  (GSOD 40030, 1990-2024):       Tmax, Tmin, mean dew point, mean wind 10 m
Questions: (1) Tizin vs Hama day by day (two networks, same cell); (2) NASA error per station and how
much it differs inside one cell; (3) Rs ratio in central Syria; (4) Hama wind homogeneity and ratio;
(5) ET0 components; (6) does one station's equation work for the other (within-cell transfer)?
Outputs: results/phase2_hama/
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower.qc import rolling_median_days                       # noqa: E402
from nashpower import config as C                                        # noqa: E402
from nashpower import io                                                 # noqa: E402
from nashpower.correction import metrics                                 # noqa: E402
from nashpower.fao56 import (angstrom, clear_sky_radiation, ea_from_rh, es,  # noqa: E402
                             extraterrestrial_radiation, penman_monteith, tdew_from_ea, wind_to_2m)
from nashpower.gsod import read_gsod                                     # noqa: E402
from nashpower.harmonic import apply, fit_additive, fit_multiplicative   # noqa: E402

OUT = os.path.join(C.RESULTS, 'phase2_hama')
os.makedirs(OUT, exist_ok=True)
LAT, Z_TIZIN, Z_HAMA, Z_CELL = 35.12, 300, 303, 483.5   # Tizin elevation assumed ~300 m (not documented)
PAIRS = [('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN'), ('tdew', 'T2MDEW')]
nasa = io.read_power('power_hama_cell_035d13N_036d66E.csv')

# ---- Tizin
t = pd.read_excel(os.path.join(C.RAW, 'phase2', 'met_directorate', 'tizin_hama_daily_1999_2009.xlsx'), header=None)
dt = pd.to_datetime(t[2], errors='coerce')
m = dt.notna()
tz = pd.DataFrame({'rhmin': t.loc[m, 3], 'rhmax': t.loc[m, 5], 'tmin': t.loc[m, 8], 'tmax': t.loc[m, 9],
                   'sun_h': t.loc[m, 12]}).apply(pd.to_numeric, errors='coerce')
tz.index = dt[m]
tz = tz[~tz.index.duplicated()]
tz.loc[tz.tmin > tz.tmax, ['tmin', 'tmax']] = np.nan
tz.loc[(tz.rhmin > tz.rhmax) | (tz.rhmax > 100) | (tz.rhmin < 1), ['rhmin', 'rhmax']] = np.nan
tz['tdew'] = tdew_from_ea(ea_from_rh(tz.tmax, tz.tmin, tz.rhmax, tz.rhmin))
tz.loc[tz.tdew > tz.tmin + 3, 'tdew'] = np.nan
Ra, N = extraterrestrial_radiation(tz.index.dayofyear.values, LAT)
tz.loc[tz.sun_h > N + 0.3, 'sun_h'] = np.nan
tz['rs'] = angstrom(tz.sun_h, N, Ra)

# ---- Hama GSOD
hm = read_gsod('40030099999')[['tmax', 'tmin', 'tdew', 'u10']].copy()
hm.loc[(hm.u10 < 0) | (hm.u10 > 25), 'u10'] = np.nan
hm.loc[hm.tdew > hm.tmin + 3, 'tdew'] = np.nan
hm['u2'] = wind_to_2m(hm.u10, 10)

S = {'Tizin': tz.join(nasa, how='inner'), 'Hama': hm.join(nasa, how='inner')}
for k, d in S.items():                                         # outliers against NASA (robust)
    for v, nv in PAIRS[:2]:
        r = d[v] - d[nv]
        d.loc[(r - rolling_median_days(r)).abs() > 8, v] = np.nan

# (1) two networks, same cell
j = S['Tizin'][['tmax', 'tmin', 'tdew']].join(S['Hama'][['tmax', 'tmin', 'tdew']], lsuffix='_tizin', rsuffix='_hama', how='inner')
net = pd.DataFrame([{'variable': v, **metrics(j[f'{v}_hama'], j[f'{v}_tizin'])} for v in ('tmax', 'tmin', 'tdew')])
net['monthly_diff_tizin_minus_hama'] = [str((j[f'{v}_tizin'] - j[f'{v}_hama']).groupby(j.index.month).mean().round(2).tolist())
                                        for v in ('tmax', 'tmin', 'tdew')]

# (2) NASA error per station
rows = []
for k, d in S.items():
    for v, nv in PAIRS:
        e = (d[v] - d[nv]).groupby(d.index.month).mean()
        rows.append({'station': k, 'variable': v, **{m_: e.get(m_, np.nan) for m_ in range(1, 13)},
                     'elevation_part': (6.5 if v != 'tdew' else 1.8) * (Z_CELL - (Z_TIZIN if k == 'Tizin' else Z_HAMA)) / 1000})
d = S['Tizin']
rr = d.rs.groupby(d.index.month).sum(min_count=1) / d.ALLSKY_SFC_SW_DWN[d.rs.notna()].groupby(d.index[d.rs.notna()].month).sum()
rows.append({'station': 'Tizin', 'variable': 'rs_ratio', **rr.to_dict()})
d = S['Hama']
k_ = d.u2.notna() & d.WS2M.notna()
wr = d.u2[k_].groupby(d.index[k_].month).sum() / d.WS2M[k_].groupby(d.index[k_].month).sum()
rows.append({'station': 'Hama', 'variable': 'u2_ratio', **wr.to_dict()})
ERR = pd.DataFrame(rows)

# (4) wind homogeneity
wy = (d.u2[k_].groupby(d.index[k_].year).sum() / d.WS2M[k_].groupby(d.index[k_].year).sum())
calm = (d.u10 == 0).groupby(d.index.year).mean() * 100

# (5) ET0 components and (6) within-cell transfer
def pm(d, tx, tn, td, rs, u2, z):                                # noqa: E302
    Ra_, _ = extraterrestrial_radiation(d.index.dayofyear.values, LAT)
    return penman_monteith(tx, tn, es(np.minimum(td, tn)), rs, u2, clear_sky_radiation(Ra_, z), z)


EQ = {k: {v: fit_additive(S[k].index.dayofyear.values, S[k][v].values, S[k][nv].values) for v, nv in PAIRS} for k in S}
EQ_rs = fit_multiplicative(S['Tizin'].index.dayofyear.values, S['Tizin'].rs.values, S['Tizin'].ALLSKY_SFC_SW_DWN.values)
et = []
for k, z in (('Tizin', Z_TIZIN), ('Hama', Z_HAMA)):
    d = S[k]
    D = d.index.dayofyear.values
    nr, nw = d.ALLSKY_SFC_SW_DWN.values, d.WS2M.values
    rs_g = np.where(np.isfinite(d.rs), d.rs, np.nan) if 'rs' in d else nr
    g = pm(d, d.tmax.values, d.tmin.values, d.tdew.values, rs_g, nw, z)      # ground T, RH (+Rs Tizin), NASA wind
    n = pm(d, d.T2M_MAX.values, d.T2M_MIN.values, d.T2MDEW.values, nr, nw, z)
    cases = {'NASA raw': n}
    for src in ('Tizin', 'Hama'):
        x = {v: apply(EQ[src][v], D, d[nv].values, 'add') for v, nv in PAIRS}
        rs_c = apply(EQ_rs, D, nr, 'mult')
        cases[f'equation from {src}'] = pm(d, x['tmax'], x['tmin'], x['tdew'], rs_c if k == 'Tizin' else nr, nw, z)
    ok = np.isfinite(g)
    for lab, s in cases.items():
        kk = ok & np.isfinite(s)
        mo = pd.Series(s[kk] - g[kk], index=d.index[kk]).groupby(d.index[kk].month).mean() / \
            pd.Series(g[kk], index=d.index[kk]).groupby(d.index[kk].month).mean() * 100
        et.append({'station': k, 'case': lab, 'n': int(kk.sum()), 'et0_ground': g[kk].mean(),
                   'bias%': 100 * (s[kk].mean() / g[kk].mean() - 1), 'rmse': np.sqrt(np.mean((s[kk] - g[kk]) ** 2)),
                   **{f'm{m_}': mo.get(m_, np.nan) for m_ in range(1, 13)}})
    if k == 'Hama':     # full ET0 with Hama's own wind (only if the wind series is homogeneous - see wy)
        gw = pm(d, d.tmax.values, d.tmin.values, d.tdew.values, nr, d.u2.values, z)
        kk = np.isfinite(gw) & np.isfinite(n)
        et.append({'station': k, 'case': 'NASA raw vs ground incl. Hama wind', 'n': int(kk.sum()),
                   'et0_ground': gw[kk].mean(), 'bias%': 100 * (n[kk].mean() / gw[kk].mean() - 1),
                   'rmse': np.sqrt(np.mean((n[kk] - gw[kk]) ** 2))})
ET = pd.DataFrame(et)

for df, f in ((net, 'tizin_vs_hama.csv'), (ERR, 'nasa_errors_monthly.csv'), (ET, 'et0.csv')):
    df.round(3).to_csv(os.path.join(OUT, f), index=False)
pd.DataFrame({'u2_ratio': wy, 'calm_%': calm}).round(2).to_csv(os.path.join(OUT, 'hama_wind_yearly.csv'))

pd.set_option('display.width', 250)
print('coverage Tizin', S['Tizin'].tmax.count(), 'Hama', S['Hama'].tmax.count(), 'overlap', len(j.dropna()))
print(net[['variable', 'n', 'r', 'MBE', 'RMSE', 'monthly_diff_tizin_minus_hama']].round(2).to_string(index=False))
print(ERR.round(2).to_string(index=False))
print('Hama wind yearly ratio:', wy.round(2).to_dict())
print('calm %:', calm.round(1).to_dict())
print(ET.round(2).to_string(index=False))
