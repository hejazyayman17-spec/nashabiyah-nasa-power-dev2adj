"""Wind equation for the Deir ez-Zor NASA cell (35.5 N, 40.0 E) from the GCSAR Al-Muraiyah research station 2002–2011.

Why: the cell had no wind equation (Deir ez-Zor GSOD wind is inhomogeneous), so the platform used the default
'ordinary' factor 0.67. Al-Muraiyah (an agricultural research farm, anemometer at 2 m, record checked against the
airport temperature: r 0.97–0.99 every year) gives a measured ratio near 0.56, lower still in summer (0.46–0.52).
Form: u2_station = WS2M_NASA * c(d), c = harmonic (2 harmonics), the same form as the other cell wind equations.
Validation: leave-one-year-out (each year predicted by the equation fitted on the other years).
Band: monthly daily-RMSE of the full corrected ET0 (cell T/Tdew equations + this wind, LOYO) against the station ET0
(FAO-56 from Tmean, RHmean, Angström Rs, station wind; ÷0.94 for the Tmean-only es bias measured on NASA data).
The station ET0 is itself approximate, so the band is conservative.
Run from the repository root (platform repo beside it):  python scripts/gcsar_stations/fit_deir_wind.py
"""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))
from nashpower.fao56 import angstrom, clear_sky_radiation, es, extraterrestrial_radiation, penman_monteith   # noqa: E402
from nashpower.harmonic import apply, fit_multiplicative                                                      # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PLAT = os.environ.get('PLATFORM', os.path.join(REPO, '..', 'syria-irrigation-platform'))
LAT, ELEV, NH = 35.333, 204.0, 2
st = pd.read_csv(os.path.join(REPO, 'data', 'gcsar_stations_2002_2012', 'daily_qc.csv'), parse_dates=['date'])
st = st[st.st == 'المريعية'].set_index('date').sort_index()
nasa = json.load(open(os.path.join(PLAT, 'tools/station_eval/out/products.json')))['muraiyah']['nasa']
na = pd.DataFrame.from_dict(nasa, orient='index'); na.index = pd.to_datetime(na.index)
d = st.join(na, how='inner')
cellm = [c for c in json.load(open(os.path.join(PLAT, 'data/correction/correction_coefficients.json')))['cells'] if c['id'] == '35.5_40.0'][0]
D = d.index.dayofyear.values
ok = d[['u', 'u2']].notna().all(axis=1).values & (d.u2.values > 0)

# leave-one-year-out wind
pred = pd.Series(np.nan, index=d.index)
for y in d.index.year.unique():
    tr = ok & (d.index.year != y); te = (d.index.year == y)
    cf = fit_multiplicative(D[tr], d.u.values[tr], d.u2.values[tr], NH)
    pred[te] = apply(cf, D[te], d.u2.values[te], 'mult')
coef = fit_multiplicative(D[ok], d.u.values[ok], d.u2.values[ok], NH)
m = ok & pred.notna().values
wind = {'n': int(m.sum()), 'obs': d.u[m].mean(), 'nasa_raw': d.u2[m].mean(), 'loyo_pred': pred[m].mean(),
        'rmse_raw': float(np.sqrt(((d.u2[m] - d.u[m]) ** 2).mean())), 'rmse_factor_067': float(np.sqrt(((0.67 * d.u2[m] - d.u[m]) ** 2).mean())),
        'rmse_loyo': float(np.sqrt(((pred[m] - d.u[m]) ** 2).mean()))}

# ET0: corrected (cell T/Tdew + LOYO wind; Rs raw as in the platform) vs station
Ra, N = extraterrestrial_radiation(D, LAT); Rso = clear_sky_radiation(Ra, ELEV)
tx = d.tmax + apply(cellm['tmax'], D, 0 * d.tmax.values, 'add'); tn = d.tmin + apply(cellm['tmin'], D, 0 * d.tmin.values, 'add')
td = d.tdew + apply(cellm['tdew'], D, 0 * d.tdew.values, 'add'); td = np.minimum(td, tn)
et_c = penman_monteith(tx, tn, es(td), d.rs, pred, Rso, ELEV)
et_d = penman_monteith(tx, tn, es(td), d.rs, 0.67 * d.u2, Rso, ELEV)
sun = d.sun.where(d.sun <= N + 0.2); rs_st = angstrom(sun, N, Ra)
et_s = penman_monteith(d.t, d.t, d.rh_b / 100 * es(d.t), rs_st, d.u, Rso, ELEV) / 0.94
E = pd.DataFrame({'c': et_c, 'd': et_d, 's': et_s}).dropna()
mon = E.groupby(E.index.month).apply(lambda g: pd.Series({'rmse_eq': np.sqrt(((g.c - g.s) ** 2).mean()), 'rmse_067': np.sqrt(((g.d - g.s) ** 2).mean()),
                                                         'bias_eq': (g.c - g.s).mean(), 'bias_067': (g.d - g.s).mean(), 'st': g.s.mean()}))
out = {'cell': '35.5_40.0', 'station': 'Al-Muraiyah GCSAR research station 2002–2011', 'u2': [round(float(x), 4) for x in coef],
       'wind_loyo': {k: round(float(v), 3) for k, v in wind.items()},
       'et0_annual_bias_pct': {'equation_loyo': round(100 * (E.c.mean() / E.s.mean() - 1), 1), 'default_0.67': round(100 * (E.d.mean() / E.s.mean() - 1), 1)},
       'et0_rmse_mm_monthly': [round(float(x), 3) for x in mon.rmse_eq], 'monthly': mon.round(3).to_dict(orient='index'),
       'c_by_month': {int(k): round(float(v), 3) for k, v in pd.Series(apply(coef, np.arange(1, 366), np.ones(365), 'mult'), index=pd.date_range('2001-01-01', periods=365)).groupby(lambda t: t.month).mean().items()}}
os.makedirs('results/gcsar_stations', exist_ok=True)
json.dump(out, open(os.path.join(REPO, 'results', 'gcsar_stations', 'deir_wind_equation.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: out[k] for k in ('u2', 'wind_loyo', 'et0_annual_bias_pct', 'et0_rmse_mm_monthly', 'c_by_month')}, ensure_ascii=False, indent=0))
print(mon.round(2))
