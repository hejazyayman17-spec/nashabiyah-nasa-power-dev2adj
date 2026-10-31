"""GHCN-Daily .dly reader (fixed width: ID 11, YEAR 4, MONTH 2, ELEMENT 4, then 31 x (VALUE 5, MFLAG, QFLAG, SFLAG)).
Temperatures in tenths of degC, PRCP in tenths of mm, -9999 missing; values with a QFLAG are set to NaN."""
import numpy as np
import pandas as pd


def read_dly(path):
    rec = {}
    for line in open(path):
        y, m, el = int(line[11:15]), int(line[15:17]), line[17:21]
        for d in range(31):
            p = 21 + d * 8
            v, q = int(line[p:p + 5]), line[p + 6]
            if v == -9999 or q.strip():
                continue
            try:
                rec[(pd.Timestamp(y, m, d + 1), el)] = v / 10.0
            except ValueError:
                pass
    s = pd.Series(rec)
    out = s.unstack()
    out.index.name = 'date'
    out.columns = [c.lower() for c in out.columns]
    return out.sort_index()
