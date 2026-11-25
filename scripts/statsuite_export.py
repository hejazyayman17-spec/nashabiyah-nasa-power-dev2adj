"""Export for StatSuite parity: paired daily series (station vs raw NASA), reference metrics, monthly
residuals after correction, site metadata. Uses the same readers, QC and FAO-56 code as the analyses.

Outputs: results/statsuite/
  pairs/<site>.csv              date, Tmax_st, Tmax_nasa, Tmin_st, Tmin_nasa, Tdew_st, Tdew_nasa, Rs_st, Rs_nasa,
                                U2_st, U2_nasa, ET0_st, ET0_nasa      (station QC applied; NASA raw; blank = missing)
  metrics_raw.csv               stat_metrics.agreement(station, NASA raw) per site × variable
  metrics_corrected_loyo.csv    same, NASA corrected by day-of-year equations fitted leave-one-year-out
  monthly_rmse_corrected.csv    RMSE per calendar month of the LOYO-corrected values, per site × variable
  sites_metadata.csv            coordinates, elevation, anemometer, NASA cell, counts, period, ET0/Rs notes
"""
import os
import shutil
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower.qc import rolling_median_days                       # noqa: E402
from nashpower import config as C                                          # noqa: E402
from nashpower import io                                                   # noqa: E402
from nashpower import io_phase2 as P                                       # noqa: E402
from nashpower.fao56 import (angstrom, clear_sky_radiation, ea_from_rh, es,  # noqa: E402
                             extraterrestrial_radiation, penman_monteith, tdew_from_ea, wind_to_2m)
from nashpower.gsod import read_gsod                                       # noqa: E402
from nashpower.harmonic import apply, evaluate, fit_additive, fit_multiplicative  # noqa: E402
from nashpower.stat_metrics import agreement                               # noqa: E402

OUT = os.path.join(C.RESULTS, 'statsuite')
os.makedirs(os.path.join(OUT, 'pairs'), exist_ok=True)
V = ['Tmax', 'Tmin', 'Tdew', 'Rs', 'U2', 'ET0']
NASA = {'Tmax': 'T2M_MAX', 'Tmin': 'T2M_MIN', 'Tdew': 'T2MDEW', 'Rs': 'ALLSKY_SFC_SW_DWN', 'U2': 'WS2M'}


def qc(st, nasa):
    """Station QC used in all analyses: order, outliers vs NASA (31-day robust), dew point, wind limits."""
    st = st.copy()
    bad = st.Tmin > st.Tmax
    st.loc[bad, ['Tmax', 'Tmin']] = np.nan
    for v in ('Tmax', 'Tmin'):
        r = st[v] - nasa[NASA[v]].reindex(st.index)
        st.loc[(r - rolling_median_days(r)).abs() > 8, v] = np.nan
    if 'Tdew' in st:
        st.loc[st.Tdew > st.Tmin + 3, 'Tdew'] = np.nan
    return st


def build(name, lat, z, st, nasa, et0_mode):
    """st: DataFrame with any of Tmax, Tmin, Tdew, Rs, U2 (station). et0_mode: 'full' | 'nasa_rs' | None."""
    st = qc(st, nasa)
    d = st.join(nasa, how='inner')
    D = d.index.dayofyear.values
    Ra, _ = extraterrestrial_radiation(D, lat)
    rso = clear_sky_radiation(Ra, z)
    out = pd.DataFrame(index=d.index)
    for v in V[:5]:
        out[f'{v}_st'] = d[v] if v in d else np.nan
        out[f'{v}_nasa'] = d[NASA[v]]
    out['ET0_nasa'] = penman_monteith(d.T2M_MAX, d.T2M_MIN, es(d.T2MDEW), d.ALLSKY_SFC_SW_DWN, d.WS2M, rso, z)
    out['ET0_st'] = np.nan
    if et0_mode:
        rs = out.Rs_st if et0_mode == 'full' else out.Rs_nasa
        out['ET0_st'] = penman_monteith(out.Tmax_st, out.Tmin_st, es(out.Tdew_st), rs, out.U2_st, rso, z)
    out.index.name = 'date'
    out.attrs.update(lat=lat, z=z, rso=rso)
    return out


def loyo_correct(df, lat, z):
    """Day-of-year correction fitted on all other years, applied to the held-out year (per variable)."""
    D, Y = df.index.dayofyear.values, df.index.year.values
    cor = pd.DataFrame(index=df.index)
    for v in V[:5]:
        g, n = df[f'{v}_st'].values, df[f'{v}_nasa'].values
        p = np.full(len(df), np.nan)
        if np.isfinite(g).sum() > 300 and len(np.unique(Y[np.isfinite(g)])) > 1:
            fit, kind = (fit_additive, 'add') if v in ('Tmax', 'Tmin', 'Tdew') else (fit_multiplicative, 'mult')
            for y in np.unique(Y):
                tr = (Y != y) & np.isfinite(g)
                if tr.sum() > 300:
                    p[Y == y] = apply(fit(D[tr], g[tr], n[tr]), D[Y == y], n[Y == y], kind)
        cor[v] = np.where(np.isfinite(p), p, n)          # variables without a station series stay raw NASA
        cor[f'{v}_corrected'] = np.isfinite(p)
    Ra, _ = extraterrestrial_radiation(D, lat)
    rso = clear_sky_radiation(Ra, z)
    cor['ET0'] = penman_monteith(cor.Tmax, cor.Tmin, es(np.minimum(cor.Tdew, cor.Tmin)), cor.Rs, cor.U2, rso, z)
    # temperature + humidity component (TRH): Rs and u2 are NASA on both sides, so only the T/Tdew error remains
    cor['ET0_TRH_st'] = penman_monteith(df.Tmax_st, df.Tmin_st, es(df.Tdew_st), df.Rs_nasa, df.U2_nasa, rso, z)
    cor['ET0_TRH'] = penman_monteith(cor.Tmax, cor.Tmin, es(np.minimum(cor.Tdew, cor.Tmin)), df.Rs_nasa, df.U2_nasa, rso, z)
    return cor


S = {}   # name -> (frame, metadata)

# 1 Al-Nashabiyah electronic station (all variables measured; wind at 10 m)
e = pd.read_csv(os.path.join(C.PROCESSED, 'nashabiyah_daily_corrected.csv'), index_col=0, parse_dates=True)
e['flag_rs'] = e.flag_rs.fillna('')
st = pd.DataFrame({'Tmax': e.tmax, 'Tmin': e.tmin, 'Tdew': tdew_from_ea(ea_from_rh(e.tmax, e.tmin, e.rhmax, e.rhmin)),
                   'Rs': e.rs_mj.where(e.flag_rs.isin(['', 'slightly low'])), 'U2': wind_to_2m(e.u10, C.WIND_HEIGHT)})
S['Nashabiyah'] = (build('Nashabiyah', C.LAT, C.ELEV, st, io.read_power_nashabiyah_recent(), 'full'),
                   dict(source='GCSAR electronic station (logger), QC in docs/station_qc_ar.md', lat=C.LAT, lon=C.LON, elev=C.ELEV,
                        anemometer='10 m, converted to 2 m (FAO-56 Eq.47, ×0.748)', rs='measured pyranometer (W/m² → MJ)',
                        et0_st='FAO-56 PM from station Tmax, Tmin, ea (Eq.17 from RHmax/RHmin), Rs, u2'))
# 2 Damascus airport (Met Directorate T/RH/sunshine + GSOD wind)
ap = io.read_airport()
ap = ap[(ap.tmin <= ap.tmax) & (ap.rhmin <= ap.rhmax)]
Ra, N = extraterrestrial_radiation(ap.index.dayofyear.values, 33.4115)
sun = ap.sun_h.where(ap.sun_h <= N + 0.3)
st = pd.DataFrame({'Tmax': ap.tmax, 'Tmin': ap.tmin, 'Tdew': tdew_from_ea(ea_from_rh(ap.tmax, ap.tmin, ap.rhmax, ap.rhmin)),
                   'Rs': angstrom(sun, N, Ra)}).join(wind_to_2m(read_gsod('40080099999').u10, 10).rename('U2'))
S['Damascus_airport'] = (build('Damascus_airport', 33.4115, 616, st, io.read_power('power_airport_2000_2017.csv'), 'full'),
                         dict(source='Met Directorate (T, RH, sunshine) + NOAA GSOD 40080 (wind)', lat=33.4115, lon=36.5156, elev=616,
                              anemometer='GSOD mean wind, 10 m assumed (WMO standard), converted to 2 m (×0.748)',
                              rs='Angstrom from sunshine (a=0.25, b=0.50)', et0_st='FAO-56 PM, all inputs from the station'))
# 3 GSOD sites with homogeneous wind (Rs not measured -> ET0_st uses NASA Rs)
for sid, name, lat, lon, z, fn, from_year in (
        ('17260099999', 'Gaziantep_TR', 36.947, 37.479, 706, 'power_gsod_036d95N_037d48E.csv', None),
        ('17262099999', 'Kilis_TR', 36.717, 37.117, 638, 'power_gsod_036d72N_037d12E.csv', None),
        ('40265099999', 'Mafraq_JO', 32.356, 36.259, 683, 'power_gsod_032d37N_036d25E.csv', None),
        ('40007099999', 'Aleppo', 36.181, 37.224, 389, 'power_aleppo_1981_2026.csv', 1999)):
    g = read_gsod(sid)
    u = wind_to_2m(g.u10.where((g.u10 >= 0) & (g.u10 <= 25)), 10)
    if from_year:
        u = u[u.index.year >= from_year]
    st = pd.DataFrame({'Tmax': g.tmax, 'Tmin': g.tmin, 'Tdew': g.tdew}).join(u.rename('U2'))
    S[name] = (build(name, lat, z, st, io.read_power(fn), 'nasa_rs'),
               dict(source=f'NOAA GSOD {sid[:5]}', lat=lat, lon=lon, elev=z,
                    anemometer='GSOD mean wind, 10 m assumed, converted to 2 m (×0.748)' + (f'; only {from_year}+ (homogeneous part)' if from_year else '; homogeneous series'),
                    rs='not measured', et0_st='FAO-56 PM from station T, Tdew, u2 with NASA Rs (Rs not measured) — wind+T+humidity component only'))
# 4 Met Directorate stations (T, RH; Latakia also sunshine)
met = P.read_met_multi()
lx = pd.read_excel(os.path.join(P.P2, 'met_directorate', 'latakia_daily_2000_2016.xlsx'), sheet_name='العناصر المناخية-يومي')
lx.index = pd.to_datetime(lx.iloc[:, 1].astype(str).str.strip(), format='%d/%m/%Y', errors='coerce')
lsun = pd.to_numeric(lx.iloc[:, 8], errors='coerce')
lsun = lsun[lsun.index.notna() & ~lsun.index.duplicated()]
for code, fn in (('HOMS0055', 'power_homs_1995_2026.csv'), ('LATA0440', 'power_latakia_1995_2026.csv'),
                 ('QUNE0076', 'power_quneitra_1995_2026.csv'), ('TART0050', 'power_tartous_1995_2026.csv')):
    i = P.MET_STATIONS[code]
    m = met.loc[code]
    m = m[~((m.rhmin > m.rhmax) | (m.rhmin < 1) | (m.rhmax > 100))]
    st = pd.DataFrame({'Tmax': m.tmax, 'Tmin': m.tmin, 'Tdew': tdew_from_ea(ea_from_rh(m.tmax, m.tmin, m.rhmax, m.rhmin))})
    rs_note = 'not measured'
    if code == 'LATA0440':
        Ra, N = extraterrestrial_radiation(lsun.index.dayofyear.values, i['lat'])
        st = st.join(pd.Series(angstrom(lsun.where(lsun <= N + 0.3).values, N, Ra), index=lsun.index, name='Rs'))
        rs_note = 'Angstrom from sunshine 2000-2016 (a=0.25, b=0.50)'
    S[i['name']] = (build(i['name'], i['lat'], i['elev'], st, io.read_power(fn), None),
                    dict(source=f'Met Directorate {code}', lat=i['lat'], lon=i['lon'], elev=i['elev'],
                         anemometer='no wind speed in the file', rs=rs_note, et0_st='not computed (no wind)'))
# 5 other GSOD stations: temperature and dew point only (their wind series are inhomogeneous)
for sid, name, lat, lon, z, fn in (
        ('40061099999', 'Palmyra', 34.557, 38.317, 403, 'power_gsod_034d56N_038d32E.csv'),
        ('40045099999', 'Deir_ez-Zor', 35.285, 40.176, 213, 'power_gsod_035d28N_040d18E.csv'),
        ('40072099999', 'Abu_Kamal', 34.417, 40.917, 182, 'power_gsod_034d42N_040d92E.csv'),
        ('40039099999', 'Raqqa', 35.933, 39.017, 246, 'power_gsod_035d93N_039d02E.csv'),
        ('40016099999', 'Hasakah', 36.5, 40.75, 308, 'power_gsod_036d50N_040d75E.csv'),
        ('40001099999', 'Qamishli', 37.021, 41.191, 451, 'power_gsod_037d02N_041d19E.csv'),
        ('40030099999', 'Hama', 35.117, 36.75, 303, 'power_hama_cell_035d13N_036d66E.csv'),
        ('40642099999', 'Rutbah_IQ', 33.033, 40.283, 615, 'power_gsod_033d03N_040d28E.csv'),
        ('17270099999', 'Sanliurfa_TR', 37.133, 38.767, 549, 'power_gsod_037d13N_038d77E.csv'),
        ('40255099999', 'Irbid_JO', 32.55, 35.85, 619, 'power_gsod_032d55N_035d85E.csv'),
        ('40260099999', 'Prince_Hasan_JO', 32.161, 37.149, 677, 'power_gsod_032d16N_037d15E.csv'),
        ('40250099999', 'H4_Ruwaished_JO', 32.539, 38.195, 686, 'power_gsod_032d54N_038d20E.csv')):
    g = read_gsod(sid)
    st = pd.DataFrame({'Tmax': g.tmax, 'Tmin': g.tmin, 'Tdew': g.tdew})
    S[name] = (build(name, lat, z, st, io.read_power(fn), None),
               dict(source=f'NOAA GSOD {sid[:5]}', lat=lat, lon=lon, elev=z,
                    anemometer='GSOD wind not used: inhomogeneous series (step changes, implausible calm)', rs='not measured',
                    et0_st='not computed (no reliable wind)'))

# ---------------------------------------------------------------- outputs
cols = ['Tmax_st', 'Tmax_nasa', 'Tmin_st', 'Tmin_nasa', 'Tdew_st', 'Tdew_nasa', 'Rs_st', 'Rs_nasa', 'U2_st', 'U2_nasa', 'ET0_st', 'ET0_nasa']
mraw, mcor, mmon, meta = [], [], [], []
for name, (df, md) in S.items():
    df[cols].round(4).to_csv(os.path.join(OUT, 'pairs', f'{name}.csv'), date_format='%Y-%m-%d')
    cor = loyo_correct(df, md['lat'], md['elev'])
    for v in V:
        o = df[f'{v}_st']
        if o.notna().sum() < 30:
            continue
        mraw.append({'site': name, 'variable': v, **agreement(o, df[f'{v}_nasa'])})
        if v == 'ET0' or cor[f'{v}_corrected'].any():
            mcor.append({'site': name, 'variable': v, **agreement(o, cor[v])})
            ok = o.notna() & cor[v].notna()
            res = (cor[v] - o)[ok]
            mon = np.sqrt((res ** 2).groupby(res.index.month).mean())
            cnt = res.groupby(res.index.month).size()
            for mth in range(1, 13):
                mmon.append({'site': name, 'variable': v, 'month': mth, 'n': int(cnt.get(mth, 0)), 'RMSE': mon.get(mth, np.nan)})
    if cor.ET0_TRH_st.notna().sum() >= 30:
        o = cor.ET0_TRH_st
        mcor.append({'site': name, 'variable': 'ET0_TRH', **agreement(o, cor.ET0_TRH)})
        res = (cor.ET0_TRH - o).dropna()
        mon, cnt = np.sqrt((res ** 2).groupby(res.index.month).mean()), res.groupby(res.index.month).size()
        for mth in range(1, 13):
            mmon.append({'site': name, 'variable': 'ET0_TRH', 'month': mth, 'n': int(cnt.get(mth, 0)), 'RMSE': mon.get(mth, np.nan)})
    la, lo = round(0.5 * np.floor(md['lat'] / 0.5 + 0.5), 4), round(0.625 * np.floor(md['lon'] / 0.625 + 0.5), 4)
    row = {'site': name, **{k: md[k] for k in ('source', 'lat', 'lon', 'elev')}, 'nasa_cell_centre': f'{la}, {lo}',
           'first_date': df.index.min().date(), 'last_date': df.index.max().date(), 'n_rows': len(df)}
    for v in V:
        row[f'n_{v}_pairs'] = int((df[f'{v}_st'].notna() & df[f'{v}_nasa'].notna()).sum())
        row[f'n_{v}_missing'] = len(df) - row[f'n_{v}_pairs']
    row.update(anemometer=md['anemometer'], rs_source=md['rs'], et0_station=md['et0_st'])
    meta.append(row)

pd.DataFrame(mraw).to_csv(os.path.join(OUT, 'metrics_raw.csv'), index=False, float_format='%.6f')
pd.DataFrame(mcor).to_csv(os.path.join(OUT, 'metrics_corrected_loyo.csv'), index=False, float_format='%.6f')
MM = pd.DataFrame(mmon)
MM.to_csv(os.path.join(OUT, 'monthly_rmse_corrected.csv'), index=False, float_format='%.6f')
pd.DataFrame(meta).to_csv(os.path.join(OUT, 'sites_metadata.csv'), index=False)
shutil.copy(os.path.join(os.path.dirname(__file__), '..', 'src', 'nashpower', 'stat_metrics.py'), os.path.join(OUT, 'stat_metrics.py'))

pd.set_option('display.width', 250)
R = pd.DataFrame(mraw)
print(R[R.site.isin(['Nashabiyah', 'Damascus_airport'])][['site', 'variable', 'n', 'MBE', 'RMSE', 'nRMSE_mean_%', 'R2', 'slope', 'intercept', 'NSE', 'd', 'KGE']].round(3).to_string(index=False))
print(pd.DataFrame(meta)[['site', 'first_date', 'last_date', 'n_rows', 'n_Tmax_pairs', 'n_U2_pairs', 'n_ET0_pairs']].to_string(index=False))
print(MM[(MM.site == 'Nashabiyah') & (MM.variable == 'ET0')].round(3).to_string(index=False))
