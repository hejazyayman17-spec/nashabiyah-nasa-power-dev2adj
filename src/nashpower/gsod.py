"""NOAA Global Summary of the Day (GSOD) reader.

GSOD is built from SYNOP/METAR reports, day = 00-24 UTC (Syria is UTC+2/+3).
Raw units: temperature degF, wind knots, precipitation inches; missing 9999.9 / 999.9 / 99.99.
MAX/MIN flagged '*' = derived from the hourly reports (no explicit max/min group) -> less reliable.
PRCP attribute 'I' = no precipitation report (not zero) -> treated as missing.
Accepts one CSV from the NCEI data-service (many years) or several yearly access files.
"""
import glob
import os

import numpy as np
import pandas as pd

from . import config as C

GSOD_DIR = os.path.join(C.RAW, 'gsod')
KNOT = 0.514444


def _f2c(x):
    return (x - 32.0) * 5.0 / 9.0


def read_gsod(station_id, folder=GSOD_DIR):
    files = sorted(glob.glob(os.path.join(folder, f'*{station_id}*.csv')))
    if not files:
        raise FileNotFoundError(f'no GSOD file for {station_id} in {folder}')
    d = pd.concat([pd.read_csv(f, dtype=str) for f in files])
    d.columns = [c.strip().upper() for c in d.columns]
    d['DATE'] = pd.to_datetime(d['DATE'])
    d = d.drop_duplicates('DATE').set_index('DATE').sort_index()
    num = lambda c, miss: pd.to_numeric(d[c], errors='coerce').where(lambda v: v < miss)   # noqa: E731
    # unit guard: Syrian daily mean temperature ~17 degC (~63 degF); a median < 40 means the file is already metric
    metric = num('TEMP', 9999).median() < 40
    conv = (lambda x: x) if metric else _f2c                                               # noqa: E731
    out = pd.DataFrame(index=d.index)
    out['tmean'] = conv(num('TEMP', 9999))
    out['tdew'] = conv(num('DEWP', 9999))
    out['tmax'] = conv(num('MAX', 9999))
    out['tmin'] = conv(num('MIN', 9999))
    out['u10'] = num('WDSP', 999) * (1.0 if metric else KNOT)                    # mean wind, usually 10 m
    out['rain'] = num('PRCP', 99) * (1.0 if metric else 25.4)
    out['n_obs'] = pd.to_numeric(d['TEMP_ATTRIBUTES'], errors='coerce') if 'TEMP_ATTRIBUTES' in d else np.nan
    flag = lambda c: d.get(c, pd.Series('', index=d.index)).fillna('').str.strip()          # noqa: E731
    out['max_derived'] = flag('MAX_ATTRIBUTES').eq('*')
    out['min_derived'] = flag('MIN_ATTRIBUTES').eq('*')
    out.loc[flag('PRCP_ATTRIBUTES').eq('I'), 'rain'] = np.nan
    out.loc[out.tmin > out.tmax, ['tmax', 'tmin']] = np.nan
    meta = d.iloc[0][['NAME', 'LATITUDE', 'LONGITUDE', 'ELEVATION']].to_dict() if 'NAME' in d else {}
    out.attrs['meta'] = meta
    return out
