import json, csv, collections, statistics as S, datetime as dt
import os as _os
_REPO = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..', '..'))
PLAT = _os.environ.get('PLATFORM', _os.path.join(_REPO, '..', 'syria-irrigation-platform'))
PD = _os.path.join(_REPO, 'results', 'statsuite', 'pairs') + _os.sep
C = json.load(open('clean.json')); R = json.load(open('raw.json'))
by = collections.defaultdict(dict)
for x in C: by[x['st']][x['date']] = x
# 1) Muraiyah vs Deir ez-Zor airport (GSOD) — independent record 8 km away
G = {r['date']: r for r in csv.DictReader(open(PD + 'Deir_ez-Zor.csv'))}
yr = collections.defaultdict(list)
for d, x in by['المريعية'].items():
    g = G.get(d)
    if not g or x['t'] is None or g['Tmax_st'] in ('', 'nan') or g['Tmin_st'] in ('', 'nan'): continue
    yr[d[:4]].append((x['t'], (float(g['Tmax_st']) + float(g['Tmin_st'])) / 2))
print('Muraiyah Tmean vs Deir airport GSOD (Tmax+Tmin)/2, by year: r, mean diff')
for y, p in sorted(yr.items()):
    if len(p) > 30: print(' ', y, len(p), round(S.correlation([a for a, _ in p], [b for _, b in p]), 3), round(S.mean(a - b for a, b in p), 2))
# lag test: is the series shifted by days?
p = [(d, x['t']) for d, x in by['المريعية'].items() if x['t'] is not None]
for lag in (-2, -1, 0, 1, 2):
    pr = []
    for d, t in p:
        d2 = (dt.date.fromisoformat(d) + dt.timedelta(days=lag)).isoformat(); g = G.get(d2)
        if g and g['Tmax_st'] not in ('', 'nan') and g['Tmin_st'] not in ('', 'nan'): pr.append((t, (float(g['Tmax_st']) + float(g['Tmin_st'])) / 2))
    print('  lag', lag, 'r', round(S.correlation([a for a, _ in pr], [b for _, b in pr]), 3))
# 2) copied blocks: identical (t, rh_a, u, sun) tuples across station-years
key = lambda x: (x['t'], x['rh_a'], x['u'], x['sun'])
sig = collections.defaultdict(list)
for st, ds in by.items():
    for d, x in ds.items():
        if None not in key(x): sig[key(x)].append((st, d))
pairs = collections.Counter()
for k, v in sig.items():
    if len(v) > 1:
        for i in range(len(v)):
            for j in range(i + 1, len(v)):
                a, b = v[i], v[j]
                if a[1][5:] == b[1][5:] or (a[0] != b[0]): pairs[(a[0], a[1][:4], b[0], b[1][:4])] += 1
print('\nstation-year pairs sharing >= 20 identical (T, RH, wind, sunshine) days:')
for k, n in pairs.most_common(25):
    if n >= 20: print(' ', n, k)
# 3) runs of constant values (>= 7 days) per station/variable
print('\nlong constant runs (>= 7 days):')
for st, ds in by.items():
    dd = sorted(ds)
    for f in ('t', 'u', 'rh_a', 'sun'):
        run, best, at = 1, 1, None
        for a, b in zip(dd, dd[1:]):
            if ds[a][f] is not None and ds[a][f] == ds[b][f]: run += 1
            else: run = 1
            if run > best: best, at = run, b
        if best >= 7: print(' ', st, f, best, 'ending', at)
# 4) Muraiyah sheets: which files/sheets feed each year, and their header metadata
print('\nMuraiyah sources:')
for s in json.load(open('raw.json'))['sheets']:
    if s.get('name') == 'المريعية': print(' ', s['file'].split('zip1/')[1], s['sheet'], s.get('lat'), s.get('lon'), s.get('elev'), s['days'])
