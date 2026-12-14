#!/usr/bin/env python3
"""The roll-up rule: every layer is exactly the sum of its parts. Fails (exit 1) when it is not.

  1. Machines partition the work classes: every member a machine names exists in the code and is a work class of that
     module; no class sits in two machines; every work class sits in exactly one (possibly '(no machine)').
  2. For every wire A -> B, the call points (class that contains the call, method called) counted on the system sheet
     equal the call points of A's machines (work classes and the helpers only that machine uses) + its shared helpers
     + code no work class reaches. And the methods offered are exactly the methods used + the methods never called.
  3. Every way in of a module either reaches a work class or is listed as reaching none.

  python3 tools/mapper.model/rollup_check.py
"""
import json, sys, collections
F = json.load(open('map/derived/factory-facts.json')); I = json.load(open('map/derived/inside.json')); CX = json.load(open('map/derived/context.json'))
bad = []
for m, v in I.items():
    ids = [c['id'] for c in v['classes']]; seen = collections.Counter(x for mc in v['machines'] for x in mc['classes'])
    if v['missing_members']: bad.append(f"{m}: the reading names classes that are not in the code: {v['missing_members']}")
    if any(n > 1 for n in seen.values()): bad.append(f"{m}: a class sits in two machines: {[k for k, n in seen.items() if n > 1]}")
    if set(seen) != set(ids): bad.append(f"{m}: machines do not cover the work classes: {set(ids) ^ set(seen)}")
    labels = collections.defaultdict(set)
    for c in v['classes']:
        for k, ls in c['ins'].items(): labels[k] |= set(ls)
    for k, ls in v['looseIns'].items(): labels[k] |= set(ls)
    for g in CX['triggers']:
        if g['module'] != m or g['label'].startswith('GET '): continue
        lab = (g['label'] + (' · ' + g['schedule'] if g.get('schedule') else '')) if g['kind'] == 'schedule' else (('/' if g['kind'] == 'request' and not g['label'].startswith('/') else '') + g['label'])
        if lab not in labels[g['kind']]: bad.append(f"{m}: way in '{lab}' is neither on a work class nor listed as reaching none")
L = json.load(open('map/derived/layers.json'))
print(f"{'wire':<24}{'system':>8} = {'machines':>9} + {'shared':>7} + {'elsewhere':>10}   {'methods':>8} {'never called':>13}")
for p in L['pairs']:
    v = I[p['from']]; to = p['to']
    cls = {c['id']: c for c in v['classes']}; mach = 0
    for mc in v['machines']:
        mach += sum(1 for i in mc['classes'] for k in cls[i]['points'] if k[0] == to) + sum(1 for h in v['helpers'] if h['id'] in mc.get('helpers', []) for k in h['points'] if k[0] == to)
    shared = sum(1 for h in v['helpers'] if h['scope'] == 'shared' for k in h['points'] if k[0] == to)
    els = sum(1 for e in v['elsewhere'] if e['module'] == to)
    tot = p['ask'] + p['change']
    print(f"{p['from'] + '->' + to:<24}{tot:>8} = {mach:>9} + {shared:>7} + {els:>10}   {p['methods']:>8} {p['never']:>13}")
    if tot != mach + shared + els: bad.append(f"{p['from']}->{to}: {tot} call points at the system level, {mach + shared + els} inside")
for c in F['conveyors']:
    v = I.get(c['owner'])
    if not v: continue
    offered = {(c['other'], p['port'], mm['name'], mm['kind']) for p in c['ports'] for mm in p['methods']} | \
              {(c['other'], '(no port) ' + d['type'], d['member'], d['kind']) for d in c.get('directMethods', [])}
    used = {tuple(k) for cl in v['classes'] for k in cl['points'] if k[0] == c['other']} | {tuple(k) for h in v['helpers'] for k in h['points'] if k[0] == c['other']} | \
           {(e['module'], e['port'], e['method'], e['kind']) for e in v['elsewhere'] if e['module'] == c['other']}
    un = {(e['module'], e['port'], e['method'], e['kind']) for e in v['unused'] if e['module'] == c['other']}
    if used - offered: bad.append(f"{c['id']}: calls to methods the wire does not offer: {sorted(used - offered)[:3]}")
    if (used | un) != offered or (used & un): bad.append(f"{c['id']}: used + never called is not what is offered ({len(used)} + {len(un)} vs {len(offered)})")
# tables of other modules: the classes' accesses together are exactly what the system sheet shows for the module
for m, v in I.items():
    sysv = collections.defaultdict(lambda: {'write': set(), 'read': set()})
    for l in CX['moduleStore']:
        o = CX['owners'].get(l['store'])
        if l['module'] == m and o and o != m: sysv[o]['write'] |= set(l['write']) | set(l['maps']); sysv[o]['read'] |= set(l['read'])
    ins = collections.defaultdict(lambda: {'write': set(), 'read': set()})
    for f in v.get('foreign', []): ins[f['owner']][f['how']].add(f['table'])
    for o in set(sysv) | set(ins):
        a = (sysv[o]['write'], sysv[o]['read'] - sysv[o]['write']); b = (ins[o]['write'], ins[o]['read'] - ins[o]['write'])
        if a != b: bad.append(f"{m} reaching into {o}'s tables: system sheet {len(a[0])} written {len(a[1])} read, inside {len(b[0])} written {len(b[1])} read")
for m, v in I.items():
    owned = collections.Counter(h for mc in v['machines'] for h in mc.get('helpers', []))
    if any(n > 1 for n in owned.values()): bad.append(f"{m}: a helper belongs to two machines")
print()
for b in bad: print('FAIL', b)
print('roll-up holds' if not bad else f'{len(bad)} failures'); sys.exit(1 if bad else 0)
