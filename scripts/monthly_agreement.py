"""Monthly agreement between ground station and NASA POWER, before and after correction.

Run after run_phase1.py:  python scripts/monthly_agreement.py
Output: results/monthly_agreement.csv  (one row per variable x calendar month)

Validation set = Al-Nashabiyah electronic station 2024-2026 (QC'd). Factors come from
results/correction_factors_monthly.csv (airport 2000-2017, manual station 2002-2008; wind
from the electronic station itself with leave-one-year-out).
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
                             extraterrestrial_radiation, penman_monteith, tdew_from_ea, wind_to_2m)

st = pd.read_csv(os.path.join(C.PROCESSED, 'nashabiyah_daily_corrected.csv'), index_col=0, parse_dates=True)
for c in ('flag_rs', 'flag_wind', 'flag_rain'):
    st[c] = st[c].fillna('')        # empty flags are read back as NaN
F = pd.read_csv(os.path.join(C.RESULTS, 'correction_factors_monthly.csv'), index_col=0)
d = st.join(io.read_power_nashabiyah_recent(), how='inner')
mo = d.index.month
f = lambda c: F[c].reindex(mo).values                                    # noqa: E731
Ra, _ = extraterrestrial_radiation(d.index.dayofyear.values, C.LAT)
Rso = clear_sky_radiation(Ra, C.ELEV)
d['ea'] = ea_from_rh(d.tmax, d.tmin, d.rhmax, d.rhmin)
d['tdew'] = tdew_from_ea(d.ea)
d['u2'] = wind_to_2m(d.u10, C.WIND_HEIGHT)
rs_ok = d.flag_rs.isin(['', 'slightly low'])
k_wind, _ = wind_factor_loyo(d.u2, d.WS2M)

pm = lambda tx, tn, ea, rs, u2: penman_monteith(tx, tn, ea, rs, u2, Rso, C.ELEV)   # noqa: E731
et0_st = pm(d.tmax, d.tmin, d.ea, d.rs_mj, d.u2)
et0_raw = pm(d.T2M_MAX, d.T2M_MIN, es(d.T2MDEW), d.ALLSKY_SFC_SW_DWN, d.WS2M)
et0_cor = pm(d.T2M_MAX + f('Tmax'), d.T2M_MIN + f('Tmin'), es(d.T2MDEW + f('Tdew')),
             d.ALLSKY_SFC_SW_DWN * f('Rs_ratio'), d.WS2M * k_wind)
et0_ok = d[['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_mj']].notna().all(axis=1) & rs_ok

# variable: (station, NASA raw, NASA corrected, factor column, factor type, mask)
VARS = {
    'Tmax (°C)': (d.tmax, d.T2M_MAX, d.T2M_MAX + f('Tmax'), 'Tmax', 'add', None),
    'Tmin (°C)': (d.tmin, d.T2M_MIN, d.T2M_MIN + f('Tmin'), 'Tmin', 'add', None),
    'Tdew (°C)': (d.tdew, d.T2MDEW, d.T2MDEW + f('Tdew'), 'Tdew', 'add', None),
    'Rs (MJ/m2/d)': (d.rs_mj, d.ALLSKY_SFC_SW_DWN, d.ALLSKY_SFC_SW_DWN * f('Rs_ratio'), 'Rs_ratio', 'mult', rs_ok),
    'u2 (m/s)': (d.u2, d.WS2M, d.WS2M * k_wind, 'u2_ratio_2024_2026', 'mult', None),
    'ET0 (mm/d)': (et0_st, et0_raw, et0_cor, None, '', et0_ok),
}


def stats(o, s):
    m = o.notna() & s.notna()
    o, s = o[m], s[m]
    if len(o) < 8:
        return dict(n=len(o), r=np.nan, MBE=np.nan, RMSE=np.nan, d=np.nan)
    e = s - o
    return dict(n=len(o), r=o.corr(s), MBE=e.mean(), RMSE=np.sqrt((e ** 2).mean()),
                d=1 - (e ** 2).sum() / ((np.abs(s - o.mean()) + np.abs(o - o.mean())) ** 2).sum())


rows = []
for var, (o, s_raw, s_cor, fcol, ftype, mask) in VARS.items():
    for m in list(range(1, 13)) + ['all']:
        sel = (mo == m) if m != 'all' else np.ones(len(d), bool)
        sel = pd.Series(sel, index=d.index)
        if mask is not None:
            sel &= mask
        a, b = stats(o[sel], s_raw[sel]), stats(o[sel], s_cor[sel])
        fac = (F.loc[m, fcol] if (fcol and m != 'all') else np.nan)
        rows.append({'variable': var, 'month': m, 'n_days': a['n'], 'mean_station': o[sel].mean(),
                     'r': a['r'], 'd_raw': a['d'], 'MBE_raw': a['MBE'], 'RMSE_raw': a['RMSE'],
                     'factor': fac, 'factor_type': ftype,
                     'd_corrected': b['d'], 'MBE_corrected': b['MBE'], 'RMSE_corrected': b['RMSE']})

out = pd.DataFrame(rows)
out.to_csv(os.path.join(C.RESULTS, 'monthly_agreement.csv'), index=False, float_format='%.3f')
pd.set_option('display.width', 250)
for var in VARS:
    x = out[out.variable == var].set_index('month')[['n_days', 'r', 'MBE_raw', 'RMSE_raw', 'factor', 'MBE_corrected', 'RMSE_corrected', 'd_raw', 'd_corrected']]
    print('====', var)
    print(x.round(2).to_string())
