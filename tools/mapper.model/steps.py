#!/usr/bin/env python3
"""S3 / D13: mechanism. What one work class does, in the order the code is written, with the condition each step sits
under. Facts only: the order is the order of call sites in the source (map/facts/call-sites.jsonl, from E5), not a
recording of a run; a step under an `if` may not happen.

For every public method of a work class, walk its call sites in source order. A call becomes a STEP when it lands on:
  thing    a method of an aggregate root or entity of the same module        (the module decides or changes what it keeps)
  store    a repository of the same module                                    (load or save)
  port     a method on one of the module's ports, or a call straight into another module  (a hand-off; ask or change)
  outside  a member that sends HTTP to an outside system
Any other call into the same module (or the wiring module) is walked into, in place, so helpers disappear and their
steps appear where they happen. Each step keeps the chain of conditions around it (if / else / each / while / case /
catch, with the condition as written).

  python3 tools/mapper.model/steps.py
Writes map/derived/steps.json
"""
import json, os, collections
R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')
K = {k['id']: k for k in jl('map/derived/kinds.jsonl')}
MR = {m['id']: m for m in jl('map/derived/member-roles.jsonl')}
FACTS = json.load(open(os.path.join(R, 'map/derived/factory-facts.json')))
I = json.load(open(os.path.join(R, 'map/derived/inside.json')))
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
sites = collections.defaultdict(list)
for s in jl('map/facts/call-sites.jsonl'): sites[s['from']].append(s)
for v in sites.values(): v.sort(key=lambda s: s['pos'])
members_of = collections.defaultdict(list)
for e in E.values():
    if e['level'] == 'member': members_of[top(e['id'])].append(e['id'])
impl = collections.defaultdict(set)                 # interface member -> implementing members
by_tn = {(top(m), E[m]['name']): m for m in E if E[m]['level'] == 'member'}
for r in REL:
    if r['type'] == 'implements' and r['dst'] in E and r['src'] in E:
        for mid in members_of.get(r['dst'], []):
            x = by_tn.get((r['src'], E[mid]['name']))
            if x: impl[mid].add(x)
ext = collections.defaultdict(set)
for r in REL:
    if r['type'] == 'calls-external': ext[r['src']].add(r['dst'][4:])
port_kind = collections.defaultdict(list)
for c in FACTS['conveyors']:
    for p in c['ports']:
        for mm in p['methods']: port_kind[(p['portId'], mm['name'])].append((c['other'], mm['kind'], p['port']))
direct_kind = {}
for c in FACTS['conveyors']:
    for d in c.get('directMethods', []): direct_kind[(c['owner'], d['id'])] = (c['other'], d['kind'], d['type'])
THING = {'aggregate-root', 'entity'}; STORE = {'repository', 'repository-implementation'}
CHANGE_ROLES = {'command', 'save', 'procedure'}
def changes(m): return bool(set((MR.get(m) or {}).get('roles', [])) & CHANGE_ROLES)

def walk(member, home, conds, seen, out, depth):
    for x in ext.get(member, ()):
        out.append({'kind': 'outside', 'lane': 'x:' + x, 'label': 'HTTP', 'mark': '!', 'conds': conds, 'line': E[member].get('start'), 'file': E[member].get('file')})
    for s in sites.get(member, ()):
        b = s['to']
        if b not in E: continue
        tb = top(b); k = kind(tb); name = E[b]['name']
        cs = conds + ([{'under': s['under'], 'cond': s['cond']}] if s['under'] else [])
        base = {'conds': cs, 'line': s['line'], 'file': E[member].get('file')}
        pk = port_kind.get((tb, name)) if mod(tb) == home else None
        dk = direct_kind.get((home, b))
        if pk:
            for (om, kd, port) in pk: out.append({**base, 'kind': 'port', 'lane': 'm:' + om, 'label': name, 'via': port, 'mark': '?' if kd == 'ask' else '!'})
        elif dk: out.append({**base, 'kind': 'port', 'lane': 'm:' + dk[0], 'label': name, 'via': '(no port) ' + dk[2], 'mark': '?' if dk[1] == 'ask' else '!'})
        elif mod(tb) == home and k in THING:
            # whether a method changes its aggregate is only known when it assigns its own fields; otherwise not claimed
            if E[b].get('memberKind') == 'method': out.append({**base, 'kind': 'thing', 'lane': 't:' + tb, 'label': name, 'mark': '!' if changes(b) else '·'})
        elif mod(tb) == home and k in STORE:
            roles = set((MR.get(b) or {}).get('roles', [])) | {r for i in impl.get(b, ()) for r in (MR.get(i) or {}).get('roles', [])}
            out.append({**base, 'kind': 'store', 'lane': 's:' + tb, 'label': name, 'mark': '!' if roles & {'save', 'command', 'procedure'} else '?'})
        elif mod(tb) in (home, wiring) and depth < 6 and k not in ('dto', 'value-object', 'enumeration', 'exception', 'read-model', 'command', 'domain-event'):
            for t in ([b] if b in sites or b in ext else []) + [i for i in impl.get(b, ()) if mod(top(i)) in (home, wiring)]:
                if t in seen: continue
                seen.add(t); walk(t, home, cs, seen, out, depth + 1)

out = {}
n_steps = 0
for m, v in I.items():
    for c in v['classes']:
        ms = [x for x in members_of[c['id']] if E[x].get('memberKind') == 'method' and E[x].get('accessibility') == 'public' and not E[x]['name'].startswith('<')]
        methods = []
        for x in sorted(ms, key=lambda x: E[x].get('start') or 0):
            steps = []; walk(x, m, [], {x}, steps, 0)
            ded = []
            for s in steps:                       # the same landing twice in a row is one step
                if ded and all(ded[-1][k] == s[k] for k in ('lane', 'label', 'mark')) and ded[-1]['conds'] == s['conds']: continue
                ded.append(s)
            if ded: methods.append({'name': E[x]['name'], 'line': E[x].get('start'), 'file': E[x].get('file'), 'steps': ded}); n_steps += len(ded)
        if methods: out[c['id']] = {'class': c['name'], 'module': m, 'methods': methods}
names = {t: E[t]['name'] for t in E if E[t]['level'] == 'type'}
json.dump({'classes': out, 'laneNames': {('t:' + t): n for t, n in names.items() if kind(t) in THING} | {('s:' + t): n for t, n in names.items() if kind(t) in STORE}},
          open(os.path.join(R, 'map/derived/steps.json'), 'w'))
print(len(out), 'work classes with steps;', n_steps, 'steps')
ex = out.get('type:T:Leads.Application.AcceptQuote')
if ex:
    for mth in ex['methods']:
        print(' ', ex['class'] + '.' + mth['name'])
        for s in mth['steps']: print('     ', s['mark'], s['lane'].split('.')[-1], s['label'], '|', ' > '.join(f"{c['under']} {c['cond'] or ''}"[:50] for c in s['conds']))
