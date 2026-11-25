"""Partial logger-download days: workbook values are dropped when the hourly record has 1-23 hours."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower.station import VALUE_COLS, drop_partial_logger_days, logger_hours   # noqa: E402


def _hourly(days=3):
    idx = pd.date_range('2025-06-01 01:00', periods=24 * days, freq='h')   # stamps 01..24
    return pd.DataFrame({'T': 20.0, 'Rs': 250.0, 'P': 0.0}, index=idx)


def _workbook(days):
    M = pd.DataFrame({c: 1.0 for c in VALUE_COLS}, index=pd.to_datetime(days))
    M['source'] = 'workbook'
    return M


def test_logger_hours_counts_distinct_valid_stamps():
    H = _hourly()
    H = H.drop(H.loc['2025-06-02 01:00':'2025-06-02 20:00'].index)            # 2025-06-02 keeps 4 hours
    H.loc['2025-06-03 05:00', :] = np.nan                                     # empty row is not an hour
    n = logger_hours(H, {})
    assert n[pd.Timestamp('2025-06-01')] == 24
    assert n[pd.Timestamp('2025-06-02')] == 4
    assert n[pd.Timestamp('2025-06-03')] == 23


def test_workbook_dropped_only_on_partial_days():
    H = _hourly()
    H = H.drop(H.loc['2025-06-02 01:00':'2025-06-02 20:00'].index)
    M = drop_partial_logger_days(_workbook(['2025-06-01', '2025-06-02', '2025-06-10']), logger_hours(H, {}))
    assert M.loc['2025-06-01', VALUE_COLS].notna().all()                       # full logger day: kept
    assert M.loc['2025-06-02', VALUE_COLS].isna().all()                        # partial: dropped
    assert M.loc['2025-06-02', 'source'] == 'workbook dropped: partial logger day'
    assert M.loc['2025-06-10', VALUE_COLS].notna().all()                       # no logger at all: kept


def test_clock_offset_moves_hours_to_the_true_day():
    H = _hourly(days=1)                                                        # 24 stamps of 2025-06-01
    n = logger_hours(H, {'2025-06': 2})                                        # logger 2 h fast
    assert n[pd.Timestamp('2025-06-01')] == 22 and n[pd.Timestamp('2025-05-31')] == 2
