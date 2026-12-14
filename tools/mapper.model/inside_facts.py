#!/usr/bin/env python3
"""S3 / D10: the inside of each module, as parts that add up. Facts only, except the NAMES of machines.

The layers, each a set of parts from the layer below (the roll-up rule, checked by rollup_check.py):
  work class   a class the kinds step calls application-service or query-handler. (Kind 'command' is a message a work
               class accepts, not a worker.) Its facts come from tracing the calls its methods actually make, stopping
               at the module's edge: what another module does with a call is that module's inside.
  machine      a named set of work classes. The name and the membership list come from the model's reading
               (map/model/factory.yaml); every member must exist in the code, and every fact shown on a machine is the
               union of its members' facts. Work classes in no machine are kept, under '(no machine)'.
  module       the union of its machines, plus port calls made by code no work class reaches ('elsewhere').
Per work class: ways in that reach it (web routes, operator commands, timed jobs: traced forward from every entry to the
first work classes it reaches); the things it handles (aggregate roots of its own module that its trace touches; if none,
the table of its own module it writes, else reads, most); tables; calls on the module's ports (module, port, method,
ask or change, from factory-facts); outside systems; whether it changes anything (its trace writes a table, reaches a
repository member that saves, reaches an aggregate or entity method that assigns its own fields, calls a changing port
method, or sends a changing HTTP verb).
Tables of other modules are attributed to the class that contains the read or write (the `foreign` list), so every such
table sits in exactly one column of a sheet.

  python3 tools/mapper.model/inside_facts.py
Writes map/derived/inside.json
"""
import json, os, collections
import yaml

R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')
K = {k['id']: k for k in jl('map/derived/kinds.jsonl')}
MR = {x['id']: x for x in jl('map/derived/member-roles.jsonl')}
ACT_ROLES = {'command', 'save', 'procedure'}         # the same roles factory_facts.py counts as acting
FACTS = json.load(open(os.path.join(R, 'map/derived/factory-facts.json')))
CX = json.load(open(os.path.join(R, 'map/derived/context.json')))
FY = yaml.safe_load(open(os.path.join(R, 'map/model/factory.yaml'))) if os.path.exists(os.path.join(R, 'map/model/factory.yaml')) else {}
wiring = FACTS['wiring']

def top(i):
    e = E.get(i)
    while e and e['level'] not in ('type', 'entry', 'table', 'external'):
        e = E.get(e.get('in_type') or e.get('parent') or '')
    if e and e['level'] == 'type':
        while (e.get('parent') or '').startswith('type:'): e = E[e['parent']]
    return e['id'] if e else None
mod = lambda i: (E.get(i) or {}).get('module')
kind = lambda t: K.get(t, {}).get('kind')
SKIP_SUB = {'construct', 'via-override'}
NO_EXPAND = {'composition-root', 'configuration', 'utility', 'exception', 'enumeration', 'unit-of-work'}
WORK = {'application-service', 'query-handler'}
KEPT = {'aggregate-root'}
def mem(i):
    e = E.get(i)
    if not e: return None
    if e['level'] in ('member', 'entry'): return i
    m = e.get('in_member')
    return m if m in E else None
nxt = collections.defaultdict(set); tbl = collections.defaultdict(dict); ext = collections.defaultdict(set)
callers_of = collections.defaultdict(set)          # member -> top types whose code calls it directly
W = {'inserts': 'write', 'updates': 'write', 'deletes': 'write', 'writes-column': 'write', 'reads-table': 'read'}
for r in REL:
    a = mem(r['src'])
    if not a: continue
    if r['type'] == 'calls':
        if r.get('sub') in SKIP_SUB: continue
        b = r['dst'] if r['dst'] in E and E[r['dst']]['level'] in ('member', 'entry') else None
        if b and b != a:
            nxt[a].add(b)
            if r.get('sub') != 'via-interface': callers_of[b].add(top(a))
    elif r['type'] in W:
        t = r['dst'][4:] if r['dst'].startswith('tbl:') else r['dst'][4:].rsplit('.', 1)[0]
        prev = tbl[a].get(t); tbl[a][t] = 'write' if 'write' in (prev, W[r['type']]) else 'read'
    elif r['type'] == 'calls-external':
        ext[a].add(r['dst'][4:])
touch = collections.defaultdict(set)              # every type a member touches: calls, references, property reads/writes
for r in REL:
    if r['type'] in ('calls', 'references', 'reads', 'writes'):
        a = mem(r['src'])
        if a and r['dst'] in E:
            t = top(r['dst'])
            if t and t.startswith('type:'): touch[a].add(t)
maps = collections.defaultdict(set)
for r in REL:
    if r['type'] in ('maps-to', 'persists-as') and r['dst'].startswith('tbl:') and r['src'] in E and E[r['src']]['level'] == 'type':
        maps[top(r['src'])].add(r['dst'][4:])
members_of = collections.defaultdict(list)
for e in E.values():
    if e['level'] == 'member': members_of[top(e['id'])].append(e['id'])
http_change = set()
if os.path.exists(os.path.join(R, 'map/facts/http-verbs.jsonl')):
    for v in jl('map/facts/http-verbs.jsonl'):
        if v['verb'] in ('POST', 'PUT', 'PATCH', 'DELETE'): http_change.add(v['member'])
port_kind = collections.defaultdict(list)          # (port id, method name) -> [(served module, kind, port name)]
port_member = {}                                   # (port id, method name) -> member id
for c in FACTS['conveyors']:
    for p in c['ports']:
        for mm in p['methods']: port_kind[(p['portId'], mm['name'])].append((c['other'], mm['kind'], p['port']))
for (pid, nm) in port_kind:
    for mid in members_of.get(pid, []):
        if E[mid]['name'] == nm: port_member[(pid, nm)] = mid
direct_kind = {}                                   # (calling module, called module, member id) -> (type name, member name, kind): calls with no port
for c in FACTS['conveyors']:
    for d in c.get('directMethods', []): direct_kind[(c['owner'], c['other'], d['id'])] = (d['type'], d['member'], d['kind'])
owner_of = CX.get('owners', {}); ref = CX.get('tableRefs', {})
# where each aggregate root is kept: the tables of the row shapes that share a repository or mapper with it
agg_tables = collections.defaultdict(set)
for t in E:
    if E[t]['level'] != 'type' or kind(t) not in ('repository-implementation', 'mapper'): continue
    tt = set().union(*[touch[x] for x in members_of[t]] or [set()])
    aggs = [x for x in tt if kind(x) in KEPT and mod(x) == mod(t)]
    tabs = set().union(*[maps[x] for x in tt] or [set()]) | {k for x in members_of[t] for k in tbl[x]}
    for a in aggs: agg_tables[a] |= {k for k in tabs if owner_of.get(k.split('.')[0]) == mod(t)}

def trace(start, home, stop_at=None):
    """Forward from the start members, inside module `home` (the wiring module is passed through)."""
    seen = set(start); q = collections.deque((s, 0) for s in start)
    kept = collections.Counter(); tables = {}; calls = set(); outside = set(); changes = False; hit = set()
    points = set(); through = set()            # (containing type, call) for every port call; home types walked through
    while q:
        a, d = q.popleft()
        if d > 14: continue
        ta = top(a)
        if mod(ta) == home:
            through.add(ta)
            for t, how in tbl[a].items(): tables[t] = 'write' if 'write' in (tables.get(t), how) else 'read'
            for tt in touch[a] | {ta}:
                if mod(tt) != home: continue
                if kind(tt) in KEPT: kept[tt] += 1
                for t in maps.get(tt, ()): tables.setdefault(t, 'maps')
            for x in ext[a]: outside.add(x)
            ra = set((MR.get(a) or {}).get('roles', []))
            if a in http_change or ('save' in ra and kind(ta) in ('repository', 'repository-implementation')) or ('command' in ra and kind(ta) in ('aggregate-root', 'entity')): changes = True
        if kind(ta) in NO_EXPAND and d > 0: continue
        for b in nxt[a]:
            if b in seen or E[b]['level'] == 'entry': continue
            tb = top(b); seen.add(b)
            if stop_at and tb in stop_at: hit.add(tb); continue
            pk = port_kind.get((tb, E[b]['name']))
            if pk and mod(tb) == home:                       # a call on one of this module's ports: record, do not follow
                for x in pk: calls.add((x[0], x[2], E[b]['name'], x[1])); points.add((ta, (x[0], x[2], E[b]['name'], x[1])))
                continue
            if mod(tb) in (home, wiring): q.append((b, d + 1))
            else:                                            # a call straight into another module, with no port
                dk = direct_kind.get((home, mod(tb), b))
                if dk: calls.add((mod(tb), '(no port) ' + dk[0], dk[1], dk[2])); points.add((ta, (mod(tb), '(no port) ' + dk[0], dk[1], dk[2])))
    if any(v == 'write' for v in tables.values()) or any(k[3] != 'ask' for k in calls): changes = True
    trace.points, trace.through = points, through
    return kept, tables, calls, outside, changes, hit

# tables of other modules, by the class that contains the access (write or map beats read)
foreign = collections.defaultdict(dict)
for r in REL:
    if r['type'] not in ('inserts', 'updates', 'deletes', 'writes-column', 'reads-table', 'maps-to', 'persists-as'): continue
    a = top(r['src']); d = r['dst']
    t = d[4:] if d.startswith('tbl:') else (d[4:].rsplit('.', 1)[0] if d.startswith('col:') else None)
    if not a or not t or a not in E or E[a]['level'] != 'type': continue
    own = owner_of.get(t.split('.')[0])
    if not own or own == mod(a) or not mod(a): continue
    how = 'read' if r['type'] == 'reads-table' else 'write'
    foreign[mod(a)][(a, t)] = 'write' if 'write' in (how, foreign[mod(a)].get((a, t))) else 'read'
out = {}
for m, f in FACTS['modules'].items():
    if m == wiring: continue
    work = sorted((t for t in E if E[t]['level'] == 'type' and E[t].get('module') == m and kind(t) in WORK and not (E[t].get('parent') or '').startswith('type:')), key=lambda t: E[t]['name'])
    things = {}
    def thing_ids(kept, tables):
        """The things a trace handles: every aggregate root it touches; if none, one table (written, else read, most used)."""
        if kept:
            for k in kept: things.setdefault(k, {'id': k, 'name': E[k]['name'], 'basis': 'aggregate', 'tables': sorted(agg_tables.get(k, ()), key=lambda x: -ref.get(x, 0))})
            return sorted(kept, key=lambda k: (-kept[k], E[k]['name']))
        own = {k: v for k, v in tables.items() if owner_of.get(k.split('.')[0]) == m}
        wr = [k for k, v in own.items() if v == 'write'] or [k for k, v in own.items() if v == 'maps']
        rd = [k for k, v in own.items() if v == 'read']
        pick = max(wr or rd, key=lambda x: (ref.get(x, 0), x)) if (wr or rd) else None
        if not pick: return []
        things.setdefault('tbl:' + pick, {'id': 'tbl:' + pick, 'name': pick, 'basis': 'table', 'tables': [pick]})
        return ['tbl:' + pick]
    classes = {}
    for t in work:
        kept, tables, calls, outside, changes, _ = trace(members_of[t], m)
        classes[t] = {'id': t, 'name': E[t]['name'], 'kind': kind(t), 'changes': changes, 'things': thing_ids(kept, tables),
                      'writes': sorted(k for k, v in tables.items() if v in ('write', 'maps')), 'reads': sorted(k for k, v in tables.items() if v == 'read'),
                      'calls': sorted(calls), 'outside': sorted(outside), 'ins': {'request': [], 'operator': [], 'schedule': []},
                      'points': sorted(k for (ty, k) in trace.points if ty == t), '_points': set(trace.points), '_through': set(trace.through) - {t}}
    work_set = set(work)
    # ways in: from every entry attributed to this module, forward to the first work classes reached
    loose_ins = collections.defaultdict(list)          # entries of this module that reach no work class
    for g in CX['triggers']:
        if g['module'] != m: continue
        label = (g['label'] + (' · ' + g['schedule'] if g.get('schedule') else '')) if g['kind'] == 'schedule' else (('/' if g['kind'] == 'request' and not g['label'].startswith('/') else '') + g['label'])
        any_hit = False
        for en in g['entries']:
            _, _, _, _, _, hit = trace([en['id']], m, stop_at=work_set)
            for t in hit:
                any_hit = True
                if label not in classes[t]['ins'][g['kind']]: classes[t]['ins'][g['kind']].append(label)
        if not any_hit and not g['label'].startswith('GET '): loose_ins[g['kind']].append(label)
    # machines: the model's named sets; members must exist; the rest is '(no machine)'
    by_name = {c['name']: t for t, c in classes.items()}
    type_names = {E[t]['name'] for t in E if E[t]['level'] == 'type' and E[t].get('module') == m}
    machines, placed, missing = [], set(), []
    for cap in ((FY.get('modules') or {}).get(m) or {}).get('capabilities') or []:
        ids = [by_name[n] for n in cap.get('commands') or [] if n in by_name]
        missing += [n for n in cap.get('commands') or [] if n not in type_names]
        ids = [i for i in ids if i not in placed]; placed |= set(ids)
        if ids: machines.append({'name': cap['name'], 'named_by': 'model', 'classes': ids})
    rest = [t for t in work if t not in placed]
    if rest: machines.append({'name': '(no machine)', 'named_by': 'none', 'classes': rest})
    # calls in from other modules: each served port traced from its adapter to the first work classes, else to things
    calls_in = []
    for c in FACTS['conveyors']:
        if c['other'] != m: continue
        for p in c['ports']:
            kept, tables, _, outside, _, hit = trace(members_of[p['viaId']], m, stop_at=work_set)
            calls_in.append({'from': c['owner'], 'port': p['port'], 'methods': [('?' if mm['kind'] == 'ask' else '!') + mm['name'] for mm in p['methods']],
                             'classes': sorted(hit), 'things': [] if hit else thing_ids(kept, tables), 'outside': sorted(outside)})
    # helpers: classes that are not work classes but hold port calls a work class reaches. Used by one machine: part of
    # that machine. Used by several: a shared part of the module, drawn once.
    machine_of = {i: mc['name'] for mc in machines for i in mc['classes']}
    users = collections.defaultdict(set); hpoints = collections.defaultdict(set)
    for t, c in classes.items():
        for (ty, k) in c['_points']:
            if ty != t and ty not in classes: hpoints[ty].add(k)
        for ty in c['_through']:
            if ty not in classes: users[ty].add(t)
    helpers = []
    for h, pts in sorted(hpoints.items(), key=lambda kv: E[kv[0]]['name']):
        ms = sorted({machine_of[u] for u in users[h]})
        helpers.append({'id': h, 'name': E[h]['name'], 'kind': kind(h), 'points': sorted(pts), 'machines': ms, 'scope': ms[0] if len(ms) == 1 else 'shared', 'users': sorted(users[h])})
    for mc in machines: mc['helpers'] = [h['id'] for h in helpers if h['scope'] == mc['name']]
    # call points no work class reaches, and port methods nothing calls. A call point is (class that contains the call, method).
    traced = {(ty, k) for c in classes.values() for (ty, k) in c['_points']}
    traced_keys = {k for (_, k) in traced}
    elsewhere, unused = [], []
    def offered():
        for c in FACTS['conveyors']:
            if c['owner'] != m: continue
            for p in c['ports']:
                for mm in p['methods']: yield (c['other'], p['port'], mm['name'], mm['kind']), port_member.get((p['portId'], mm['name']))
            for d in c.get('directMethods', []): yield (c['other'], '(no port) ' + d['type'], d['member'], d['kind']), d['id']
    for key, mid in offered():
        callers = {x for x in callers_of.get(mid, ()) if x in E and mod(x) in (m, wiring)}
        loose = [x for x in callers if (x, key) not in traced]
        for x in sorted(loose, key=lambda x: E[x]['name']):
            elsewhere.append({'module': key[0], 'port': key[1], 'method': key[2], 'kind': key[3], 'caller': E[x]['name'], 'callers': [E[x]['name']]})
        if not callers and key not in traced_keys: unused.append({'module': key[0], 'port': key[1], 'method': key[2], 'kind': key[3], 'callers': []})
    for c in classes.values(): del c['_points']; c['reaches'] = sorted(x for x in c.pop('_through') if x in hpoints)
    out[m] = {'module': m, 'classes': list(classes.values()), 'things': list(things.values()), 'machines': machines, 'missing_members': sorted(set(missing)),
              'foreign': [{'type': a, 'name': E[a]['name'], 'owner': owner_of[t.split('.')[0]], 'table': t, 'how': h} for (a, t), h in sorted(foreign[m].items())],
              'helpers': helpers, 'callsIn': calls_in, 'elsewhere': elsewhere, 'unused': unused, 'looseIns': dict(loose_ins)}
json.dump(out, open(os.path.join(R, 'map/derived/inside.json'), 'w'), indent=1)
for m, v in out.items():
    print(f"{m:>11}: {len(v['classes'])} work classes in {len(v['machines'])} machines ({sum(len(x['classes']) for x in v['machines'] if x['named_by'] == 'none')} in none), "
          f"{len(v['things'])} things, {sum(h['scope'] == 'shared' for h in v['helpers'])} shared helpers, {sum(h['scope'] != 'shared' for h in v['helpers'])} private, {len(v['elsewhere'])} call points elsewhere, {len(v['unused'])} never called")
