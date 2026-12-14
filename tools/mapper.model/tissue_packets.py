#!/usr/bin/env python3
"""S4 input at the tissue and organ levels: one packet per module (organ) and per folder in it (tissue).

Deterministic. Tissue boundary = the folder under the module (its layer folder or topic folder; files at the
module root are '(root)'). Clusters (D5) ride along as evidence that a boundary may sit elsewhere. Each packet
holds the group's ways out (outside systems, tables, other modules), ways in (who calls it, through what), its
cells with their kind/roles from S3, and the edges between its cells.

  python3 tools/mapper.model/tissue_packets.py Ion Qbo Hosting      (no args: every module)
Writes map/model/tissue-packets.jsonl
"""
import json, os, sys, collections

R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')
K = {k['id']: k for k in jl('map/derived/kinds.jsonl')}
CL = jl('map/derived/clusters.jsonl')
cluster_of = {t: c['cluster'] for c in CL for t in c['types']}

def top_type(i):
    e = E.get(i)
    while e and e['level'] not in ('type', 'entry'): e = E.get(e.get('parent') or '')
    if e and e['level'] == 'entry': return e['id']
    while e and (e.get('parent') or '').startswith('type:'): e = E.get(e['parent'])
    return e['id'] if e else None
def folder(t):
    p = (E[t].get('file') or '').split('/')
    return p[2] if len(p) > 3 else '(root)'
def mod(t): return (E.get(t) or {}).get('module')

mods = sys.argv[1:] or sorted({e.get('module') for e in E.values() if e['level'] == 'type' and e.get('module')})
tops = [t for t, e in E.items() if e['level'] == 'type' and not (e.get('parent') or '').startswith('type:')]

# lift every relation to (top type -> top type / table / external)
lifted = collections.Counter()
for r in REL:
    if r['type'] == 'contains': continue
    a = top_type(r['src'])
    d = r['dst']
    b = d if d.startswith(('tbl:', 'col:', 'ext:', 'chan:')) else top_type(d)
    if d.startswith('col:'): b = 'tbl:' + d[4:].rsplit('.', 1)[0]
    if a and b and a != b: lifted[(a, b, r['type'])] += 1

def cell(t):
    k = K.get(t, {})
    nested = [K[n]['name'] + ':' + K[n]['kind'] for n in K if (E[n].get('parent') == t)][:12]
    return {'id': t, 'name': E[t]['name'], 'kind': k.get('kind'), 'sub': k.get('sub'), 'rule_id': k.get('rule_id'),
            'typeKind': E[t].get('typeKind'), 'roles': k.get('roles'), 'cluster': cluster_of.get(t),
            'stubOnly': k.get('stubOnly'), 'nested': nested, 'file': E[t].get('file')}

def group_packet(level, gid, module, members):
    S = set(members)
    out_ext, out_tbl, out_mod, out_tissue, in_from, inside = (collections.Counter() for _ in range(6))
    for (a, b, ty), n in lifted.items():
        if a in S and b not in S:
            if b.startswith('ext:'): out_ext[(E[a]['name'], b[4:], ty)] += n
            elif b.startswith('tbl:'): out_tbl[(b[4:], ty)] += n
            elif mod(b) and mod(b) != module: out_mod[(mod(b), E[b]['name'], ty)] += n
            elif b in E and E[b]['level'] == 'type': out_tissue[(folder(b), E[b]['name'], ty)] += n
        elif b in S and a not in S:
            src = E.get(a) or {}
            where = 'entry' if src.get('level') == 'entry' else (src.get('module') if src.get('module') != module else f'{module}/{folder(a)}')
            in_from[(where, src.get('name'), E[b]['name'], ty)] += n
        elif a in S and b in S:
            inside[(E[a]['name'], E[b]['name'], ty)] += n
    fmt = lambda c, keys, cap: [dict(zip(keys, k), count=v) for k, v in c.most_common(cap)]
    return {'level': level, 'id': gid, 'module': module, 'cells': [cell(t) for t in sorted(S, key=lambda t: E[t]['name'])],
            'clusters': dict(collections.Counter(cluster_of.get(t) for t in S)),
            'waysOut': {'external': fmt(out_ext, ['from', 'system', 'relation'], 30),
                        'tables': fmt(out_tbl, ['table', 'relation'], 30),
                        'otherModules': fmt(out_mod, ['module', 'type', 'relation'], 30),
                        'otherTissues': fmt(out_tissue, ['tissue', 'type', 'relation'], 30)},
            'waysIn': fmt(in_from, ['from', 'fromName', 'to', 'relation'], 40),
            'inside': fmt(inside, ['from', 'to', 'relation'], 60)}

packets = []
for m in mods:
    ts = [t for t in tops if E[t].get('module') == m]
    if not ts: continue
    by_folder = collections.defaultdict(list)
    for t in ts: by_folder[folder(t)].append(t)
    organ = group_packet('organ', f'organ:{m}', m, ts)
    organ['tissues'] = {f: len(v) for f, v in sorted(by_folder.items())}
    organ['cells'] = [{'id': c['id'], 'name': c['name'], 'kind': c['kind'], 'tissue': folder(c['id'])} for c in organ['cells']]
    organ.pop('inside')
    packets.append(organ)
    for f, v in sorted(by_folder.items()):
        packets.append(group_packet('tissue', f'tissue:{m}/{f}', m, v))

with open(os.path.join(R, 'map/model/tissue-packets.jsonl'), 'w') as fh:
    for p in packets: fh.write(json.dumps(p) + '\n')
print(len(packets), 'packets:', [(p['id'], len(p['cells'])) for p in packets])
