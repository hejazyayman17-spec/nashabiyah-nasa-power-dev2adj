"""Phase 2 - apply the fixed methodology to the four Met Directorate stations.

Stations: Homs (483 m), Latakia (7 m), Quneitra (941 m), Tartous (5 m), 1995-2022.
Station variables: Tmax, Tmin, RHmax, RHmin (-> Tdew via FAO-56 Eq.17). No wind or radiation,
except Latakia sunshine 2000-2016 (-> Rs by Angstrom, a=0.25, b=0.50).

Steps (same as Al-Nashabiyah):
 1 QC  2 monthly error per variable  3 elevation layer (cell vs station)  4 residual = regional+local
 5 DOY harmonic equations, validated leave-one-year-out (LOYO)
 6 ET0 effect of each variable (swap one variable at a time; NASA Rs/wind kept where station has none)

Outputs in results/phase2/.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower.qc import rolling_median_days                       # noqa: E402
from nashpower import config as C                                       # noqa: E402
from nashpower import io                                                # noqa: E402
from nashpower import io_phase2 as P                                    # noqa: E402
from nashpower.correction import metrics                                # noqa: E402
from nashpower.fao56 import (angstrom, clear_sky_radiation, ea_from_rh, es,  # noqa: E402
                             extraterrestrial_radiation, hargreaves_samani, penman_monteith,
                             tdew_from_ea)
from nashpower.harmonic import apply, fit_additive, fit_multiplicative  # noqa: E402

OUT = os.path.join(C.RESULTS, 'phase2')
os.makedirs(OUT, exist_ok=True)
LAPSE_T, LAPSE_TD = 6.5, 1.8                      # K per km (environmental lapse; dew-point lapse)
FILES = {'HOMS0055': 'power_homs_1995_2026.csv', 'LATA0440': 'power_latakia_1995_2026.csv',
         'QUNE0076': 'power_quneitra_1995_2026.csv', 'TART0050': 'power_tartous_1995_2026.csv'}
NH = 2


def cell_elevation(name):
    with open(os.path.join(C.RAW, 'nasa_power', name)) as fh:
        for line in fh:
            if 'elevation from MERRA-2' in line:
                return float(line.split('=')[1].split()[0])


def qc(d):
    """Station QC: physical limits + consistency + outliers against NASA (robust, 31-day window)."""
    bad = (d.tmin > d.tmax) | (d.tmax > 50) | (d.tmin < -20)
    d.loc[bad, ['tmax', 'tmin']] = np.nan
    badrh = (d.rhmin > d.rhmax) | (d.rhmin < 1) | (d.rhmax > 100)
    d.loc[badrh, ['rhmin', 'rhmax']] = np.nan
    n_out = 0
    for v, nv in (('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN')):
        r = d[v] - d[nv]
        o = (r - rolling_median_days(r)).abs() > 8
        d.loc[o, v] = np.nan
        n_out += int(o.sum())
    return d, int(bad.sum()), int(badrh.sum()), n_out


def loyo_add(D, g, n, years):
    p = np.full(len(g), np.nan)
    for y in np.unique(years):
        tr, te = years != y, years == y
        p[te] = apply(fit_additive(D[tr], g[tr], n[tr], NH), D[te], n[te], 'add')
    return p


def loyo_month(g, n, months, years, kind='add'):
    p = np.full(len(g), np.nan)
    for y in np.unique(years):
        tr, te = years != y, years == y
        for m in range(1, 13):
            a, b = tr & (months == m), te & (months == m)
            ok = a & np.isfinite(g) & np.isfinite(n)
            if kind == 'add':
                p[b] = n[b] + np.mean(g[ok] - n[ok])
            else:
                p[b] = n[b] * g[ok].sum() / n[ok].sum()
    return p


met = P.read_met_multi()
lat_sun = None
lx = pd.read_excel(os.path.join(P.P2, 'met_directorate', 'latakia_daily_2000_2016.xlsx'),
                   sheet_name='العناصر المناخية-يومي')
lx.index = pd.to_datetime(lx.iloc[:, 1].astype(str).str.strip(), format='%d/%m/%Y', errors='coerce')
lat_sun = pd.to_numeric(lx.iloc[:, 8], errors='coerce')
lat_sun = lat_sun[lat_sun.index.notna()]
lat_sun = lat_sun[~lat_sun.index.duplicated(keep='first')]

summary, monthly_rows, val_rows, coef_rows, et0_rows = [], [], [], [], []
for code, info in P.MET_STATIONS.items():
    zc = cell_elevation(FILES[code])
    dz = zc - info['elev']                                   # + : cell higher than station
    st = met.loc[code].copy()
    nasa = io.read_power(FILES[code])
    d = st.join(nasa, how='inner')
    d, n_bad, n_badrh, n_out = qc(d)
    d['tdew'] = tdew_from_ea(ea_from_rh(d.tmax, d.tmin, d.rhmax, d.rhmin))
    d.loc[d.tdew > d.tmin + 3, 'tdew'] = np.nan              # implausible (dew point far above Tmin)
    if code == 'LATA0440':
        d['sun_h'] = lat_sun.reindex(d.index)
    D, M, Y = d.index.dayofyear.values, d.index.month.values, d.index.year.values
    Ra, N = extraterrestrial_radiation(D, info['lat'])
    if 'sun_h' in d:
        d.loc[d.sun_h > N + 0.3, 'sun_h'] = np.nan
        d['rs'] = angstrom(d.sun_h, N, Ra)

    el = {'tmax': LAPSE_T * dz / 1000, 'tmin': LAPSE_T * dz / 1000, 'tdew': LAPSE_TD * dz / 1000}
    pairs = [('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN'), ('tdew', 'T2MDEW')]
    corr = {}
    for v, nv in pairs:
        g, n = d[v].values, d[nv].values
        corr[v] = loyo_add(D, g, n, Y)
        # monthly table: total error, elevation part, residual (regional + local)
        for m in range(1, 13):
            k = (M == m) & np.isfinite(g) & np.isfinite(n)
            monthly_rows.append({'station': info['name'], 'variable': v, 'month': m,
                                 'error_total': np.mean(g[k] - n[k]), 'elevation_part': el[v],
                                 'residual_regional_local': np.mean(g[k] - n[k]) - el[v],
                                 'r': np.corrcoef(g[k], n[k])[0, 1]})
        o = d[v]
        for lab, sim in (('NASA raw', n), ('elevation only', n + el[v]),
                         ('monthly factors (LOYO)', loyo_month(g, n, M, Y)), ('DOY equation (LOYO)', corr[v])):
            val_rows.append({'station': info['name'], 'variable': v, 'level': lab,
                             **metrics(o, pd.Series(sim, index=d.index))})
        c = fit_additive(D, g, n, NH)
        coef_rows.append({'station': info['name'], 'variable': v, 'type': 'add',
                          **dict(zip(['a0', 'a1', 'b1', 'a2', 'b2'], c))})
    if 'rs' in d:
        g, n = d.rs.values, d.ALLSKY_SFC_SW_DWN.values
        corr['rs'] = np.full(len(g), np.nan)
        for y in np.unique(Y):
            tr, te = Y != y, Y == y
            corr['rs'][te] = apply(fit_multiplicative(D[tr], g[tr], n[tr], NH), D[te], n[te], 'mult')
        for m in range(1, 13):
            k = (M == m) & np.isfinite(g) & np.isfinite(n)
            monthly_rows.append({'station': info['name'], 'variable': 'rs_ratio', 'month': m,
                                 'error_total': g[k].sum() / n[k].sum(), 'r': np.corrcoef(g[k], n[k])[0, 1]})
        for lab, sim in (('NASA raw', n), ('monthly factors (LOYO)', loyo_month(g, n, M, Y, 'mult')),
                         ('DOY equation (LOYO)', corr['rs'])):
            val_rows.append({'station': info['name'], 'variable': 'rs', 'level': lab,
                             **metrics(d.rs, pd.Series(sim, index=d.index))})
        c = fit_multiplicative(D, g, n, NH)
        coef_rows.append({'station': info['name'], 'variable': 'rs', 'type': 'mult',
                          **dict(zip(['a0', 'a1', 'b1', 'a2', 'b2'], c))})

    # ---- ET0: what each station variable does to NASA ET0 (wind always NASA; Rs station only at Latakia)
    Rso = clear_sky_radiation(Ra, info['elev'])
    pm = lambda tx, tn, td, rs: penman_monteith(tx, tn, es(td), rs, d.WS2M.values, Rso, info['elev'])  # noqa: E731
    nx, nn, nd, nr = d.T2M_MAX.values, d.T2M_MIN.values, d.T2MDEW.values, d.ALLSKY_SFC_SW_DWN.values
    sr = np.where(np.isfinite(d.rs.values), d.rs.values, nr) if 'rs' in d else nr   # NASA Rs where no sunshine
    gx, gn, gd = d.tmax.values, d.tmin.values, np.minimum(d.tdew.values, d.tmin.values)
    E = pd.DataFrame(index=d.index)
    E['nasa'] = pm(nx, nn, nd, nr)
    E['ground'] = pm(gx, gn, gd, sr)                       # station T, humidity (+Rs at Latakia), NASA wind
    E['only_tmax'] = pm(gx, nn, np.minimum(nd, nn), nr)
    E['only_tmin'] = pm(nx, gn, np.minimum(nd, gn), nr)
    E['only_tdew'] = pm(nx, nn, np.minimum(gd, nn), nr)
    E['only_rs'] = pm(nx, nn, nd, sr) if 'rs' in d else np.nan
    E['elev_corr'] = pm(nx + el['tmax'], nn + el['tmin'], np.minimum(nd + el['tdew'], nn + el['tmin']), nr)
    cx, cn, cd = corr['tmax'], corr['tmin'], corr['tdew']
    E['doy_corr'] = pm(cx, cn, np.minimum(cd, cn), corr.get('rs', nr))
    E['hs_ground'] = hargreaves_samani(gx, gn, Ra)
    E['hs_nasa'] = hargreaves_samani(nx, nn, Ra)
    if 'rs' in d:                                           # Latakia: keep only days with measured sunshine
        E.loc[~np.isfinite(d.rs.values), 'ground'] = np.nan
    E = E[np.isfinite(E.ground)]
    for m in list(range(1, 13)) + ['year']:
        e = E if m == 'year' else E[E.index.month == m]
        row = {'station': info['name'], 'month': m, 'n': len(e), 'et0_ground': e.ground.mean()}
        for k in ('nasa', 'elev_corr', 'doy_corr'):
            row[f'bias%_{k}'] = 100 * (e[k].mean() / e.ground.mean() - 1)
        for k in ('only_tmax', 'only_tmin', 'only_tdew', 'only_rs'):
            row[f'effect_{k[5:]}_mm'] = (e[k] - e.nasa).mean()     # ET0 change when this variable is set to ground
        row['rmse_nasa'] = np.sqrt(((e.nasa - e.ground) ** 2).mean())
        row['rmse_doy'] = np.sqrt(((e.doy_corr - e.ground) ** 2).mean())
        et0_rows.append(row)

    summary.append({'station': info['name'], 'elev_station': info['elev'], 'elev_cell': zc, 'dz_cell_minus_station': dz,
                    'elev_corr_T': el['tmax'], 'elev_corr_Tdew': el['tdew'], 'days': len(d),
                    'qc_T_removed': n_bad, 'qc_RH_removed': n_badrh, 'qc_T_outliers': n_out,
                    'period': f'{d.index.min():%Y-%m}..{d.index.max():%Y-%m}'})

w = lambda df, f: df.round(3).to_csv(os.path.join(OUT, f), index=False)   # noqa: E731
S, MO, V, CO, ET = map(pd.DataFrame, (summary, monthly_rows, val_rows, coef_rows, et0_rows))
w(S, 'stations_summary.csv'); w(MO, 'monthly_errors.csv'); w(V, 'validation.csv')
w(CO, 'harmonic_coefficients.csv'); w(ET, 'et0_effects_monthly.csv')

pd.set_option('display.width', 250)
print(S.round(2).to_string(index=False))
for v in ('tmax', 'tmin', 'tdew', 'rs_ratio'):
    t = MO[MO.variable == v].pivot(index='station', columns='month', values='error_total')
    print('\n', v, '(station - NASA; ratio for Rs)'); print(t.round(2).to_string())
print('\nresidual after elevation (Tmax / Tmin / Tdew):')
for v in ('tmax', 'tmin', 'tdew'):
    print(v); print(MO[MO.variable == v].pivot(index='station', columns='month', values='residual_regional_local').round(2).to_string())
print(V[['station', 'variable', 'level', 'n', 'r', 'MBE', 'RMSE']].round(2).to_string(index=False))
print(ET.round(2).to_string(index=False))
