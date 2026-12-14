#!/usr/bin/env python3
"""S3 / D5: call-graph clusters per module. Evidence for tissue boundaries, alongside folders.

Graph: one node per top-level type in a module; an edge between two types for every call or reference between
their members (nested types roll up to their outer type), weighted by count. Communities by greedy modularity
(networkx), which is deterministic for the same graph. A cluster is a fact about who talks to whom; it names nothing.

  python3 tools/mapper.model/clusters.py      (after build.py)
Writes map/derived/clusters.jsonl: {module, cluster, types:[ids], size, folders:{folder: n}, internal_edges}
"""
import json, os, collections
import networkx as nx
from networkx.algorithms.community import greedy_modularity_communities

R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}

def top_type(i):
    e = E.get(i)
    while e and e['level'] != 'type': e = E.get(e.get('parent') or '')
    while e and (e.get('parent') or '').startswith('type:'): e = E.get(e['parent'])
    return e['id'] if e else None

def folder(e):
    p = (e.get('file') or '').split('/')
    return p[2] if len(p) > 3 else '(root)'

G = collections.defaultdict(nx.Graph)
for e in E.values():
    if e['level'] == 'type' and not (e.get('parent') or '').startswith('type:'): G[e.get('module')].add_node(e['id'])
for l in open(os.path.join(R, 'map/model/relations.jsonl')):
    r = json.loads(l)
    if r['type'] not in ('calls', 'references', 'implements', 'inherits'): continue
    a, b = top_type(r['src']), top_type(r['dst'])
    if not a or not b or a == b or E[a].get('module') != E[b].get('module'): continue
    g = G[E[a]['module']]
    g.add_edge(a, b, weight=g.get_edge_data(a, b, {'weight': 0})['weight'] + 1)

rows = []
for m, g in sorted(G.items(), key=lambda x: str(x[0])):
    if g.number_of_nodes() == 0: continue
    comms = greedy_modularity_communities(g, weight='weight') if g.number_of_edges() else [set(g.nodes)]
    comms = sorted((sorted(c) for c in comms), key=lambda c: (-len(c), c[0]))
    for i, c in enumerate(comms):
        sub = g.subgraph(c)
        rows.append({'module': m, 'cluster': f'{m}#{i + 1}', 'size': len(c), 'types': c,
                     'folders': dict(collections.Counter(folder(E[t]) for t in c).most_common()),
                     'internal_edges': int(sub.size(weight='weight'))})
with open(os.path.join(R, 'map/derived/clusters.jsonl'), 'w') as fh:
    for r in rows: fh.write(json.dumps(r) + '\n')
for m in sorted({r['module'] for r in rows}, key=str):
    rs = [r for r in rows if r['module'] == m]
    print(m, len(rs), 'clusters; sizes', [r['size'] for r in rs][:8])
