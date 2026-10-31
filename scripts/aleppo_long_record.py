"""Aleppo International: GHCN-Daily (1955-2025) = GSOD (1990-2025) day for day; NASA cell 378.7 m.
(1) wind homogeneity (GSOD), (2) stability of the NASA error 1981-2025 (annual station - NASA,
Pettitt change-point test), (3) station warming trend 1956-2011 vs NASA 1981-2025."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C                 # noqa: E402
from nashpower import io                          # noqa: E402
from nashpower.fao56 import wind_to_2m            # noqa: E402
from nashpower.ghcnd import read_dly              # noqa: E402
from nashpower.gsod import read_gsod              # noqa: E402

OUT = os.path.join(C.RESULTS, 'phase2_gsod')


def pettitt(x):
    """Pettitt (1979) change point: returns (index, K, approx p)."""
    x = np.asarray(x, float)
    n = len(x)
    U = np.array([np.sum(np.sign(x[t + 1:, None] - x[None, :t + 1])) for t in range(n - 1)])
    k = int(np.argmax(np.abs(U)))
    K = np.abs(U[k])
    p = 2 * np.exp(-6 * K ** 2 / (n ** 3 + n ** 2))
    return k, K, min(p, 1.0)


g = read_dly(os.path.join(C.RAW, 'ghcnd', 'SYE00147760.dly'))
gs = read_gsod('40007099999')
n = io.read_power('power_aleppo_1981_2026.csv')

# (1) wind
w = pd.concat([wind_to_2m(gs.u10, 10), n.WS2M], axis=1, join='inner').dropna()
wy = w.iloc[:, 0].groupby(w.index.year).sum() / w.iloc[:, 1].groupby(w.index.year).sum()
calm = (gs.u10 == 0).groupby(gs.index.year).mean() * 100

# (2) stability of NASA error (annual means, years with >= 250 days)
st = g[['tmax', 'tmin']].combine_first(gs[['tmax', 'tmin']])       # same source; GSOD fills GHCN gaps after 1990
j = st.join(n[['T2M_MAX', 'T2M_MIN']], how='inner').dropna()
cnt = j.groupby(j.index.year).size()
ok = cnt[cnt >= 250].index
A = pd.DataFrame({'dTmax': (j.tmax - j.T2M_MAX).groupby(j.index.year).mean(),
                  'dTmin': (j.tmin - j.T2M_MIN).groupby(j.index.year).mean(), 'days': cnt}).loc[ok]
res = {}
for v in ('dTmax', 'dTmin'):
    k, K, p = pettitt(A[v].values)
    res[v] = dict(change_year=int(A.index[k + 1]), p=round(p, 4),
                  mean_before=round(A[v].iloc[:k + 1].mean(), 2), mean_after=round(A[v].iloc[k + 1:].mean(), 2))

# (3) trends (degC per decade), annual means of years with >= 300 days
def trend(s):                                                   # noqa: E302
    s = s.dropna()
    return 10 * np.polyfit(s.index.values.astype(float), s.values, 1)[0]


# anomalies from the monthly climatology, so that missing months do not bias the annual means
an = st - st.groupby(st.index.month).transform('mean')
ga = an.groupby(an.index.year)[['tmax', 'tmin']].agg(['mean', 'count'])
full = ga[('tmax', 'count')] >= 250
na = n[['T2M_MAX', 'T2M_MIN']] - n[['T2M_MAX', 'T2M_MIN']].groupby(n.index.month).transform('mean')
tr = {'station Tmax 1956-2011': trend(ga[('tmax', 'mean')][full].loc[1956:2011]),
      'station Tmin 1956-2011': trend(ga[('tmin', 'mean')][full].loc[1956:2011]),
      'NASA Tmax 1981-2025': trend(na.T2M_MAX.groupby(na.index.year).mean().loc[1981:2025]),
      'NASA Tmin 1981-2025': trend(na.T2M_MIN.groupby(na.index.year).mean().loc[1981:2025]),
      'station Tmax 1981-2011': trend(ga[('tmax', 'mean')][full].loc[1981:2011]),
      'station Tmax 1981-2025': trend(ga[('tmax', 'mean')][full].loc[1981:2025]),
      'station Tmin 1981-2025': trend(ga[('tmin', 'mean')][full].loc[1981:2025]),
      'NASA Tmax 1981-2011': trend(na.T2M_MAX.groupby(na.index.year).mean().loc[1981:2011])}

pd.DataFrame({'u2_ratio': wy, 'calm_%': calm}).round(2).to_csv(os.path.join(OUT, 'aleppo_wind_yearly.csv'))
A.round(3).to_csv(os.path.join(OUT, 'aleppo_nasa_error_yearly.csv'))
print('wind ratio by year:', wy.round(2).to_dict())
print('calm %:', calm.round(1).to_dict())
print(A.round(2).T.to_string())
print('Pettitt:', res)
print('trends degC/decade:', {k: round(v, 2) for k, v in tr.items()})
