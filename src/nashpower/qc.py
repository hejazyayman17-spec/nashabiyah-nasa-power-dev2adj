"""Shared quality-control helpers."""
import pandas as pd


def rolling_median_days(r, days=31, min_periods=10):
    """Centred rolling median over a window of `days` calendar days (not rows).

    A row-count window (r.rolling(31)) stretches over more than 31 days wherever the series has
    gaps, so the 'local' median used by the spike filter can mix different seasons. A time-based
    window always covers the same span of the calendar. Requires a sorted DatetimeIndex.
    """
    if not isinstance(r.index, pd.DatetimeIndex):
        raise TypeError('rolling_median_days needs a DatetimeIndex')
    if not r.index.is_monotonic_increasing:
        r = r.sort_index()
    return r.rolling(f'{days}D', center=True, min_periods=min_periods).median()
