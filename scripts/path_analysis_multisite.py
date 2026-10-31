"""Path analysis dataset + reference results for the four sites with homogeneous measured wind.

Sites: Al-Nashabiyah (electronic station 2024-26: T, RH, Rs, wind), Damascus airport (Met T/RH/sunshine
2000-17 + GSOD wind), Gaziantep and Kilis (GSOD T, dew point, wind; Rs = NASA on both sides).

Exports (for AMOS / SmartPLS / the planned C# app):
  results/path_multisite/path_dataset.csv  - one row per site-day, ground and NASA values, errors,
                                              ET0 and its radiative / aerodynamic terms
Reference results (to check the external software against):
  A drivers  : standardized direct / indirect effects on ground ET0 (per site, per season)
  B errors   : path analysis of dET0 = ET0_NASA - ET0_ground on the input errors
  C budget   : one-at-a-time error contributions, and the interaction (compounding) part,
               in particular wind x vapour-pressure-deficit, which enters ET0 as a product (aerodynamic term)
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C                                          # noqa: E402
from nashpower import io                                                   # noqa: E402
from nashpower.fao56 import (angstrom, clear_sky_radiation, ea_from_rh, es,  # noqa: E402
                             extraterrestrial_radiation, psychrometric_constant, tdew_from_ea, wind_to_2m)
from nashpower.gsod import read_gsod                                       # noqa: E402

OUT = os.path.join(C.RESULTS, 'path_multisite')
os.makedirs(OUT, exist_ok=True)
SEASON = {12: 'DJF', 1: 'DJF', 2: 'DJF', 3: 'MAM', 4: 'MAM', 5: 'MAM', 6: 'JJA', 7: 'JJA', 8: 'JJA',
          9: 'SON', 10: 'SON', 11: 'SON'}


def pm_terms(tmax, tmin, ea, rs, u2, rso, z):
    """FAO-56 Eq.6 split into radiative and aerodynamic terms (mm/d); G = 0."""
    g = psychrometric_constant(z)
    T = (tmax + tmin) / 2
    esd = (es(tmax) + es(tmin)) / 2
    dl = 4098 * es(T) / (T + 237.3) ** 2
    rnl = 4.903e-9 * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2 * (0.34 - 0.14 * np.sqrt(ea)) \
        * (1.35 * np.clip(rs / rso, 0.25, 1.0) - 0.35)
    den = dl + g * (1 + 0.34 * u2)
    rad = 0.408 * dl * (0.77 * rs - rnl) / den
    aero = g * 900 / (T + 273) * u2 * (esd - ea) / den
    return rad, aero, esd - ea


def site_frame(name, region, lat, z, ground, nasa):
    d = ground.join(nasa, how='inner')
    D = d.index.dayofyear.values
    Ra, _ = extraterrestrial_radiation(D, lat)
    rso = clear_sky_radiation(Ra, z)
    f = pd.DataFrame(index=d.index)
    f['site'], f['region'] = name, region
    f['year'], f['month'] = d.index.year, d.index.month
    f['season'] = f.month.map(SEASON)
    f['Tmax'], f['Tmin'], f['Tdew'] = d.tmax, d.tmin, np.minimum(d.tdew, d.tmin)
    f['Rs'], f['u2'] = d.rs, d.u2
    f['Tmax_n'], f['Tmin_n'], f['Tdew_n'] = d.T2M_MAX, d.T2M_MIN, np.minimum(d.T2MDEW, d.T2M_MIN)
    f['Rs_n'], f['u2_n'] = d.ALLSKY_SFC_SW_DWN, d.WS2M
    f['Rs_measured'] = ground.rs_measured if 'rs_measured' in ground else 1
    for sfx in ('', '_n'):
        rad, aero, vpd = pm_terms(f['Tmax' + sfx], f['Tmin' + sfx], es(f['Tdew' + sfx]), f['Rs' + sfx], f['u2' + sfx], rso, z)
        f['ea' + sfx], f['VPD' + sfx] = es(f['Tdew' + sfx]), vpd
        f['ET0_rad' + sfx], f['ET0_aero' + sfx], f['ET0' + sfx] = rad, aero, rad + aero
    for v in ('Tmax', 'Tmin', 'Tdew', 'Rs', 'u2', 'VPD', 'ET0'):
        f['d' + v] = f[v + '_n'] - f[v]                          # error = NASA - ground
    # one-at-a-time error contributions (all other inputs at ground values) and interactions
    base = dict(Tmax=f.Tmax, Tmin=f.Tmin, Tdew=f.Tdew, Rs=f.Rs, u2=f.u2)
    nas = dict(Tmax=f.Tmax_n, Tmin=f.Tmin_n, Tdew=f.Tdew_n, Rs=f.Rs_n, u2=f.u2_n)

    def et(**kw):
        x = {**base, **kw}
        r, a, _ = pm_terms(x['Tmax'], x['Tmin'], es(np.minimum(x['Tdew'], x['Tmin'])), x['Rs'], x['u2'], rso, z)
        return r + a
    for v in ('Tmax', 'Tmin', 'Tdew', 'Rs', 'u2'):
        f['c_' + v] = et(**{v: nas[v]}) - f.ET0                    # effect of this error alone
    f['c_interaction'] = f.dET0 - f[[f'c_{v}' for v in ('Tmax', 'Tmin', 'Tdew', 'Rs', 'u2')]].sum(axis=1)
    # wind error effect when the other inputs are ground vs NASA -> compounding of wind with the rest
    f['wind_effect_ground_rest'] = f.c_u2
    f['wind_effect_nasa_rest'] = f.ET0_n - et(Tmax=f.Tmax_n, Tmin=f.Tmin_n, Tdew=f.Tdew_n, Rs=f.Rs_n)
    return f.dropna(subset=['ET0', 'ET0_n'])


frames = []
# Al-Nashabiyah
st = pd.read_csv(os.path.join(C.PROCESSED, 'nashabiyah_daily_corrected.csv'), index_col=0, parse_dates=True)
st['flag_rs'] = st.flag_rs.fillna('')
g = pd.DataFrame(index=st.index)
g['tmax'], g['tmin'] = st.tmax, st.tmin
g['tdew'] = tdew_from_ea(ea_from_rh(st.tmax, st.tmin, st.rhmax, st.rhmin))
g['rs'] = st.rs_mj.where(st.flag_rs.isin(['', 'slightly low']))
g['u2'] = wind_to_2m(st.u10, C.WIND_HEIGHT)
frames.append(site_frame('Nashabiyah', 'Ghouta (protected)', C.LAT, C.ELEV, g, io.read_power_nashabiyah_recent()))
# Damascus airport
ap = io.read_airport()
ap = ap[(ap.tmin <= ap.tmax) & (ap.rhmin <= ap.rhmax)].copy()
Ra, N = extraterrestrial_radiation(ap.index.dayofyear.values, 33.41)
ap.loc[ap.sun_h > N + 0.3, 'sun_h'] = np.nan
g = pd.DataFrame(index=ap.index)
g['tmax'], g['tmin'] = ap.tmax, ap.tmin
g['tdew'] = tdew_from_ea(ea_from_rh(ap.tmax, ap.tmin, ap.rhmax, ap.rhmin))
g['rs'] = angstrom(ap.sun_h, N, Ra)
g = g.join(wind_to_2m(read_gsod('40080099999').u10, 10).rename('u2'), how='inner')
frames.append(site_frame('Damascus_airport', 'Damascus plain (open)', 33.41, 616, g, io.read_power('power_airport_2000_2017.csv')))
# Gaziantep, Kilis (Rs not measured -> NASA Rs used as ground, Rs error = 0 by construction)
for sid, name, lat, z, fn in (('17260099999', 'Gaziantep', 36.947, 706, 'power_gsod_036d95N_037d48E.csv'),
                              ('17262099999', 'Kilis', 36.717, 638, 'power_gsod_036d72N_037d12E.csv')):
    gs = read_gsod(sid)
    nasa = io.read_power(fn)
    g = pd.DataFrame({'tmax': gs.tmax, 'tmin': gs.tmin, 'tdew': gs.tdew, 'u2': wind_to_2m(gs.u10, 10)})
    g = g[(g.u2 >= 0) & (g.u2 < 20)]
    g['rs'] = nasa.ALLSKY_SFC_SW_DWN.reindex(g.index)
    g['rs_measured'] = 0
    frames.append(site_frame(name, 'North (Turkey border)', lat, z, g, nasa))
DATA = pd.concat(frames)
DATA.index.name = 'date'
DATA.round(4).to_csv(os.path.join(OUT, 'path_dataset.csv'))


def path(df, y, xs):
    z = df[[y] + xs].dropna()
    z = z.loc[:, z.std() > 0]
    xs = [x for x in xs if x in z]
    z = (z - z.mean()) / z.std(ddof=0)
    R = z[xs].corr().values
    ry = z[xs].corrwith(z[y]).values
    P = np.linalg.solve(R, ry)
    eff = R * P[np.newaxis, :]
    t = pd.DataFrame({'variable': xs, 'direct': P, 'indirect': eff.sum(axis=1) - P, 'r_with_y': ry})
    t['R2'] = float(P @ ry)
    t['residual_path'] = np.sqrt(max(0.0, 1 - t.R2.iloc[0]))
    t['n'] = len(z)
    return t


A, B, Cb, Wc = [], [], [], []
X = ['Tmax', 'Tmin', 'Tdew', 'Rs', 'u2']
for s, f in DATA.groupby('site', sort=False):
    for blk, ff in [('all', f)] + list(f.groupby('season')):
        A.append(path(ff, 'ET0', X).assign(site=s, block=blk))
    B.append(path(f, 'dET0', ['d' + v for v in X]).assign(site=s))
    # error budget (mm/d and % of ground ET0), annual and by season
    for blk, ff in [('all', f)] + list(f.groupby('season')):
        row = {'site': s, 'block': blk, 'ET0_ground': ff.ET0.mean(), 'dET0': ff.dET0.mean()}
        for v in X + ['interaction']:
            row['c_' + v] = ff['c_' + v].mean()
        row['interaction_share_of_|dET0|_%'] = 100 * ff.c_interaction.abs().mean() / ff.dET0.abs().mean()
        row['wind_effect_ground_rest'] = ff.wind_effect_ground_rest.mean()
        row['wind_effect_nasa_rest'] = ff.wind_effect_nasa_rest.mean()
        row['wind_compounding_mm'] = row['wind_effect_nasa_rest'] - row['wind_effect_ground_rest']
        Cb.append(row)
    Wc.append(pd.Series(f[X].corr()['u2'].drop('u2'), name=s))
A, B, Cb = pd.concat(A), pd.concat(B), pd.DataFrame(Cb)
W = pd.DataFrame(Wc)
for df, fn in ((A, 'A_drivers.csv'), (B, 'B_error_paths.csv'), (Cb, 'C_error_budget.csv')):
    df.round(3).to_csv(os.path.join(OUT, fn), index=False)
W.round(3).to_csv(os.path.join(OUT, 'wind_correlation_with_inputs.csv'))

pd.set_option('display.width', 250)
print(DATA.groupby('site').size().to_string())
print('\nwind correlation with the other inputs (ground):'); print(W.round(2).to_string())
print('\nA drivers (all days):'); print(A[A.block == 'all'][['site', 'variable', 'direct', 'indirect', 'r_with_y', 'R2']].round(3).to_string(index=False))
print('\nB error paths:'); print(B[['site', 'variable', 'direct', 'indirect', 'r_with_y', 'R2']].round(3).to_string(index=False))
print('\nC error budget (mm/d):'); print(Cb.round(3).to_string(index=False))
