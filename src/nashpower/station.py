"""Rebuild a quality-controlled daily series for the Al-Nashabiyah electronic station.

Priority: (1) days computed directly from raw hourly logger data, after correcting the logger
clock; (2) the compiled workbook with every diagnosed error fixed or removed; (3) the station's
Aug-Sep 2026 monthly files.
"""
import numpy as np
import pandas as pd

from . import config as C
from .fao56 import extraterrestrial_radiation


def solar_noon_local(month_period, lon=C.LON, utc_offset=3):
    """Expected local clock time of solar noon (equation of time, Spencer approximation)."""
    d = pd.Timestamp(str(month_period) + '-15')
    B = 2 * np.pi * (d.dayofyear - 81) / 364
    eot = 9.87 * np.sin(2 * B) - 7.53 * np.cos(B) - 1.5 * np.sin(B)    # minutes
    return 12 + (utc_offset * 15 - lon) * 4 / 60 - eot / 60


def logger_clock_offset(H, threshold=30):
    """Monthly logger clock error (h): median midpoint of daylight hours minus expected solar noon."""
    H = H.copy()
    H['hr'] = H.index.hour
    rows = {}
    for m, x in H.groupby(H.index.to_period('M')):
        mids = []
        for _, v in x.groupby(x.index.normalize()):
            on = v[v.Rs > threshold]
            if len(on) > 3:
                mids.append(((on.hr.min() - 1) + on.hr.max()) / 2)   # stamps mark end of hour
        if len(mids) >= 5:
            rows[str(m)] = np.median(mids) - solar_noon_local(m)
    return pd.Series(rows, name='clock_offset_h')


HOURLY_AGG = {'tmax': ('Tmax', 'max'), 'tmin': ('Tmin', 'min'), 'rhmax': ('RHmax', 'max'), 'rhmin': ('RHmin', 'min'),
              'u10': ('U', 'mean'), 'rs_w': ('Rs', 'mean'), 'sun_min': ('SUN', 'sum'), 'rain': ('P', 'sum')}


def _true_stamps(H, offsets):
    """Clock-corrected start time of each hourly record (stamps 01..24 -> hours 00..23 of the true day)."""
    off = H.index.to_period('M').astype(str).map(lambda m: int(round(offsets.get(m, 0)))).astype(int)
    return H.index - pd.to_timedelta(off.values + 1, unit='h')


def logger_hours(H, offsets):
    """Distinct hourly stamps per true calendar day that have at least one valid value."""
    stamp = _true_stamps(H, offsets)
    valid = H.notna().any(axis=1).values
    return pd.Series(stamp.hour[valid]).groupby(stamp.normalize()[valid]).nunique().astype(int)


def drop_partial_logger_days(M, hours):
    """Remove workbook values on days whose hourly logger record is partial (download days).

    On those days the logger holds 1-23 hours and the workbook value is an aggregate of the same
    partial day, so sums and means (Rs, sunshine, rain, wind) and the extremes are biased.
    """
    lo, hi = C.PARTIAL_LOGGER_HOURS
    days = hours.index[(hours >= lo) & (hours <= hi)]
    M = M.copy()
    m = M.index.isin(days)
    M.loc[m, [c for c in VALUE_COLS if c in M]] = np.nan
    M.loc[m, 'source'] = 'workbook dropped: partial logger day'
    return M


def daily_from_hourly(H, offsets, hours_required=24):
    """True-calendar-day aggregates from hourly logger data (clock corrected, stamps 01..24).

    A daily value is kept only when the day has `hours_required` distinct hourly stamps with a valid
    value for that variable. Counting rows (size) would accept duplicated stamps or empty rows, and
    23 hours bias the sums (rain, sunshine) and the 24-h mean of Rs (a missing daylight hour lowers
    it, a missing night hour raises it by 24/23).
    """
    stamp = _true_stamps(H, offsets)
    day = stamp.normalize()
    hour = pd.Series(stamp.hour, index=H.index)
    g = H.groupby(day)
    D = g.agg(**{k: v for k, v in HOURLY_AGG.items()})
    for k, (col, _) in HOURLY_AGG.items():
        n_valid = hour[H[col].notna()].groupby(day[H[col].notna()]).nunique().reindex(D.index).fillna(0)
        D.loc[n_valid < hours_required, k] = np.nan
    D = D.dropna(how='all')
    D['sun_h'] = D.pop('sun_min') / 60
    return D


def fix_master(M):
    """Apply every diagnosed correction to the compiled workbook.

    Date shift: a value labelled D inside SHIFTED_PERIOD belongs to D-1. The radiation columns
    (Rs, sunshine) are shifted only from RADIATION_SHIFTED_FROM. When a shifted value lands on a day
    that already has an unshifted record (the day before the shifted block), the shifted value wins:
    the record labelled with the first shifted date is the one measured on that day. The merge uses a
    stable sort so the result does not depend on the sorting algorithm.
    """
    M = M[['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_w', 'sun_h', 'rain']].copy()
    a, b = C.SHIFTED_PERIOD
    in_block = lambda idx, start: (idx >= pd.Timestamp(start)) & (idx <= pd.Timestamp(b))   # noqa: E731

    def shift_cols(X, cols, start):
        m = in_block(X.index, start)
        keep = X.loc[~m, cols]
        moved = X.loc[m, cols].shift(-1, freq='D')          # value labelled D belongs to D-1
        Y = pd.concat([keep, moved]).sort_index(kind='stable')
        return Y[~Y.index.duplicated(keep='last')]           # shifted (appended last) wins

    rad = [c for c in C.RADIATION_COLS if c in M]
    other = [c for c in M.columns if c not in rad]
    M = pd.concat([shift_cols(M, other, a), shift_cols(M, rad, C.RADIATION_SHIFTED_FROM)], axis=1)[M.columns]
    day0 = pd.Timestamp(a) - pd.Timedelta(days=1)
    rad0 = pd.Timestamp(C.RADIATION_SHIFTED_FROM) - pd.Timedelta(days=1)
    M['source'] = 'workbook'
    M.loc[(M.index >= day0) & (M.index < pd.Timestamp(b)), 'source'] = 'workbook, date shifted -1 d'
    M.loc[(M.index >= day0) & (M.index < rad0), 'source'] = 'workbook, date shifted -1 d except Rs/sunshine'
    months = M.index.to_period('M').astype(str)
    M.loc[months.isin(C.BAD_WIND_MONTHS), 'u10'] = np.nan
    M.loc[(M.index >= C.FAKE_SUNSHINE[0]) & (M.index <= C.FAKE_SUNSHINE[1]), 'sun_h'] = np.nan
    M.loc[M.index < C.RAIN_GAUGE_OK_FROM, 'rain'] = np.nan
    return M


VALUE_COLS = ['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_w', 'sun_h', 'rain']


def merge_sources(layers):
    """Fill each value from the first layer that has it and label the row with every layer used.

    `combine_first` alone keeps the source label of the first layer even when some values of that day
    were filled from a lower-priority layer. Here the label lists all contributing layers in priority
    order, and `source_cols` names the variables taken from the secondary layers.
    """
    idx = layers[0].index
    for L in layers[1:]:
        idx = idx.union(L.index)
    out = pd.DataFrame(index=idx, columns=VALUE_COLS, dtype=float)
    prov = pd.DataFrame(index=idx, columns=VALUE_COLS, dtype=object)
    for L in layers:
        L = L.reindex(idx)
        for c in VALUE_COLS:
            if c not in L:
                continue
            fill = out[c].isna() & L[c].notna()
            out.loc[fill, c] = L.loc[fill, c]
            prov.loc[fill, c] = L.loc[fill, 'source']
    first = pd.Series(np.nan, index=idx, dtype=object)
    for L in layers:                                   # label of rows without any value
        first = first.fillna(L['source'].reindex(idx))
    src, detail = [], []
    for t, row in prov.iterrows():
        used = list(dict.fromkeys(v for v in row.values if isinstance(v, str)))
        src.append(' + '.join(used) if used else first[t])
        detail.append('; '.join(f"{c} from {v}" for c, v in row.items() if isinstance(v, str) and len(used) > 1 and v != used[0]))
    out['source'] = src
    out['source_cols'] = detail
    return out


def build_series(H, master, monthly2026):
    offsets = logger_clock_offset(H)
    raw = daily_from_hourly(H, offsets.to_dict())
    raw.loc[raw.index < C.RAIN_GAUGE_OK_FROM, 'rain'] = np.nan
    raw['source'] = 'raw logger (hourly)'
    hours = logger_hours(H, offsets.to_dict())
    fixed = drop_partial_logger_days(fix_master(master), hours)
    m26 = monthly2026[['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_w', 'sun_h', 'rain']].copy()
    m26['source'] = 'station monthly file 2026'
    out = merge_sources([raw, fixed, m26])
    out = out.loc['2024-01-01':]
    cols = ['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_w', 'sun_h']
    out.loc[out.index.isin(pd.to_datetime(C.BAD_DAYS)), cols] = np.nan
    _, N = extraterrestrial_radiation(out.index.dayofyear.values, C.LAT)
    out.loc[out.sun_h > N + 0.1, 'sun_h'] = np.nan
    out['rs_mj'] = out.rs_w * 0.0864                    # 24-h mean W/m2 -> MJ m-2 d-1
    out['flag_rs'] = out.index.to_period('M').astype(str).map(C.RS_LOW_MONTHS).fillna('')
    out['flag_wind'] = np.where(out.u10.isna(), 'removed', '')
    out['flag_rain'] = np.where(out.index < C.RAIN_GAUGE_OK_FROM, 'gauge faulty', '')
    out['logger_hours'] = hours.reindex(out.index).fillna(0).astype(int)
    return out, offsets
