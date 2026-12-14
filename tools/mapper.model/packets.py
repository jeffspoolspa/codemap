#!/usr/bin/env python3
"""S4 input: one evidence packet per type the rules did not settle (or that a person flagged).

Deterministic: same model in, same packets out. The interpreting model reads only these packets and
instructions/interpret.md, never the repo, so its answers rest on the same evidence a person would see.

  python3 tools/mapper.model/packets.py [--also type:T:Leads.Domain.LeadEvent ...]
Writes map/model/packets.jsonl
"""
import json, os, sys, collections

R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')
K = {k['id']: k for k in jl('map/derived/kinds.jsonl')}
MR = {m['id']: m for m in jl('map/derived/member-roles.jsonl')}
out_by = collections.defaultdict(list); in_by = collections.defaultdict(list)
for r in REL: out_by[r['src']].append(r); in_by[r['dst']].append(r)
members_of = collections.defaultdict(list)
for i, e in E.items():
    if e['level'] == 'member': members_of[e['parent']].append(i)

also = [a for a in sys.argv[1:] if a.startswith('type:')]
targets = [t for t, k in K.items() if k['kind'] == 'unclassified'] + [a for a in also if a in K]

def kind_of(t): return K.get(t, {}).get('kind')
def source(e, cap=90):
    try:
        lines = open(os.path.join(R, e['file'])).read().splitlines()
        body = lines[e['start'] - 1:e['end']]
        return '\n'.join(body[:cap]) + (f'\n... ({len(body) - cap} more lines)' if len(body) > cap else '')
    except Exception as ex: return f'(source unavailable: {ex})'

packets = []
for t in sorted(set(targets)):
    e = E[t]; k = K[t]
    used_by = collections.Counter()
    for r in in_by[t]:
        if r['type'] in ('references', 'implements', 'inherits', 'di-binds'):
            used_by[(r['type'], r.get('sub'), kind_of(r['src']), E.get(r['src'], {}).get('name'))] += 1
    calls_in = collections.Counter()
    for m in members_of[t]:
        for r in in_by[m]:
            if r['type'] == 'calls':
                src = E.get(r['src'], {}); st = src.get('parent') if src.get('level') == 'member' else src.get('id')
                calls_in[(kind_of(st) or src.get('level'), E.get(st, {}).get('name'))] += 1
    packets.append({
        'id': t, 'name': e['name'], 'module': e.get('module'), 'layer': e.get('layer'), 'file': e.get('file'),
        'lines': [e.get('start'), e.get('end')], 'typeKind': e.get('typeKind'), 'baseType': e.get('baseType'),
        'interfaces': e.get('interfaces'), 'nestedIn': e['parent'] if e['parent'].startswith('type:') else None,
        'ruleResult': {'kind': k['kind'], 'sub': k.get('sub'), 'rule': k['rule']},
        'members': [{'name': MR[m]['name'], 'memberKind': MR[m]['memberKind'], 'roles': MR[m]['roles'],
                     'signature': E[m].get('signature')} for m in members_of[t] if m in MR][:40],
        'usedBy': [{'relation': a, 'sub': b, 'byKind': c, 'byName': d, 'count': n} for (a, b, c, d), n in used_by.most_common(15)],
        'calledBy': [{'byKind': a, 'byName': b, 'count': n} for (a, b), n in calls_in.most_common(15)],
        'mapsToTable': [r['dst'] for r in out_by[t] if r['type'] == 'maps-to'],
        'source': source(e),
    })

with open(os.path.join(R, 'map/model/packets.jsonl'), 'w') as fh:
    for p in packets: fh.write(json.dumps(p) + '\n')
print(len(packets), 'packets', collections.Counter(p['module'] for p in packets).most_common())
