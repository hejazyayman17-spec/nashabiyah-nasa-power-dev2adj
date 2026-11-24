"""Regression tests for the sample-pairing and date-shift fixes (see docs/fix_comparison_ar.md)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C                                   # noqa: E402
from nashpower.correction import paired_ratio, wind_factor_loyo     # noqa: E402
from nashpower.station import fix_master                            # noqa: E402


def test_paired_ratio_ignores_unpaired_days():
    idx = pd.date_range('2020-01-01', periods=4, freq='D')
    ground = pd.Series([1.0, np.nan, 1.0, 1.0], idx)
    nasa = pd.Series([2.0, 100.0, 2.0, 2.0], idx)       # day 2 has no station value
    assert paired_ratio(ground, nasa).loc[1] == 0.5    # unpaired mean would give 3 / 106


def test_wind_loyo_requires_both_series():
    idx = pd.date_range('2020-01-01', '2021-12-31', freq='D')
    s = pd.Series(1.0, idx)
    n = pd.Series(2.0, idx)
    n.iloc[::3] = np.nan                                # NASA gaps must not bias the ratio
    s.iloc[::3] = 50.0
    _, k_all = wind_factor_loyo(s, n)
    assert np.allclose(k_all.values, 0.5)


def _master(days):
    idx = pd.date_range(*days, freq='D')
    x = np.arange(len(idx), dtype=float)
    return pd.DataFrame({c: x + i * 1000 for i, c in
                         enumerate(['tmax', 'tmin', 'rhmax', 'rhmin', 'u10', 'rs_w', 'sun_h', 'rain'])}, idx)


def test_fix_master_shift_is_deterministic_and_shifted_value_wins():
    a, _ = C.SHIFTED_PERIOD
    M = _master((pd.Timestamp(a) - pd.Timedelta(days=5), pd.Timestamp(a) + pd.Timedelta(days=5)))
    F = fix_master(M)
    day_before = pd.Timestamp(a) - pd.Timedelta(days=1)
    assert F.loc[day_before, 'tmax'] == M.loc[pd.Timestamp(a), 'tmax']   # value labelled a -> a-1
    assert not F.index.duplicated().any()


def test_radiation_shift_starts_later():
    M = _master(('2025-03-25', '2025-05-10'))
    F = fix_master(M)
    apr = pd.Timestamp('2025-04-15')
    assert F.loc[apr, 'rs_w'] == M.loc[apr, 'rs_w']                          # true date kept
    assert F.loc[apr, 'tmax'] == M.loc[apr + pd.Timedelta(days=1), 'tmax']   # T shifted
    may = pd.Timestamp('2025-05-05')
    assert F.loc[may, 'rs_w'] == M.loc[may + pd.Timedelta(days=1), 'rs_w']   # shifted from May
