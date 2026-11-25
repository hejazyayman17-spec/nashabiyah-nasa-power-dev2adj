"""Rain products vs the GCSAR research-station records 2002–2012 (rain year 1 Sep–31 Aug).
Products are those already fetched for the nearest reference point (tools/rain_eval): a first pass; distance noted."""
import json, math, collections, statistics as S
import os as _os
_REPO = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..', '..'))
PLAT = _os.environ.get('PLATFORM', _os.path.join(_REPO, '..', 'syria-irrigation-platform'))
PD = _os.path.join(_REPO, 'results', 'statsuite', 'pairs') + _os.sep
P = json.load(open(_os.path.join(PLAT, 'tools', 'rain_eval', 'out', 'products.json')))
C = json.load(open('clean.json'))
PAIR = {'المريعية': 'deirezzor', 'عب الخوين': 'raqqa', 'المقاسم الخمسة': 'hasakah', 'المختارية': 'homs', 'خان أرنبة': 'quneitra'}
def rykey(d): y, m = int(d[:4]), int(d[5:7]); return y if m >= 9 else y - 1
def hybrid_daily(nasa):
    mon = collections.defaultdict(float)
    for d, v in nasa.items(): mon[d[:7]] += v
    return mon
out = {}; pool = collections.defaultdict(list)
for st, pid in PAIR.items():
    obs = {x['date']: x['p'] for x in C if x['st'] == st and x['p'] is not None}
    nasa, ch = P[pid]['nasa'], P[pid]['chirps']
    nm = hybrid_daily(nasa)
    hyb = {}
    for d, v in nasa.items():
        k = d[:7]; c = ch.get(k)
        hyb[d] = v * c / nm[k] if c is not None and nm[k] >= 1 else v
    T = collections.defaultdict(lambda: collections.defaultdict(float)); N = collections.Counter()
    for d, o in obs.items():
        if d not in nasa: continue
        r = rykey(d); N[r] += 1
        T[r]['obs'] += o; T[r]['nasa'] += nasa[d]; T[r]['hyb'] += hyb[d]
    for r in list(T):
        ms = [f'{r}-{m:02d}' for m in range(9, 13)] + [f'{r+1}-{m:02d}' for m in range(1, 9)]
        T[r]['chirps'] = sum(ch.get(m, float('nan')) for m in ms)
    yrs = sorted(r for r in T if N[r] >= 355)
    rows = [(r, T[r]) for r in yrs]
    s = sorted(t['obs'] for _, t in rows); n = len(s)
    lo, hi = (s[n // 3], s[(2 * n) // 3]) if n >= 6 else (None, None)
    def met(p, sel=lambda r, t: True):
        pr = [(t['obs'], t[p]) for r, t in rows if sel(r, t)]
        if not pr: return None
        o = [a for a, _ in pr]; m = [b for _, b in pr]
        return {'n': len(pr), 'obs': S.mean(o), 'sim': S.mean(m), 'bias': 100 * (S.mean(m) - S.mean(o)) / S.mean(o), 'rmse': math.sqrt(S.mean([(b - a) ** 2 for a, b in pr])),
                'r': (S.correlation(o, m) if len(pr) > 2 else float('nan'))}
    out[st] = {'pid': pid, 'years': [(r, round(t['obs']), round(t['nasa']), round(t['chirps']), round(t['hyb'])) for r, t in rows],
               'all': {p: met(p) for p in ('nasa', 'chirps', 'hyb')}}
    for r, t in rows:
        c = None if lo is None else ('dry' if t['obs'] < lo else 'wet' if t['obs'] >= hi else 'normal')
        for p in ('nasa', 'chirps', 'hyb'):
            pool[(st in ('المريعية', 'عب الخوين', 'المقاسم الخمسة'), p, 'all')].append((t['obs'], t[p]))
            if c: pool[(st in ('المريعية', 'عب الخوين', 'المقاسم الخمسة'), p, c)].append((t['obs'], t[p]))
    # daily skill (>= 1 mm) and heavy days
    def skill(series):
        h = m = f = 0; ho = hs = 0
        for d, o in obs.items():
            if d not in series: continue
            a, b = o >= 1, series[d] >= 1; h += a and b; m += a and not b; f += b and not a
            if o >= 10: ho += o; hs += series[d]
        return {'POD': h / (h + m), 'FAR': f / (h + f), 'CSI': h / (h + m + f), 'heavy10': hs / ho if ho else None}
    out[st]['daily'] = {'nasa': skill(nasa), 'hyb': skill(hyb)}
json.dump(out, open('rain_results.json', 'w'), ensure_ascii=False, indent=1)
for st, v in out.items():
    print(f"\n{st} ↔ {v['pid']}  ({len(v['years'])} rain years)")
    for p in ('nasa', 'chirps', 'hyb'):
        m = v['all'][p]; print(f"  {p:6s} obs {m['obs']:.0f} sim {m['sim']:.0f} bias {m['bias']:+.0f}% RMSE {m['rmse']:.0f} r {m['r']:.2f}")
    print('  years (obs/nasa/chirps/hyb):', ' '.join(f'{r}:{o}/{n}/{c}/{h}' for r, o, n, c, h in v['years']))
    d = v['daily']; print('  daily NASA POD %.2f FAR %.2f CSI %.2f heavy %.2f | hybrid CSI %.2f heavy %.2f' % (d['nasa']['POD'], d['nasa']['FAR'], d['nasa']['CSI'], d['nasa']['heavy10'] or 0, d['hyb']['CSI'], d['hyb']['heavy10'] or 0))
def agg(pr):
    o = [a for a, _ in pr]; m = [b for _, b in pr]
    return f"n {len(pr)} bias {100*(S.mean(m)-S.mean(o))/S.mean(o):+.0f}% RMSE {math.sqrt(S.mean([(b-a)**2 for a,b in pr])):.0f}"
for east in (True, False):
    print('\n', 'EAST' if east else 'WEST (Homs, Quneitra)')
    for c in ('all', 'dry', 'normal', 'wet'):
        print(f'  {c:6s}', ' | '.join(f"{p} {agg(pool[(east, p, c)])}" for p in ('nasa', 'chirps', 'hyb') if pool[(east, p, c)]))
