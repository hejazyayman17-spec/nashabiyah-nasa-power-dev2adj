"""Quneitra NASA cell (centre 33.0N, 35.625E; mean elevation 392 m): three independent stations.
  Quneitra (Met Directorate, 941 m, daily 1995-2022)
  Har-Kna'an / Zefat (WMO 40153, 934 m, monthly CLIMAT 2024-02..2026-01)
  GCSAR research station A (Quneitra-like, daily 2018-2025; elevation unknown)
Monthly station - NASA for Tmax and Tmin; what the elevation layer predicts (6.5 K/km)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C          # noqa: E402
from nashpower import io                   # noqa: E402
from nashpower import io_phase2 as P       # noqa: E402

n = io.read_power('power_quneitra_1995_2026.csv')[['T2M_MAX', 'T2M_MIN']]
nm = n.resample('MS').mean()


def climat(path):
    c = pd.read_csv(path, skiprows=[0, 2], skipinitialspace=True)
    c.columns = [x.strip() for x in c.columns]
    c = c.dropna(subset=['Year'])
    c.index = pd.to_datetime(dict(year=c.Year.astype(int), month=c.Month.astype(int), day=1))
    return pd.DataFrame({'tmax': c['Max.Temp.(Monthly Mean)'], 'tmin': c['Min.Temp.(Monthly Mean)']}).astype(float)


S = {}
q = P.read_met_multi().loc['QUNE0076'][['tmax', 'tmin']]
S['Quneitra Met 1995-2022 (941 m)'] = q.resample('MS').mean().where(q.resample('MS').count() >= 20)
S["Har-Kna'an CLIMAT 2024-26 (934 m)"] = climat(os.path.join(C.RAW, 'climat', 'climat_40153_harknaan_202402-202601.csv'))
a = P.read_research_station(os.path.join(P.P2, 'gcsar_research', 'station_A_quneitra_like_2018_2025.xlsx'))[['tmax', 'tmin']]
a = a[(a.tmin <= a.tmax)]
S['Research station A 2018-25'] = a.resample('MS').mean().where(a.resample('MS').count() >= 20)

rows = []
for k, s in S.items():
    j = s.join(nm, how='inner').dropna()
    for v, nv in (('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN')):
        e = (j[v] - j[nv]).groupby(j.index.month).mean()
        rows.append({'station': k, 'variable': v, 'months': len(j), **{m: e.get(m, np.nan) for m in range(1, 13)},
                     'annual': (j[v] - j[nv]).mean()})
R = pd.DataFrame(rows)
R.round(2).to_csv(os.path.join(C.RESULTS, 'phase2', 'quneitra_cell_three_stations.csv'), index=False)
pd.set_option('display.width', 220)
print('elevation layer predicts', round(6.5 * (392 - 934) / 1000, 2), 'degC (station colder)')
print(R.round(2).to_string(index=False))
