#!/usr/bin/env python3
"""D14. A module's wiring: which of its doors lead to which other doors, and what kind of code the way passes.

A door is a place where something crosses the module's border:
  in    a port another module owns that this module answers (through an adapter in the wiring module),
        or a way in from outside the program: a typed command, a web path, a timed job (context.json triggers)
  out   a table (grouped by schema, owner from context.json), a port of this module that another module answers,
        or a call that leaves the codebase

A line from an in-door to an out-door means: starting from the adapter's method for that port and following every
call that stays inside the module, the code can reach that exit. "Can", not "always". No order, no count.

Each line carries its stops: the classes on the shortest chain of calls from the door to the exit, each with its kind
copied from kinds.jsonl, and two more facts: `sql` (its own code names a table) and `rows` (it uses mapped row types). A stop is a fact (this class is on the way), its type is a fact (its kind). Nothing is named
by a model here.

How an exit is used:
  table   read | write when SQL or an EF write names it; when it is reached through a mapped row type, the member's
          own role decides: save -> write, query -> read, neither -> "maps" (direction not known)
  port    ask | tell | tell+reply, copied from factory-facts
  outside the name of what is called

Not every table access is reached by a trace: the call graph has gaps (a method only reached through an interface the
extractor did not resolve, or through a string it builds). Those are kept as `loose`: the module does touch the table,
and no door is known to lead there. A drawing must show them, or it would hide a real reach.

  python3 tools/mapper.model/wiring_facts.py            -> map/derived/wiring.json
"""
import json, os, collections
R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')
K = {k['id']: k for k in jl('map/derived/kinds.jsonl')}
MR = {x['id']: x for x in jl('map/derived/member-roles.jsonl')}
FACTS = json.load(open(os.path.join(R, 'map/derived/factory-facts.json')))
CX = json.load(open(os.path.join(R, 'map/derived/context.json')))
wiring = FACTS['wiring']; owner_of = CX.get('owners', {})

def top(i):
    e = E.get(i)
    while e and e['level'] not in ('type', 'entry', 'table', 'external'):
        e = E.get(e.get('in_type') or e.get('parent') or '')
    if e and e['level'] == 'type':
        while (e.get('parent') or '').startswith('type:'): e = E[e['parent']]
    return e['id'] if e else None
mod = lambda i: (E.get(i) or {}).get('module')
kind = lambda t: K.get(t, {}).get('kind') or 'unclassified'
def mem(i):
    e = E.get(i)
    if not e: return None
    if e['level'] in ('member', 'entry'): return i
    m = e.get('in_member')
    return m if m in E else None

SKIP_SUB = {'construct', 'via-override'}
NO_EXPAND = {'composition-root', 'configuration', 'utility', 'exception', 'enumeration', 'unit-of-work'}
W = {'inserts': 'write', 'updates': 'write', 'deletes': 'write', 'writes-column': 'write', 'reads-table': 'read'}
sql_types = set()                                  # classes whose own code names a table (SQL text or a direct write)
nxt = collections.defaultdict(set); tbl = collections.defaultdict(dict); ext = collections.defaultdict(set)
touch = collections.defaultdict(set); maps = collections.defaultdict(set); members_of = collections.defaultdict(list)
for r in REL:
    a = mem(r['src'])
    if r['type'] in ('maps-to', 'persists-as') and r['dst'].startswith('tbl:') and r['src'] in E and E[r['src']]['level'] == 'type':
        maps[top(r['src'])].add(r['dst'][4:])
    if not a: continue
    if r['type'] == 'calls':
        if r.get('sub') in SKIP_SUB: continue
        b = r['dst'] if r['dst'] in E and E[r['dst']]['level'] in ('member', 'entry') else None
        if b and b != a: nxt[a].add(b)
    elif r['type'] in W:
        sql_types.add(top(a))
        t = r['dst'][4:] if r['dst'].startswith('tbl:') else r['dst'][4:].rsplit('.', 1)[0]
        tbl[a][t] = 'write' if 'write' in (tbl[a].get(t), W[r['type']]) else 'read'
    elif r['type'] == 'calls-external':
        ext[a].add(r['dst'][4:])
    if r['type'] in ('calls', 'references', 'reads', 'writes') and r['dst'] in E:
        t = top(r['dst'])
        if t and t.startswith('type:'): touch[a].add(t)
for e in E.values():
    if e['level'] == 'member': members_of[top(e['id'])].append(e['id'])
port_kind = collections.defaultdict(list)          # (port id, method name) -> [(answering module, kind, port name)]
for c in FACTS['conveyors']:
    for p in c['ports']:
        for mm in p['methods']: port_kind[(p['portId'], mm['name'])].append((c['other'], mm['kind'], p['port']))
ROWS = ('persistence-model',)
via_of = {}                                         # port id -> its adapter in the wiring module
for c in FACTS['conveyors']:
    for p in c['ports']:
        if p.get('viaId'): via_of[p['portId']] = p['viaId']
_ans = {}
def answerers(port_id):
    """The modules whose code runs when this port is called: follow the adapter's calls through the wiring module
    and through interfaces until a class that is neither is reached. An interface says who owns the contract, not
    who answers it."""
    if port_id in _ans: return _ans[port_id]
    via = via_of.get(port_id); found = set()
    if via:
        seen = set(members_of.get(via, [])); q = collections.deque(seen)
        while q:
            a = q.popleft()
            for b in nxt[a]:
                if b in seen or E[b]['level'] == 'entry': continue
                seen.add(b); tb = top(b)
                if mod(tb) == wiring: q.append(b)
                elif kind(tb) != 'port' and E[tb].get('kind') != 'interface' and mod(tb): found.add(mod(tb))
    _ans[port_id] = found
    return found

def lands(via, names, home):
    """The classes of the answering project that a door's connecting piece hands the call to. When the answering project
    holds the connecting piece itself, that piece is the class."""
    if mod(via) == home: return [via]
    out = set()
    for a in members_of.get(via, []):
        if E[a]['name'] in names:
            for b in nxt[a]:
                tb = top(b)
                if tb and mod(tb) == home and E[tb].get('typeKind') != 'interface' and kind(tb) != 'port': out.add(tb)
    return sorted(out)
layer_of = lambda t: E[t].get('layer') or 'ModuleRoot'

def passes(t):
    """A class that only connects others: every class of the wiring module, and any class whose kind is composition-root
    (kinds.jsonl). Work does not arrive in such a class, it passes through it."""
    return mod(t) == wiring or kind(t) == 'composition-root'

def arrives(entry, home):
    """The classes of `home` a way in reaches first (None for an entry that is not written in a class). An entry written
    in a class of `home` that does work has arrived in that class. An entry written in a class that only connects
    others (passes) is followed through such classes until it calls a class of `home` that does work.
    Nothing past that first class is followed. -> [(layer, class id or None)]"""
    host = E[entry].get('in_type')
    if mod(entry) == home and not (host in E and passes(host)): return [(E[entry].get('layer') or 'ModuleRoot', host if host in E else None)]
    out = set(); seen = {entry}; q = collections.deque([entry])
    while q:
        a = q.popleft()
        for b in nxt[a]:
            if b in seen or E[b]['level'] == 'entry': continue
            seen.add(b); tb = top(b)
            if not tb: continue
            if passes(tb):
                if mod(tb) in (home, wiring): q.append(b)
            elif mod(tb) == home and E[tb].get('typeKind') != 'interface' and kind(tb) != 'port': out.add((layer_of(tb), tb))
    return sorted(out)

def reach_of(home):
    """Every place the code of `home` itself touches stored data or another program, by the layer of the class that
    does it. Not traced from anywhere: each member is asked what it does at the border (exits_at)."""
    agg = {}
    for a, e in E.items():
        if e['level'] != 'member': continue
        ta = top(a)
        if not ta or mod(ta) != home: continue
        layer = E[ta].get('layer') or 'ModuleRoot'
        for key, how in exits_at(a, home):
            if key[0] == 'table':
                schema = key[1].split('.')[0]; k = (layer, 'schema', schema)
            else: k = (layer, 'outside', key[1])
            r = agg.setdefault(k, {'read': 0, 'write': 0, 'maps': 0, 'calls': 0, 'classes': set(), 'ids': set()}); r[how] += 1; r['classes'].add(E[ta]['name']); r['ids'].add(ta)
    return [{'layer': l, 'to': t, ('schema' if t == 'schema' else 'name'): n, **({'owner': owner_of.get(n)} if t == 'schema' else {}),
             **{h: r[h] for h in ('read', 'write', 'maps', 'calls') if r[h]}, 'classes': sorted(r['classes']), 'class_ids': sorted(r['ids'])} for (l, t, n), r in sorted(agg.items())]

def exits_at(a, home):
    """What member `a` itself does at the border: [(exit key, how)]"""
    out = []; ta = top(a)
    for t, how in tbl[a].items(): out.append((('table', t), how))
    roles = set((MR.get(a) or {}).get('roles', []))
    how = 'write' if 'save' in roles else 'read' if 'query' in roles else 'maps'
    for tt in touch[a]:                                      # a mapped row type used here: the table is reached
        if kind(tt) in ROWS:
            for t in maps.get(tt, ()):
                if ('table', t) not in [k for k, _ in out]: out.append((('table', t), how))
    for x in ext[a]: out.append((('outside', x), 'calls'))
    return out

def stops(chain, home):
    seen = []; prev = None
    for m in chain:
        t = top(m)
        if t != prev and t not in [s['id'] for s in seen]:
            seen.append({'id': t, 'name': E[t]['name'], 'kind': kind(t), 'module': mod(t), 'file': E[t].get('file'), 'line': E[t].get('start'),
                         'sql': t in sql_types, 'rows': any(kind(x) in ROWS and maps.get(x) for mm in members_of[t] for x in touch[mm])})
        prev = t
    return seen

visited = collections.defaultdict(set)              # module -> every member some trace walked through

def trace(start, home):
    """Forward from the start members inside `home`. -> {exit key: {'how', 'chain' of members to the exit}}"""
    parent = {s: None for s in start}; q = collections.deque((s, 0) for s in start); found = {}; entity = {}
    def chain(a):
        c = []
        while a is not None: c.append(a); a = parent[a]
        return c[::-1]
    def note(key, how, a):
        f = found.get(key)
        if not f: found[key] = {'how': how, 'chain': chain(a)}
        elif how != f['how'] and 'write' in (how, f['how']): f['how'] = 'write'
        elif f['how'] == 'maps' and how in ('read', 'write'): f['how'] = how
    while q:
        a, d = q.popleft()
        if d > 14: continue
        ta = top(a)
        if mod(ta) == home:
            for key, how in exits_at(a, home): note(key, how, a)
        if kind(ta) in NO_EXPAND and d > 0: continue
        for b in sorted(nxt[a]):
            if b in parent or E[b]['level'] == 'entry': continue
            tb = top(b)
            pk = port_kind.get((tb, E[b]['name']))
            if pk and mod(tb) == home:                       # a call on one of this module's own ports: an out-door
                ans = answerers(tb) - {home} or {o for o, _, _ in pk}
                for other in sorted(ans): note(('port', other, pk[0][2], E[b]['name']), pk[0][1], a)
                continue
            if mod(tb) in (home, wiring):
                parent[b] = a; q.append((b, d + 1))
                if mod(tb) == home and kind(tb) in ('aggregate-root', 'entity') and kind(ta) not in ('repository-implementation', 'mapper', 'aggregate-root', 'entity'):
                    roles = set((MR.get(b) or {}).get('roles', []))
                    e = entity.setdefault(tb, {'id': tb, 'name': E[tb]['name'], 'kind': kind(tb), 'commands': set(), 'from': top(a)})
                    if 'command' in roles: e['commands'].add(E[b]['name'])
    visited[home] |= set(parent)
    return found, entity

out = {}; skipped = []
for home in sorted(FACTS['modules'] if isinstance(FACTS['modules'], dict) else {m['name'] for m in FACTS['modules']}):
    doors = []; done = set()
    for c in FACTS['conveyors']:
        for p in c['ports']:
            via = p.get('viaId')
            if not via or (c['owner'], p['portId']) in done or c['owner'] == home: continue
            if home not in (answerers(p['portId']) or {c['other']}): continue
            done.add((c['owner'], p['portId']))
            names = {mm['name'] for mm in p['methods']}
            start = [m for m in members_of.get(via, []) if E[m]['name'] in names]
            if not start: skipped.append(f"{c['owner']} -> {home} {p['port']} (via {E[via]['name']})"); continue      # never dropped silently
            found, entity = trace(start, home)
            lines = []
            for key, f in sorted(found.items(), key=lambda kv: str(kv[0])):
                st = stops(f['chain'], home)
                if key[0] == 'table':
                    schema = key[1].split('.')[0]
                    lines.append({'to': 'schema', 'schema': schema, 'owner': owner_of.get(schema), 'table': key[1], 'how': f['how'], 'stops': st})
                elif key[0] == 'port':
                    lines.append({'to': 'port', 'module': key[1], 'port': key[2], 'method': key[3], 'how': f['how'], 'stops': st})
                else:
                    lines.append({'to': 'outside', 'name': key[1], 'how': f['how'], 'stops': st})
            ents = [{**e, 'commands': sorted(e['commands']), 'fromId': e['from'], 'from': E[e['from']]['name'],
                     'file': E[e['id']].get('file'), 'line': E[e['id']].get('start')} for e in entity.values()]
            doors.append({'from': c['owner'], 'port': p['port'], 'portId': p['portId'], 'adapter': E[via]['name'],
                          'answered_by': sorted(answerers(p['portId']) or {c['other']}), 'held_by': mod(via),    # held_by: the project the connecting piece lives in
                          'declared_in': E[p['portId']].get('layer') or 'ModuleRoot',                          # the asking project's layer the door is declared in
                          'lands_in': sorted({layer_of(t) for t in lands(via, names, home)}), 'lands_at': lands(via, names, home),     # the classes, and their layers,                                                   # the answering project's layers the call is handed to
                          'methods': sorted(names), 'lines': lines, 'entities': sorted(ents, key=lambda e: e['name'])})
    ways = []                                               # ways in: a typed command, a web path, a timed job
    for g in CX['triggers']:
        if g['module'] != home: continue
        start = [x['id'] for x in g['entries'] if x['id'] in E]
        if not start: continue
        found, entity = trace(start, home)
        lines = []
        for key, f in sorted(found.items(), key=lambda kv: str(kv[0])):
            st = stops(f['chain'], home)
            if key[0] == 'table':
                schema = key[1].split('.')[0]
                lines.append({'to': 'schema', 'schema': schema, 'owner': owner_of.get(schema), 'table': key[1], 'how': f['how'], 'stops': st})
            elif key[0] == 'port':
                lines.append({'to': 'port', 'module': key[1], 'port': key[2], 'method': key[3], 'how': f['how'], 'stops': st})
            else:
                lines.append({'to': 'outside', 'name': key[1], 'how': f['how'], 'stops': st})
        ents = [{**e, 'commands': sorted(e['commands']), 'fromId': e['from'], 'from': E[e['from']]['name'],
                 'file': E[e['id']].get('file'), 'line': E[e['id']].get('start')} for e in entity.values()]
        arr = collections.Counter(l for x in start for l in ({l for l, _ in arrives(x, home)} or ['?']))
        ways.append({'kind': g['kind'], 'label': g['label'], 'entries': sorted(x['name'] for x in g['entries']),
                     'written_in': dict(sorted(collections.Counter(mod(x) for x in start).items())),     # the project each entry is written in -> how many
                     'arrives_in': dict(sorted(arr.items())), 'arrives_at': sorted({t for x in start for _, t in arrives(x, home) if t}),      # layer of this project -> how many of the entries reach it first ('?': none found)
                     'lines': lines, 'entities': sorted(ents, key=lambda e: e['name'])})
    loose = []                                              # a table named by code no door or way in was traced to
    for a, ts in tbl.items():
        ta = top(a)
        if mod(ta) != home or a in visited[home]: continue
        for t, how in sorted(ts.items()):
            schema = t.split('.')[0]
            loose.append({'schema': schema, 'owner': owner_of.get(schema), 'table': t, 'how': how, 'class': E[ta]['name'], 'member': E[a]['name'], 'file': E[a].get('file'), 'line': E[a].get('start')})
    out[home] = {'module': home, 'doors': sorted(doors, key=lambda d: (d['from'], d['port'])), 'ways': sorted(ways, key=lambda w: (w['kind'], w['label'])),
                 'loose': sorted(loose, key=lambda x: (x['table'], x['class'], x['member'])), 'reach': reach_of(home)}
json.dump(out, open(os.path.join(R, 'map/derived/wiring.json'), 'w'), indent=1)
import sys as _sys
if skipped: print('doors with no method found on the connecting piece (not in wiring.json):', sorted(set(skipped)), file=_sys.stderr)

if __name__ == '__main__':
    import sys
    for home in (sys.argv[1:] or ['Billing']):
        for d in out[home]['doors']:
            print(f"{d['from']} -> {home}  {d['port']}  (adapter {d['adapter']})")
            ex = collections.OrderedDict()
            for l in d['lines']:
                k = (f"{l['schema']} schema ({l['owner']})" if l['to'] == 'schema' else f"{l['module']}.{l['port']}" if l['to'] == 'port' else f"outside {l['name']}")
                e = ex.setdefault(k, {'how': set(), 'stops': l['stops'], 'n': 0}); e['how'].add(l['how']); e['n'] += 1
                if len(l['stops']) < len(e['stops']): e['stops'] = l['stops']
            for k, e in ex.items():
                print(f"    {k:34} {'/'.join(sorted(e['how'])):12} via " + ' > '.join(f"{s['name']}[{s['kind']}]" for s in e['stops'][1:]))
            for e in d['entities']: print(f"    entity {e['name']} called from {e['from']}; commands: {e['commands'] or 'none'}")
