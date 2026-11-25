"""NASA POWER inputs (research-repo pairs, same NASA cell) vs GCSAR research-station daily records 2002–2011."""
import json, csv, math, collections, statistics as S, datetime as dt
import os as _os
_REPO = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..', '..'))
PLAT = _os.environ.get('PLATFORM', _os.path.join(_REPO, '..', 'syria-irrigation-platform'))
PD = _os.path.join(_REPO, 'results', 'statsuite', 'pairs') + _os.sep
C = json.load(open('clean.json'))
PAIR = {'المريعية': ('Deir_ez-Zor', 35.333), 'المقاسم الخمسة': ('Hasakah', 36.5), 'عب الخوين': ('Raqqa', 36.03), 'المختارية': ('Homs', 34.75), 'خان أرنبة': ('Quneitra', 33.18)}
e0 = lambda t: 0.6108 * math.exp(17.27 * t / (t + 237.3))
def Ra_N(lat, d):
    J = d.timetuple().tm_yday; phi = math.radians(lat); dr = 1 + 0.033 * math.cos(2 * math.pi * J / 365); de = 0.409 * math.sin(2 * math.pi * J / 365 - 1.39)
    ws = math.acos(-math.tan(phi) * math.tan(de)); Ra = 24 * 60 / math.pi * 0.082 * dr * (ws * math.sin(phi) * math.sin(de) + math.cos(phi) * math.cos(de) * math.sin(ws))
    return Ra, 24 / math.pi * ws
res = {}
for st, (pid, lat) in PAIR.items():
    N = {r['date']: r for r in csv.DictReader(open(PD + pid + '.csv'))}
    acc = collections.defaultdict(list); mon = collections.defaultdict(lambda: collections.defaultdict(list))
    for x in C:
        if x['st'] != st or x['date'] not in N: continue
        n = N[x['date']]; g = lambda k: float(n[k]) if n[k] not in ('', 'nan') else None
        tx, tn, td, rs, u2 = g('Tmax_nasa'), g('Tmin_nasa'), g('Tdew_nasa'), g('Rs_nasa'), g('U2_nasa')
        d = dt.date.fromisoformat(x['date']); m = d.month
        if x['t'] is not None and tx is not None: acc['T'].append((x['t'], (tx + tn) / 2)); mon[m]['T'].append((x['t'], (tx + tn) / 2))
        if x['t'] is not None and x['rh_b'] is not None and td is not None:
            ea_s = x['rh_b'] / 100 * e0(x['t']); acc['ea'].append((ea_s, e0(td)))
        if x['sun'] is not None and rs is not None:
            Ra, NN = Ra_N(lat, d); rs_s = (0.25 + 0.5 * min(x['sun'], NN) / NN) * Ra; acc['Rs'].append((rs_s, rs))
        if x['u'] is not None and u2 is not None: acc['u'].append((x['u'], u2)); mon[m]['u'].append((x['u'], u2))
    def st_(p):
        o = [a for a, _ in p]; s = [b for _, b in p]
        return {'n': len(p), 'obs': round(S.mean(o), 2), 'nasa': round(S.mean(s), 2), 'bias': round(S.mean(s) - S.mean(o), 2), 'pct': round(100 * (S.mean(s) - S.mean(o)) / S.mean(o), 1), 'r': round(S.correlation(o, s), 2), 'rmse': round(math.sqrt(S.mean([(b - a) ** 2 for a, b in p])), 2)}
    res[st] = {k: st_(v) for k, v in acc.items()}
    res[st]['u_ratio_by_month'] = {m: round(S.mean(a for a, _ in v['u']) / S.mean(b for _, b in v['u']), 2) for m, v in sorted(mon.items()) if v['u']}
    res[st]['T_bias_by_month'] = {m: round(S.mean(b - a for a, b in v['T']), 1) for m, v in sorted(mon.items()) if v['T']}
    print(st, pid, json.dumps(res[st], ensure_ascii=False))
json.dump(res, open('inputs_results.json', 'w'), ensure_ascii=False, indent=1)
