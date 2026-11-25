"""Fit and validate day-of-year correction equations for NASA POWER at Al-Nashabiyah.

Calibration (independent of the validation years):
  Tmax, Tdew   : Damascus airport 2000-2017
  Tmin         : manual station 2002-2008 (Tmean) combined with the airport Tmax equation
  Rs           : manual station 2002-2008 (Angstrom from Campbell-Stokes)
  u2, ET0      : electronic station 2024-2026, leave-one-year-out (no independent source exists)
Validation: electronic station 2024-2026 (QC'd), compared with the monthly step factors.

Run after run_phase1.py:  python scripts/harmonic_equations.py
Outputs: results/harmonic_coefficients.csv, results/harmonic_validation.csv, results/harmonic_curves.csv
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower.qc import rolling_median_days                       # noqa: E402
from nashpower import config as C                                     # noqa: E402
from nashpower import io                                              # noqa: E402
from nashpower.correction import ea_from_rh, metrics                  # noqa: E402
from nashpower.fao56 import (angstrom, clear_sky_radiation, es,       # noqa: E402
                             extraterrestrial_radiation, penman_monteith, tdew_from_ea, wind_to_2m)
from nashpower.harmonic import (apply, coef_table, evaluate, fit_additive,  # noqa: E402
                                fit_multiplicative)

NH = 2
doy = lambda idx: idx.dayofyear.values                                 # noqa: E731

# ---------------------------------------------------------------- calibration: airport
ap = io.read_airport()
ap = ap[(ap.tmin <= ap.tmax) & (ap.rhmin <= ap.rhmax)].copy()
ap['tdew'] = tdew_from_ea(ea_from_rh(ap.tmax, ap.tmin, ap.rhmax, ap.rhmin))
ja = ap.join(io.read_power('power_airport_2000_2017.csv'), how='inner')
c_tmax = fit_additive(doy(ja.index), ja.tmax.values, ja.T2M_MAX.values, NH)
c_tdew = fit_additive(doy(ja.index), ja.tdew.values, ja.T2MDEW.values, NH)

# ---------------------------------------------------------------- calibration: manual station
ms = io.read_manual_station()
ms.loc[ms.tmean > 45, 'tmean'] /= 10
Ra, N = extraterrestrial_radiation(doy(ms.index), C.LAT)
ms.loc[ms.sun_h > N + 0.2, 'sun_h'] = np.nan
ms['rs'] = angstrom(ms.sun_h, N, Ra)
jm = ms.join(io.read_power('power_nashabiyah_2002_2011.csv'), how='inner')
jm['tm_na'] = (jm.T2M_MAX + jm.T2M_MIN) / 2
r = jm.tmean - jm.tm_na
jm = jm[(r - rolling_median_days(r)).abs() <= 8]
c_tmean = fit_additive(doy(jm.index), jm.tmean.values, jm.tm_na.values, NH)
c_tmin = 2 * c_tmean - c_tmax                    # Tmean = (Tmax+Tmin)/2  ->  Tmin correction
c_rs = fit_multiplicative(doy(jm.index), jm.rs.values, jm.ALLSKY_SFC_SW_DWN.values, NH)

# ---------------------------------------------------------------- validation data: electronic station
st = pd.read_csv(os.path.join(C.PROCESSED, 'nashabiyah_daily_corrected.csv'), index_col=0, parse_dates=True)
for c in ('flag_rs', 'flag_wind', 'flag_rain'):
    st[c] = st[c].fillna('')
d = st.join(io.read_power_nashabiyah_recent(), how='inner')
D = doy(d.index)
Ra_d, _ = extraterrestrial_radiation(D, C.LAT)
Rso = clear_sky_radiation(Ra_d, C.ELEV)
d['ea'] = ea_from_rh(d.tmax, d.tmin, d.rhmax, d.rhmin)
d['tdew'] = tdew_from_ea(d.ea)
d['u2'] = wind_to_2m(d.u10, C.WIND_HEIGHT)
rs_ok = d.flag_rs.isin(['', 'slightly low'])
pm = lambda tx, tn, ea, rs, u2: penman_monteith(tx, tn, ea, rs, u2, Rso, C.ELEV)   # noqa: E731
d['et0'] = pm(d.tmax, d.tmin, d.ea, d.rs_mj, d.u2)
d['et0_nasa'] = pm(d.T2M_MAX, d.T2M_MIN, es(d.T2MDEW), d.ALLSKY_SFC_SW_DWN, d.WS2M)
et0_ok = d[['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_mj']].notna().all(axis=1) & rs_ok


def loyo(ground, nasa, mask):
    """Leave-one-year-out multiplicative fit; returns predictions and the all-years coefficients."""
    pred = pd.Series(np.nan, index=d.index)
    for y in d.index.year.unique():
        tr = mask & (d.index.year != y)
        cf = fit_multiplicative(D[tr], ground[tr].values, nasa[tr].values, NH)
        te = d.index.year == y
        pred[te] = apply(cf, D[te], nasa[te].values, 'mult')
    return pred, fit_multiplicative(D[mask], ground[mask].values, nasa[mask].values, NH)


u2_pred, c_u2 = loyo(d.u2, d.WS2M, d.u2.notna())
et0_direct, c_et0 = loyo(d.et0, d.et0_nasa, et0_ok)

H = {'tmax': apply(c_tmax, D, d.T2M_MAX.values, 'add'), 'tmin': apply(c_tmin, D, d.T2M_MIN.values, 'add'),
     'tdew': apply(c_tdew, D, d.T2MDEW.values, 'add'), 'rs': apply(c_rs, D, d.ALLSKY_SFC_SW_DWN.values, 'mult'),
     'u2': u2_pred.values}
H['tdew'] = np.minimum(H['tdew'], H['tmin'])
et0_inputs = pm(H['tmax'], H['tmin'], es(H['tdew']), H['rs'], H['u2'])

# monthly step factors for comparison
F = pd.read_csv(os.path.join(C.RESULTS, 'correction_factors_monthly.csv'), index_col=0)
f = lambda c: F[c].reindex(d.index.month).values                       # noqa: E731

V = {}
def add(name, obs, sim, mask=None):                                    # noqa: E302
    m = obs.notna() if mask is None else (obs.notna() & mask)
    V[name] = metrics(obs[m], pd.Series(np.asarray(sim), index=d.index)[m])

add('Tmax | NASA raw', d.tmax, d.T2M_MAX)
add('Tmax | monthly factors', d.tmax, d.T2M_MAX + f('Tmax'))
add('Tmax | DOY equation', d.tmax, H['tmax'])
add('Tmin | NASA raw', d.tmin, d.T2M_MIN)
add('Tmin | monthly factors', d.tmin, d.T2M_MIN + f('Tmin'))
add('Tmin | DOY equation', d.tmin, H['tmin'])
add('Tdew | NASA raw', d.tdew, d.T2MDEW)
add('Tdew | monthly factors', d.tdew, d.T2MDEW + f('Tdew'))
add('Tdew | DOY equation', d.tdew, H['tdew'])
add('Rs | NASA raw', d.rs_mj, d.ALLSKY_SFC_SW_DWN, rs_ok)
add('Rs | monthly factors', d.rs_mj, d.ALLSKY_SFC_SW_DWN * f('Rs_ratio'), rs_ok)
add('Rs | DOY equation', d.rs_mj, H['rs'], rs_ok)
add('u2 | NASA raw', d.u2, d.WS2M)
add('u2 | DOY equation (LOYO)', d.u2, H['u2'])
add('ET0 | NASA raw', d.et0, d.et0_nasa, et0_ok)
add('ET0 | PM from DOY-corrected inputs', d.et0, et0_inputs, et0_ok)
add('ET0 | direct DOY equation x ET0_NASA (LOYO)', d.et0, et0_direct, et0_ok)
VV = pd.DataFrame(V).T
VV['bias_%'] = 100 * VV.MBE / VV.mean_obs
VV.round(3).to_csv(os.path.join(C.RESULTS, 'harmonic_validation.csv'))

coefs = {'Tmax (add, °C)': ('add', c_tmax), 'Tmin (add, °C)': ('add', c_tmin), 'Tdew (add, °C)': ('add', c_tdew),
         'Rs (mult)': ('mult', c_rs), 'u2 (mult)': ('mult', c_u2), 'ET0 direct (mult)': ('mult', c_et0)}
coef_table(coefs).round(4).to_csv(os.path.join(C.RESULTS, 'harmonic_coefficients.csv'), index=False)
days = np.arange(1, 366)
curves = pd.DataFrame({k.split(' ')[0]: evaluate(v[1], days) for k, v in coefs.items()}, index=days)
curves.index.name = 'doy'
curves.round(4).to_csv(os.path.join(C.RESULTS, 'harmonic_curves.csv'))

pd.set_option('display.width', 220)
print(coef_table(coefs).round(4).to_string(index=False))
print(VV[['n', 'r', 'MBE', 'RMSE', 'bias_%', 'd_Willmott']].round(3).to_string())
print(curves.iloc[[0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]].round(2).to_string())
