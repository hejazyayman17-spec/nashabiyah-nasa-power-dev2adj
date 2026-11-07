"""Parse the GCSAR/Met climate workbooks (2002–2012) into one daily table. Layout of every sheet:
row0: station name (col1), governorate (col4), basin (col7), stability zone (col10); row1: lat (1), lon (4), elev (7), year serial (10)
row2: header — date | T (mean) | RH a | RH b | sunshine h | wind | P | P eff | ET Blaney-Criddle | ET Ivanov | ET Penman | Class A pan
then one row per day, date as an Excel serial."""
import sys, os, re, json, glob, xlrd, datetime as dt, collections
dec = lambda s: re.sub(r'#U([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), s)
COLS = ['t', 'rh_a', 'rh_b', 'sun', 'u', 'p', 'peff', 'et_bc', 'et_iv', 'et_pen', 'epan']
root = sys.argv[1]; rows = []; sheets = []
num = lambda v: float(v) if isinstance(v, (int, float)) and v != '' else (float(v) if isinstance(v, str) and re.fullmatch(r'-?\d+(\.\d+)?', v.strip() or 'x') else None)
for p in sorted(glob.glob(root + '/**/*.xls', recursive=True)):
    b = xlrd.open_workbook(p)
    for s in b.sheets():
        if s.nrows < 4: continue
        head = [str(s.cell_value(2, c)) for c in range(min(12, s.ncols))]
        if 'التاريخ' not in head[0]: sheets.append({'file': dec(p), 'sheet': s.name, 'skip': 'layout', 'h': head[:3]}); continue
        meta = {'name': str(s.cell_value(0, 1)).strip(), 'gov': str(s.cell_value(0, 4)).strip(), 'lat': num(s.cell_value(1, 1)), 'lon': num(s.cell_value(1, 4)), 'elev': num(s.cell_value(1, 7))}
        n = 0
        for r in range(3, s.nrows):
            d = s.cell_value(r, 0)
            if not isinstance(d, float) or not 30000 < d < 47000: continue
            date = (dt.date(1899, 12, 30) + dt.timedelta(days=int(d))).isoformat()
            vals = {k: num(s.cell_value(r, i + 1)) if i + 1 < s.ncols else None for i, k in enumerate(COLS)}
            if all(v is None for v in vals.values()): continue
            rows.append({'file': dec(p), 'sheet': s.name, **meta, 'date': date, **vals}); n += 1
        sheets.append({'file': dec(p), 'sheet': s.name, **meta, 'days': n})
json.dump({'rows': rows, 'sheets': sheets}, open('raw.json', 'w'), ensure_ascii=False)
print(len(rows), 'rows from', sum(1 for x in sheets if x.get('days')), 'sheets;', sum(1 for x in sheets if x.get('skip')), 'skipped')
c = collections.Counter((r['name'], r['gov'], r['lat'], r['lon'], r['elev']) for r in rows)
for k, v in sorted(c.items(), key=lambda x: (x[0][1], x[0][0])): print(v, k)
for x in sheets:
    if x.get('skip'): print('SKIP', x)
