#!/usr/bin/env python3
"""D18. How each group works: its ways in, the jobs they start, and each job's steps in the order the code is written.

A job is a class whose kind is application-service (kinds.jsonl): it runs the steps of one piece of work. For each job:
  steps   every call its own code makes, in source order (call-sites.jsonl: line, then position), with the condition
          the call sits under when there is one. Each step is typed by what it reaches, from facts only:
            change   a method of an aggregate root or entity that writes a field (logic-sites: kind write)
            ask      a method of an aggregate root or entity that writes nothing
            rule     a method of a domain service
            value    a method or constructor of a value object, read model, or other data class
            store    a method of the group's own repository or port (an interface its own code fills in)
            out      a method of a port another group answers (a door out; wiring.json)
            job      a method of another job
            own      another method of the same job (its steps are listed under it)
            other    anything else in the group
  logic   how many decisions, calculations and field writes the job's own code holds (logic-sites)
For each way in: the jobs it reaches first, following calls through classes that are not jobs (an entry class, the
host, the group's setup file), and what it reaches without passing a job (reached_directly).
For each aggregate root, entity and domain service: its methods that a job calls, with whether each writes a field.

  python3 tools/mapper.model/work_facts.py        -> map/derived/work.json
"""
import json, os, collections
R = os.getcwd()
E = {}
for l in open(os.path.join(R, 'map/model/elements.jsonl')):
    e = json.loads(l); E[e['id']] = e
K = {}
for l in open(os.path.join(R, 'map/derived/kinds.jsonl')):
    k = json.loads(l); K[k['id']] = k
W = json.load(open(os.path.join(R, 'map/derived/wiring.json')))
C = json.load(open(os.path.join(R, 'map/derived/context.json')))
HOSTS = json.load(open(os.path.join(R, 'map/facts/projects.json')))['hosts']

def top(i):
    e = E.get(i)
    while e and e['level'] not in ('type',): e = E.get(e.get('in_type') or e.get('parent') or '')
    while e and (e.get('parent') or '').startswith('type:'): e = E.get(e['parent'])
    return e['id'] if e else None
kind = lambda t: (K.get(t) or {}).get('kind') or 'unclassified'
mod = lambda i: (E.get(i) or {}).get('module')

sites = collections.defaultdict(list)
for l in open(os.path.join(R, 'map/facts/call-sites.jsonl')):
    c = json.loads(l); sites[c['from']].append(c)
for v in sites.values(): v.sort(key=lambda c: (c.get('line') or 0, c.get('pos') or 0))
calls_from = collections.defaultdict(set); IMPL = set()
for l in open(os.path.join(R, 'map/model/relations.jsonl')):
    r = json.loads(l)
    if r['type'] == 'calls': calls_from[r['src']].add(r['dst'])
    elif r['type'] == 'implements':
        a, b = r['src'], r['dst']
        if a.startswith('type:') and b.startswith('type:'): IMPL.add((a, b))

logic = collections.defaultdict(collections.Counter); writes_member = set()
for l in open(os.path.join(R, 'map/facts/logic-sites.jsonl')):
    s = json.loads(l)
    key = (s.get('module'), s.get('containingType')); logic[key][s['kind']] += 1
    if s['kind'] == 'write' and s.get('member'): writes_member.add((s.get('module'), s['member']))

# a method changes its object when it writes a field itself or calls another method of the same class that does
writers = {i for i, e in E.items() if e['level'] == 'member' and (e.get('module'), f"{E[top(i)]['name'] if top(i) else ''}.{e['name']}") in writes_member}
grew = True
while grew:
    grew = False
    for i, e in E.items():
        if e['level'] != 'member' or i in writers: continue
        t = top(i)
        if t and any(b in writers and top(b) == t for b in calls_from[i]): writers.add(i); grew = True
doors_out = {}                                       # port type id -> the group that answers it
for other, w in W.items():
    for d in w['doors']: doors_out[(d['from'], d['portId'])] = other

def member_label(mid):
    e = E[mid]; t = top(mid); return f"{E[t]['name']}.{e['name']}" if t else e['name']

def step_type(m, job, to):
    t = top(to)
    if not t: return None
    if t == job: return 'own'
    if (m, t) in doors_out: return 'out'
    if mod(t) != m: return 'other-group'
    k = kind(t)
    if k in ('aggregate-root', 'entity'):
        return 'change' if to in writers else 'ask'
    if k == 'domain-service': return 'rule'
    if k in ('value-object', 'read-model', 'dto', 'command', 'enumeration', 'domain-event', 'persistence-model', 'exception', 'configuration'): return 'value'
    if k in ('port', 'repository'): return 'store'
    if k == 'application-service': return 'job'
    return 'other'

out = {}
for m in sorted(W):
    if m in HOSTS: continue
    types = [t for t, e in E.items() if e['level'] == 'type' and e.get('module') == m and not (e.get('parent') or '').startswith('type:')]
    jobs = sorted([t for t in types if kind(t) == 'application-service'], key=lambda t: E[t]['name'])
    jd = []
    for j in jobs:
        mems = sorted([i for i, e in E.items() if e['level'] == 'member' and e.get('in_type') == j and sites.get(i)], key=lambda i: E[i].get('start') or 0)
        parts = []
        for mm in mems:
            steps = []
            if E[mm].get('name', '').startswith(('get_', 'set_', '.ctor')): continue
            for c in sites[mm]:
                st = step_type(m, j, c['to'])
                if not st: continue
                t = top(c['to'])
                steps.append({'type': st, 'call': member_label(c['to']), 'class': t, 'member': c['to'], 'line': c.get('line'),
                              'when': c.get('cond') or c.get('under'), **({'to_group': doors_out.get((m, t)) or mod(t)} if st in ('out', 'other-group') else {})})
            if steps: parts.append({'member': E[mm]['name'], 'id': mm, 'start': E[mm].get('start'), 'steps': steps})
        lg = logic[(m, E[j]['name'])]
        jd.append({'id': j, 'name': E[j]['name'], 'file': E[j].get('file'), 'layer': E[j].get('layer'), 'parts': parts,
                   'logic': {k: lg[k] for k in ('decision', 'calculation', 'write') if lg[k]}})
    jobset = set(jobs)
    # ways in -> the jobs they reach first
    ways = []
    for e in sorted([e for e in E.values() if e['level'] == 'entry' and e.get('module') == m], key=lambda e: (e.get('entryKind') or '', e['name'])):
        seen = {e['id']}; q = collections.deque([(e['id'], 0)]); hit = set(); direct = set()
        while q:
            a, dpt = q.popleft()
            for b in sorted(calls_from[a]):
                if b in seen: continue
                seen.add(b); t = top(b)
                if not t: continue
                if t in jobset: hit.add(t); continue
                k = kind(t)
                passes = mod(t) in HOSTS or k in ('driving-adapter', 'composition-root', 'unclassified', 'utility') or E[t].get('layer') in ('Presentation',)
                if mod(t) == m and k in ('aggregate-root', 'entity', 'domain-service', 'repository-implementation', 'adapter', 'port', 'repository', 'query-handler'): direct.add(t); continue
                if passes and dpt < 6: q.append((b, dpt + 1))
        ways.append({'id': e['id'], 'name': e['name'], 'kind': e.get('entryKind'), 'written_in': E[e.get('in_type')]['name'] if e.get('in_type') in E else None,
                     'written_in_group': mod(e.get('in_type')), 'jobs': sorted(hit), 'reached_directly': sorted(direct)})
    # typed commands written in the host that belong to this group (wiring.json ways, written_in)
    for wy in W[m]['ways']:
        if wy['kind'] == 'operator' and any(h in wy.get('written_in', {}) for h in HOSTS):
            hit = {t for t in wy.get('arrives_at', []) if t in jobset}; direct = {t for t in wy.get('arrives_at', []) if t not in jobset}
            ways.append({'id': 'cmd:' + wy['label'], 'name': wy['label'], 'kind': 'operator', 'written_in': 'Program', 'written_in_group': HOSTS[0],
                         'jobs': sorted(hit), 'reached_directly': sorted(direct)})
    impl = collections.defaultdict(set)
    for (a, b) in IMPL:
        if mod(a) == m: impl[b].add(a)
    reach_by_class = collections.defaultdict(set)
    for r in W[m].get('reach', []):
        for c in r.get('class_ids', []): reach_by_class[c].add(r.get('schema') or r.get('name'))
    stores = {}
    for j in jd:
        for p in j['parts']:
            for s_ in p['steps']:
                if s_['type'] == 'store':
                    st = stores.setdefault(s_['class'], {'id': s_['class'], 'name': E[s_['class']]['name'], 'methods': {}, 'filled_by': sorted(E[c]['name'] for c in impl.get(s_['class'], ())),
                                                          'touches': sorted({x for c in impl.get(s_['class'], ()) for x in reach_by_class[c]})})
                    st['methods'][s_['call'].split('.', 1)[1]] = True
    for st in stores.values(): st['methods'] = sorted(st['methods'])
    # domain: what the jobs call on it
    used = collections.defaultdict(dict)
    for j in jd:
        for p in j['parts']:
            for s in p['steps']:
                if s['type'] in ('change', 'ask', 'rule'): used[s['class']].setdefault(s['call'].split('.', 1)[1], s['type'])
    dom = []
    for t in types:
        k = kind(t)
        if k in ('aggregate-root', 'entity', 'domain-service'):
            lg = logic[(m, E[t]['name'])]
            dom.append({'id': t, 'name': E[t]['name'], 'kind': k, 'layer': E[t].get('layer'), 'used': dict(sorted(used.get(t, {}).items())),
                        'logic': {k2: lg[k2] for k2 in ('decision', 'calculation', 'write') if lg[k2]}})
    by_layer = collections.defaultdict(collections.Counter)
    for t in types:
        lg = logic[(m, E[t]['name'])]
        for k2 in ('decision', 'calculation', 'write'): by_layer[E[t].get('layer') or 'ModuleRoot'][k2] += lg[k2]
    out[m] = {'jobs': jd, 'ways': ways, 'domain': sorted(dom, key=lambda d: (d['kind'] != 'aggregate-root', d['kind'], d['name'])),
              'stores': sorted(stores.values(), key=lambda x: x['name']), 'values': sum(1 for t in types if kind(t) == 'value-object'), 'events': sum(1 for t in types if kind(t) == 'domain-event'),
              'logic_by_layer': {l: dict(c) for l, c in sorted(by_layer.items())}}
json.dump(out, open(os.path.join(R, 'map/derived/work.json'), 'w'), indent=1, sort_keys=True)
for m, v in out.items():
    print(f"{m:11} jobs {len(v['jobs']):3} ways {len(v['ways']):3} (to no job {sum(1 for w in v['ways'] if not w['jobs'])}) domain {len(v['domain'])}")
