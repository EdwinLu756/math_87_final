"""Build a MODELED, optimizer-ready graph from raw_routes.csv (raw files are never changed).
Usage: python3 clean_graph.py
1. Add Apple's start/end offsets as straight connectors (time: offset / median Apple pace).
2. Distance: use the shorter direction for both. Time stays directed; if the reverse route is
   >10 m shorter, also consider that distance at this direction's own Apple pace.
3. Add two-way walkways from manual_links.csv (these can only shorten routes; blank time = median pace).
4. Run shortest paths (distance and time separately), never passing THROUGH a NO_TRANSIT building.
"""
import csv, math, itertools, statistics
NO_TRANSIT = {'m023'}   # Dowling: street and footbridge entrances are on different levels (elevator not modeled)
B = {r['id']: r for r in csv.DictReader(open('buildings.csv'))}
ids = list(B); name = {i: B[i]['name'] for i in ids}; pairs = list(itertools.permutations(ids, 2))
def hav(a, b):
    la1, lo1, la2, lo2 = (math.radians(float(x)) for x in (B[a]['lat'], B[a]['lon'], B[b]['lat'], B[b]['lon']))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*6371008.8*math.asin(math.sqrt(h))
raw = {(r['from_id'], r['to_id']): tuple(float(r[k]) for k in ('distance_m','time_s','start_snap_m','end_snap_m'))
       for r in csv.DictReader(open('raw_routes.csv'))}
assert all(p in raw for p in pairs), 'raw_routes.csv is missing pairs; rerun walk_routes first'
pace = statistics.median(v[0]/v[1] for v in raw.values() if v[0] > 150)
d0 = {p: max(raw[p][0] + raw[p][2] + raw[p][3], hav(*p)) for p in pairs}
t0 = {p: raw[p][1] + (raw[p][2] + raw[p][3]) / pace for p in pairs}
dist, time, rev_d, rev_t = {}, {}, set(), set()
for a, b in pairs:
    p, q = (a, b), (b, a)
    dist[p] = min(d0[p], d0[q]); time[p] = t0[p]
    if d0[p] - d0[q] > 10:
        rev_d.add(p)
        cand = d0[q] / (d0[p] / t0[p])
        if cand < time[p] - 0.5: time[p] = cand; rev_t.add(p)
links = list(csv.DictReader(open('manual_links.csv')))
def solve(w, kind, use_links):
    w = dict(w)
    if use_links:
        for l in links:
            m = float(l['distance_m']); v = m if kind == 'd' else float(l['time_s'] or m / pace)
            for p in ((l['from_id'], l['to_id']), (l['to_id'], l['from_id'])): w[p] = min(w[p], v)
    for k in ids:
        if k in NO_TRANSIT: continue
        for a, b in pairs:
            if k not in (a, b): w[a,b] = min(w[a,b], w[a,k] + w[k,b])
    return w
D, T = solve(dist, 'd', True), solve(time, 't', True)
Dn, Tn = solve(dist, 'd', False), solve(time, 't', False)

def changes(p):
    out = ['offsets_added']
    if p in rev_d: out.append('reverse_distance_used')
    if p in rev_t: out.append('reverse_time_estimated')
    if Dn[p] - D[p] > .5 or Tn[p] - T[p] > .5: out.append('manual_link_used')
    if dist[p] - Dn[p] > .5: out.append('distance_shortest_path')
    if time[p] - Tn[p] > .5: out.append('time_shortest_path')
    return ';'.join(out)
with open('tufts_clean_edges_directed.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['source','target','distance_m','time_s','apple_distance_m','apple_time_s','straight_line_m',
                'source_tier','target_tier','changes','review'])
    for a, b in pairs:
        p = (a, b); line = hav(*p)
        w.writerow([name[a], name[b], f'{D[p]:.1f}', f'{T[p]:.1f}', f'{raw[p][0]:.1f}', f'{raw[p][1]:.0f}', f'{line:.1f}',
                    B[a]['tier'], B[b]['tier'], changes(p), 'large_detour' if line > 60 and D[p]/line > 2.5 else ''])
for X, fn in ((D, 'tufts_clean_distance_matrix_m.csv'), (T, 'tufts_clean_time_matrix_s.csv')):
    with open(fn, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['from\\to'] + [name[i] for i in ids])
        for a in ids: w.writerow([name[a]] + ['0' if a == b else f'{X[a,b]:.1f}' for b in ids])
print(f'{len(pairs)} directed pairs; connector pace {pace:.3f} m/s')
