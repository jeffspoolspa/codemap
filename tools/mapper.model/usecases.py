#!/usr/bin/env python3
"""S3 / D8: use-case traces. Facts only; the machines they start from come from the factory reading.

For each machine (capability) in map/model/factory.yaml: start at its command classes and the entries named as its
doors, follow calls forward (direct, through interfaces to implementations, handlers), across modules, until the
calls run out or reach a table or an outside system. Every class reached is credited to the machine whose command
reached it first ("owner"); the trace records:
  steps     owner machine -> next machine (in any module), with the port interfaces crossed on the way
  tables    machine -> table, read (SELECT / EF query) or write (INSERT / UPDATE / DELETE / column writes) or maps
  outside   machine -> outside system
  modules   every module the trace enters
Classes that belong to no machine are credited to the machine that reached them; the count is kept as 'helpers'.

  python3 tools/mapper.model/usecases.py
Writes map/derived/usecases.json
"""
import json, os, collections
import yaml

R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')
K = {k['id']: k for k in jl('map/derived/kinds.jsonl')}
F = yaml.safe_load(open(os.path.join(R, 'map/model/factory.yaml')))
FACTS = json.load(open(os.path.join(R, 'map/derived/factory-facts.json')))

def top(i):
    e = E.get(i)
    while e and e['level'] not in ('type', 'entry', 'table', 'external'):
        e = E.get(e.get('in_type') or e.get('parent') or '')
    if e and e['level'] == 'type':
        while (e.get('parent') or '').startswith('type:'): e = E[e['parent']]
    return e['id'] if e else None
mod = lambda i: (E.get(i) or {}).get('module')

# What a trace does not follow: building a data shape is not doing work ('construct'); an override fan-out
# (ToString, GetUtcNow) is not a step of the use case ('via-override'). What it passes through without
# expanding: wiring, settings and shared technical plumbing (their own calls are not this use case's steps).
SKIP_SUB = {'construct', 'via-override'}
NO_EXPAND = {'composition-root', 'configuration', 'utility', 'exception', 'enumeration', 'unit-of-work'}
MAPPED = {'persistence-model', 'repository-implementation'}
# method-level forward graph: a step is a call one method actually makes, not anything its class does
def mem(i):
    e = E.get(i)
    if not e: return None
    if e['level'] in ('member', 'entry'): return i
    m = e.get('in_member')
    return m if m in E else None
def tof(m):                                       # the top type of a member (an entry stands for itself)
    return top(m)
nxt = collections.defaultdict(set); tbl = collections.defaultdict(dict); ext = collections.defaultdict(set); via_iface = {}
W = {'inserts': 'write', 'updates': 'write', 'deletes': 'write', 'writes-column': 'write', 'reads-table': 'read'}
for r in REL:
    a = mem(r['src'])
    if not a: continue
    if r['type'] == 'calls':
        if r.get('sub') in SKIP_SUB: continue
        b = r['dst'] if r['dst'] in E and E[r['dst']]['level'] in ('member', 'entry') else None
        if b and b != a:
            nxt[a].add(b)
            if r.get('sub') == 'via-interface': via_iface[(a, b)] = True
    elif r['type'] in W:
        t = r['dst'] if r['dst'].startswith('tbl:') else 'tbl:' + r['dst'][4:].rsplit('.', 1)[0]
        prev = tbl[a].get(t); tbl[a][t] = 'write' if 'write' in (prev, W[r['type']]) else 'read'
    elif r['type'] == 'calls-external':
        ext[a].add(r['dst'])
maps = collections.defaultdict(set)              # persistence types -> tables they map to
for r in REL:
    if r['type'] in ('maps-to', 'persists-as') and r['dst'].startswith('tbl:') and r['src'] in E and E[r['src']]['level'] == 'type':
        maps[top(r['src'])].add(r['dst'])
ifaces_of = collections.defaultdict(set)          # class -> first-party interfaces it implements
for r in REL:
    if r['type'] == 'implements' and r['src'] in E and r['dst'] in E and E[r['dst']].get('typeKind') == 'interface':
        ifaces_of[r['src']].add(r['dst'])
members_of = collections.defaultdict(list)
for e in E.values():
    if e['level'] == 'member': members_of[top(e['id'])].append(e['id'])

machine_of = {}                                   # type id -> (module, machine name)
entry_by_name = collections.defaultdict(dict)
for e in E.values():
    if e['level'] == 'entry': entry_by_name[e.get('module')][e['name']] = e['id']
for m, fm in (F.get('modules') or {}).items():
    names = {E[t]['name']: t for t in E if E[t]['level'] == 'type' and E[t].get('module') == m and not (E[t].get('parent') or '').startswith('type:')}
    for c in fm.get('capabilities') or []:
        for cmd in c.get('commands') or []:
            if cmd in names: machine_of[names[cmd]] = (m, c['name'])
wiring = FACTS['wiring']

out = []
for m, fm in (F.get('modules') or {}).items():
    for c in fm.get('capabilities') or []:
        me = (m, c['name'])
        seeds = [t for t, mm in machine_of.items() if mm == me]
        doors = []
        for d in c.get('doors') or []:
            eid = entry_by_name.get(m, {}).get(d) or entry_by_name.get(wiring, {}).get(d)
            if eid: doors.append(eid)
        start = [mm for t in seeds for mm in members_of[t]]
        owner = {x: me for x in start}; via = {x: [] for x in start}; depth = {x: 0 for x in start}
        q = collections.deque(start)
        for d in doors:
            for b in nxt[d]:
                if b not in owner: owner[b] = machine_of.get(tof(b), me); via[b] = []; depth[b] = 1; q.append(b)
        steps = collections.Counter(); ports = collections.defaultdict(set); tables = {}; outside = collections.Counter()
        seen_mods = set(); seen_types = set(); reaches = collections.defaultdict(set)
        while q:
            a = q.popleft(); oa = owner[a]; ta = tof(a)
            if depth[a] > 14: continue
            seen_mods.add(mod(a)); seen_types.add(ta)
            for t, how in tbl[a].items():
                k = (oa, t); tables[k] = 'write' if 'write' in (tables.get(k), how) else (tables.get(k) or how)
            for x in ext[a]: outside[(oa, x)] += 1
            if K.get(ta, {}).get('kind') in NO_EXPAND and depth[a] > 0: continue
            for b in nxt[a]:
                if b in owner or E[b]['level'] == 'entry': continue
                tb = tof(b)
                ob = machine_of.get(tb, oa)
                crossed = [E[tb]['name']] if E[tb].get('typeKind') == 'interface' else []
                if via_iface.get((a, b)):          # called through an interface: the port is that interface
                    crossed += [E[i]['name'] for i in ifaces_of[tb] if any(E[x]['name'] == E[b]['name'] for x in members_of[i])]
                v = via[a] + crossed
                if ob != oa:
                    steps[(oa, ob)] += 1
                    for p in v: ports[(oa, ob)].add(p)
                    v = []
                elif mod(tb) not in (oa[0], wiring, None):
                    reaches[(oa, mod(tb))].add(tb)
                    for p in v: ports[(oa, ('', mod(tb)))].add(p)
                owner[b] = ob; via[b] = v; depth[b] = depth[a] + 1; q.append(b)
        for t in seen_types:                          # persistence shapes the trace touched: the tables they map
            if K.get(t, {}).get('kind') in MAPPED:
                for tb in maps[t]:
                    k = (owner.get(next((x for x in owner if tof(x) == t), None), me), tb)
                    tables.setdefault(k, 'maps')
        out.append({
            'id': f'{m}/{c["name"]}', 'module': m, 'machine': c['name'], 'summary': c.get('summary'),
            'doors': [{'id': d, 'name': E[d]['name'], 'module': mod(d)} for d in doors],
            'commands': [E[s]['name'] for s in seeds],
            'steps': [{'from': list(a), 'to': list(b), 'n': n, 'ports': sorted(ports[(a, b)])} for (a, b), n in steps.most_common()],
            'tables': [{'from': list(a), 'table': t[4:], 'how': how} for (a, t), how in sorted(tables.items(), key=lambda x: (x[0][1]))],
            'outside': [{'from': list(a), 'system': x[4:], 'n': n} for (a, x), n in outside.most_common()],
            'reaches': [{'from': list(a), 'module': m2, 'classes': sorted(E[t]['name'] for t in ts)[:30], 'n': len(ts),
                         'ports': sorted(ports[(a, ('', m2))])} for (a, m2), ts in sorted(reaches.items(), key=lambda x: -len(x[1]))],
            'modules': sorted(x for x in seen_mods if x),
            'reached': len(seen_types)})

json.dump(out, open(os.path.join(R, 'map/derived/usecases.json'), 'w'), indent=1)
print(len(out), 'use cases')
for u in out:
    print(f"{u['id']:<52} reached {u['reached']:>4}  steps {len(u['steps']):>3}  tables {len(u['tables']):>3}  outside {len(u['outside'])}  modules {u['modules']}")
