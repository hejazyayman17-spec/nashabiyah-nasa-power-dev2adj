"""Regression tests for review items 3, 5 and 6 (see docs/fix_comparison_2_ar.md)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower.qc import rolling_median_days, rolling_median_source                        # noqa: E402
from nashpower.station import daily_from_hourly, merge_sources      # noqa: E402


# item 3 -------------------------------------------------------------------
def test_rolling_window_is_calendar_days_not_rows():
    # 12 days of 0 in January, a 200-day gap, then 30 days of 10
    idx = pd.date_range('2020-01-01', periods=12).append(pd.date_range('2020-08-01', periods=30))
    r = pd.Series([0.0] * 12 + [10.0] * 30, index=idx)
    med = rolling_median_days(r, days=31, min_periods=10)
    # a 31-day window never crosses the gap; a 31-row window takes January's median from August
    assert (med[:12] == 0).all() and (med[12:] == 10).all()
    row_med = r.rolling(31, center=True, min_periods=10).median()
    assert (row_med != med).any()


def test_sparse_days_still_get_a_reference_median():
    # dense June data in several years, plus isolated June days 2001 with one gross spike
    idx = pd.DatetimeIndex([])
    for y in (1998, 1999, 2000):
        idx = idx.append(pd.date_range(f'{y}-06-01', periods=30))
    iso = pd.DatetimeIndex(['2001-06-02', '2001-06-20', '2001-07-25'])
    r = pd.Series(0.0, index=idx.append(iso))
    r[pd.Timestamp('2001-06-02')] = 11.0
    med = rolling_median_days(r, days=31, min_periods=10)
    assert med[r.notna()].notna().all()                      # no day is left unchecked
    assert abs(r[pd.Timestamp('2001-06-02')] - med[pd.Timestamp('2001-06-02')]) > 8
    src = rolling_median_source(r)
    assert src[pd.Timestamp('2001-06-02')] == 'month climatology'
    assert src[pd.Timestamp('1999-06-15')] == '31D'


def test_wider_window_before_climatology():
    idx = pd.date_range('2020-01-01', periods=60, freq='4D')    # ~8 values per 31 days, ~23 per 91
    r = pd.Series(np.arange(60) * 0.01, index=idx)
    med = rolling_median_days(r)
    assert med.notna().all() and (rolling_median_source(r) == '91D').all()


def test_rolling_requires_datetime_index():
    try:
        rolling_median_days(pd.Series([1.0, 2.0]))
    except TypeError:
        return
    raise AssertionError('expected TypeError')


# item 5 -------------------------------------------------------------------
def _hourly(days=2):
    idx = pd.date_range('2025-06-01 01:00', periods=24 * days, freq='h')   # stamps 01..24
    n = len(idx)
    return pd.DataFrame({'T': 20.0, 'Tmax': 25.0, 'Tmin': 15.0, 'RHmax': 80.0, 'RHmin': 30.0, 'U': 2.0,
                         'Rs': 250.0, 'SUN': 30.0, 'P': 0.1}, index=idx).iloc[:n]


def test_full_day_kept():
    D = daily_from_hourly(_hourly(), {})
    assert len(D) == 2 and np.isclose(D.rain.iloc[0], 2.4) and np.isclose(D.sun_h.iloc[0], 12.0)


def test_day_with_23_hours_rejected():
    H = _hourly().drop(pd.Timestamp('2025-06-01 13:00'))
    D = daily_from_hourly(H, {})
    assert pd.Timestamp('2025-06-01') not in D.index
    assert pd.Timestamp('2025-06-02') in D.index


def test_duplicate_stamp_does_not_complete_a_day():
    H = _hourly()
    H = pd.concat([H.drop(pd.Timestamp('2025-06-01 13:00')), H.loc[['2025-06-01 12:00']]]).sort_index()
    D = daily_from_hourly(H, {})                      # 24 rows but only 23 distinct hours
    assert pd.Timestamp('2025-06-01') not in D.index


def test_missing_hour_of_one_variable_only_blanks_that_variable():
    H = _hourly()
    H.loc['2025-06-01 13:00', 'P'] = np.nan
    D = daily_from_hourly(H, {})
    d = D.loc['2025-06-01']
    assert np.isnan(d.rain) and d.tmax == 25.0 and np.isclose(d.rs_w, 250.0)


# item 6 -------------------------------------------------------------------
def test_source_label_lists_every_contributing_layer():
    idx = pd.date_range('2025-01-01', periods=3)
    cols = ['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_w', 'sun_h', 'rain']
    raw = pd.DataFrame(np.nan, index=idx[:2], columns=cols)
    raw['tmax'] = 20.0
    raw['source'] = 'raw'
    wb = pd.DataFrame(1.0, index=idx, columns=cols)
    wb['source'] = 'wb'
    out = merge_sources([raw, wb])
    assert out.loc[idx[0], 'tmax'] == 20.0 and out.loc[idx[0], 'tmin'] == 1.0
    assert out.loc[idx[0], 'source'] == 'raw + wb'
    assert 'tmin from wb' in out.loc[idx[0], 'source_cols']
    assert out.loc[idx[2], 'source'] == 'wb' and out.loc[idx[2], 'source_cols'] == ''
