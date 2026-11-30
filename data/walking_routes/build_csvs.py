"""Validate raw_routes.csv and build edge-list + matrix CSVs. Usage: python3 build_csvs.py"""
import csv, math, itertools
B = {r['id']: r for r in csv.DictReader(open('buildings.csv'))}
ids = list(B); name = {i: B[i]['name'] for i in ids}
R = {(r['from_id'], r['to_id']): {k: float(r[k]) for k in ('distance_m','time_s','start_snap_m','end_snap_m')}
     for r in csv.DictReader(open('raw_routes.csv'))}
def hav(a, b):
    la1, lo1, la2, lo2 = (math.radians(float(x)) for x in (B[a]['lat'], B[a]['lon'], B[b]['lat'], B[b]['lon']))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*6371008.8*math.asin(math.sqrt(h))
pairs = list(itertools.permutations(ids, 2))
missing = [p for p in pairs if p not in R]
print(f'{len(ids)} buildings, {len(pairs)} directed pairs, {len(R)} fetched, {len(missing)} missing')
for a, b in missing: print('  MISSING', name[a], '->', name[b])

def flags(a, b):
    """Review flags only; Apple's numbers are never altered."""
    d, line, out = R[a,b]['distance_m'], hav(a, b), []
    if d < 1: out.append('zero_length')
    if line - d > 10: out.append('shorter_than_straight_line')
    if line > 60 and d / line > 2.5: out.append('large_detour')
    if (b,a) in R and abs(d - R[b,a]['distance_m']) > 50: out.append('direction_mismatch_gt50m')
    if any(d - R[a,c]['distance_m'] - R[c,b]['distance_m'] > 25 for c in ids
           if c not in (a,b) and (a,c) in R and (c,b) in R): out.append('triangle_violation_gt25m')
    return ';'.join(out)

with open('tufts_walking_edges_directed.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['source','target','apple_distance_m','apple_time_s','straight_line_m','source_offset_m','target_offset_m','source_tier','target_tier','review_flags'])
    for a, b in pairs:
        if (a, b) in R:
            r = R[a, b]
            w.writerow([name[a], name[b], round(r['distance_m']), round(r['time_s']), round(hav(a,b)),
                        round(r['start_snap_m']), round(r['end_snap_m']), B[a]['tier'], B[b]['tier'], flags(a, b)])
for key, fn in (('distance_m','tufts_walking_distance_matrix_m.csv'), ('time_s','tufts_walking_time_matrix_s.csv')):
    with open(fn, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['from\\to'] + [name[i] for i in ids])
        for a in ids:
            w.writerow([name[a]] + [0 if a == b else (round(R[a,b][key]) if (a,b) in R else '') for b in ids])

print('\n-- route shorter than straight line by >10 m (centroid-to-path offset matters) --')
short = [(hav(*p)-R[p]['distance_m'], p) for p in R if hav(*p)-R[p]['distance_m'] > 10]
print(len(short), 'directed pairs')
for d, (a, b) in sorted(short, reverse=True)[:10]: print(f'  {name[a]} -> {name[b]}: route {R[a,b]["distance_m"]:.0f} vs line {hav(a,b):.0f}')
print('zero-length routes:', [(name[a], name[b]) for (a, b) in R if R[a,b]['distance_m'] < 1])
print('\n-- largest detour ratios (line > 60 m) --')
for q, (a, b) in sorted(((R[p]['distance_m']/hav(*p), p) for p in R if hav(*p) > 60), reverse=True)[:10]:
    print(f'  {name[a]} -> {name[b]}: {q:.2f}x ({R[a,b]["distance_m"]:.0f} m vs {hav(a,b):.0f} m)')
print('\n-- direction asymmetry --')
und = [(a, b) for a, b in itertools.combinations(ids, 2) if (a,b) in R and (b,a) in R]
for key, u, t in (('distance_m','m',10), ('time_s','s',30)):
    d = sorted(((abs(R[a,b][key]-R[b,a][key]), a, b) for a, b in und), reverse=True)
    print(f'{key}: {sum(x[0] > t for x in d)}/{len(d)} pairs differ by >{t}{u}; max:', [(round(x), name[a], name[b]) for x, a, b in d[:3]])
print('\n-- triangle inequality violations >25 m (a->b longer than a->c->b) --')
v = {}
for a, b in R:
    for c in ids:
        if c not in (a, b) and (a,c) in R and (c,b) in R:
            g = R[a,b]['distance_m'] - R[a,c]['distance_m'] - R[c,b]['distance_m']
            if g > 25 and g > v.get((a,b), (0,))[0]: v[a,b] = (g, c)
print(len(v), 'directed pairs')
for (a, b), (g, c) in sorted(v.items(), key=lambda x: -x[1][0])[:10]: print(f'  {name[a]} -> {name[b]} is {g:.0f} m longer than via {name[c]}')
print('\n-- endpoint offset from Tufts coordinate to Apple path (median over routes) --')
for i in ids:
    s = sorted([R[p]['start_snap_m'] for p in R if p[0]==i] + [R[p]['end_snap_m'] for p in R if p[1]==i])
    if s and s[len(s)//2] > 25: print(f'  {name[i]}: {s[len(s)//2]:.0f} m')
