#!/usr/bin/env python3
"""D15. A flow: one way in, followed to where it ends, in the order the code is written.

Start at the entry of one way in. Walk its calls in source order (map/facts/call-sites.jsonl), going into every method
that stays in the module (through interfaces to the class that implements them). Each time the walk reaches the
module's border, write an event: a table read or written, a call on a port another module answers, a call that leaves
the codebase. The loop or condition a call sits under is copied from the code. Events that touch stored data one after
another are one step. For a port, the step also lists what the answering module can reach from that one method.

Order is the order the code is written, depth first. A step under `each` happens once per item; a step under `if` may
not happen. Nothing here is named by a model.

  python3 tools/mapper.model/flow_facts.py Billing issue      -> map/derived/flows.json  (adds or replaces that flow)
"""
import json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wiring_facts as WF
E, top, mod = WF.E, WF.top, WF.mod
sites = collections.defaultdict(list)
for l in open('map/facts/call-sites.jsonl'):
    x = json.loads(l); sites[x['from']].append(x)
for v in sites.values(): v.sort(key=lambda x: (x['line'], x['pos']))
impl = collections.defaultdict(set)                 # (calling member, method name) -> implementations reached through an interface
for r in WF.REL:
    if r['type'] == 'calls' and r.get('sub') == 'via-interface' and r['dst'] in E:
        a = WF.mem(r['src'])
        if a: impl[(a, E[r['dst']]['name'])].add(r['dst'])

def WF_join(cur, how):
    """read then write on the same schema is both, not just the stronger one"""
    kinds = set((cur or '').split('+')) | {how}; kinds.discard(''); kinds.discard('maps') if kinds - {'maps'} else None
    return 'read+write' if {'read', 'write'} <= kinds else sorted(kinds)[0]

def reach(found):
    out = collections.OrderedDict()
    for key, f in sorted(found.items(), key=lambda kv: str(kv[0])):
        k = ('schema', key[1].split('.')[0]) if key[0] == 'table' else ('port', key[1]) if key[0] == 'port' else ('outside', key[1])
        out.setdefault(k, set()).add(f['how'])
    res = []
    for k, hw in out.items():
        if k[0] == 'schema': res.append({'to': 'schema', 'schema': k[1], 'owner': WF.owner_of.get(k[1]), 'how': 'write' if 'write' in hw else 'read' if 'read' in hw else 'maps'})
        elif k[0] == 'port': res.append({'to': 'module', 'module': k[1], 'how': sorted(hw)[-1]})
        else: res.append({'to': 'outside', 'name': k[1]})
    return res

def flow(home, start):
    events = []; seen = set()
    def walk(a, conds, depth):
        if a in seen or depth > 30: return
        seen.add(a)
        if mod(top(a)) == home:
            for key, how in WF.exits_at(a, home):
                events.append({'t': 'data' if key[0] == 'table' else 'outside', 'key': key, 'how': how, 'conds': conds, 'at': E[a]['name'], 'cls': E[top(a)]['name']})
        for cs in sites.get(a, []):
            b = cs['to']
            if b not in E: continue
            tb = top(b); c2 = conds + ([[cs['under'], cs.get('cond') or '']] if cs.get('under') else [])
            pk = WF.port_kind.get((tb, E[b]['name']))
            if pk and mod(tb) == home:
                ans = sorted(WF.answerers(tb) or {o for o, _, _ in pk}); via = WF.via_of.get(tb); then = {}
                for other in ans:
                    st = [m for m in WF.members_of.get(via, []) if E[m]['name'] == E[b]['name']] if via else []
                    then[other] = reach(WF.trace(st, other)[0]) if st and other != home else []
                events.append({'t': 'port', 'modules': ans, 'port': pk[0][2], 'method': E[b]['name'], 'how': pk[0][1], 'conds': c2,
                               'from': E[top(a)]['name'], 'file': E[a].get('file'), 'line': cs['line'], 'then': then})
                continue
            for t in [b] + sorted(impl.get((a, E[b]['name']), ())):
                if t in E and mod(top(t)) in (home, WF.wiring): walk(t, c2, depth + 1)
    for s in start: walk(s, [], 0)
    steps = []
    for ev in events:
        if ev['t'] == 'data':
            schema = ev['key'][1].split('.')[0]; last = steps[-1] if steps else None
            if not (last and last['to'] == 'data' and last['conds'] == ev['conds']):
                last = {'to': 'data', 'schemas': collections.OrderedDict(), 'conds': ev['conds'], 'by': []}; steps.append(last)
            cur = last['schemas'].get(schema); how = ev['how']
            last['schemas'][schema] = WF_join(cur, how)
            if ev['cls'] not in last['by']: last['by'].append(ev['cls'])
        elif ev['t'] == 'port':
            steps.append({'to': 'port', 'modules': ev['modules'], 'port': ev['port'], 'method': ev['method'], 'how': ev['how'], 'conds': ev['conds'],
                          'from': ev['from'], 'file': ev['file'], 'line': ev['line'], 'then': ev['then']})
        else:
            steps.append({'to': 'outside', 'name': ev['key'][1], 'conds': ev['conds'], 'by': [ev['cls']]})
    for s in steps:
        if s['to'] == 'data': s['schemas'] = [{'schema': k, 'owner': WF.owner_of.get(k), 'how': v} for k, v in s['schemas'].items()]
    for i, s in enumerate(steps): s['n'] = i + 1
    return steps

if __name__ == '__main__':
    home, label = sys.argv[1], sys.argv[2]
    g = [t for t in WF.CX['triggers'] if t['module'] == home and t['label'] == label][0]
    steps = flow(home, [x['id'] for x in g['entries'] if x['id'] in E])
    path = 'map/derived/flows.json'; allf = json.load(open(path)) if os.path.exists(path) else {}
    allf[f'{home}:{label}'] = {'module': home, 'kind': g['kind'], 'label': label, 'entries': [x['name'] for x in g['entries']], 'steps': steps}
    json.dump(allf, open(path, 'w'), indent=1)
    for s in steps:
        c = ' > '.join(f"{u} {x}"[:60] for u, x in s['conds'])
        if s['to'] == 'port': print(f"{s['n']:2} {s['how']:10} {'/'.join(s['modules'])}.{s['port']}.{s['method']}   [{c}]   then {[(k, [(r.get('schema') or r.get('module') or r.get('name'), r.get('how')) for r in v]) for k, v in s['then'].items()]}")
        elif s['to'] == 'data': print(f"{s['n']:2} data       {[(x['schema'], x['how']) for x in s['schemas']]} by {s['by']}   [{c}]")
        else: print(f"{s['n']:2} outside    {s['name']}   [{c}]")
