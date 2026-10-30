"""Phase 1 pipeline — Al-Nashabiyah. Run from the repository root:  python scripts/run_phase1.py

Outputs
  data/processed/nashabiyah_daily_corrected.csv   QC'd daily series of the electronic station
  results/logger_clock_offset.csv                 monthly logger clock error (h)
  results/correction_factors_monthly.csv          NASA POWER correction factors
  results/validation_variables.csv                NASA vs station, raw and corrected
  results/validation_et0.csv                      ET0 scenarios vs station ET0 (overall and by season)
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C                                    # noqa: E402
from nashpower import io                                             # noqa: E402
from nashpower.correction import (airport_factors, manual_station_factors,  # noqa: E402
                                  metrics, wind_factor_loyo)
from nashpower.fao56 import (clear_sky_radiation, ea_from_rh, es,    # noqa: E402
                             extraterrestrial_radiation, penman_monteith, tdew_from_ea, wind_to_2m)
from nashpower.station import build_series                           # noqa: E402

os.makedirs(C.PROCESSED, exist_ok=True)
os.makedirs(C.RESULTS, exist_ok=True)
SEASON = {12: 'DJF', 1: 'DJF', 2: 'DJF', 3: 'MAM', 4: 'MAM', 5: 'MAM',
          6: 'JJA', 7: 'JJA', 8: 'JJA', 9: 'SON', 10: 'SON', 11: 'SON'}

# 1 ---------------------------------------------------------------- corrected station series
H, _ = io.read_logger_all()
st, clock = build_series(H, io.read_master(), io.read_monthly_2026())
st.to_csv(os.path.join(C.PROCESSED, 'nashabiyah_daily_corrected.csv'), index_label='date', float_format='%.3f')
clock.round(2).to_csv(os.path.join(C.RESULTS, 'logger_clock_offset.csv'), header=True)
print(f'station series: {len(st)} days, sources {st.source.value_counts().to_dict()}')

# 2 ---------------------------------------------------------------- correction factors (independent of 2024-26)
fa = airport_factors(io.read_airport(), io.read_power('power_airport_2000_2017.csv'))
fm = manual_station_factors(io.read_manual_station(), io.read_power('power_nashabiyah_2002_2011.csv'), fa.Tmax)
F = pd.concat([fa, fm], axis=1)
F.index.name = 'month'
F.round(3).to_csv(os.path.join(C.RESULTS, 'correction_factors_monthly.csv'))

# 3 ---------------------------------------------------------------- validation on the electronic station
P = io.read_power_nashabiyah_recent()
d = st.join(P, how='inner')
mo = d.index.month
f = lambda c: F[c].reindex(mo).values                                   # noqa: E731
Ra, _ = extraterrestrial_radiation(d.index.dayofyear.values, C.LAT)
Rso = clear_sky_radiation(Ra, C.ELEV)
d['ea'] = ea_from_rh(d.tmax, d.tmin, d.rhmax, d.rhmin)
d['tdew'] = tdew_from_ea(d.ea)
d['u2'] = wind_to_2m(d.u10, C.WIND_HEIGHT)
rs_ok = d.flag_rs.isin(['', 'slightly low'])

V = {
    'Tmax raw': metrics(d.tmax, d.T2M_MAX), 'Tmax corrected': metrics(d.tmax, d.T2M_MAX + f('Tmax')),
    'Tmin raw': metrics(d.tmin, d.T2M_MIN), 'Tmin corrected': metrics(d.tmin, d.T2M_MIN + f('Tmin')),
    'Tdew raw': metrics(d.tdew, d.T2MDEW), 'Tdew corrected': metrics(d.tdew, d.T2MDEW + f('Tdew')),
    'Rs raw': metrics(d.rs_mj[rs_ok], d.ALLSKY_SFC_SW_DWN[rs_ok]),
    'Rs corrected': metrics(d.rs_mj[rs_ok], (d.ALLSKY_SFC_SW_DWN * f('Rs_ratio'))[rs_ok]),
    'u10 raw': metrics(d.u10, d.WS10M),
}
pd.DataFrame(V).T.round(3).to_csv(os.path.join(C.RESULTS, 'validation_variables.csv'))

k_wind, k_all = wind_factor_loyo(d.u2, d.WS2M)
F['u2_ratio_2024_2026'] = k_all
F.round(3).to_csv(os.path.join(C.RESULTS, 'correction_factors_monthly.csv'))

pm = lambda tx, tn, ea, rs, u2: penman_monteith(tx, tn, ea, rs, u2, Rso, C.ELEV)   # noqa: E731
ref = pm(d.tmax, d.tmin, d.ea, d.rs_mj, d.u2)
tx, tn = d.T2M_MAX + f('Tmax'), d.T2M_MIN + f('Tmin')
S = {
    'NASA raw': pm(d.T2M_MAX, d.T2M_MIN, es(d.T2MDEW), d.ALLSKY_SFC_SW_DWN, d.WS2M),
    'T corrected': pm(tx, tn, es(d.T2MDEW), d.ALLSKY_SFC_SW_DWN, d.WS2M),
    'T+Rs corrected': pm(tx, tn, es(d.T2MDEW), d.ALLSKY_SFC_SW_DWN * f('Rs_ratio'), d.WS2M),
    'T+Rs+Tdew corrected': pm(tx, tn, es(d.T2MDEW + f('Tdew')), d.ALLSKY_SFC_SW_DWN * f('Rs_ratio'), d.WS2M),
    'T+Rs+Tdew+wind corrected': pm(tx, tn, es(d.T2MDEW + f('Tdew')), d.ALLSKY_SFC_SW_DWN * f('Rs_ratio'), d.WS2M * k_wind),
    'substitution: T from NASA': pm(d.T2M_MAX, d.T2M_MIN, d.ea, d.rs_mj, d.u2),
    'substitution: ea from NASA': pm(d.tmax, d.tmin, es(d.T2MDEW), d.rs_mj, d.u2),
    'substitution: Rs from NASA': pm(d.tmax, d.tmin, d.ea, d.ALLSKY_SFC_SW_DWN, d.u2),
    'substitution: u2 from NASA': pm(d.tmax, d.tmin, d.ea, d.rs_mj, d.WS2M),
}
mask = d[['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_mj']].notna().all(axis=1) & rs_ok
season = pd.Series(mo.map(SEASON), index=d.index)
rows = {}
for name, s in S.items():
    r = metrics(ref[mask], s[mask])
    r['bias_%'] = 100 * r['MBE'] / r['mean_obs']
    for se in ['DJF', 'MAM', 'JJA', 'SON']:
        mm = mask & (season == se)
        r[f'bias_%_{se}'] = 100 * (s[mm] - ref[mm]).mean() / ref[mm].mean()
    x = pd.DataFrame({'o': ref[mask], 's': s[mask]})
    for rule, lab in [('7D', 'week'), ('MS', 'month')]:
        y = x.resample(rule).mean().dropna()
        r[f'nRMSE_%_{lab}'] = 100 * np.sqrt(((y.s - y.o) ** 2).mean()) / y.o.mean()
    rows[name] = r
E = pd.DataFrame(rows).T
E.round(3).to_csv(os.path.join(C.RESULTS, 'validation_et0.csv'))
print(f'ET0 validation days: {int(mask.sum())}')
print(E[['bias_%', 'RMSE', 'bias_%_DJF', 'bias_%_JJA', 'nRMSE_%_week', 'nRMSE_%_month']].round(2).to_string())
