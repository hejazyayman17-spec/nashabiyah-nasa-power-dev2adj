"""Shared quality-control helpers."""
import numpy as np
import pandas as pd


def rolling_median_days(r, days=31, min_periods=10, wide_days=91):
    """Centred local median of `r` over calendar days (not rows), with fallbacks for sparse data.

    A row-count window (r.rolling(31)) stretches over more than 31 days wherever the series has
    gaps, so the reference median used by the spike filter can mix different seasons. A time-based
    window always covers the same span of the calendar, but in sparse periods it may hold fewer
    than `min_periods` values; returning NaN there would silently switch the spike filter off.
    Fallback order for such days:
      1. a wider centred window of `wide_days` days (same season);
      2. the median of the same calendar month over all years (seasonal climatology);
      3. the median of the whole series.
    Every day with a value therefore gets a reference median. Requires a DatetimeIndex.
    """
    if not isinstance(r.index, pd.DatetimeIndex):
        raise TypeError('rolling_median_days needs a DatetimeIndex')
    if not r.index.is_monotonic_increasing:
        r = r.sort_index()
    med = r.rolling(f'{days}D', center=True, min_periods=min_periods).median()
    need = r.notna() & med.isna()
    if need.any():
        wide = r.rolling(f'{wide_days}D', center=True, min_periods=min_periods).median()
        med = med.where(~need, wide)
        need = r.notna() & med.isna()
    if need.any():
        month = r.index.month
        g = r.groupby(month)
        clim = g.median().where(g.count() >= min_periods)
        med = med.where(~need, pd.Series(np.asarray(clim.reindex(month)), index=r.index))
        need = r.notna() & med.isna()
    if need.any():
        med = med.where(~need, r.median())
    return med


def rolling_median_source(r, days=31, min_periods=10, wide_days=91):
    """Which level of `rolling_median_days` supplied each day's reference (for reporting)."""
    if not r.index.is_monotonic_increasing:
        r = r.sort_index()
    out = pd.Series('', index=r.index, dtype=object)
    a = r.rolling(f'{days}D', center=True, min_periods=min_periods).median().notna()
    b = r.rolling(f'{wide_days}D', center=True, min_periods=min_periods).median().notna()
    g = r.groupby(r.index.month)
    okm = (g.count() >= min_periods).reindex(r.index.month).values
    v = r.notna()
    out[v & a] = f'{days}D'
    out[v & ~a & b] = f'{wide_days}D'
    out[v & ~a & ~b & okm] = 'month climatology'
    out[v & ~a & ~b & ~okm] = 'series median'
    return out
