import sys, os, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0, 'src')
import numpy as np, pandas as pd
from nashpower import io, io_phase2 as P
from nashpower.fao56 import *
from nashpower.harmonic import fit_additive, apply
met = P.read_met_multi()
F = {'LATA0440': 'power_latakia_1995_2026.csv', 'TART0050': 'power_tartous_1995_2026.csv'}
D = {}
for c, f in F.items():
    i = P.MET_STATIONS[c]; d = met.loc[c].join(io.read_power(f), how='inner')
    d = d[(d.tmin <= d.tmax) & (d.rhmin <= d.rhmax)].copy()
    d['tdew'] = np.minimum(tdew_from_ea(ea_from_rh(d.tmax, d.tmin, d.rhmax, d.rhmin)), d.tmin)
    Ra, _ = extraterrestrial_radiation(d.index.dayofyear.values, i['lat'])
    d['Rso'] = clear_sky_radiation(Ra, i['elev']); D[c] = d
pairs = [('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN'), ('tdew', 'T2MDEW')]
def eq(d): return {v: fit_additive(d.index.dayofyear.values, d[v].values, d[n].values) for v, n in pairs}
pool = pd.concat(D.values())
E = {'own': {c: eq(D[c]) for c in D}, 'pooled coast': {c: eq(pool) for c in D},
     'other station': {'LATA0440': eq(D['TART0050']), 'TART0050': eq(D['LATA0440'])}}
for c, d in D.items():
    doy = d.index.dayofyear.values
    pm = lambda tx, tn, td: penman_monteith(tx, tn, es(td), d.ALLSKY_SFC_SW_DWN.values, d.WS2M.values, d.Rso.values, 5)
    g = pm(d.tmax.values, d.tmin.values, d.tdew.values); ok = np.isfinite(g)
    n = pm(d.T2M_MAX.values, d.T2M_MIN.values, d.T2MDEW.values)
    print(c, 'raw ET0 bias %.1f%%  RMSE %.2f' % (100*(n[ok].mean()/g[ok].mean()-1), np.sqrt(np.mean((n-g)[ok]**2))))
    for k, e in E.items():
        x = {v: apply(e[c][v], doy, d[nv].values, 'add') for v, nv in pairs}
        s = pm(x['tmax'], x['tmin'], np.minimum(x['tdew'], x['tmin']))
        mb = pd.Series((s-g)[ok], index=d.index[ok]).groupby(d.index[ok].month).mean() / pd.Series(g[ok], index=d.index[ok]).groupby(d.index[ok].month).mean() * 100
        print('  %-14s ET0 bias %5.1f%%  RMSE %.2f  worst month %5.1f%%   Tmax MBE %.2f Tmin MBE %.2f' % (k, 100*(s[ok].mean()/g[ok].mean()-1), np.sqrt(np.mean((s-g)[ok]**2)), mb.iloc[mb.abs().argmax()], np.nanmean(x['tmax']-d.tmax), np.nanmean(x['tmin']-d.tmin)))

# save pooled coastal coefficients (Latakia + Tartous = one region)
rows = [{'region': 'coast (Latakia+Tartous)', 'variable': v, 'type': 'add',
         **dict(zip(['a0', 'a1', 'b1', 'a2', 'b2'], E['pooled coast']['LATA0440'][v]))} for v, _ in pairs]
pd.DataFrame(rows).round(4).to_csv('results/phase2/coast_pooled_coefficients.csv', index=False)
print(pd.DataFrame(rows).round(3).to_string(index=False))
