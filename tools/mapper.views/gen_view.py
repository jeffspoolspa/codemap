#!/usr/bin/env python3
"""S6 view: one self-contained HTML map of the whole codebase, built only from map/ files.

Reads the model (elements, relations, meta), S3 kinds and member roles, D5 clusters, and the S4 drafts
(meaning.yaml for cells, tissues.yaml for tissues and organs). Writes map/view/codemap.html, which embeds the
data and the page template tools/mapper.views/map.html. Deterministic: the same map/ files give the same page.

  python3 tools/mapper.views/gen_view.py [--repo-url https://github.com/owner/repo]
"""
import json, os, sys, collections, re
import yaml

R = os.getcwd()
HERE = os.path.dirname(os.path.abspath(__file__))
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
def opt(p, f):
    q = os.path.join(R, p)
    return f(q) if os.path.exists(q) else None

repo_url = sys.argv[sys.argv.index('--repo-url') + 1] if '--repo-url' in sys.argv else 'https://github.com/jeffspoolspa/jpsinternal'
meta = json.load(open(os.path.join(R, 'map/model/meta.json')))
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')
K = {k['id']: k for k in jl('map/derived/kinds.jsonl')}
MR = {m['id']: m for m in jl('map/derived/member-roles.jsonl')}
CL = opt('map/derived/clusters.jsonl', lambda q: [json.loads(l) for l in open(q)]) or []
cluster_of = {t: c['cluster'] for c in CL for t in c['types']}
meaning = {}
for doc in (opt('map/model/meaning.yaml', lambda q: list(yaml.safe_load_all(open(q)))) or [])[:1]:
    for m in doc or []: meaning[m['id']] = m
tissue_docs = opt('map/model/tissues.yaml', lambda q: [d for d in yaml.safe_load_all(open(q)) if d]) or []
job_of = {c['id']: c for d in tissue_docs for c in (d.get('cells') or [])}

def folder(e):
    p = (e.get('file') or '').split('/')
    return p[2] if len(p) > 3 else '(root)'
def top_type(i):
    e = E.get(i)
    while e and e['level'] not in ('type', 'entry', 'table', 'external'):
        e = E.get(e.get('in_type') or e.get('parent') or '')
    if e and e['level'] == 'type':
        while (e.get('parent') or '').startswith('type:'): e = E[e['parent']]
    return e['id'] if e else None

# ---------------------------------------------------------------- nodes
types = [e for e in E.values() if e['level'] == 'type']
idx = {}
nodes = []
def add(n):
    idx[n['id']] = len(nodes); nodes.append(n)

members_of = collections.defaultdict(list)
for e in E.values():
    if e['level'] == 'member': members_of[e['parent']].append(e)

for e in sorted(types, key=lambda e: (e.get('module') or '', e['name'])):
    t = e['id']; k = K.get(t, {}); m = meaning.get(t); j = job_of.get(t)
    parent = e.get('parent') if (e.get('parent') or '').startswith('type:') else None
    add({'id': t, 'g': 'type', 'n': e['name'], 'full': t[7:], 'm': e.get('module'), 't': folder(e), 'l': e.get('layer'),
         'tk': e.get('typeKind'), 'k': k.get('kind'), 's': k.get('sub'), 'rid': k.get('rule_id'), 'rule': k.get('rule'),
         'ro': k.get('roles') or {}, 'lm': k.get('layer_match', True), 'xl': k.get('expected_layer'),
         'so': bool(k.get('stubOnly')), 'hb': [[E[h['by']]['name'], h['byKind'], h['member'], h['collection']] for h in k.get('heldBy') or [] if h['by'] in E],
         'bw': k.get('boundWhen') or [], 'f': e.get('file'), 'a': e.get('start'), 'b': e.get('end'), 'c': cluster_of.get(t),
         'p': parent,
         'mem': [[x['name'], (MR.get(x['id']) or {}).get('memberKind') or x.get('memberKind'), (MR.get(x['id']) or {}).get('roles', []), x.get('start')]
                 for x in sorted(members_of[t], key=lambda x: x.get('start') or 0)][:80],
         'md': {'k': m['kind'], 's': m.get('sub'), 'cf': m.get('confidence'), 'why': m.get('reason'), 'q': m.get('question') if m.get('escalate') else None} if m else None,
         'job': {'j': j.get('job'), 'pk': j.get('proposed_kind'), 'note': j.get('note')} if j else None})
for e in E.values():
    if e['level'] == 'entry':
        add({'id': e['id'], 'g': 'entry', 'n': e['name'], 'm': e.get('module'), 't': '(entries)', 'k': e.get('entryKind'),
             'f': e.get('file'), 'a': e.get('start'), 'b': e.get('end')})
    elif e['level'] == 'table':
        add({'id': e['id'], 'g': 'table', 'n': e['id'][4:], 'm': None, 't': e['id'][4:].split('.')[0]})
    elif e['level'] == 'external':
        add({'id': e['id'], 'g': 'external', 'n': e['id'][4:], 'm': None, 't': 'outside'})

# ---------------------------------------------------------------- edges, lifted to top types / entries / tables
KEEP = {'calls', 'references', 'implements', 'inherits', 'di-binds', 'reads-table', 'inserts', 'updates', 'deletes',
        'writes-column', 'calls-external', 'maps-to', 'persists-as', 'reads', 'writes', 'notifies', 'listens'}
ec = collections.Counter()
for r in REL:
    if r['type'] not in KEEP: continue
    a = top_type(r['src']); d = r['dst']
    if d.startswith('col:'): d = 'tbl:' + d[4:].rsplit('.', 1)[0]
    b = d if d.startswith(('tbl:', 'ext:')) else top_type(d)
    if r['type'] == 'writes-column': ty = 'writes'
    elif r['type'] in ('inserts', 'updates', 'deletes'): ty = 'writes'
    elif r['type'] in ('reads-table',): ty = 'reads'
    elif r['type'] in ('persists-as', 'maps-to'): ty = 'maps-to'
    else: ty = r['type']
    if a in idx and b in idx and a != b: ec[(idx[a], idx[b], ty)] += 1
edges = [[a, b, ty, n] for (a, b, ty), n in sorted(ec.items())]

# ---------------------------------------------------------------- groups (organs, tissues) with S4 drafts
groups = {}
for d in tissue_docs:
    groups[d['id']] = {k: d.get(k) for k in ('id', 'level', 'purpose', 'summary', 'evidence', 'confidence', 'chains', 'conflicts', 'escalate', 'question', 'status')}
modules = sorted({n['m'] for n in nodes if n['g'] == 'type' and n['m']})
factory = {'facts': opt('map/derived/factory-facts.json', lambda q: json.load(open(q))),
           'read': opt('map/model/factory.yaml', lambda q: yaml.safe_load(open(q))),
           'usecases': opt('map/derived/usecases.json', lambda q: json.load(open(q))),
           'context': opt('map/derived/context.json', lambda q: json.load(open(q))),
           'inside': opt('map/derived/inside.json', lambda q: json.load(open(q))),
           'layers': opt('map/derived/layers.json', lambda q: json.load(open(q))),
           'steps': opt('map/derived/steps.json', lambda q: json.load(open(q)))}

data = {'meta': {'commit': meta.get('commit') or meta.get('git'), 'built': meta.get('built'), 'repo': repo_url,
                 'counts': {'types': len(types), 'edges': len(edges), 'entries': sum(n['g'] == 'entry' for n in nodes)}},
        'modules': modules, 'nodes': nodes, 'edges': edges, 'groups': groups, 'factory': factory}
html = open(os.path.join(HERE, 'map.html')).read().replace('/*__FACTORY__*/', open(os.path.join(HERE, 'factory.js')).read()) \
    .replace('/*__SCHEMATIC__*/', open(os.path.join(HERE, 'schematic.js')).read()) \
    .replace('/*__PLANT__*/', open(os.path.join(HERE, 'plant.js')).read() + '\n' + open(os.path.join(HERE, 'board.js')).read()) \
    .replace('/*__DATA__*/null', json.dumps(data, separators=(',', ':')))
os.makedirs(os.path.join(R, 'map/view'), exist_ok=True)
out = os.path.join(R, 'map/view/codemap.html')
open(out, 'w').write(html)
print(out, f'{len(html) / 1e6:.1f} MB', len(nodes), 'nodes', len(edges), 'edges', len(groups), 'groups')
