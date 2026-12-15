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

logic = collections.defaultdict(collections.Counter); writes_member = set(); mlogic = collections.defaultdict(collections.Counter)
for l in open(os.path.join(R, 'map/facts/logic-sites.jsonl')):
    s = json.loads(l)
    key = (s.get('module'), s.get('containingType')); logic[key][s['kind']] += 1
    if s.get('member'): mlogic[(s.get('module'), s['member'])][s['kind']] += 1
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

def split_top(t):
    out, d, cur = [], 0, ''
    for ch in t:
        if ch in '<([{': d += 1
        if ch in '>)]}': d -= 1
        if ch == ',' and d == 0: out.append(cur.strip()); cur = ''
        else: cur += ch
    if cur.strip(): out.append(cur.strip())
    return out
def data_of(mid):
    """What a method takes and gives, read off its signature: parameter types (not the cancellation token), and the
    returned type with Task<> taken off. -> (takes, gives)"""
    sig = (E.get(mid) or {}).get('signature') or ''
    if '(' not in sig: return [], None
    head, params = sig[:sig.index('(')], sig[sig.index('(') + 1:sig.rindex(')')] if ')' in sig else ''
    parts = head.rsplit(' ', 1); ret = parts[0].strip() if len(parts) == 2 else None
    if ret:
        for w in ('static ', 'async ', 'override ', 'virtual '): ret = ret.replace(w, '')
        if ret.startswith('Task<') and ret.endswith('>'): ret = ret[5:-1]
        elif ret.startswith('ValueTask<') and ret.endswith('>'): ret = ret[10:-1]
        if ret in ('Task', 'void', 'ValueTask'): ret = None
    takes = []
    for p_ in split_top(params):
        p_ = p_.split('=')[0].strip(); t_ = p_.rsplit(' ', 1)[0] if ' ' in p_ else p_
        for w in ('this ', 'params ', 'ref ', 'out ', 'in '): t_ = t_.replace(w, '')
        if t_ and 'CancellationToken' not in t_: takes.append(t_)
    return takes, ret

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
                tk, gv = data_of(c['to'])
                steps.append({'type': st, 'call': member_label(c['to']), 'class': t, 'member': c['to'], 'line': c.get('line'), 'takes': tk, 'gives': gv,
                              'when': c.get('cond') or c.get('under'), **({'to_group': doors_out.get((m, t)) or mod(t)} if st in ('out', 'other-group') else {})})
            if steps:
                tk, gv = data_of(mm); parts.append({'member': E[mm]['name'], 'id': mm, 'start': E[mm].get('start'), 'steps': steps, 'takes': tk, 'gives': gv})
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

# ---- routes: for each way in, every class its work passes through, each with what it does there, in order
def lg_of(m, t, member):
    c = mlogic[(m, f"{E[t]['name']}.{member}")]; return {k: c[k] for k in ('decision', 'calculation', 'write') if c[k]}
def acts(m, frm, owner):
    rows = []
    for c in sites.get(frm, []):
        st = step_type(m, owner, c['to'])
        if not st: continue
        t = top(c['to']); mm = E[c['to']]['name']
        if mm.startswith(('get_', 'set_')): continue
        tk, gv = data_of(c['to'])
        rows.append({'type': st, 'call': member_label(c['to']), 'to': t, 'member': mm, 'when': c.get('cond') or c.get('under'), 'line': c.get('line'), 'takes': tk, 'gives': gv,
                     **({'to_group': doors_out.get((m, t)) or mod(t)} if st in ('out', 'other-group') else {})})
    return rows
MEM = {}
for i, e_ in E.items():
    if e_['level'] == 'member': MEM.setdefault((e_.get('in_type'), e_['name']), i)
for m, v in out.items():
    jobs_by = {j['id']: j for j in v['jobs']}
    impl = collections.defaultdict(set)
    for (a, b) in IMPL:
        if mod(a) == m: impl[b].add(a)
    for w in v['ways']:
        cards = collections.OrderedDict(); groups = []
        def card(t, role):
            if t not in cards: cards[t] = {'id': t, 'name': E[t]['name'], 'layer': E[t].get('layer') or 'ModuleRoot', 'group': mod(t), 'kind': kind(t), 'role': role, 'rows': [], 'members': collections.OrderedDict()}
            return cards[t]
        def follow(rows):
            for r in rows:
                t = r.get('to')
                if not t: continue
                if r['type'] in ('change', 'ask', 'rule'):
                    c = card(t, 'domain'); prev = c['members'].get(r['member'])
                    c['members'][r['member']] = 'change' if 'change' in (prev, r['type']) else r['type']
                elif r['type'] == 'store':
                    card(t, 'store')['members'].setdefault(r['member'], 'store')
                    for f in sorted(impl.get(t, ())):
                        ac = card(f, 'access'); ac['members'].setdefault(r['member'], 'fills'); ac['fills_for'] = t
                elif r['type'] == 'job' and t in jobs_by: add_job(t, r.get('member'))
                elif r['type'] in ('out', 'other-group') and r['to_group'] not in groups: groups.append(r['to_group'])
        def add_job(j, start=None):
            jb = jobs_by[j]; parts = {p['member']: p for p in jb['parts']}
            want = []                                # the job's methods this route runs: the one called, and its own methods it goes on to
            todo = [start] if start in parts else [p['member'] for p in jb['parts']]
            while todo:
                x = todo.pop(0)
                if x in want or x not in parts: continue
                want.append(x); todo += [s_['call'].split('.', 1)[1] for s_ in parts[x]['steps'] if s_['type'] == 'own']
            c = card(j, 'job'); have = c.setdefault('_parts', [])
            new = [x for x in want if x not in have]
            if not new: return
            have += new; c['rows'] = []
            for x in have:
                c['rows'].append({'type': 'part', 'call': x, 'member': x, 'takes': parts[x].get('takes', []), 'gives': parts[x].get('gives')})
                c['rows'] += [dict(s_, to=s_['class'], member=s_['call'].split('.', 1)[1]) for s_ in parts[x]['steps']]
            follow([r for x in new for r in [dict(s_, to=s_['class'], member=s_['call'].split('.', 1)[1]) for s_ in parts[x]['steps']]])
        if w['id'].startswith('ent:'):
            host = E[w['id']].get('in_type')
            ent = card(host, 'entry') if host in E else None
            rows = acts(m, w['id'], host)
            if ent is not None: ent['rows'] = rows
            # an entry's calls into its own helpers are followed one step, so what the endpoint really runs is seen
            for r in rows:
                if r['type'] == 'own' or (r['type'] == 'other' and mod(r['to']) == m and E[r['to']].get('layer') == E[host].get('layer')):
                    mid = MEM.get((r['to'], r['member']))
                    if mid: follow(acts(m, mid, r['to']))
                    sub = acts(m, mid, r['to']) if mid else []
            follow(rows)
        for j in w['jobs']:
            if j not in cards: add_job(j)
        for c in cards.values():
            c.pop('_parts', None)
            c['members'] = [dict(member=k, type=tp, logic=lg_of(m, c['id'], k), **dict(zip(('takes', 'gives'), data_of(MEM.get((c['id'], k)))))) for k, tp in c['members'].items()]
        w['route'] = {'cards': list(cards.values()), 'groups': groups}
json.dump(out, open(os.path.join(R, 'map/derived/work.json'), 'w'), indent=1, sort_keys=True)
for m, v in out.items():
    print(f"{m:11} jobs {len(v['jobs']):3} ways {len(v['ways']):3} (to no job {sum(1 for w in v['ways'] if not w['jobs'])}) domain {len(v['domain'])}")
