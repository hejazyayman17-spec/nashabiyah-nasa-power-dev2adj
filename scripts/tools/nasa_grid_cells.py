import json, sys, numpy as np
from shapely.geometry import shape, box, Point
from shapely.ops import unary_union
ne = sys.argv[1]
c0 = [f for f in json.load(open(ne+'/adm0.geojson'))['features'] if f['properties']['ADM0_A3']=='SYR'][0]
syr = shape(c0['geometry'])
a1 = [f for f in json.load(open(ne+'/adm1.geojson'))['features'] if f['properties']['adm0_a3']=='SYR']
gov = {f['properties']['name']: shape(f['geometry']) for f in a1}
print('governorates:', sorted(gov))
def cells(poly, dlat, dlon, lat0=-90, lon0=-180):
    minx, miny, maxx, maxy = poly.bounds
    out = []
    for j in range(int(np.floor((miny-lat0)/dlat))-1, int(np.ceil((maxy-lat0)/dlat))+2):
        for i in range(int(np.floor((minx-lon0)/dlon))-1, int(np.ceil((maxx-lon0)/dlon))+2):
            la, lo = lat0+j*dlat, lon0+i*dlon
            b = box(lo-dlon/2, la-dlat/2, lo+dlon/2, la+dlat/2)
            fr = b.intersection(poly).area / b.area
            if fr > 0: out.append((la, lo, fr))
    return out
print('Syria area deg2 %.2f' % syr.area)
for nm, dl, dn, l0, n0 in [('MERRA-2 meteorology 0.5x0.625', 0.5, 0.625, -90, -180), ('CERES radiation 1x1', 1, 1, -89.5, -179.5)]:
    c = cells(syr, dl, dn, l0, n0)
    fr = np.array([x[2] for x in c])
    print(nm, 'touching', len(c), 'centre-inside', sum(syr.contains(Point(x[1], x[0])) for x in c), '>50% land in Syria', (fr > .5).sum(), 'equivalent full cells %.1f' % fr.sum())
coast = unary_union([gov[k] for k in gov if k in ('Lattakia', 'Tartus', 'Latakia', 'Tartous')])
for nm, dl, dn, l0, n0 in [('MERRA-2', 0.5, 0.625, -90, -180), ('CERES', 1, 1, -89.5, -179.5)]:
    c = cells(coast, dl, dn, l0, n0)
    print('COAST', nm)
    for la, lo, fr in c:
        b = box(lo-dn/2, la-dl/2, lo+dn/2, la+dl/2)
        print('  centre %.2fN %.3fE  coast-gov share of cell %.0f%%  cell inside Syria %.0f%%' % (la, lo, 100*fr, 100*b.intersection(syr).area/b.area))
