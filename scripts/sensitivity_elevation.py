"""Monthly ET0 sensitivity, error-propagation check, and elevation (lapse-rate) correction.

1) Sensitivity: dET0/dx for each input (mm/d per unit) and the dimensionless relative
   sensitivity S = (dET0/dx)(x/ET0) (McCuen 1974), by central differences, per calendar month.
   Computed on the corrected NASA series 2000-2026 (complete months at the site).
2) Error propagation: predicted monthly ET0 bias = sum_i (dET0/dx_i) * bias_i, compared with the
   bias actually observed against the station (raw NASA, 2024-2026).
3) Elevation: NASA cell mean elevation 1072 m vs station 618 m. Physical correction of temperature
   (environmental lapse rate 6.5 K/km), dew point (1.8 K/km) and pressure (FAO-56 Eq. 7, via station z),
   compared with the empirical monthly factors and evaluated on ET0.

Run after run_phase1.py:  python scripts/sensitivity_elevation.py
Outputs: results/et0_sensitivity_monthly.csv, results/error_propagation_monthly.csv,
         results/elevation_correction.csv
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

CELL_ELEV = 1072.05
DZ = C.ELEV - CELL_ELEV                       # -454 m: station is lower than the cell
LAPSE_T, LAPSE_TD = 6.5e-3, 1.8e-3            # K/m

F = pd.read_csv(os.path.join(C.RESULTS, 'correction_factors_monthly.csv'), index_col=0)


def et0(df, z=C.ELEV):
    Ra, _ = extraterrestrial_radiation(df.index.dayofyear.values, C.LAT)
    return penman_monteith(df.tmax, df.tmin, es(df.tdew), df.rs, df.u2, clear_sky_radiation(Ra, C.ELEV), z)


# 1 ---------------------------------------------------------------- sensitivity
st = pd.read_csv(os.path.join(C.PROCESSED, 'nashabiyah_daily_corrected.csv'), index_col=0, parse_dates=True)
for c in ('flag_rs', 'flag_wind', 'flag_rain'):
    st[c] = st[c].fillna('')
Precent = io.read_power_nashabiyah_recent()
d = st.join(Precent, how='inner')
d['u2s'] = wind_to_2m(d.u10, C.WIND_HEIGHT)
_, k_all = wind_factor_loyo(d.u2s, d.WS2M)

P = pd.concat([io.read_power('power_airport_2000_2017.csv'), Precent])
P = P[~P.index.duplicated()].sort_index()
m = P.index.month
g = lambda c: F[c].reindex(m).values                                  # noqa: E731
L = pd.DataFrame({'tmax': P.T2M_MAX + g('Tmax'), 'tmin': P.T2M_MIN + g('Tmin'), 'tdew': P.T2MDEW + g('Tdew'),
                  'rs': P.ALLSKY_SFC_SW_DWN * g('Rs_ratio'), 'u2': P.WS2M * k_all.reindex(m).values}, index=P.index).dropna()
L['tdew'] = np.minimum(L.tdew, L.tmin)                                # dew point cannot exceed Tmin
base = et0(L)
STEP = {'tmax': 0.5, 'tmin': 0.5, 'tdew': 0.5, 'rs': 0.5, 'u2': 0.1}
UNIT = {'tmax': 'mm/d per °C', 'tmin': 'mm/d per °C', 'tdew': 'mm/d per °C', 'rs': 'mm/d per MJ/m2/d', 'u2': 'mm/d per m/s'}
rows = []
for x, h in STEP.items():
    up, dn = L.copy(), L.copy()
    up[x] += h
    dn[x] -= h
    if x == 'tdew':
        up['tdew'] = np.minimum(up.tdew, up.tmin)
    grad = (et0(up) - et0(dn)) / (2 * h)
    rel = grad * L[x] / base
    for mon in range(1, 13):
        sel = L.index.month == mon
        rows.append({'variable': x, 'month': mon, 'dET0_dx': grad[sel].mean(), 'unit': UNIT[x],
                     'relative_S': rel[sel].mean(), 'mean_x': L[x][sel].mean(), 'mean_ET0': base[sel].mean()})
S = pd.DataFrame(rows)
S.round(4).to_csv(os.path.join(C.RESULTS, 'et0_sensitivity_monthly.csv'), index=False)
grad_tab = S.pivot(index='month', columns='variable', values='dET0_dx')

# 2 ---------------------------------------------------------------- error propagation
Ra, _ = extraterrestrial_radiation(d.index.dayofyear.values, C.LAT)
Rso = clear_sky_radiation(Ra, C.ELEV)
d['ea'] = ea_from_rh(d.tmax, d.tmin, d.rhmax, d.rhmin)
d['tdew_s'] = tdew_from_ea(d.ea)
ok = d[['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_mj']].notna().all(axis=1) & d.flag_rs.isin(['', 'slightly low'])
e_st = penman_monteith(d.tmax, d.tmin, d.ea, d.rs_mj, d.u2s, Rso, C.ELEV)
e_na = penman_monteith(d.T2M_MAX, d.T2M_MIN, es(d.T2MDEW), d.ALLSKY_SFC_SW_DWN, d.WS2M, Rso, C.ELEV)
bias = pd.DataFrame({'tmax': d.T2M_MAX - d.tmax, 'tmin': d.T2M_MIN - d.tmin, 'tdew': d.T2MDEW - d.tdew_s,
                     'rs': d.ALLSKY_SFC_SW_DWN - d.rs_mj, 'u2': d.WS2M - d.u2s, 'ET0': e_na - e_st})[ok]
mb = bias.groupby(bias.index.month).mean()
contrib = mb[list(STEP)] * grad_tab.reindex(mb.index)[list(STEP)]
EP = contrib.add_prefix('contrib_')
EP['predicted_ET0_bias'] = contrib.sum(axis=1)
EP['observed_ET0_bias'] = mb.ET0
EP['n_days'] = bias.groupby(bias.index.month).size()
EP.round(3).to_csv(os.path.join(C.RESULTS, 'error_propagation_monthly.csv'), index_label='month')

# 3 ---------------------------------------------------------------- elevation
emp = pd.DataFrame({'Tmax_empirical': F.Tmax, 'Tmin_empirical': F.Tmin, 'Tdew_empirical': F.Tdew})
emp['T_lapse'] = -LAPSE_T * DZ
emp['Tdew_lapse'] = -LAPSE_TD * DZ
emp['Tmax_residual_local'] = emp.Tmax_empirical - emp.T_lapse
emp['Tmin_residual_local'] = emp.Tmin_empirical - emp.T_lapse
emp['Tdew_residual_local'] = emp.Tdew_empirical - emp.Tdew_lapse
mm = d.index.month
k = wind_factor_loyo(d.u2s, d.WS2M)[0]
sc = {
    'raw (pressure of cell, z=1072)': penman_monteith(d.T2M_MAX, d.T2M_MIN, es(d.T2MDEW), d.ALLSKY_SFC_SW_DWN, d.WS2M, Rso, CELL_ELEV),
    'raw (pressure of station, z=618)': e_na,
    'elevation only (T, Tdew, pressure)': penman_monteith(d.T2M_MAX - LAPSE_T * DZ, d.T2M_MIN - LAPSE_T * DZ,
                                                          es(d.T2MDEW - LAPSE_TD * DZ), d.ALLSKY_SFC_SW_DWN, d.WS2M, Rso, C.ELEV),
    'elevation + wind': penman_monteith(d.T2M_MAX - LAPSE_T * DZ, d.T2M_MIN - LAPSE_T * DZ,
                                        es(d.T2MDEW - LAPSE_TD * DZ), d.ALLSKY_SFC_SW_DWN, d.WS2M * k, Rso, C.ELEV),
    'empirical monthly (full)': penman_monteith(d.T2M_MAX + F.Tmax.reindex(mm).values, d.T2M_MIN + F.Tmin.reindex(mm).values,
                                                es(d.T2MDEW + F.Tdew.reindex(mm).values),
                                                d.ALLSKY_SFC_SW_DWN * F.Rs_ratio.reindex(mm).values, d.WS2M * k, Rso, C.ELEV),
}
ev = {}
for name, s in sc.items():
    e = (s - e_st)[ok]
    ev[name] = {'bias_%': 100 * e.mean() / e_st[ok].mean(), 'RMSE': float(np.sqrt((e ** 2).mean())),
                'bias_%_DJF': 100 * e[mm[ok].isin([12, 1, 2])].mean() / e_st[ok][mm[ok].isin([12, 1, 2])].mean(),
                'bias_%_JJA_SON': 100 * e[mm[ok].isin([6, 7, 8, 9, 10, 11])].mean() / e_st[ok][mm[ok].isin([6, 7, 8, 9, 10, 11])].mean()}
EV = pd.DataFrame(ev).T
out = pd.concat([emp.round(2)], axis=1)
out.to_csv(os.path.join(C.RESULTS, 'elevation_correction.csv'), index_label='month')
EV.round(3).to_csv(os.path.join(C.RESULTS, 'elevation_et0_scenarios.csv'))

pd.set_option('display.width', 250)
print('=== dET0/dx (mm/d per unit)')
print(grad_tab[list(STEP)].round(3).to_string())
print('=== relative sensitivity S')
print(S.pivot(index='month', columns='variable', values='relative_S')[list(STEP)].round(2).to_string())
print('=== error propagation (mm/d)')
print(EP.round(2).to_string())
print('corr predicted vs observed', round(EP.predicted_ET0_bias.corr(EP.observed_ET0_bias), 3))
print('=== elevation vs empirical factors (degC)')
print(emp.round(2).to_string())
print('=== ET0 scenarios')
print(EV.round(2).to_string())
