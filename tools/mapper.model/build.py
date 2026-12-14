#!/usr/bin/env python3
"""Merge every fact file into one model: map/model/elements.jsonl + map/model/relations.jsonl.

One id per element, one parent per element, every relationship between ids. Each element also
carries its ancestors (module, layer, type, member) so any relation rolls up by a GROUP BY.

Levels: system > module > layer > type > member > statement;  plus entry, external, table > column, channel.
Run from repo root after the extractors:  python3 tools/mapper.model/build.py
"""
import json, os, re, subprocess, collections
from pglast.parser import parse_sql_json

R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/facts/graph-elements.jsonl')}
REL = set()
def rel(src, dst, typ, sub=None, ev=None):
    if src and dst and src != dst: REL.add((src, dst, typ, sub, ev))
for r in jl('map/facts/graph-relations.jsonl'): rel(r['src'], r['dst'], r['type'], r.get('sub'))

def el(id, level, parent, name, **kw):
    if id in E: return
    E[id] = dict(id=id, level=level, parent=parent, name=name, **kw)
    if parent: rel(parent, id, 'contains')

# name lookups into the structure half
by_full_member = collections.defaultdict(list)   # "Ns.Type.Name" -> [mem ids]
for e in E.values():
    if e['level'] == 'member':
        full = re.sub(r'^mem:[A-Z]:', '', e['id'])
        full = re.sub(r'\(.*$', '', full)          # drop parameter list
        by_full_member[full].append(e['id'])
def member_ids(full): return by_full_member.get(full, [])

# ---------- data: tables, columns, ORM mapping ----------
for p in jl('map/facts/persisted-types.jsonl'):
    if not p.get('table'): continue
    tid = f"tbl:{p['schema']}.{p['table']}"
    el(tid, 'table', 'sys', f"{p['schema']}.{p['table']}", schema=p['schema'])
    clr = p['clrType'].replace('+', '.')
    rel(f"type:T:{clr}", tid, 'maps-to', p['context'].split('.')[-1], ev=p['id'])
    for prop in p['properties']:
        cid = f"col:{p['schema']}.{p['table']}.{prop['column']}"
        el(cid, 'column', tid, prop['column'])
        for m in member_ids(f"{clr}.{prop['name']}"): rel(m, cid, 'maps-to', ev=p['id'])

# ---------- row <-> domain ----------
for r in jl('map/derived/row-domain-map.jsonl'):
    for c in r['candidates']:
        rel(f"type:T:{r['row']}", f"type:T:{c['domain']}", 'persists-as', '+'.join(c['directions']), ev=','.join(c['links'][:5]))

# ---------- statements (logic census) ----------
spans = collections.defaultdict(list)     # file -> [(start, end, id)] for members and entries
for e in E.values():
    if e['level'] in ('member', 'entry') and e.get('file'): spans[e['file']].append((e['start'], e['end'], e['id']))
def innermost(file, line):
    best = None
    for s, t, i in spans.get(file, []):
        if s <= line <= t and (best is None or (t - s) < (best[1] - best[0])): best = (s, t, i)
    return best[2] if best else None

def parse_sql(sql):
    """Tables read/inserted/updated/deleted, columns written, notify channels. Uses Postgres's own parser."""
    text = sql.replace('{params}', '')
    text = re.sub(r"'\{[^{}]*\}'", "'__p__'", text)          # quoted interpolation
    text = re.sub(r'\{[^{}]*\}', '__p__', text)              # identifier or expression interpolation
    text = re.sub(r'(?<![:@\w])@(\w+)', r'$1', text)          # Npgsql named parameter -> positional
    try: tree = json.loads(parse_sql_json(text))
    except Exception: return None
    out = {'insert': set(), 'update': set(), 'delete': set(), 'read': set(), 'cols': set(), 'notify': set(), 'listen': set()}
    def name(rv): return (rv.get('schemaname', 'public') + '.' + rv['relname']).lower()
    def real(t): return '__p__' not in t      # an interpolated table name is unknown, never a table called __p__
    def walk(n):
        if isinstance(n, dict):
            for k, v in n.items():
                if k in ('InsertStmt', 'UpdateStmt', 'DeleteStmt') and 'relation' in v:
                    t = name(v['relation']); out[k[:6].lower()].add(t)
                    if k == 'InsertStmt' and 'onConflictClause' in v: out.setdefault('upsert', set()).add(t)
                    for tgt in v.get('cols', []) + v.get('targetList', []):
                        if 'ResTarget' in tgt and 'name' in tgt['ResTarget']: out['cols'].add(f"{t}.{tgt['ResTarget']['name']}")
                    v = {kk: vv for kk, vv in v.items() if kk != 'relation'}
                    walk(v); continue
                if k == 'RangeVar': out['read'].add(name(v))
                if k == 'FuncCall' and [s['String']['sval'] for s in v.get('funcname', []) if 'String' in s][-1:] == ['pg_notify']:
                    a = v.get('args', [{}])[0].get('A_Const', {}).get('sval', {}).get('sval')
                    if a: out['notify'].add(a)
                if k == 'ListenStmt': out['listen'].add(v.get('conditionname'))
                walk(v)
        elif isinstance(n, list):
            for x in n: walk(x)
    walk(tree)
    return out

seq = collections.Counter(); sql_unparsed = 0
for s in jl('map/facts/logic-sites.jsonl'):
    seq[(s['file'], s['line'], s['kind'])] += 1
    sid = f"st:{s['file']}:{s['line']}:{s['kind']}:{seq[(s['file'], s['line'], s['kind'])]}"
    parent = innermost(s['file'], s['line']) or f"lay:{s['module']}/{s['layer']}"
    el(sid, 'statement', parent, s['kind'], kind=s['kind'], subkind=s['subkind'], file=s['file'], start=s['line'], end=s['line'], text=s['text'], census=s['id'])
    for r in s['reads']:
        for m in member_ids(r): rel(sid, m, 'reads')
    if s.get('writes'):
        for m in member_ids(s['writes']): rel(sid, m, 'writes', s['kind'])
    if s['kind'] == 'call' and s.get('target'):
        for m in member_ids(s['target']): rel(sid, m, 'calls', 'domain')
    if s['kind'] == 'sql' and s.get('sql'):
        p = parse_sql(s['sql'])
        if p is None:
            sql_unparsed += 1; E[sid]['sqlParse'] = 'failed'
            for verb, t in re.findall(r'\b(from|join|into|update|delete\s+from)\s+([a-z_]+\.[a-z_]+)', s['sql'], re.I):
                kind = {'into': 'inserts', 'update': 'updates'}.get(verb.lower(), 'deletes' if verb.lower().startswith('delete') else 'reads-table')
                el(f"tbl:{t.lower()}", 'table', 'sys', t.lower()); rel(sid, f"tbl:{t.lower()}", kind, 'regex')
            continue
        for verb, typ in (('insert', 'inserts'), ('update', 'updates'), ('delete', 'deletes'), ('read', 'reads-table')):
            for t in p[verb]:
                if '__p__' in t: E[sid]['dynamicTable'] = True; continue
                el(f"tbl:{t}", 'table', 'sys', t); rel(sid, f"tbl:{t}", typ, 'sql')
        for t in p.get('upsert', ()):
            if '__p__' not in t: rel(sid, f"tbl:{t}", 'updates', 'upsert')
        for c in p['cols']:
            if '__p__' in c: continue
            t = c.rsplit('.', 1)[0]; el(f"tbl:{t}", 'table', 'sys', t)
            el(f"col:{c}", 'column', f"tbl:{t}", c.rsplit('.', 1)[1]); rel(sid, f"col:{c}", 'writes-column', 'sql')
        for ch in p['notify']: el(f"chan:{ch}", 'channel', 'sys', ch); rel(sid, f"chan:{ch}", 'notifies')
        for ch in p['listen']: el(f"chan:{ch}", 'channel', 'sys', ch); rel(sid, f"chan:{ch}", 'listens')

# ---------- ancestors on every element (for roll-up by GROUP BY) ----------
def ancestors(e):
    """Walk up parents. An entry (route lambda, CLI block, job) is the executable unit for what it holds:
    it stands in as the member, and lends its module, layer and declaring type."""
    a = {}; cur = e; guard = 0
    while cur and guard < 20:
        if cur['level'] == 'entry':
            a.setdefault('member', cur['id'])
            if cur.get('module'):
                a.setdefault('module', f"mod:{cur['module']}"); a.setdefault('layer', f"lay:{cur['module']}/{cur['layer']}")
            owner = E.get(cur.get('declaredIn') or '')
            if owner: a.setdefault('type', owner.get('parent'))
            break
        a.setdefault(cur['level'], cur['id']); cur = E.get(cur.get('parent')); guard += 1
    return a
for e in E.values():
    a = ancestors(e)
    for lvl in ('module', 'layer', 'type', 'member'): e[f'in_{lvl}'] = a.get(lvl)

# ---------- write ----------
os.makedirs(os.path.join(R, 'map/model'), exist_ok=True)
with open(os.path.join(R, 'map/model/elements.jsonl'), 'w') as f:
    for k in sorted(E): f.write(json.dumps(E[k], sort_keys=True) + '\n')
with open(os.path.join(R, 'map/model/relations.jsonl'), 'w') as f:
    for s, d, t, sub, ev in sorted(REL, key=lambda x: tuple(v or '' for v in x)):
        f.write(json.dumps({'src': s, 'dst': d, 'type': t, 'sub': sub, 'evidence': ev}) + '\n')
try: commit = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, cwd=os.environ.get('MAP_GIT_DIR', R)).stdout.strip() or None
except Exception: commit = None
meta = {'commit': commit, 'elements': collections.Counter(e['level'] for e in E.values()),
        'relations': collections.Counter(t for _, _, t, _, _ in REL), 'sqlUnparsed': sql_unparsed}
json.dump(meta, open(os.path.join(R, 'map/model/meta.json'), 'w'), indent=1, default=dict)
print(json.dumps(meta, indent=1, default=dict))
