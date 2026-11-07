import json, collections, statistics as S
R = json.load(open('raw.json'))['rows']
ALIAS = {'ست خيرس': 'ستخيرس', 'مركز': 'مركز الرقة', '': 'مركز الرقة', 'مركز حمص': 'المختارية'}
for r in R: r['st'] = ALIAS.get(r['name'], r['name'])
# 'مركز الرقة' and 'عب الخوين' share coordinates → same Raqqa research station?
by = collections.defaultdict(list)
for r in R: by[(r['st'], r['date'])].append(r)
dup = {k: v for k, v in by.items() if len(v) > 1}
conf = collections.Counter()
for k, v in dup.items():
    for f in ('t', 'p', 'u', 'rh_a'):
        xs = {x[f] for x in v if x[f] is not None}
        if len(xs) > 1: conf[(k[0], f)] += 1
print('station-days', len(by), 'duplicated', len(dup)); print('conflicting duplicates', dict(conf))
# QC ranges (daily)
LIM = {'t': (-15, 45), 'rh_a': (1, 100), 'rh_b': (1, 100), 'sun': (0, 14.5), 'u': (0, 25), 'p': (0, 200), 'epan': (0, 25), 'et_pen': (0, 15)}
bad = collections.Counter(); clean = {}
for k, v in by.items():
    x = dict(v[0])
    for f, (a, b) in LIM.items():
        if x[f] is not None and not a <= x[f] <= b: bad[(k[0], f)] += 1; x[f] = None
    clean[k] = x
print('out of range (set missing):', sorted(bad.items(), key=lambda z: -z[1])[:25])
inv = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.Counter()))
for (st, d), x in clean.items():
    for f in ('t', 'rh_a', 'sun', 'u', 'p', 'epan'):
        if x[f] is not None: inv[st][d[:4]][f] += 1
for st, ys in inv.items():
    print(st, ' '.join(f"{y}:{c['p']}/{c['t']}/{c['u']}/{c['epan']}" for y, c in sorted(ys.items())))
json.dump([{'st': k[0], **{f: v[f] for f in ('date', 'gov', 'lat', 'lon', 'elev', 't', 'rh_a', 'rh_b', 'sun', 'u', 'p', 'peff', 'et_bc', 'et_iv', 'et_pen', 'epan')}} for k, v in sorted(clean.items())], open('clean.json', 'w'), ensure_ascii=False)
# RH columns: which is min? and wind unit hints: monthly means per station
for st in inv:
    xs = [x for (s, d), x in clean.items() if s == st]
    m = lambda f: S.mean([x[f] for x in xs if x[f] is not None]) if any(x[f] is not None for x in xs) else None
    print(f"{st:14s} T {m('t'):.1f} RHa {m('rh_a'):.0f} RHb {m('rh_b'):.0f} sun {m('sun'):.1f} u {m('u'):.2f} P/yr {365*m('p'):.0f} pan {m('epan') or 0:.1f} pen {m('et_pen') or 0:.2f}")
