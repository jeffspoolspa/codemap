#!/usr/bin/env python3
"""D16. Traffic: every way in followed across groups, and the counts that follow from all of them together.

A route is one way in and everything it can reach: the groups it passes, the connections it uses, and its endings
(a schema written, another program called). Traffic on a connection is the number of routes that use it.

How a route is followed across groups: from the way in, through each port to the group that answers it, and on from
there with everything that port's door can reach (wiring.json). That is the door as a whole, not the one method, so a
route may be credited with a little more than it truly reaches. It never misses a connection.

Counts overlap on purpose: a route with three endings counts at each of them.   -> map/derived/traffic.json
"""
import json, collections
W = json.load(open('map/derived/wiring.json'))
door = {(m, d['from'], d['port']): d for m, w in W.items() for d in w['doors']}

def follow(M, lines, seen, r):
    for l in lines:
        if l['to'] == 'schema':
            r['data'].setdefault(l['schema'], set()).add(l['how']); r['reach'].add((M, l['schema'], l.get('owner')))
        elif l['to'] == 'outside': r['outside'].add(l['name'])
        else:
            O = l['module']; r['edges'].add((M, O)); r['groups'].add(O); k = (O, M, l['port'])
            if k in door and k not in seen: seen.add(k); follow(O, door[k]['lines'], seen, r)

routes = []
for M, w in sorted(W.items()):
    for x in w['ways']:
        r = {'group': M, 'kind': x['kind'], 'label': x['label'], 'groups': {M}, 'edges': set(), 'data': {}, 'outside': set(), 'reach': set()}
        follow(M, x['lines'], set(), r); routes.append(r)
edge = collections.Counter(e for r in routes for e in r['edges'])
cross = collections.Counter(g for r in routes for g in r['groups'])
stay = collections.Counter(r['group'] for r in routes if len(r['groups']) == 1)
wrote = collections.Counter(s for r in routes for s, h in r['data'].items() if 'write' in h)
outs = collections.Counter(n for r in routes for n in r['outside'])
stray = collections.Counter((g, s, o) for r in routes for (g, s, o) in r['reach'] if o and o != g)
kinds = collections.Counter((frozenset(r['groups']), frozenset(s for s, h in r['data'].items() if 'write' in h), frozenset(r['outside'])) for r in routes)
out = {'routes': [{'group': r['group'], 'kind': r['kind'], 'label': r['label'], 'groups': sorted(r['groups']), 'edges': sorted(map(list, r['edges'])),
                   'writes': sorted(s for s, h in r['data'].items() if 'write' in h), 'reads': sorted(s for s, h in r['data'].items() if 'write' not in h), 'outside': sorted(r['outside'])} for r in routes],
       'edge': [{'from': a, 'to': b, 'routes': n} for (a, b), n in sorted(edge.items())],
       'crossroads': dict(cross), 'stay': dict(stay), 'written': dict(wrote), 'outside': dict(outs),
       'stray': [{'group': g, 'schema': s, 'owner': o, 'routes': n} for (g, s, o), n in sorted(stray.items())],
       'kinds': len(kinds), 'ways': len(routes)}
json.dump(out, open('map/derived/traffic.json', 'w'), indent=1, sort_keys=True)
pairs = {(d['from'], m) for m, w in W.items() for d in w['doors']}
print(f"{len(routes)} routes, {len(edge)} connections carry traffic of {len(pairs)} that have a door, {len(kinds)} kinds of route, {sum(stay.values())} stay in one group")
print('doors no route reaches:', sorted(pairs - set(edge)))
