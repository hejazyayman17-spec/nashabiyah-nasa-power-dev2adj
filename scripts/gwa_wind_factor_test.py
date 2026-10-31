"""Test: can the Global Wind Atlas (GWA v3, 250 m, 10 m height) predict the local wind factor
(station wind / NASA POWER wind) without a station?

Hypothesis: observed ratio  u2_station / WS2M_NASA  =  k * (GWA_site / GWA_cell_mean)
where GWA_cell_mean is the GWA mean over the NASA MERRA-2 cell (0.5 x 0.625 deg) containing the site
and k is a constant (NASA bias for an 'average' location of the cell). Both GWA terms are at 10 m,
so the height of the atlas cancels in the ratio.
Input: data/raw/gwa/*.tif (GWA country rasters, wind-speed 10 m: SYR, TUR).
"""
import glob
import os
import sys

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import from_bounds

ROOT = os.path.join(os.path.dirname(__file__), '..')
# observed ratios (homogeneous series only): station u2 / NASA WS2M, whole record
SITES = [  # name, lat, lon, observed ratio, source
    ('Al-Nashabiyah', 33.5097, 36.4831, 0.72, 'electronic station 2024-26 (LOYO a0)'),
    ('Damascus airport', 33.4115, 36.5156, 1.25, 'GSOD 2000-2017'),
    ('Gaziantep', 36.9472, 37.4787, 0.67, 'GSOD 1990-2025'),
    ('Kilis', 36.7167, 37.1167, 0.63, 'GSOD 2008-2025'),
]
rasters = [rasterio.open(f) for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'raw', 'gwa', '*.tif')))]
if not rasters:
    sys.exit('put the GWA GeoTIFFs in data/raw/gwa/')


def sample(lat, lon):
    for r in rasters:
        try:
            v = next(r.sample([(lon, lat)]))[0]
            if np.isfinite(v) and v > 0 and v != r.nodata:
                return float(v)
        except Exception:
            pass
    return np.nan


def cell_mean(lat, lon):
    la0, lo0 = round(lat / 0.5) * 0.5, round(lon / 0.625) * 0.625
    b = (lo0 - 0.3125, la0 - 0.25, lo0 + 0.3125, la0 + 0.25)
    vals = []
    for r in rasters:
        w = from_bounds(*b, transform=r.transform).round_offsets().round_lengths()
        a = r.read(1, window=w, boundless=True, fill_value=np.nan).astype(float)
        if r.nodata is not None:
            a[a == r.nodata] = np.nan
        vals.append(a[a > 0])
    v = np.concatenate(vals) if vals else np.array([])
    return float(np.nanmean(v)) if v.size else np.nan, (la0, lo0), int(v.size)


rows = []
for name, lat, lon, obs, src in SITES:
    site = sample(lat, lon)
    # 3x3 neighbourhood (~750 m) to soften the exact-pixel sensitivity
    near = np.nanmean([sample(lat + dy, lon + dx) for dy in (-0.0023, 0, 0.0023) for dx in (-0.0028, 0, 0.0028)])
    cm, centre, npx = cell_mean(lat, lon)
    rows.append(dict(site=name, lat=lat, lon=lon, gwa_site=site, gwa_750m=near, gwa_cell_mean=cm,
                     cell_centre=centre, cell_pixels=npx, gwa_ratio=near / cm, observed_ratio=obs, source=src))
R = pd.DataFrame(rows)
k = np.exp(np.mean(np.log(R.observed_ratio / R.gwa_ratio)))       # geometric-mean constant
R['predicted_ratio'] = k * R.gwa_ratio
R['error_%'] = 100 * (R.predicted_ratio / R.observed_ratio - 1)
# leave-one-site-out: k estimated without the site
R['predicted_loo'] = [np.exp(np.mean(np.log((R.observed_ratio / R.gwa_ratio).drop(i)))) * R.gwa_ratio[i] for i in R.index]
R['error_loo_%'] = 100 * (R.predicted_loo / R.observed_ratio - 1)
os.makedirs(os.path.join(ROOT, 'results', 'gwa'), exist_ok=True)
R.round(3).to_csv(os.path.join(ROOT, 'results', 'gwa', 'gwa_wind_factor_test.csv'), index=False)
pd.set_option('display.width', 220)
print('k =', round(k, 3))
print(R.drop(columns=['source']).round(3).to_string(index=False))
print('key check: GWA airport/Nashabiyah = %.2f   observed = %.2f' % (
    R.gwa_750m[1] / R.gwa_750m[0], R.observed_ratio[1] / R.observed_ratio[0]))
