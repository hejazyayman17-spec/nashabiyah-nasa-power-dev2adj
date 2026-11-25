"""Project-wide constants and paths."""
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
RAW = os.path.join(ROOT, 'data', 'raw')
PROCESSED = os.path.join(ROOT, 'data', 'processed')
RESULTS = os.path.join(ROOT, 'results')

# Al-Nashabiyah electronic station (coordinates from the station's 2026 files)
LAT = 33.503078
LON = 36.486778
ELEV = 618            # m a.s.l.
WIND_HEIGHT = 10      # m (electronic station); manual station measured at 2 m

# Damascus International Airport (approximate; verify)
AIRPORT_LAT = 33.4114
AIRPORT_ELEV = 611

# NASA POWER MERRA-2 cell containing both sites: mean elevation 1072.05 m

# Periods with known problems in the station's compiled workbook (see docs/station_qc_ar.md)
SHIFTED_PERIOD = ('2024-11-01', '2025-12-31')       # daily values carry the next day's date
# Rs and sunshine come from a separate sheet that kept the true date until April 2025:
# lag correlation with NASA is highest at 0 d for Rs/sun_h in 11/2024-04/2025 and at -1 d from 05/2025
# (T, RH and wind are shifted over the whole SHIFTED_PERIOD). See docs/fix_comparison_ar.md.
RADIATION_SHIFTED_FROM = '2025-05-01'
RADIATION_COLS = ['rs_w', 'sun_h']
# months where the compiled wind column is a gust / mean of hourly maxima, not the mean
BAD_WIND_MONTHS = ['2024-04', '2024-07', '2024-08', '2024-09', '2024-10', '2024-11', '2024-12',
                   '2025-01', '2025-02', '2025-03', '2025-04', '2025-06', '2025-11', '2025-12']
FAKE_SUNSHINE = ('2025-07-31', '2025-12-31')        # column equals Rs(W/m2)/24 after the date fix
RAIN_GAUGE_OK_FROM = '2025-09-01'                   # gauge produced spurious pulses before
# Logger download days: the hourly record has 1-23 hours, and the compiled workbook value of that day is an
# aggregate of the same partial day (Rs 0.20-0.50 of NASA, or 2.38 on 2025-11-30). Workbook values are
# dropped on those days. See docs/partial_logger_days_ar.md.
PARTIAL_LOGGER_HOURS = (1, 23)
BAD_DAYS = ['2025-08-12']                           # physically impossible record (13/8 before date fix)
# months where the pyranometer reads low on clear days (soiling); not used as Rs reference
RS_LOW_MONTHS = {'2024-06': 'low', '2024-07': 'low', '2024-11': 'slightly low', '2025-05': 'uncertain',
                 '2025-06': 'low', '2025-07': 'low', '2025-08': 'low', '2025-12': 'low', '2026-01': 'low',
                 '2026-08': 'slightly low', '2026-09': 'slightly low'}
