"""Three maps of Syria: (1) NASA POWER meteorology grid (MERRA-2 0.5 x 0.625 deg),
(2) NASA POWER solar grid (CERES 1 x 1 deg), (3) ground-data status per grid cell.

Boundaries: Natural Earth 1:10m, with the occupied Golan (Natural Earth 'Golan Heights' polygon)
drawn as part of Syria. Rendered as SVG -> PNG with Chromium (correct Arabic shaping).
Usage: python scripts/tools/syria_maps.py <natural-earth-dir> <font-dir> <out-dir>
"""
import json
import os
import sys

import numpy as np
from shapely.geometry import Point, box, shape
from shapely.ops import unary_union

NE, FONTS, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)

# ------------------------------------------------------------------ geometry
adm0 = json.load(open(os.path.join(NE, 'adm0.geojson')))['features']
golan = [shape(f['geometry']) for f in json.load(open(os.path.join(NE, 'disputed.geojson')))['features']
         if f['properties'].get('NAME') == 'Golan Heights'][0]
syr = unary_union([shape([f for f in adm0 if f['properties']['ADM0_A3'] == 'SYR'][0]['geometry']), golan]).buffer(0)
X0, X1, Y0, Y1 = 35.05, 42.75, 32.05, 37.70
VIEW = box(X0, Y0, X1, Y1)
others = []
for f in adm0:
    g = shape(f['geometry'])
    if f['properties']['ADM0_A3'] != 'SYR' and g.intersects(VIEW):
        others.append(g.difference(golan).intersection(VIEW))
gov = [shape(f['geometry']).intersection(syr) for f in json.load(open(os.path.join(NE, 'adm1.geojson')))['features']
       if f['properties']['adm0_a3'] == 'SYR']
lakes = [shape(f['geometry']).intersection(VIEW) for f in json.load(open(os.path.join(NE, 'coast.geojson')))['features']
         if shape(f['geometry']).intersects(VIEW)]

K, COSL = 150.0, np.cos(np.radians(34.9))
W, H = (X1 - X0) * COSL * K, (Y1 - Y0) * K
PAD_T, PAD_B = 92, 96
px = lambda lon: (lon - X0) * COSL * K                                    # noqa: E731
py = lambda lat: PAD_T + (Y1 - lat) * K                                   # noqa: E731


def path(g):
    if g.is_empty:
        return ''
    polys = getattr(g, 'geoms', [g])
    out = []
    for p in polys:
        if p.geom_type != 'Polygon':
            continue
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)
            out.append('M' + 'L'.join(f'{px(x):.1f},{py(y):.1f}' for x, y in c) + 'Z')
    return ''.join(out)


def cells(dlat, dlon, lat0, lon0):
    res = []
    for la in np.arange(lat0, 38.5, dlat):
        for lo in np.arange(lon0, 43.5, dlon):
            b = box(lo - dlon / 2, la - dlat / 2, lo + dlon / 2, la + dlat / 2)
            if b.intersects(syr) and b.intersection(syr).area > 1e-6:
                res.append(dict(lat=la, lon=lo, box=b, inside=syr.contains(Point(lo, la)),
                                frac=b.intersection(syr).area / b.area))
    return res


MERRA = cells(0.5, 0.625, 30.0, 33.75)        # centres: lat k*0.5, lon k*0.625 (33.75 = 54*0.625)
CERES = cells(1.0, 1.0, 30.5, 33.5)           # centres at x.5
for n, c in (('MERRA-2', MERRA), ('CERES', CERES)):
    print(n, 'touching', len(c), 'centre inside', sum(x['inside'] for x in c), 'equivalent %.1f' % sum(x['frac'] for x in c))

# ------------------------------------------------------------------ styling
SEA, LAND_O, LAND_S = '#e4eef8', '#efeeea', '#fcfcfb'
INK, INK2, MUTED, HAIR = '#0b0b0b', '#52514e', '#898781', '#c3c2b7'
BLUE, BLUE_L, BLUE_XL, GRIDLINE = '#2a78d6', '#9ec5f4', '#cde2fb', '#5598e7'
ORANGE, MAGENTA = '#eb6834', '#d55181'

CITIES = [('دمشق', 33.513, 36.292), ('حلب', 36.202, 37.134), ('حمص', 34.730, 36.709), ('حماة', 35.131, 36.758),
          ('اللاذقية', 35.523, 35.792), ('طرطوس', 34.889, 35.887), ('إدلب', 35.931, 36.633), ('درعا', 32.618, 36.102),
          ('السويداء', 32.709, 36.566), ('تدمر', 34.551, 38.270), ('دير الزور', 35.336, 40.141),
          ('الرقة', 35.950, 39.009), ('الحسكة', 36.507, 40.746), ('القامشلي', 37.052, 41.226)]


def base(title, subtitle):
    s = [f'<defs><clipPath id="m"><rect x="0" y="{PAD_T}" width="{W:.0f}" height="{H:.0f}"/></clipPath></defs>',
         f'<rect x="0" y="0" width="{W:.0f}" height="{H + PAD_T + PAD_B:.0f}" fill="#fcfcfb"/>',
         f'<rect x="0" y="{PAD_T}" width="{W:.0f}" height="{H:.0f}" fill="{SEA}"/>']
    s += [f'<path d="{path(g)}" fill="{LAND_O}" stroke="{HAIR}" stroke-width="0.7"/>' for g in others]
    s.append(f'<path d="{path(syr)}" fill="{LAND_S}"/>')
    s += [f'<path d="{path(g)}" fill="{SEA}" stroke="none"/>' for g in lakes]
    s.append(f'<text x="{W - 24:.0f}" y="40" class="t1">{title}</text>')
    s.append(f'<text x="{W - 24:.0f}" y="68" class="t2">{subtitle}</text>')
    return s


def top(s, cities=True):
    s += [f'<path d="{path(g)}" fill="none" stroke="{HAIR}" stroke-width="0.6"/>' for g in gov]
    s.append(f'<path d="{path(syr)}" fill="none" stroke="{INK2}" stroke-width="1.6"/>')
    s.append(f'<rect x="0.5" y="{PAD_T + .5}" width="{W - 1:.0f}" height="{H - 1:.0f}" fill="none" stroke="{HAIR}"/>')
    if cities:
        for nm, la, lo in CITIES:
            s.append(f'<circle cx="{px(lo):.1f}" cy="{py(la):.1f}" r="2.6" fill="{INK2}"/>'
                     f'<text x="{px(lo) - 5:.1f}" y="{py(la) + 4:.1f}" class="city">{nm}</text>')
    for nm, la, lo in (('تركيا', 37.45, 39.6), ('العراق', 33.9, 42.2), ('الأردن', 32.25, 37.6),
                       ('لبنان', 33.75, 35.55), ('البحر المتوسط', 34.2, 35.38)):
        s.append(f'<text x="{px(lo):.0f}" y="{py(la):.0f}" class="ctry">{nm}</text>')
    return s


def grid_lines(s, dlat, dlon, lat_edges0, lon_edges0):
    for la in np.arange(lat_edges0, Y1 + dlat, dlat):
        if Y0 < la < Y1:
            s.append(f'<line x1="0" x2="{W:.0f}" y1="{py(la):.1f}" y2="{py(la):.1f}" stroke="{GRIDLINE}" stroke-width="0.6" stroke-opacity=".7"/>')
    for lo in np.arange(lon_edges0, X1 + dlon, dlon):
        if X0 < lo < X1:
            s.append(f'<line y1="{PAD_T}" y2="{PAD_T + H:.0f}" x1="{px(lo):.1f}" x2="{px(lo):.1f}" stroke="{GRIDLINE}" stroke-width="0.6" stroke-opacity=".7"/>')


def rect(c, fill, op):
    b = c['box'].bounds
    return (f'<rect clip-path="url(#m)" x="{px(b[0]):.1f}" y="{py(b[3]):.1f}" width="{px(b[2]) - px(b[0]):.1f}" '
            f'height="{py(b[1]) - py(b[3]):.1f}" fill="{fill}" fill-opacity="{op}"/>')


def legend(s, items, note):
    y = PAD_T + H + 30
    x = W - 24
    for col, op, label, ring in items:
        st = f' stroke="{ring}" stroke-width="2"' if ring else ''
        s.append(f'<rect x="{x - 16:.0f}" y="{y - 12:.0f}" width="16" height="14" rx="3" fill="{col}" fill-opacity="{op}"{st}/>')
        s.append(f'<text x="{x - 24:.0f}" y="{y:.0f}" class="leg">{label}</text>')
        x -= 30 + 8.6 * len(label)
    s.append(f'<text x="{W - 24:.0f}" y="{y + 30:.0f}" class="note">{note}</text>')


def save(name, s):
    css = f"""@font-face{{font-family:P;src:url('file://{FONTS}/IBMPlexSansArabic-Regular.ttf');font-weight:400}}
@font-face{{font-family:P;src:url('file://{FONTS}/IBMPlexSansArabic-SemiBold.ttf');font-weight:600}}
text{{font-family:P,'DejaVu Sans';direction:rtl;text-anchor:start}}
.t1{{font-size:24px;font-weight:600;fill:{INK}}} .t2{{font-size:15px;fill:{INK2}}}
.city{{font-size:12.5px;fill:{INK2}}} .ctry{{font-size:13px;fill:{MUTED};text-anchor:middle;letter-spacing:.5px}}
.leg{{font-size:14px;fill:{INK}}} .note{{font-size:12.5px;fill:{INK2}}} .st{{font-size:12.5px;fill:{INK};font-weight:600}}
.st2{{font-size:12px;fill:{INK2}}} .halo{{stroke:#fcfcfb;stroke-width:3.5px;paint-order:stroke;stroke-linejoin:round}}"""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H + PAD_T + PAD_B:.0f}">'
           f'<style>{css}</style>' + ''.join(s) + '</svg>')
    open(os.path.join(OUT, name + '.svg'), 'w').write(svg)
    html = f'<html><body style="margin:0">{svg}</body></html>'
    open(os.path.join(OUT, name + '.html'), 'w').write(html)


# ------------------------------------------------------------------ map 1: MERRA-2
n_in = sum(c['inside'] for c in MERRA)
s = base('خلايا ناسا للحرارة والرطوبة والرياح', f'شبكة MERRA-2 ‏(0.5° × 0.625°، نحو 55 × 57 كم): {n_in} خلية مركزها داخل سوريا، و{len(MERRA)} تلامس حدودها')
s += [rect(c, BLUE_L if c['inside'] else BLUE_XL, .75 if c['inside'] else .7) for c in MERRA]
grid_lines(s, 0.5, 0.625, 30.25, 33.75 + 0.3125)
s.append(f'<line y1="{PAD_T}" y2="{PAD_T + H:.0f}" x1="{px(35.9375):.1f}" x2="{px(35.9375):.1f}" stroke="{ORANGE}" stroke-width="1.6" stroke-dasharray="5 4"/>')
s.append(f'<text x="{px(35.9375) + 6:.1f}" y="{py(32.25):.0f}" class="st2 halo" style="fill:{ORANGE};text-anchor:end">35.9375° ق — حد الخلايا الساحلية</text>')
s = top(s)
legend(s, [(BLUE_L, .75, f'مركز الخلية داخل سوريا ({n_in})', None),
           (BLUE_XL, .7, f'خلية تلامس الحدود فقط ({len(MERRA) - n_in})', None)],
       'كل نقطة داخل الخلية تأخذ القيمة اليومية نفسها من ناسا. الحدود: Natural Earth 1:10m، والجولان المحتل ضمن سوريا.')
save('map1_nasa_merra2_grid', s)

# ------------------------------------------------------------------ map 2: CERES
n_in = sum(c['inside'] for c in CERES)
s = base('خلايا ناسا للإشعاع الشمسي', f'شبكة CERES ‏(1° × 1°، نحو 111 × 91 كم): {n_in} خلية مركزها داخل سوريا، و{len(CERES)} تلامس حدودها')
s += [rect(c, BLUE_L if c['inside'] else BLUE_XL, .75 if c['inside'] else .7) for c in CERES]
grid_lines(s, 1.0, 1.0, 31.0, 34.0)
s = top(s)
legend(s, [(BLUE_L, .75, f'مركز الخلية داخل سوريا ({n_in})', None),
           (BLUE_XL, .7, f'خلية تلامس الحدود فقط ({len(CERES) - n_in})', None)],
       'الإشعاع في ناسا على شبكة مستقلة أخشن بثلاث مرات تقريبًا من شبكة الحرارة والرطوبة والرياح.')
save('map2_nasa_ceres_grid', s)

# ------------------------------------------------------------------ map 3: data status
ANALYZED = [  # name, lat, lon, label offset (dx, dy), source
    ('النشابية ومطار دمشق', 33.46, 36.50, (-8, -9)), ('حمص', 34.729, 36.725, (-8, 17)),
    ('اللاذقية', 35.524, 35.779, (-8, -8)), ('طرطوس', 34.871, 35.883, (-8, 16)), ('القنيطرة', 33.125, 35.822, (-8, 16)),
    ('تدمر', 34.557, 38.317, (-8, -9)), ('دير الزور', 35.285, 40.176, (-8, 16)), ('البوكمال', 34.417, 40.917, (-8, 16)),
    ('الرقة', 35.933, 39.017, (-8, 16)), ('الحسكة', 36.500, 40.750, (-8, 16)), ('القامشلي', 37.021, 41.191, (-8, 16)),
    ('الرطبة (العراق)', 33.033, 40.283, (-8, 16)), ('شانلي أورفا (تركيا)', 37.133, 38.767, (-8, -9)),
    ('غازي عنتاب (تركيا)', 36.947, 37.479, (-8, -9)), ('كلس (تركيا)', 36.717, 37.117, (-8, 16)),
    ('حماة وتيزين', 35.117, 36.750, (9, -6)), ('حلب', 36.181, 37.224, (-8, 16)), ('المفرق (الأردن)', 32.356, 36.259, (-8, 17)),
    ('إربد (الأردن)', 32.550, 35.850, (-8, 17)), ('الأمير حسن (الأردن)', 32.161, 37.149, (-8, 17)),
    ('H4 الرويشد (الأردن)', 32.539, 38.195, (-8, 17))]
AVAILABLE = [  # GSOD stations not yet analysed (period = first..last record in the GSOD inventory)
    ('مطار اللاذقية (–2025)', 35.401, 35.949, (14, 16)), ('صافيتا (–2024)', 34.817, 36.133, (-6, 24)),
    ('جرابلس (–2023)', 36.817, 38.000, (9, 18)), ('سلمية (–2018)', 35.000, 37.033, (9, 5)),
    ('السبع بيار (–2011)', 33.783, 37.700, (-8, 16)), ('أثريا (–2007)', 35.400, 37.850, (-8, -9)),
    ('الرستن (–2007)', 34.933, 36.733, (-8, 5)), ('درعا (–1997)', 32.600, 36.100, (9, -6)),
    ('النبك (–1997)', 34.033, 36.717, (-8, 16)), ('التنف (–1997)', 33.483, 38.667, (-8, 16)),
    ('إدلب (–1997)', 35.933, 36.617, (-8, 5))]
REQUESTED = []


def lab(x, y, dx, dy, txt, cls, style=''):
    anchor = 'text-anchor:end;' if dx > 0 else ''
    return f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" class="{cls} halo" style="{anchor}{style}">{txt}</text>'


def cell_of(la, lo):
    for c in MERRA:
        b = c['box'].bounds
        if b[0] <= lo < b[2] and b[1] <= la < b[3]:
            return c
    return None


an = {id(cell_of(la, lo)) for _, la, lo, _ in ANALYZED if cell_of(la, lo)}
av = {id(cell_of(la, lo)) for _, la, lo, _ in AVAILABLE if cell_of(la, lo)} - an
n_an = sum(id(c) in an for c in MERRA)
n_av = sum(id(c) in av for c in MERRA)
n_no = len(MERRA) - n_an - n_av
print('status cells: analysed', n_an, 'available', n_av, 'none', n_no, 'of', len(MERRA))
s = base('البيانات الأرضية: ما حللناه وما ينقص',
         f'لكل خلية من خلايا ناسا ({len(MERRA)} خلية تلامس سوريا): {n_an} فيها بيانات حللناها، و{n_av} فيها بيانات متاحة لم تحلل بعد، و{n_no} بلا أي بيانات أرضية')
s += [rect(c, BLUE, .38) if id(c) in an else rect(c, ORANGE, .30) if id(c) in av else '' for c in MERRA]
grid_lines(s, 0.5, 0.625, 30.25, 33.75 + 0.3125)
s = top(s, cities=False)
for nm, la, lo, (dx, dy) in AVAILABLE:
    s.append(f'<circle cx="{px(lo):.1f}" cy="{py(la):.1f}" r="5" fill="#fcfcfb" stroke="{ORANGE}" stroke-width="2.2"/>'
             + lab(px(lo), py(la), dx, dy, nm, 'st2'))
for nm, la, lo, (dx, dy) in ANALYZED:
    s.append(f'<circle cx="{px(lo):.1f}" cy="{py(la):.1f}" r="5.5" fill="{BLUE}" stroke="#fcfcfb" stroke-width="2"/>'
             + lab(px(lo), py(la), dx, dy, nm, 'st'))
for nm, la, lo, (dx, dy) in REQUESTED:
    x, y = px(lo), py(la)
    s.append(f'<path d="M{x:.1f},{y - 7:.1f}L{x + 7:.1f},{y:.1f}L{x:.1f},{y + 7:.1f}L{x - 7:.1f},{y:.1f}Z" fill="{MAGENTA}" stroke="#fcfcfb" stroke-width="2"/>'
             + lab(x, y, dx, dy, nm, 'st', f'fill:{MAGENTA}'))
legend(s, [(BLUE, .38, f'خلية فيها محطة حللناها ({n_an})', None), (ORANGE, .30, f'خلية فيها محطة متاحة لم تحلل ({n_av})', None),
           ('#fcfcfb', 1, f'خلية بلا بيانات ({n_no})', HAIR)],
       'غير ممثلة لعدم توفر إحداثياتها: المحطات البحثية A وB وC، ومركز بحوث حمص. فترات المحطات المتاحة من فهرس GSOD (آخر سجل)، والانقطاعات محتملة.')
save('map3_ground_data_status', s)
