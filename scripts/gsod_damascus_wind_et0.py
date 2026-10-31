"""Damascus airport: wind (GSOD) and full FAO-56 PM ET0, compared with NASA and with the
Al-Nashabiyah DOY equations (same NASA cell, 11 km apart). Run after gsod_vs_met_damascus.py."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C                                        # noqa: E402
from nashpower import io                                                 # noqa: E402
from nashpower.fao56 import (angstrom, clear_sky_radiation, ea_from_rh, es,  # noqa: E402
                             extraterrestrial_radiation, penman_monteith, tdew_from_ea, wind_to_2m)
from nashpower.gsod import read_gsod                                     # noqa: E402
from nashpower.harmonic import apply                                     # noqa: E402

LAT, Z = 33.4115, 616
g = read_gsod('40080099999')
m = io.read_airport()
m = m[(m.tmin <= m.tmax) & (m.rhmin <= m.rhmax)].copy()
n = io.read_power('power_airport_2000_2017.csv')
d = m.join(g[['u10']], how='inner').join(n, how='inner')
D = d.index.dayofyear.values
Ra, N = extraterrestrial_radiation(D, LAT)
d.loc[d.sun_h > N + 0.3, 'sun_h'] = np.nan
d['rs'] = angstrom(d.sun_h, N, Ra)
d['ea'] = ea_from_rh(d.tmax, d.tmin, d.rhmax, d.rhmin)
d['u2'] = wind_to_2m(d.u10, 10)
Rso = clear_sky_radiation(Ra, Z)

# wind: daily agreement and yearly ratio (homogeneity check)
ok = d.u2.notna() & d.WS2M.notna()
print('daily wind r = %.2f' % d.u2[ok].corr(d.WS2M[ok]))
yr = d[ok].groupby(d[ok].index.year).apply(lambda x: x.u2.sum() / x.WS2M.sum())
print('yearly u2/WS2M:', yr.round(2).to_dict())

pm = lambda tx, tn, ea, rs, u2: penman_monteith(tx, tn, ea, rs, u2, Rso, Z)       # noqa: E731
d['et0'] = pm(d.tmax, d.tmin, d.ea, d.rs, d.u2)
d['et0_nasa'] = pm(d.T2M_MAX, d.T2M_MIN, es(d.T2MDEW), d.ALLSKY_SFC_SW_DWN, d.WS2M)

# Al-Nashabiyah DOY equations (results/harmonic_coefficients.csv)
H = pd.read_csv(os.path.join(C.RESULTS, 'harmonic_coefficients.csv'))
cf = {r.variable.split(' ')[0]: r[['a0', 'a1', 'b1', 'a2', 'b2']].values.astype(float) for _, r in H.iterrows()}
tx = apply(cf['Tmax'], D, d.T2M_MAX.values, 'add')
tn = apply(cf['Tmin'], D, d.T2M_MIN.values, 'add')
td = np.minimum(apply(cf['Tdew'], D, d.T2MDEW.values, 'add'), tn)
rs = apply(cf['Rs'], D, d.ALLSKY_SFC_SW_DWN.values, 'mult')
d['et0_nash_eq'] = pm(tx, tn, es(td), rs, apply(cf['u2'], D, d.WS2M.values, 'mult'))
d['et0_nash_eq_nasawind'] = pm(tx, tn, es(td), rs, d.WS2M.values)
d['et0_nash_eq_airportwind'] = pm(tx, tn, es(td), rs, d.u2.values)

e = d.dropna(subset=['et0'])
rows = []
for m_ in list(range(1, 13)) + ['year']:
    x = e if m_ == 'year' else e[e.index.month == m_]
    r = {'month': m_, 'n': len(x), 'et0_airport': x.et0.mean(), 'u2_airport': x.u2.mean(), 'ws2m_nasa': x.WS2M.mean()}
    for k in ('et0_nasa', 'et0_nash_eq', 'et0_nash_eq_nasawind', 'et0_nash_eq_airportwind'):
        r['bias%_' + k] = 100 * (x[k].mean() / x.et0.mean() - 1)
        r['rmse_' + k] = np.sqrt(((x[k] - x.et0) ** 2).mean())
    rows.append(r)
R = pd.DataFrame(rows)
os.makedirs(os.path.join(C.RESULTS, 'gsod'), exist_ok=True)
R.round(3).to_csv(os.path.join(C.RESULTS, 'gsod', 'damascus_airport_et0.csv'), index=False)
pd.set_option('display.width', 250)
print(R.round(2).to_string(index=False))
