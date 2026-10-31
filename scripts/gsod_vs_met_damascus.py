"""Quality test of GSOD before using it in the Badia/Jazira: Damascus Intl (40080099999)
GSOD vs the Met Directorate airport file (2000-2017), and both vs NASA POWER.

Questions:
 1. Does GSOD reproduce the Met Tmax/Tmin/Tdew day by day (r, bias, RMSE)?
 2. Are the '*' (derived from hourly reports) Tmax/Tmin worse? -> rule: keep or drop them.
 3. Would the NASA correction derived from GSOD equal the one derived from Met data?
    (if yes, GSOD can replace the national data where these are not available)
 4. Coverage per year (gaps).
Output: results/gsod/damascus_*.csv
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C                     # noqa: E402
from nashpower import io                              # noqa: E402
from nashpower.correction import metrics              # noqa: E402
from nashpower.fao56 import ea_from_rh, tdew_from_ea  # noqa: E402
from nashpower.gsod import read_gsod                  # noqa: E402

OUT = os.path.join(C.RESULTS, 'gsod')
os.makedirs(OUT, exist_ok=True)

g = read_gsod('40080099999')
m = io.read_airport()
m = m[(m.tmin <= m.tmax) & (m.rhmin <= m.rhmax)].copy()
m['tdew'] = tdew_from_ea(ea_from_rh(m.tmax, m.tmin, m.rhmax, m.rhmin))   # FAO-56 Eq.17 (daily)
n = io.read_power('power_airport_2000_2017.csv')

j = m.join(g, lsuffix='_met', rsuffix='_gsod', how='inner').join(n, how='left')

# 4. coverage
cov = pd.DataFrame({'gsod_days': g.tmax.groupby(g.index.year).count(),
                    'gsod_tmax_derived_%': 100 * g.max_derived.groupby(g.index.year).mean(),
                    'gsod_tmin_derived_%': 100 * g.min_derived.groupby(g.index.year).mean(),
                    'gsod_wind_days': g.u10.groupby(g.index.year).count(),
                    'met_days': m.tmax.groupby(m.index.year).count()})
cov.round(1).to_csv(os.path.join(OUT, 'damascus_coverage.csv'))

# 1-2. agreement GSOD vs Met
rows = []
for v, flagcol in (('tmax', 'max_derived'), ('tmin', 'min_derived'), ('tdew', None)):
    o, s = j[f'{v}_met'], j[f'{v}_gsod']
    rows.append({'variable': v, 'subset': 'all', **metrics(o, s)})
    if flagcol:
        for lab, k in (('explicit max/min', ~j[flagcol]), ('derived (*)', j[flagcol])):
            rows.append({'variable': v, 'subset': lab, **metrics(o[k], s[k])})
    # same date vs one-day shift (UTC day vs local observing day)
    for L in (-1, 1):
        rows.append({'variable': v, 'subset': f'GSOD shifted {L:+d} day',
                     **metrics(o, j[f'{v}_gsod'].shift(L))})
A = pd.DataFrame(rows)
A.round(3).to_csv(os.path.join(OUT, 'damascus_gsod_vs_met.csv'), index=False)

# 3. NASA monthly correction from each ground source
fac = []
for v, nv in (('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN'), ('tdew', 'T2MDEW')):
    for src in ('met', 'gsod'):
        e = (j[f'{v}_{src}'] - j[nv]).groupby(j.index.month).mean()
        fac.append(pd.Series(e, name=f'{v}_{src}'))
F = pd.concat(fac, axis=1)
for v in ('tmax', 'tmin', 'tdew'):
    F[f'{v}_diff'] = F[f'{v}_gsod'] - F[f'{v}_met']
F.round(2).to_csv(os.path.join(OUT, 'damascus_nasa_factor_met_vs_gsod.csv'))

# wind: GSOD vs NASA (no wind in the Met file) - ratio u2_gsod / WS2M by month
u2 = g.u10 * 4.87 / np.log(67.8 * 10 - 5.42)                            # FAO-56 Eq.47
w = pd.concat([u2, n.WS2M], axis=1, join='inner').dropna()
wr = w.iloc[:, 0].groupby(w.index.month).sum() / w.iloc[:, 1].groupby(w.index.month).sum()
wr.round(3).to_csv(os.path.join(OUT, 'damascus_wind_ratio_gsod_nasa.csv'))

pd.set_option('display.width', 200)
print(g.attrs.get('meta'))
print(cov.round(1).to_string())
print(A[['variable', 'subset', 'n', 'r', 'MBE', 'RMSE']].round(2).to_string(index=False))
print(F.round(2).to_string())
print('wind ratio u2(GSOD)/WS2M(NASA):', wr.round(2).to_dict())
