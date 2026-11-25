"""Phase 2 - Badia and Jazira (GSOD stations) with the fixed methodology.

Ground: GSOD daily Tmax, Tmin, mean dew point, mean wind (10 m). No radiation -> NASA Rs on both
sides, so ET0 results measure the temperature + humidity + wind components only.
Steps: QC -> monthly error -> elevation layer -> wind ratio -> DOY equations (LOYO) ->
ET0 effects -> regional transfer (leave-one-station-out inside each region).
Outputs: results/phase2_gsod/
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower.qc import rolling_median_days                       # noqa: E402
from nashpower import config as C                                   # noqa: E402
from nashpower import io                                            # noqa: E402
from nashpower.correction import metrics                            # noqa: E402
from nashpower.fao56 import (clear_sky_radiation, es,                # noqa: E402
                             extraterrestrial_radiation, penman_monteith, wind_to_2m)
from nashpower.gsod import read_gsod                                # noqa: E402
from nashpower.harmonic import apply, fit_additive, fit_multiplicative  # noqa: E402

OUT = os.path.join(C.RESULTS, 'phase2_gsod')
os.makedirs(OUT, exist_ok=True)
NH, LAPSE_T, LAPSE_TD = 2, 6.5, 1.8

ST = {  # id: name, Arabic, region, lat, lon, elev, NASA file
    '40061099999': ('Palmyra', 'تدمر', 'Badia', 34.557, 38.317, 403, '034d56N_038d32E'),
    '40045099999': ('Deir ez-Zor', 'دير الزور', 'Badia', 35.285, 40.176, 213, '035d28N_040d18E'),
    '40072099999': ('Abu Kamal', 'البوكمال', 'Badia', 34.417, 40.917, 182, '034d42N_040d92E'),
    '40642099999': ('Rutbah (IQ)', 'الرطبة (العراق)', 'Badia', 33.033, 40.283, 615, '033d03N_040d28E'),
    '40039099999': ('Raqqa', 'الرقة', 'Jazira', 35.933, 39.017, 246, '035d93N_039d02E'),
    '40016099999': ('Hasakah', 'الحسكة', 'Jazira', 36.500, 40.750, 308, '036d50N_040d75E'),
    '40001099999': ('Qamishli', 'القامشلي', 'Jazira', 37.021, 41.191, 451, '037d02N_041d19E'),
    '17270099999': ('Sanliurfa (TR)', 'شانلي أورفا (تركيا)', 'Jazira', 37.133, 38.767, 549, '037d13N_038d77E'),
    '17260099999': ('Gaziantep (TR)', 'غازي عنتاب (تركيا)', 'North', 36.947, 37.479, 706, '036d95N_037d48E'),
    '17262099999': ('Kilis (TR)', 'كلس (تركيا)', 'North', 36.717, 37.117, 638, '036d72N_037d12E'),
    '40007099999': ('Aleppo', 'حلب', 'North', 36.181, 37.224, 389, '036d18N_037d22E'),
    '40265099999': ('Mafraq (JO)', 'المفرق (الأردن)', 'Yarmouk', 32.356, 36.259, 683, '032d37N_036d25E'),
    '40255099999': ('Irbid (JO)', 'إربد (الأردن)', 'Yarmouk', 32.550, 35.850, 619, '032d55N_035d85E'),
    '40250099999': ('H4 Ruwaished (JO)', 'H4 الرويشد (الأردن)', 'Badia', 32.539, 38.195, 686, '032d54N_038d20E'),
    '40260099999': ('Prince Hasan (JO)', 'الأمير حسن (الأردن)', 'Badia', 32.161, 37.149, 677, '032d16N_037d15E'),
}
PAIRS = [('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN'), ('tdew', 'T2MDEW')]


def cell_elev(fn):
    for line in open(os.path.join(C.RAW, 'nasa_power', fn)):
        if 'elevation from MERRA-2' in line:
            return float(line.split('=')[1].split()[0])


def load(sid):
    name, ar, reg, lat, lon, z, cell = ST[sid]
    fn = f'power_gsod_{cell}.csv'
    g = read_gsod(sid)
    d = g.join(io.read_power(fn), how='inner')
    # QC: outliers against NASA (robust 31-day window), wind limits, dew point consistency
    nout = 0
    for v, nv in PAIRS[:2]:
        r = d[v] - d[nv]
        o = (r - rolling_median_days(r)).abs() > 8
        d.loc[o, v] = np.nan
        nout += int(o.sum())
    d.loc[(d.u10 < 0) | (d.u10 > 25), 'u10'] = np.nan
    d.loc[d.tdew > d.tmin + 3, 'tdew'] = np.nan
    d['u2'] = wind_to_2m(d.u10, 10)
    Ra, _ = extraterrestrial_radiation(d.index.dayofyear.values, lat)
    d['Rso'] = clear_sky_radiation(Ra, z)
    return d, dict(id=sid, name=name, name_ar=ar, region=reg, lat=lat, lon=lon, elev=z,
                   elev_cell=cell_elev(fn), qc_outliers=nout)


def pm(d, tx, tn, td, u2, z):
    return penman_monteith(tx, tn, es(np.minimum(td, tn)), d.ALLSKY_SFC_SW_DWN.values, u2, d.Rso.values, z)


def loyo(D, g, n, Y, kind):
    fit = fit_additive if kind == 'add' else fit_multiplicative
    p = np.full(len(g), np.nan)
    for y in np.unique(Y):
        tr, te = Y != y, Y == y
        if np.isfinite(g[tr]).sum() > 300:
            p[te] = apply(fit(D[tr], g[tr], n[tr], NH), D[te], n[te], kind)
    return p


data, info = {}, {}
for sid in ST:
    data[sid], info[sid] = load(sid)

summ, monthly, val, coefs, et0 = [], [], [], [], []
for sid, d in data.items():
    I = info[sid]
    dz = I['elev_cell'] - I['elev']
    el = {'tmax': LAPSE_T * dz / 1000, 'tmin': LAPSE_T * dz / 1000, 'tdew': LAPSE_TD * dz / 1000}
    D, M, Y = d.index.dayofyear.values, d.index.month.values, d.index.year.values
    corr = {}
    for v, nv in PAIRS:
        g, n = d[v].values, d[nv].values
        corr[v] = loyo(D, g, n, Y, 'add')
        for m in range(1, 13):
            k = (M == m) & np.isfinite(g) & np.isfinite(n)
            monthly.append({'station': I['name'], 'region': I['region'], 'variable': v, 'month': m,
                            'error_total': np.mean(g[k] - n[k]), 'elevation_part': el[v],
                            'residual': np.mean(g[k] - n[k]) - el[v]})
        for lab, sim in (('NASA raw', n), ('elevation only', n + el[v]), ('DOY equation (LOYO)', corr[v])):
            val.append({'station': I['name'], 'variable': v, 'level': lab, **metrics(d[v], pd.Series(sim, index=d.index))})
        coefs.append({'station': I['name'], 'variable': v, 'type': 'add',
                      **dict(zip(['a0', 'a1', 'b1', 'a2', 'b2'], fit_additive(D, g, n, NH)))})
    g, n = d.u2.values, d.WS2M.values
    corr['u2'] = loyo(D, g, n, Y, 'mult')
    for m in range(1, 13):
        k = (M == m) & np.isfinite(g) & np.isfinite(n)
        monthly.append({'station': I['name'], 'region': I['region'], 'variable': 'u2_ratio', 'month': m,
                        'error_total': g[k].sum() / n[k].sum()})
    for lab, sim in (('NASA raw', n), ('DOY equation (LOYO)', corr['u2'])):
        val.append({'station': I['name'], 'variable': 'u2', 'level': lab, **metrics(d.u2, pd.Series(sim, index=d.index))})
    coefs.append({'station': I['name'], 'variable': 'u2', 'type': 'mult',
                  **dict(zip(['a0', 'a1', 'b1', 'a2', 'b2'], fit_multiplicative(D, g, n, NH)))})

    z = I['elev']
    nx, nn, nd, nw = d.T2M_MAX.values, d.T2M_MIN.values, d.T2MDEW.values, d.WS2M.values
    E = pd.DataFrame(index=d.index)
    E['ground'] = pm(d, d.tmax.values, d.tmin.values, d.tdew.values, d.u2.values, z)
    # GSOD wind of Syrian stations is inhomogeneous (step changes, calm-report artefacts): the reliable
    # comparison keeps NASA wind on both sides -> temperature + humidity component of the ET0 error
    E['ground_TRH'] = pm(d, d.tmax.values, d.tmin.values, d.tdew.values, nw, z)
    E['nasa'] = pm(d, nx, nn, nd, nw, z)
    E['elev'] = pm(d, nx + el['tmax'], nn + el['tmin'], nd + el['tdew'], nw, z)
    E['corr_T_RH'] = pm(d, corr['tmax'], corr['tmin'], corr['tdew'], nw, z)       # NASA wind kept
    E['corr_all'] = pm(d, corr['tmax'], corr['tmin'], corr['tdew'], corr['u2'], z)
    for v, nv in PAIRS + [('u2', 'WS2M')]:
        x = {k: d[k2].values for k, k2 in (('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN'), ('tdew', 'T2MDEW'), ('u2', 'WS2M'))}
        x[v] = d[v].values
        E['only_' + v] = pm(d, x['tmax'], x['tmin'], x['tdew'], x['u2'], z)
    E = E[np.isfinite(E.ground_TRH) & np.isfinite(E.corr_T_RH)]
    for m in list(range(1, 13)) + ['year']:
        e = E if m == 'year' else E[E.index.month == m]
        r = {'station': I['name'], 'region': I['region'], 'month': m, 'n': len(e), 'et0_ground': e.ground.mean()}
        for k in ('nasa', 'elev', 'corr_T_RH', 'corr_all'):
            r['bias%_' + k] = 100 * (e[k].mean() / e.ground.mean() - 1)
            r['rmse_' + k] = np.sqrt(((e[k] - e.ground) ** 2).mean())
        for v in ('tmax', 'tmin', 'tdew', 'u2'):
            r['effect_' + v] = (e['only_' + v] - e.nasa).mean()
        f = e[np.isfinite(e.ground_TRH)]
        r['et0_ground_TRH'] = f.ground_TRH.mean()
        r['TRH_bias%_nasa'] = 100 * (f.nasa.mean() / f.ground_TRH.mean() - 1)
        r['TRH_bias%_elev'] = 100 * (f.elev.mean() / f.ground_TRH.mean() - 1)
        r['TRH_bias%_corr'] = 100 * (f.corr_T_RH.mean() / f.ground_TRH.mean() - 1)
        r['TRH_rmse_nasa'] = np.sqrt(((f.nasa - f.ground_TRH) ** 2).mean())
        r['TRH_rmse_corr'] = np.sqrt(((f.corr_T_RH - f.ground_TRH) ** 2).mean())
        et0.append(r)
    yrs = d.dropna(subset=['tmax', 'u2']).index.year
    summ.append({**I, 'dz_cell_minus_station': dz, 'elev_corr_T': el['tmax'], 'days_ET0': len(E),
                 'years': f'{yrs.min()}-{yrs.max()}', 'wind_ratio_year': np.nansum(d.u2[np.isfinite(d.WS2M)]) / d.WS2M[d.u2.notna()].sum()})

# ---- regional transfer: leave-one-station-out inside each region
transfer = []
for reg in ('Badia', 'Jazira', 'North', 'Yarmouk'):
    ids = [s for s in ST if ST[s][2] == reg]
    for sid in (ids if len(ids) > 1 else []):
        others = [data[o] for o in ids if o != sid]
        pool = pd.concat(others)
        Dp = pool.index.dayofyear.values
        cf = {v: fit_additive(Dp, pool[v].values, pool[nv].values, NH) for v, nv in PAIRS}
        cw = fit_multiplicative(Dp, pool.u2.values, pool.WS2M.values, NH)
        d = data[sid]
        D = d.index.dayofyear.values
        z = info[sid]['elev']
        x = {v: apply(cf[v], D, d[nv].values, 'add') for v, nv in PAIRS}
        g = pm(d, d.tmax.values, d.tmin.values, d.tdew.values, d.u2.values, z)
        own = [r for r in et0 if r['station'] == info[sid]['name'] and r['month'] == 'year'][0]
        gt = pm(d, d.tmax.values, d.tmin.values, d.tdew.values, d.WS2M.values, z)
        st_ = pm(d, x['tmax'], x['tmin'], x['tdew'], d.WS2M.values, z)
        k = np.isfinite(gt) & np.isfinite(st_)
        mo = pd.Series(st_[k] - gt[k], index=d.index[k]).groupby(d.index[k].month).mean() / \
            pd.Series(gt[k], index=d.index[k]).groupby(d.index[k].month).mean() * 100
        transfer.append({'region': reg, 'station': info[sid]['name'], 'case': 'T/RH only: regional equation (NASA wind both sides)',
                         'n': int(k.sum()), 'bias%': 100 * (st_[k].mean() / gt[k].mean() - 1),
                         'rmse': np.sqrt(np.mean((st_[k] - gt[k]) ** 2)), 'worst_month%': mo.iloc[mo.abs().argmax()],
                         'own_station_eq_bias%': own['TRH_bias%_corr'], 'nasa_raw_bias%': own['TRH_bias%_nasa']})
        for lab, u in (('regional T/RH, NASA wind', d.WS2M.values),
                       ('regional T/RH + regional wind', apply(cw, D, d.WS2M.values, 'mult')),
                       ('regional T/RH + own measured wind', d.u2.values)):
            s = pm(d, x['tmax'], x['tmin'], x['tdew'], u, z)
            k = np.isfinite(g) & np.isfinite(s)
            mo = pd.Series(s[k] - g[k], index=d.index[k]).groupby(d.index[k].month).mean() / \
                pd.Series(g[k], index=d.index[k]).groupby(d.index[k].month).mean() * 100
            transfer.append({'region': reg, 'station': info[sid]['name'], 'case': lab, 'n': int(k.sum()),
                             'bias%': 100 * (s[k].mean() / g[k].mean() - 1),
                             'rmse': np.sqrt(np.mean((s[k] - g[k]) ** 2)),
                             'worst_month%': mo.iloc[mo.abs().argmax()],
                             'own_station_eq_bias%': own['bias%_corr_all'], 'nasa_raw_bias%': own['bias%_nasa']})
    # pooled regional coefficients (all stations of the region) for the platform
    pool = pd.concat([data[s] for s in ids])
    Dp = pool.index.dayofyear.values
    for v, nv in PAIRS:
        coefs.append({'station': f'REGION {reg}', 'variable': v, 'type': 'add',
                      **dict(zip(['a0', 'a1', 'b1', 'a2', 'b2'], fit_additive(Dp, pool[v].values, pool[nv].values, NH)))})
    coefs.append({'station': f'REGION {reg}', 'variable': 'u2', 'type': 'mult',
                  **dict(zip(['a0', 'a1', 'b1', 'a2', 'b2'], fit_multiplicative(Dp, pool.u2.values, pool.WS2M.values, NH)))})

w = lambda df, f: pd.DataFrame(df).round(3).to_csv(os.path.join(OUT, f), index=False)   # noqa: E731
for df, f in ((summ, 'stations_summary.csv'), (monthly, 'monthly_errors.csv'), (val, 'validation.csv'),
              (coefs, 'harmonic_coefficients.csv'), (et0, 'et0_monthly.csv'), (transfer, 'regional_transfer.csv')):
    w(df, f)

pd.set_option('display.width', 260)
S = pd.DataFrame(summ)
print(S[['name', 'region', 'elev', 'elev_cell', 'dz_cell_minus_station', 'elev_corr_T', 'years', 'days_ET0', 'qc_outliers', 'wind_ratio_year']].round(2).to_string(index=False))
MO = pd.DataFrame(monthly)
for v in ('tmax', 'tmin', 'tdew', 'u2_ratio'):
    print('\n', v, 'station - NASA (ratio for wind)')
    print(MO[MO.variable == v].pivot_table(index='station', columns='month', values='error_total', sort=False).round(2).to_string())
for v in ('tmax', 'tmin'):
    print('\n', v, 'residual after elevation')
    print(MO[MO.variable == v].pivot_table(index='station', columns='month', values='residual', sort=False).round(2).to_string())
V = pd.DataFrame(val)
print(V.pivot_table(index=['station'], columns=['variable', 'level'], values='RMSE', sort=False).round(2).to_string())
print(V.pivot_table(index=['station'], columns=['variable', 'level'], values='MBE', sort=False).round(2).to_string())
ET = pd.DataFrame(et0)
print(ET[ET.month == 'year'][['station', 'n', 'et0_ground_TRH', 'TRH_bias%_nasa', 'TRH_bias%_elev', 'TRH_bias%_corr', 'TRH_rmse_nasa', 'TRH_rmse_corr', 'effect_tmax', 'effect_tmin', 'effect_tdew']].round(2).to_string(index=False))
print(ET.pivot_table(index='station', columns='month', values='TRH_bias%_nasa', sort=False).round(1).to_string())
print(pd.DataFrame(transfer).round(2).to_string(index=False))
