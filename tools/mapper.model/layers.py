#!/usr/bin/env python3
"""S3 / D11: where each module sits. Position on the sheets is bound to these facts and to nothing else.

weight(A -> B) = the call points from A to B: one for each (class of A that contains the call, method of B it calls),
                 through a port or straight. Each call point sits in exactly one class, so the number adds up through
                 every layer: system = sum over the module's machines, shared helpers and the rest.
  mutual     A and B call each other and the lighter direction is at least half the heavier: no order between them.
  back call  A and B call each other and one direction is less than half the other: the light one is an exception,
             kept and marked, not used for depth.
  knot       a longer cycle left after that: its members share a depth.
  depth      0 for a module that calls no module; otherwise 1 + the deepest module it calls. Drawn bottom (0) to top.
  role       'driver' if it uses more methods on others than others use on it, else 'service'. No wires: 'alone'.
Left to right carries no fact, so the sheets say so.

  python3 tools/mapper.model/layers.py
Writes map/derived/layers.json
"""
import json, collections
F = json.load(open('map/derived/factory-facts.json')); I = json.load(open('map/derived/inside.json'))
MUTUAL = 0.5
w = collections.Counter(); detail = {}
def points_of(v):
    """Every call point of a module: (class that contains the call, (module, port, method, kind)). Each is in exactly one place."""
    for c in v.get('classes', []):
        for k in c['points']: yield c['name'], tuple(k)
    for h in v.get('helpers', []):
        for k in h['points']: yield h['name'], tuple(k)
    for e in v.get('elsewhere', []): yield e['caller'], (e['module'], e['port'], e['method'], e['kind'])
for c in F['conveyors']:
    v = I.get(c['owner'], {})
    pts = [(who, k) for who, k in points_of(v) if k[0] == c['other']]
    if not pts: continue
    ask = sum(k[3] == 'ask' for _, k in pts); chg = len(pts) - ask
    by_port = collections.defaultdict(set)
    for _, k in pts: by_port[k[1]].add(('?' if k[3] == 'ask' else '!') + k[2])
    never = sum(1 for e in v.get('unused', []) if e['module'] == c['other'])
    k = (c['owner'], c['other']); w[k] = len(pts)
    detail[k] = {'from': c['owner'], 'to': c['other'], 'ask': ask, 'change': chg, 'methods': len({k for _, k in pts}), 'never': never,
                 'ports': [{'port': p, 'methods': sorted(ms)} for p, ms in sorted(by_port.items())]}
mods = [m for m in F['modules'] if m != F['wiring']]
parent = {m: m for m in mods}
def find(x):
    while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
    return x
back = []; mutual = []
for (a, b), n in sorted(w.items()):
    r = w.get((b, a), 0)
    if not r or a > b: continue
    lo, hi = sorted((n, r))
    if lo / hi >= MUTUAL: parent[find(a)] = find(b); mutual.append([a, b])
    else: back.append([a, b] if n < r else [b, a])
edges = collections.defaultdict(set)
def build():
    edges.clear()
    for (a, b) in w:
        if [a, b] in back: continue
        ga, gb = find(a), find(b)
        if ga != gb: edges[ga].add(gb)
build()
knots = []
while True:                                   # merge any longer cycle (Tarjan would do; the graph is tiny)
    merged = False
    def reach(x, seen):
        for y in edges[x]:
            if y not in seen: seen.add(y); reach(y, seen)
        return seen
    for g in {find(m) for m in mods}:
        for h in reach(g, set()):
            if h != g and g in reach(h, set()): parent[find(g)] = find(h); knots.append(sorted([g, h])); merged = True; break
        if merged: break
    if not merged: break
    build()
depth = {}
def d(g):
    if g not in depth: depth[g] = 0 if not edges[g] else 1 + max(d(h) for h in edges[g])
    return depth[g]
wired = {m for k in w for m in k}
out = {'rule': {'mutual_ratio': MUTUAL}, 'modules': {}, 'pairs': list(detail.values()), 'mutual': mutual, 'back': back, 'knots': knots}
for m in mods:
    o = sum(n for (a, b), n in w.items() if a == m); i = sum(n for (a, b), n in w.items() if b == m)
    out['modules'][m] = {'depth': d(find(m)) if m in wired else None, 'group': sorted(x for x in mods if find(x) == find(m)), 'uses': o, 'used_by': i,
                         'role': 'alone' if m not in wired else 'driver' if o > i else 'service'}
json.dump(out, open('map/derived/layers.json', 'w'), indent=1)
for m, v in sorted(out['modules'].items(), key=lambda kv: -(kv[1]['depth'] if kv[1]['depth'] is not None else -1)):
    print(f"{m:>11} depth {v['depth']}  {v['role']:<8} uses {v['uses']:>3}  used by {v['used_by']:>3}  with {v['group'] if len(v['group']) > 1 else ''}")
print('mutual', mutual, '| back calls', back, '| knots', knots)
