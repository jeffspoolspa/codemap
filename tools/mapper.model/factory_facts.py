#!/usr/bin/env python3
"""S3 / D7: the facts the factory view is drawn from. Facts only; the model names and groups them (S4).

Per module:
  doors     its entries (http routes, cli commands, background workers), grouped by kind
  storage   the tables its types map to or write, grouped by schema
  outside   the outside systems its types call
  clock     the modules that register scheduled jobs with another module's Schedule/SweeperRegistration
            (found as: a module root calling a type in another module that a background entry runs)
  commands  its Application commands, application services and query handlers (names + ids)
Conveyors, one per (port owner, other module) pair:
  via-port  a port (interface) owned by module A, implemented by a class in a third module (the wiring module)
            or in B, whose implementation calls into module B.
            direction: the port's members' roles. query/load only -> A pulls goods from B; any command/save/
            procedure/send -> A pushes to B. Both -> both.
            goods: the types in the port's member signatures, plus the B types the implementation uses.
  direct    a type in A calling or referencing a type in B with no port between (A, B not the wiring module).
The wiring module is the host: the one project the build files mark as a runnable program. Its adapters are the conveyors.

  python3 tools/mapper.model/factory_facts.py
Writes map/derived/factory-facts.json
"""
import json, os, re, collections

R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')
K = {k['id']: k for k in jl('map/derived/kinds.jsonl')}
MR = {m['id']: m for m in jl('map/derived/member-roles.jsonl')}

def top(i):
    e = E.get(i)
    while e and e['level'] not in ('type', 'entry', 'table', 'external'):
        e = E.get(e.get('in_type') or e.get('parent') or '')
    if e and e['level'] == 'type':
        while (e.get('parent') or '').startswith('type:'): e = E[e['parent']]
    return e['id'] if e else None
def mod(i): return (E.get(i) or {}).get('module')
def name(i): return (E.get(i) or {}).get('name')

types = {i: e for i, e in E.items() if e['level'] == 'type'}
modules = sorted({e['module'] for e in types.values() if e.get('module')})
# the wiring module is the host: the project the build files mark as a runnable program (map/facts/projects.json),
# not a project that happens to hold a class called Program
_hosts = json.load(open(os.path.join(R, 'map/facts/projects.json')))['hosts'] if os.path.exists(os.path.join(R, 'map/facts/projects.json')) else []
assert len(_hosts) == 1, f'this step handles one host; the build files give {_hosts}'
wiring = _hosts[0]
members_of = collections.defaultdict(list)
for e in E.values():
    if e['level'] == 'member': members_of[e['parent']].append(e['id'])

lift = collections.Counter()                       # (top src, top dst, type) -> n
for r in REL:
    if r['type'] in ('contains',): continue
    a = top(r['src']); d = r['dst']
    if d.startswith('col:'): d = 'tbl:' + d[4:].rsplit('.', 1)[0]
    b = d if d.startswith(('tbl:', 'ext:')) else top(d)
    if a and b and a != b: lift[(a, b, r['type'])] += 1
out_of = collections.defaultdict(list)
for (a, b, t), n in lift.items(): out_of[a].append((b, t, n))

calls_by_type = collections.defaultdict(list)       # top type -> called member ids (first-party)
for r in REL:
    if r['type'] == 'calls' and r['dst'] in E and E[r['dst']]['level'] == 'member':
        a = top(r['src'])
        if a: calls_by_type[a].append(r['dst'])
# acts: a member that changes state or sends, itself or through anything it calls (interfaces followed to their
# implementations). Interface members have no body, so without this every port looks like a read.
# Sending counts as acting only when the HTTP verb says it asks the other side to change something. A GET is a
# question. Verbs come from E5 (map/facts/http-verbs.jsonl): HttpClient method names and HttpMethod.X literals,
# recorded on the member where they appear. A shared helper that only forwards a verb it was handed is neither.
ACT = {'command', 'save', 'procedure'}
WRITE_VERBS = {'POST', 'PUT', 'PATCH', 'DELETE'}
http_verbs = collections.defaultdict(set)
import os
if os.path.exists('map/facts/http-verbs.jsonl'):
    for l in open('map/facts/http-verbs.jsonl'):
        v = json.loads(l); http_verbs[v['member']].add(v['verb'])
callees = collections.defaultdict(set)
for r in REL:
    if r['type'] == 'calls' and r['dst'] in E and E[r['dst']]['level'] == 'member': callees[r['src']].add(r['dst'])
impl_member = collections.defaultdict(set)          # interface member -> implementing members (same name on implementors)
mem_by_type_name = {(E[m]['parent'], E[m]['name']) : m for m in E if E[m]['level'] == 'member'}
for r in REL:
    if r['type'] == 'implements' and r['dst'] in E and r['src'] in E:
        for (t, nm), mid in list(mem_by_type_name.items()):
            if t == r['dst'] and (r['src'], nm) in mem_by_type_name: impl_member[mid].add(mem_by_type_name[(r['src'], nm)])
acts = {m for m, x in MR.items() if set(x.get('roles', [])) & ACT} | {m for m, v in http_verbs.items() if v & WRITE_VERBS}
changed = True
while changed:
    changed = False
    for m in list(callees) + list(impl_member):
        if m in acts: continue
        if any(c in acts for c in callees.get(m, ())) or any(c in acts for c in impl_member.get(m, ())):
            acts.add(m); changed = True

implementors = collections.defaultdict(set)
for r in REL:
    if r['type'] == 'implements' and r['dst'] in types and r['src'] in types: implementors[r['dst']].add(r['src'])

# ---------------------------------------------------------------- per module facts
facts = {}
for m in modules:
    ts = [t for t, e in types.items() if e.get('module') == m and not (e.get('parent') or '').startswith('type:')]
    entries = [e for e in E.values() if e['level'] == 'entry' and e.get('module') == m]
    doors = collections.defaultdict(list)
    for e in sorted(entries, key=lambda e: e['name']): doors[e.get('entryKind') or 'other'].append({'id': e['id'], 'name': e['name']})
    storage = collections.defaultdict(collections.Counter); reads = collections.defaultdict(collections.Counter); outside = collections.Counter()
    for t in ts:
        for b, ty, n in out_of[t]:
            if b.startswith('tbl:') and ty in ('maps-to', 'persists-as', 'inserts', 'updates', 'deletes', 'writes-column'):
                storage[b[4:].split('.')[0]][b[4:]] += n
            elif b.startswith('tbl:') and ty == 'reads-table':
                reads[b[4:].split('.')[0]][b[4:]] += n
            if b.startswith('ext:') and ty == 'calls-external': outside[b[4:]] += n
    cmds = [{'id': t, 'name': name(t), 'kind': K[t]['kind']} for t in ts
            if K.get(t, {}).get('kind') in ('application-service', 'command', 'query-handler')]
    facts[m] = {'module': m, 'classes': len(ts), 'wiring': m == wiring,
                'kinds': dict(collections.Counter(K[t]['kind'] for t in ts if t in K)),
                'decisions': sum((K.get(t, {}).get('roles') or {}).get('policy', 0) for t in ts),
                'doors': dict(doors), 'storage': {s: dict(c) for s, c in storage.items()},
                'readsTables': {s: dict(c) for s, c in reads.items() if s not in storage}, 'outside': dict(outside),
                'commands': sorted(cmds, key=lambda c: c['name']), 'clockFrom': None, 'clockWakes': []}

# ---------------------------------------------------------------- doors in the wiring module, by the modules they reach
reach = collections.defaultdict(collections.Counter)
for e in E.values():
    if e['level'] == 'entry' and e.get('module') == wiring:
        for b, ty, n in out_of[e['id']]:
            if b in types and mod(b) not in (wiring, None) and ty in ('calls', 'references', 'reads'): reach[e['id']][mod(b)] += n
for eid, c in reach.items():
    for m in c:
        facts[m].setdefault('doorsViaWiring', []).append({'id': eid, 'name': E[eid]['name'], 'kind': E[eid].get('entryKind')})
for m in facts: facts[m]['doorsViaWiring'] = sorted(facts[m].get('doorsViaWiring', []), key=lambda d: d['name'])

# ---------------------------------------------------------------- clock: module roots calling another module's scheduling types
bg_files = {e['file'] for e in E.values() if e['level'] == 'entry' and e.get('entryKind') == 'background'}
for (a, b, t), n in lift.items():
    if t != 'calls' or a not in types or b not in types: continue
    ma, mb = mod(a), mod(b)
    if ma == mb or not ma or not mb: continue
    if K.get(a, {}).get('kind') == 'composition-root' and types[b].get('file') in bg_files | {f for f in (types[x].get('file') for x in types if mod(x) == mb)} \
       and re.search(r'(Schedule|Sweeper)', name(b) or ''):
        if ma != wiring and ma not in facts[mb]['clockWakes']: facts[mb]['clockWakes'].append(ma)

# ---------------------------------------------------------------- conveyors
conv = {}
def key(a, b): return f'{a}->{b}'
NORET = {'System.Void', 'void', 'System.Threading.Tasks.Task', 'System.Threading.Tasks.ValueTask', None, ''}
import re
PLAIN = {'IReadOnlyDictionary', 'IDictionary', 'Dictionary', 'HashSet', 'ISet', 'Func', 'Action', 'Nullable', 'CancellationToken', 'Exception', 'Guid', 'string', 'int', 'long', 'bool', 'decimal', 'DateOnly', 'DateTime', 'DateTimeOffset', 'TimeSpan', 'object'}
def short(t):
    # drop namespaces and the async/collection wrappers, keep the named shapes a reader recognises
    t = re.sub(r'[A-Za-z_][\w]*\.', '', t or '')
    t = re.sub(r'\b(Task|ValueTask|IReadOnlyList|IReadOnlyCollection|IEnumerable|List|IAsyncEnumerable)<', '<', t)
    return sorted({x for x in re.findall(r'[A-Za-z_]\w*', t) if x not in PLAIN and x not in ('Bills', 'Skipped')})
def accepts_of(sig, name):
    # the parameter list is the parentheses right after the method name (a tuple return type has its own)
    k = (sig or '').find('.' + name + '(')
    if k < 0: return []
    inner = sig[k + len(name) + 2:sig.rindex(')')]
    parts, depth, cur = [], 0, ''
    for ch in inner:
        depth += ch in '<(' ; depth -= ch in '>)'
        if ch == ',' and depth == 0: parts.append(cur); cur = ''
        else: cur += ch
    if cur.strip(): parts.append(cur)
    types = [' '.join(p.strip().split(' ')[:-1]) for p in parts]
    return sorted({x for t in types if 'CancellationToken' not in t for x in short(t)} or {'plain values'} if types else set())
def gives_of(vt):
    if (vt or '') in NORET: return []
    return short(vt) or ['plain values']
def wire_kind(returns, act):
    return 'tell+reply' if act and returns else 'tell' if act else 'ask' if returns else 'tell'
# which modules one implementing member reaches (through other members of the wiring module), so a port whose adapter
# serves two modules gives each wire only the methods that really land there
mtouch = collections.defaultdict(set)
for r in REL:
    if r['type'] in ('calls', 'references') and r['dst'] in E:
        a = r['src'] if E.get(r['src'], {}).get('level') == 'member' else E.get(r['src'], {}).get('in_member')
        t = top(r['dst'])
        if a and t and t in types and types[t].get('module'): mtouch[a].add(t)
def lands_in(member, home):
    seen = {member}; q = [member]; mods_ = set()
    while q:
        a = q.pop()
        for t in mtouch.get(a, ()):
            if types[t]['module'] not in (home, wiring): mods_.add(types[t]['module'])
        for b in callees.get(a, ()):
            if b not in seen and mod(top(b)) == wiring: seen.add(b); q.append(b)
    return mods_
def port_methods(p, impl=None, other=None):
    out = []
    keep = None
    if impl and other and mod(impl) == wiring:
        landing = {mid: set().union(*[lands_in(x, mod(p)) for x in impl_member.get(mid, ()) if top(x) == impl] or [set()]) for mid in members_of[p]}
        if any(other in v for v in landing.values()): keep = {mid for mid, v in landing.items() if other in v}
    for mid in members_of[p]:
        e = E[mid]
        if e.get('memberKind') != 'method': continue
        if keep is not None and mid not in keep: continue
        returns = (e.get('valueType') or '') not in NORET
        act = mid in acts or any(x in acts for x in impl_member.get(mid, ()))
        out.append({'name': e['name'], 'kind': wire_kind(returns, act), 'returns': returns, 'acts': act, 'signature': e.get('signature'),
                    'accepts': accepts_of(e.get('signature'), e['name']), 'gives': gives_of(e.get('valueType'))})
    return out
def add(owner, other, how, port, impl, goods, direction, n):
    k = key(owner, other)
    c = conv.setdefault(k, {'id': k, 'owner': owner, 'other': other, 'ports': [], 'direct': [], 'goods': collections.Counter(),
                            'pull': 0, 'push': 0, 'weight': 0})
    if how == 'port':
        if not any(x['portId'] == port for x in c['ports']):
            c['ports'].append({'port': name(port), 'portId': port, 'via': name(impl), 'viaId': impl, 'viaModule': mod(impl), 'direction': direction, 'methods': port_methods(port, impl, other)})
    else:
        c['direct'].append({'from': name(port), 'to': name(impl), 'n': n})
    for g in goods: c['goods'][g] += 1
    if direction in ('pull', 'both'): c['pull'] += 1
    if direction in ('push', 'both'): c['push'] += 1
    c['weight'] += n

for p, ims in sorted(implementors.items()):
    e = types[p]
    if e.get('typeKind') != 'interface' or not e.get('module'): continue
    owner = e['module']
    roles = collections.Counter(r for mid in members_of[p] for r in (MR.get(mid) or {}).get('roles', []))
    sig_types = set()
    for mid in members_of[p]:
        for b, ty, n in out_of.get(mid, []): pass
    for (a, b, ty), n in lift.items():
        if a == p and b in types and ty == 'references': sig_types.add(b)
    for im in sorted(ims):                             # a fixed order: when a port has two implementations in one project, the same one is taken every run
        mi = mod(im)
        if mi == owner and mi != wiring: continue
        reached = collections.Counter()
        for b, ty, n in out_of[im]:
            if b in types and ty in ('calls', 'references') and mod(b) not in (owner, mi, None): reached[mod(b)] += n
        if mi != owner and mi != wiring: reached[mi] += 1          # implemented directly in the other module
        for other, n in reached.items():
            # direction: what the implementation does in `other`. Calls to members there that change state
            # (command/save/procedure/send/handler roles) = the owner pushes work; only reads = the owner pulls.
            called = [d for mm in members_of[im] for r in REL if False for d in ()]
            act = collections.Counter()
            for mm in members_of[im]:
                for b, ty, k in out_of.get(mm, []):
                    pass
            for r in calls_by_type[im]:
                if mod(r) == other or (other == mi and mod(r) == mi):
                    act['command' if r in acts else 'query'] += 1
            if other == mi and mi != wiring:
                for mm in members_of[im]:
                    for x in (MR.get(mm) or {}).get('roles', []): act[x] += 1
            w = act['command'] + act['save'] + act['procedure'] + act['send'] + act['handler']
            q = act['query'] + act['load']
            direction = 'push' if w and not q else ('both' if w else 'pull')
            goods = {name(t) for t in sig_types if mod(t) in (owner, other)} | \
                    {name(b) for b, ty, k in out_of[im] if b in types and mod(b) == other and K.get(b, {}).get('kind') in
                     ('dto', 'read-model', 'command', 'value-object', 'aggregate-root', 'entity', 'domain-event', 'persistence-model')}
            add(owner, other, 'port', p, im, goods, direction, n)

for (a, b, ty), n in lift.items():
    if ty not in ('calls', 'references') or a not in types or b not in types: continue
    ma, mb = mod(a), mod(b)
    if not ma or not mb or ma == mb or wiring in (ma, mb): continue
    if K.get(b, {}).get('kind') in ('composition-root',): continue
    add(ma, mb, 'direct', a, b, [name(b)] if K.get(b, {}).get('kind') in ('dto', 'read-model', 'command', 'value-object') else [], 'direct', n)

via_port = {(c['owner'], c['other']) for c in conv.values() if c['ports']}
for k in list(conv):
    c = conv[k]
    if not c['ports'] and (c['other'], c['owner']) in via_port: del conv[k]; continue
    if c['other'] == wiring or facts[c['other']]['clockWakes'] or facts[c['owner']]['clockWakes']:
        if not c['ports'] or c['other'] == wiring: del conv[k]; continue
# direct calls (no port): type each called member of the other module the same way
direct_calls = collections.defaultdict(list)
for r in REL:
    # a call that reaches the other module through an interface is the port call itself, already counted on the port
    if r['type'] != 'calls' or r.get('sub') in ('construct', 'via-interface', 'via-override'): continue
    a, b = top(r['src']), r['dst']
    if not a or b not in E or E[b]['level'] != 'member': continue
    ma, mb = mod(a), mod(b)
    if ma and mb and ma != mb and wiring not in (ma, mb): direct_calls[(ma, mb)].append(b)
conveyors = []
for c in conv.values():
    kinds = collections.Counter(m['kind'] for p in c['ports'] for m in p['methods'])
    dm = []
    for b in sorted(set(direct_calls.get((c['owner'], c['other']), []))):
        e = E[b]; returns = (e.get('valueType') or '') not in NORET; act = b in acts
        tname = E[top(b)]['name'] if top(b) in E else E[e['parent']]['name']
        dm.append({'id': b, 'type': tname, 'member': e['name'], 'name': f"{tname}.{e['name']}", 'kind': wire_kind(returns, act), 'signature': e.get('signature')}); kinds[wire_kind(returns, act)] += 1
    c['directMethods'] = dm
    c['kinds'] = dict(kinds)
    c['goods'] = [g for g, _ in sorted(c['goods'].items(), key=lambda kv: (-kv[1], kv[0]))[:12]]     # ties by name, so every run lists the same twelve
    c['direct'] = sorted(c['direct'], key=lambda d: -d['n'])[:10]
    conveyors.append(c)
conveyors.sort(key=lambda c: -c['weight'])

# what each module is fed and what it hands out, as named types (records, entities, results; plain values dropped).
# Fed: what its doors accept (its command services' public methods), what callers hand it on the ports it serves,
# and what it gets back on the ports it calls. Hands out: the reverse of each.
def io_add(d, m, types, frm):
    for t in types:
        if t != 'plain values' and t[:1].isupper() and t not in ('IReadOnlySet', 'ISet', 'IList', 'ICollection'): d[m].setdefault(t, set()).add(frm)
fed, out_ = collections.defaultdict(dict), collections.defaultdict(dict)
for m, f in facts.items():
    for c in f.get('commands', []):
        for mid in members_of.get(c['id'], ()):
            e = E[mid]
            if e.get('memberKind') != 'method' or e.get('access', 'public') not in ('public', None) or e['name'].startswith('<'): continue
            io_add(fed, m, accepts_of(e.get('signature'), e['name']), 'doors')
            io_add(out_, m, gives_of(e.get('valueType')), 'doors')
for c in conveyors:
    for pp in c['ports']:
        for mm in pp['methods']:
            io_add(fed, c['other'], mm['accepts'], c['owner']); io_add(out_, c['other'], mm['gives'], c['owner'])
            io_add(out_, c['owner'], mm['accepts'], c['other']); io_add(fed, c['owner'], mm['gives'], c['other'])
for m in facts:
    facts[m]['fedWith'] = [{'type': t, 'from': sorted(v)} for t, v in sorted(fed[m].items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    facts[m]['handsOut'] = [{'type': t, 'to': sorted(v)} for t, v in sorted(out_[m].items(), key=lambda kv: (-len(kv[1]), kv[0]))]
out = {'wiring': wiring, 'modules': facts, 'conveyors': conveyors}
json.dump(out, open(os.path.join(R, 'map/derived/factory-facts.json'), 'w'), indent=1)
print('wiring module:', wiring, '| conveyors:', len(conveyors))
for c in conveyors[:40]:
    print(f"  {c['owner']:>10} -> {c['other']:<10} w={c['weight']:<4} ports={len(c['ports'])} direct={len(c['direct'])} pull={c['pull']} push={c['push']} goods={c['goods'][:5]}")
for m, f in facts.items():
    print(f"{m:>10}: doors {{{', '.join(f'{k}:{len(v)}' for k, v in f['doors'].items())}}} storage {list(f['storage'])} outside {list(f['outside'])} cmds {len(f['commands'])} wakes {f['clockWakes']}")
