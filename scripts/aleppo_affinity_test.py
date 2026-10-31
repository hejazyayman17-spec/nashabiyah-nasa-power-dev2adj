"""Which region's equation fits Aleppo best? Temperature+humidity component of ET0 (NASA wind on both sides).
Equations fitted on other stations (never on Aleppo), applied to Aleppo NASA data 1999-2025."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import io                                                  # noqa: E402
from nashpower.fao56 import clear_sky_radiation, es, extraterrestrial_radiation, penman_monteith  # noqa: E402
from nashpower.gsod import read_gsod                                      # noqa: E402
from nashpower.harmonic import apply, fit_additive                        # noqa: E402

PAIRS = [('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN'), ('tdew', 'T2MDEW')]
SRC = {  # GSOD id: NASA file
    '40030099999': 'power_hama_cell_035d13N_036d66E.csv', '40061099999': 'power_gsod_034d56N_038d32E.csv',
    '40045099999': 'power_gsod_035d28N_040d18E.csv', '40039099999': 'power_gsod_035d93N_039d02E.csv',
    '40001099999': 'power_gsod_037d02N_041d19E.csv', '17260099999': 'power_gsod_036d95N_037d48E.csv',
    '17262099999': 'power_gsod_036d72N_037d12E.csv', '17270099999': 'power_gsod_037d13N_038d77E.csv'}


def load(sid, fn):
    d = read_gsod(sid)[['tmax', 'tmin', 'tdew']].join(io.read_power(fn), how='inner')
    d.loc[d.tdew > d.tmin + 3, 'tdew'] = np.nan
    return d


D = {s: load(s, f) for s, f in SRC.items()}
GROUPS = {
    'interior: Hama': ['40030099999'],
    'interior: Badia (Palmyra, Deir ez-Zor)': ['40061099999', '40045099999'],
    'interior: Jazira (Raqqa, Qamishli)': ['40039099999', '40001099999'],
    'border: Gaziantep + Kilis': ['17260099999', '17262099999'],
    'border: Gaziantep + Kilis + Sanliurfa': ['17260099999', '17262099999', '17270099999'],
}
al = load('40007099999', 'power_aleppo_1981_2026.csv')
al = al[al.index.year >= 1999]
doy = al.index.dayofyear.values
Ra, _ = extraterrestrial_radiation(doy, 36.18)
rso = clear_sky_radiation(Ra, 389)


def pm(tx, tn, td):
    return penman_monteith(tx, tn, es(np.minimum(td, tn)), al.ALLSKY_SFC_SW_DWN.values, al.WS2M.values, rso, 389)


g = pm(al.tmax.values, al.tmin.values, al.tdew.values)
rows = [{'equation from': 'none (NASA raw)', **{}}]
cases = {'none (NASA raw)': pm(al.T2M_MAX.values, al.T2M_MIN.values, al.T2MDEW.values)}
for name, ids in GROUPS.items():
    pool = pd.concat([D[i] for i in ids])
    P = pool.index.dayofyear.values
    x = {v: apply(fit_additive(P, pool[v].values, pool[nv].values), doy, al[nv].values, 'add') for v, nv in PAIRS}
    cases[name] = pm(x['tmax'], x['tmin'], x['tdew'])
rows = []
for name, s in cases.items():
    k = np.isfinite(g) & np.isfinite(s)
    mo = pd.Series(s[k] - g[k], index=al.index[k]).groupby(al.index[k].month).mean() / \
        pd.Series(g[k], index=al.index[k]).groupby(al.index[k].month).mean() * 100
    rows.append({'equation from': name, 'n': int(k.sum()), 'bias_%': 100 * (s[k].mean() / g[k].mean() - 1),
                 'rmse_mm': np.sqrt(np.mean((s[k] - g[k]) ** 2)), 'mean_abs_monthly_bias_%': mo.abs().mean(),
                 'worst_month_%': mo.iloc[mo.abs().argmax()]})
R = pd.DataFrame(rows)
R.round(2).to_csv(os.path.join(os.path.dirname(__file__), '..', 'results', 'phase2_gsod', 'aleppo_affinity.csv'), index=False)
print(R.round(2).to_string(index=False))
