#!/usr/bin/env python3
"""S3 / D9: the system context: each high-level element and the connections between them. Facts only.

Elements
  trigger   what sets code running. request: web routes, grouped by the first path segment, per module they run;
            operator: CLI commands, grouped by name family (the part before the first '-' or space);
            schedule: one per background worker, with its timing read from its registration call.
  module    every module (role from the factory reading when present).
  store     every database schema.
  outside   every outside system.
Connections
  trigger -> module   the module whose code the entry calls first (entries in the wiring module: the modules
                      their own calls reach, excluding the wiring module)
  module  -> store    write (INSERT/UPDATE/DELETE, column writes), read (SELECT), maps (EF model maps a class of the
                      module to a table: it is read and/or written through EF; direction not extracted yet)
  module  -> module   the conveyors (factory-facts.json)
  module  -> outside  calls-external
  python3 tools/mapper.model/context_facts.py   -> map/derived/context.json
"""
import json, os, re, collections

R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')
FF = json.load(open(os.path.join(R, 'map/derived/factory-facts.json')))
wiring = FF['wiring']

def top(i):
    e = E.get(i)
    while e and e['level'] not in ('type', 'entry', 'table', 'external'):
        e = E.get(e.get('in_type') or e.get('parent') or '')
    if e and e['level'] == 'type':
        while (e.get('parent') or '').startswith('type:'): e = E[e['parent']]
    return e['id'] if e else None
mod = lambda i: (E.get(i) or {}).get('module')

# ---------------------------------------------------------------- the first modules an entry's own calls reach
first = collections.defaultdict(collections.Counter)
for r in REL:
    if r['type'] not in ('calls', 'references', 'reads'): continue
    a = top(r['src']); b = top(r['dst'])
    if not a or not b or not a.startswith('ent:') or not b.startswith('type:'): continue
    first[a][mod(b)] += 1

tcalls = collections.defaultdict(collections.Counter)   # type -> called types (type level), for walking through the wiring
for r in REL:
    if r['type'] == 'calls':
        a, b = top(r['src']), top(r['dst'])
        if a and b and a != b and b.startswith('type:'): tcalls[a][b] += 1
def targets(e):
    m = e.get('module')
    if m != wiring: return [m]
    # walk through classes of the wiring module until the calls reach other modules
    found = collections.Counter(); seen = {e['id']}; frontier = [e['id']]
    for _ in range(4):
        nxt = []
        for a in frontier:
            for b, n in (tcalls[a] if a.startswith('type:') else first_types[a]).items():
                if b in seen: continue
                seen.add(b)
                if mod(b) == wiring: nxt.append(b)
                elif mod(b): found[mod(b)] += n
        if found: break
        frontier = nxt
    t = [x for x, n in found.most_common()]
    return t[:3] or [wiring]
first_types = collections.defaultdict(collections.Counter)
for r in REL:
    if r['type'] in ('calls', 'references', 'reads'):
        a, b = top(r['src']), top(r['dst'])
        if a and b and a.startswith('ent:') and b.startswith('type:'): first_types[a][b] += 1

# ---------------------------------------------------------------- schedule text from the registration call
def schedule_of(e):
    try: line = open(os.path.join(R, e['file'])).read().splitlines()[e['start'] - 1]
    except Exception: return None
    m = re.search(r'Schedule\.At\(new TimeOnly\((\d+),\s*(\d+)\)', line)
    if m: return f'daily {int(m.group(1)):02d}:{int(m.group(2)):02d}' + (' ET' if 'Eastern' in line else '')
    m = re.search(r'Schedule\.Every\(TimeSpan\.From(Seconds|Minutes|Hours)\((\d+)\)', line)
    if m: return f'every {m.group(2)} {dict(Seconds="s", Minutes="min", Hours="h")[m.group(1)]}'
    return 'always running' if e.get('entryKind') == 'background' else None

# ---------------------------------------------------------------- triggers
groups = {}
def tgroup(kind, label, target, e):
    gid = f'trig:{kind}:{label}>{target}'
    g = groups.setdefault(gid, {'id': gid, 'kind': kind, 'label': label, 'module': target, 'entries': []})
    g['entries'].append({'id': e['id'], 'name': e['name'], 'schedule': schedule_of(e) if kind == 'schedule' else None})
for e in E.values():
    if e['level'] != 'entry': continue
    k = e.get('entryKind')
    for t in targets(e):
        if k == 'http':
            seg = re.sub(r'^(GET|POST|PUT|PATCH|DELETE)\s+\{group\}/?', '', e['name']).split('/')[0] or '/'
            seg = '{id}' if seg.startswith('{') else seg
            tgroup('request', seg, t, e)
        elif k == 'cli':
            tgroup('operator', re.split(r'[- ]', e['name'])[0], t, e)
        else:
            tgroup('schedule', e['name'], t, e)
for g in groups.values():
    if g['kind'] == 'schedule': g['schedule'] = g['entries'][0]['schedule']

# ---------------------------------------------------------------- module -> store, module -> outside
store = collections.defaultdict(lambda: {'write': set(), 'read': set(), 'maps': set()})
outside = collections.Counter()
ext_types = collections.defaultdict(set)
table_refs = collections.Counter()   # how many code relations touch each table: a rough measure of how central it is
for r in REL:
    a = top(r['src']); m = mod(a) if a else None
    if not m: continue
    d = r['dst']
    if r['type'] in ('inserts', 'updates', 'deletes', 'writes-column', 'reads-table', 'maps-to', 'persists-as'):
        t = d[4:] if d.startswith('tbl:') else (d[4:].rsplit('.', 1)[0] if d.startswith('col:') else None)
        if not t: continue
        how = 'read' if r['type'] == 'reads-table' else ('maps' if r['type'] in ('maps-to', 'persists-as') else 'write')
        store[(m, t.split('.')[0])][how].add(t)
        table_refs[t] += 1
    elif r['type'] == 'calls-external':
        outside[(m, d[4:])] += 1
        ext_types[(m, d[4:])].add(a)

# HTTP verbs used toward each outside system: every verb recorded on a member of the client classes that call it
verbs_by_type = collections.defaultdict(collections.Counter)
import os
if os.path.exists('map/facts/http-verbs.jsonl'):
    for l in open('map/facts/http-verbs.jsonl'):
        v = json.loads(l)
        if v['verb'] != 'SEND' and v['member'] in E: verbs_by_type[top(v['member'])][v['verb']] += 1
ext_verbs = {k: dict(sum((verbs_by_type[t] for t in ts), collections.Counter())) for k, ts in ext_types.items()}
modules = sorted({e['module'] for e in E.values() if e['level'] == 'type' and e.get('module')})
# who owns a schema: the module that maps or writes the most of its tables. A read by anyone else is a direct read of
# another module's tables (a shared-database integration that bypasses the ports).
own = {}
for (m, s2), v in store.items():
    k = len(v['write']) + len(v['maps'])
    if k and k > own.get(s2, ('', 0))[1]: own[s2] = (m, k)
shared = [{'module': m, 'store': s2, 'owner': own[s2][0], 'tables': sorted(v['read'])}
          for (m, s2), v in sorted(store.items()) if v['read'] and s2 in own and own[s2][0] != m and not v['write'] and not v['maps']]
schemas = sorted({k[1] for k in store})
out = {
    'wiring': wiring,
    'triggers': sorted(groups.values(), key=lambda g: (g['kind'], g['label'])),
    'modules': modules,
    'stores': schemas,
    'outside': sorted({k[1] for k in outside}),
    'moduleStore': [{'module': m, 'store': s, 'write': sorted(v['write']), 'read': sorted(v['read']), 'maps': sorted(v['maps'])}
                    for (m, s), v in sorted(store.items())],
    'moduleOutside': [{'module': m, 'system': x, 'n': n, 'verbs': ext_verbs.get((m, x), {})} for (m, x), n in sorted(outside.items())],
    'owners': {s2: o[0] for s2, o in own.items()},
    'tableRefs': dict(table_refs.most_common()),
    'sharedReads': shared,
    'moduleModule': [{'owner': c['owner'], 'other': c['other'], 'id': c['id'], 'weight': c['weight']} for c in FF['conveyors']],
}
json.dump(out, open(os.path.join(R, 'map/derived/context.json'), 'w'), indent=1)
print(len(out['triggers']), 'trigger groups:', collections.Counter(g['kind'] for g in out['triggers']))
print(len(schemas), 'stores', schemas)
print(len(out['moduleStore']), 'module-store links;', len(out['moduleOutside']), 'module-outside;', len(out['moduleModule']), 'module-module')
for g in out['triggers']:
    if g['kind'] == 'schedule': print('  schedule', g['label'], '->', g['module'], '|', g['schedule'])
