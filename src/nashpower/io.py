"""Readers for every data source used in Phase 1."""
import glob
import os
import re

import numpy as np
import pandas as pd

from .config import RAW

# LSI-LASTEM/NESA logger sensor and elaboration codes found in the export files.
SENSOR = {1: 'T', 2: 'RH', 3: 'Rs', 4: 'Wd', 9: 'U', 10: 'P', 44: 'SUN', 108: 'Vb1', 158: 'Vb2'}
ELAB = {1: '', 2: '', 3: 'min', 4: 'max', 7: ''}   # 2=mean, 3=min, 4=max, 7=accumulated
HOURLY_COLS = ['T', 'Tmin', 'Tmax', 'RH', 'RHmin', 'RHmax', 'Rs', 'Rsmin', 'Rsmax',
               'Wd', 'U', 'Umin', 'Umax', 'P', 'SUN', 'Vb1', 'Vb2']


# ---------------------------------------------------------------- logger (raw)
def _parse_record(line):
    """One logger record: S,elab,HH,MM,SS,DD,MM,YYYY,(sensor,elab,value)*,#"""
    t = re.split('[,;]', line.strip().rstrip('#').strip(',;'))
    if not t or t[0] != 'S':
        return None
    try:
        hh, mi, ss, dd, mo, yy = map(int, t[2:8])
        rec = {'elab': int(t[1]), 'ts': pd.Timestamp(yy, mo, dd, hh, mi, ss)}
    except (ValueError, IndexError):
        return None
    v = t[8:]
    for i in range(0, len(v) - 2, 3):
        try:
            s, e, val = int(v[i]), int(v[i + 1]), float(v[i + 2])
        except ValueError:
            continue
        rec[SENSOR.get(s, f's{s}') + ELAB.get(e, f'_e{e}')] = val
    return rec


def read_logger_csv(folder=None):
    """All raw logger CSV/TXT exports -> dict {elaboration: DataFrame indexed by logger timestamp}.

    Elaboration 1/3/8 = hourly, 2 = daily (and 10-min rain in early 2024), 4 = 6-hourly rain.
    Timestamps mark the END of each interval, in the logger's own clock.
    """
    folder = folder or os.path.join(RAW, 'station_electronic', 'logger_csv')
    recs = []
    for f in sorted(glob.glob(os.path.join(folder, '*'))):
        with open(f, encoding='latin-1') as fh:
            recs += [r for r in (_parse_record(l) for l in fh) if r]
    df = pd.DataFrame(recs)
    out = {}
    for e, g in df.groupby('elab'):
        out[e] = g.drop(columns='elab').drop_duplicates('ts').set_index('ts').sort_index()
    return out


def read_logger_xls(path):
    """Excel exports of the logger software (sheets 000001..000008)."""
    names = ['date', 'time'] + HOURLY_COLS[:3] + ['RH', 'RHmin', 'RHmax', 'Rs', 'Rsmin', 'Rsmax',
                                                  'Wd', 'Wdmin', 'Wdmax', 'U', 'Umin', 'Umax', 'P', 'SUN', 'Vb1', 'Vb2']
    out = {}
    x = pd.ExcelFile(path, engine='xlrd')
    for s in x.sheet_names:
        df = x.parse(s, header=None)
        first = next(i for i in range(len(df)) if pd.notna(pd.to_datetime(df.iloc[i, 0], errors='coerce')))
        df = df.iloc[first:].copy()
        if df.shape[1] == 42:   # sheet 000001 has spacer columns
            df = df.iloc[:, [0, 1, 2, 3, 4, 6, 7, 8, 14, 15, 16, 22, 23, 24, 32, 33, 34, 37, 39, 40, 41]]
        if df.shape[1] != 21:
            continue
        df.columns = names
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        df = df.dropna(subset=['date']).set_index('date')
        df = df.drop(columns=['time']).apply(pd.to_numeric, errors='coerce')
        out[s] = df[~df.index.duplicated()]
    return out


def _is_date_str(v):
    return isinstance(v, str) and re.match(r'^\s*\d{4}-\d{2}-\d{2}', v) is not None


def read_logger_all():
    """Merged hourly series and daily-sheet series from every raw logger source."""
    csv = read_logger_csv()
    hourly = [csv[e][csv[e].index.minute == 0] for e in (3, 1, 8) if e in csv]
    daily = [csv[2][csv[2]['T'].notna() & (csv[2].index.hour == 0)]] if 2 in csv else []
    for f in sorted(glob.glob(os.path.join(RAW, 'station_electronic', 'logger_xls', '*.xls'))):
        x = read_logger_xls(f)
        if '000003' in x:
            hourly.append(x['000003'])
        if '000002' in x:
            daily.append(x['000002'])
    H = hourly[0]
    for h in hourly[1:]:
        H = H.combine_first(h)
    Dd = daily[0]
    for d in daily[1:]:
        Dd = Dd.combine_first(d)
    keep = [c for c in HOURLY_COLS if c in H]
    return H[keep].sort_index(), Dd[[c for c in HOURLY_COLS if c in Dd]].sort_index()


# ---------------------------------------------------------------- compiled station files
def read_master():
    """The station's compiled daily workbook (Jan 2024 - Apr 2026)."""
    p = os.path.join(RAW, 'station_electronic', 'compiled', 'master_2024-01_2026-04.xlsx')
    d = pd.read_excel(p, header=None, skiprows=3).iloc[:, :12]
    d.columns = ['date', 'tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_w', 'sun_h', '_rsmj', '_rhm', 'eto_file', 'rain']
    d['date'] = pd.to_datetime(d['date'], errors='coerce')
    d = d.dropna(subset=['date']).set_index('date').drop(columns=['_rsmj', '_rhm']).apply(pd.to_numeric, errors='coerce')
    d.loc[d.rain == 999, 'rain'] = np.nan
    return d


def read_monthly_2026():
    """Aug-Sep 2026 monthly files (computed from hourly by station staff)."""
    out = []
    for m in ('2026-08', '2026-09'):
        d = pd.read_excel(os.path.join(RAW, 'station_electronic', 'compiled', f'{m}.xlsx'), header=None, skiprows=4).iloc[:, :13]
        d.columns = ['date', 'tmin', 'tmax', 'tmean', 'rhmin', 'rhmax', 'rhmean', 'rs_w', 'rs_mj', 'sun_h', 'u10', 'rain', 'eto_file']
        d['date'] = pd.to_datetime(d['date'], errors='coerce')
        out.append(d.dropna(subset=['date']).set_index('date').apply(pd.to_numeric, errors='coerce'))
    return pd.concat(out)


def read_manual_station():
    """GCSAR manual station sheets (one sheet per year): mean T, RHmin, RHmean, sunshine, u2, rain, evaporation."""
    return read_gcsar_station(os.path.join(RAW, 'station_manual_2002_2008', 'nashabiyah_manual_2002_2008.xls'))


def read_gcsar_station(path):
    cols = ['date', 'tmean', 'rhmin', 'rhmean', 'sun_h', 'u2', 'rain', 'rain_eff', 'ev_blaney', 'ev_ivanov', 'ev_penman', 'ev_panA']
    x = pd.ExcelFile(path, engine='xlrd')
    parts = []
    for s in x.sheet_names:
        if not str(s).strip().isdigit():
            continue
        d = x.parse(s, header=None, skiprows=3)
        if d.shape[1] < 12:
            continue
        d = d.iloc[:, :12]
        d.columns = cols
        d['date'] = pd.to_datetime(d['date'], errors='coerce')
        parts.append(d.dropna(subset=['date']))
    d = pd.concat(parts).drop_duplicates('date').set_index('date').sort_index()
    return d.apply(pd.to_numeric, errors='coerce')


def read_airport():
    p = os.path.join(RAW, 'airport_damascus', 'damascus_airport_2000_2017.xlsx')
    parts = []
    for _, v in pd.read_excel(p, sheet_name=None, header=0).items():
        v = v.iloc[:, :8].copy()
        v.columns = ['station', 'date', 'rhmin', 'rhmax', 'tmin', 'tmax', 'rain', 'sun_h']
        v['date'] = pd.to_datetime(v['date'].astype(str).str.strip(), format='%d/%m/%Y', errors='coerce')
        parts.append(v)
    d = pd.concat(parts).dropna(subset=['date']).drop_duplicates('date').set_index('date').sort_index()
    d = d.drop(columns='station').apply(pd.to_numeric, errors='coerce')
    d.loc[d.sun_h > 15, 'sun_h'] = np.nan
    return d


def read_power(name):
    """NASA POWER daily CSV (header skipped, -999 -> NaN)."""
    p = os.path.join(RAW, 'nasa_power', name)
    with open(p) as fh:
        skip = next(i for i, l in enumerate(fh) if l.startswith('-END HEADER-')) + 1
    d = pd.read_csv(p, skiprows=skip)
    d.index = pd.to_datetime(d.YEAR.astype(str), format='%Y') + pd.to_timedelta(d.DOY - 1, unit='D')
    return d.drop(columns=['YEAR', 'DOY']).replace(-999, np.nan)


def read_power_nashabiyah_recent():
    a = read_power('power_nashabiyah_2024-01_2026-04.csv')
    b = read_power('power_nashabiyah_2026-01_2026-09.csv')
    return b.combine_first(a)
