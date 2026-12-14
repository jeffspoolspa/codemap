#!/usr/bin/env python3
"""S3 / D2: label every member with roles and every type with a kind, by rules over the model.

Traditional vocabulary: DDD (Evans), Ports and Adapters (Cockburn), Clean Architecture (Martin),
CQRS / command-query separation (Meyer), Enterprise Integration Patterns, data mapper (Fowler).
Rules only. A type no rule settles is 'unclassified' with the reason; that queue is S4's (LLM) and Carter's.

Levels labelled:  statement (molecule, already: decision/write/sql/...)
                  member    (organelle): roles
                  type      (cell):      kind
                  file      (grouping):  kinds per file
Run from the repo root after build.py:  python3 tools/mapper.model/kinds.py
Writes map/derived/member-roles.jsonl, kinds.jsonl, file-kinds.jsonl and prints a summary.
"""
import json, os, re, collections

R = os.getcwd()
def jl(p): return [json.loads(l) for l in open(os.path.join(R, p))]
E = {e['id']: e for e in jl('map/model/elements.jsonl')}
REL = jl('map/model/relations.jsonl')

out_by = collections.defaultdict(list); in_by = collections.defaultdict(list)
for r in REL:
    out_by[r['src']].append(r); in_by[r['dst']].append(r)

types = {i: e for i, e in E.items() if e['level'] == 'type'}
members = {i: e for i, e in E.items() if e['level'] == 'member'}
members_of = collections.defaultdict(list)
for i, m in members.items(): members_of[m['parent']].append(i)
stmts_of = collections.defaultdict(list)
for i, e in E.items():
    if e['level'] == 'statement' and e.get('in_member'): stmts_of[e['in_member']].append(i)

def short(t): return (t or '').split('.')[-1]
def layer(t): return types[t].get('layer') or ''
def typekind(t): return types[t].get('typeKind') or ''

# ---------------------------------------------------------------- facts used by both levels
row_types = {r['src'] for r in REL if r['type'] == 'maps-to' and r['src'] in types}
implements = collections.defaultdict(set)          # type -> interfaces it implements (first-party)
for r in REL:
    if r['type'] == 'implements': implements[r['src']].add(r['dst'])
implementors = collections.defaultdict(set)
for t, ifs in implements.items():
    for i in ifs: implementors[i].add(t)

owned = {'type:T:' + json.loads(l)['clrType'].replace('+', '.') for l in open(os.path.join(R, 'map/facts/persisted-types.jsonl')) if json.loads(l).get('owned')}
aggregates = set()
for r in jl('map/derived/row-domain-map.jsonl'):
    if r['status'] == 'linked' and r.get('primary'):
        t = 'type:T:' + r['primary']
        if t in types and layer(t) == 'Domain': aggregates.add(t)
for t in row_types:                                  # domain classes mapped straight to a table (Leads, Support)
    if layer(t) == 'Domain' and any(short(m) == 'Id' or m.endswith('.Id') for m in members_of[t]): aggregates.add(t)

SAVE_NAMES = re.compile(r'^(Save|Add|Update|Delete|Remove|Commit|Insert|Upsert|Store|Write|Persist|Append|Put|Record)', re.I)
LOAD_NAMES = re.compile(r'^(Get|Find|Load|Read|List|Fetch|Query|Search|All|For|By|Ready|Open)', re.I)
VOIDISH = re.compile(r'^(void|System\.Threading\.Tasks\.Task|System\.Threading\.Tasks\.ValueTask)$')

# ---------------------------------------------------------------- organelle: member roles
member_roles = {}
for mid, m in members.items():
    t = m['parent']; kind = m.get('memberKind'); vt = m.get('valueType') or ''
    sts = [E[s] for s in stmts_of[mid]]
    sig = collections.Counter()
    for s in sts:
        k = s.get('kind')
        if k == 'decision' or k == 'mapping-guard': sig['decisions'] += 1
        if k == 'calculation': sig['calculations'] += 1
        for r in out_by[s['id']]:
            if r['type'] in ('inserts', 'updates', 'deletes', 'writes-column'): sig['sql_write'] += 1
            if r['type'] == 'reads-table': sig['sql_read'] += 1
        if k == 'bulk-update': sig['sql_write'] += 1
    callees = set(); construct = set()
    for r in out_by[mid]:
        d = E.get(r['dst'])
        if not d: continue
        if r['type'] == 'writes':
            dp = d.get('parent')
            if r.get('sub') == 'initializer':
                sig['init_row' if dp in row_types else 'init_other'] += 1
            elif dp == t: sig['writes_own'] += 1
            elif dp in row_types: sig['writes_row'] += 1
            else: sig['writes_other'] += 1
        elif r['type'] == 'calls' and d['level'] == 'member':
            dp = d.get('parent')
            if r.get('sub') == 'construct': construct.add(dp); continue
            if dp != t: callees.add(r['dst'])
            if dp in types and typekind(dp) == 'interface':
                if SAVE_NAMES.match(d['name']): sig['calls_save'] += 1
                elif LOAD_NAMES.match(d['name']): sig['calls_load'] += 1
        elif r['type'] == 'calls-external': sig['external'] += 1
    sig['callees'] = len(callees); sig['callee_types'] = len({members[c]['parent'] for c in callees if c in members})
    sig['constructs_other'] = len(construct - {t})

    roles = []
    returns_value = kind == 'method' and vt and not VOIDISH.match(vt)
    if kind in ('property', 'field', 'event'): roles.append('state')
    elif kind == 'constructor': roles.append('constructor')
    elif kind == 'top-level': roles.append('composition')
    else:
        if any(r['type'] == 'calls' and r.get('sub') == 'handler' for r in in_by[mid]): roles.append('handler')
        if sig['sql_write'] or sig['calls_save'] or sig['writes_row'] or (sig['init_row'] and SAVE_NAMES.match(m['name'])):
            roles.append('save')
        if sig['sql_read'] or sig['calls_load']: roles.append('load')
        if sig['external']: roles.append('send')
        if sig['writes_own']: roles.append('command')
        if m.get('isStatic') and (short(vt).split('<')[0] == types[t]['name'] or vt.endswith('.' + types[t]['name'])): roles.append('factory')
        if (sig['init_row'] or sig['init_other'] or sig['constructs_other']) and 'save' not in roles and sig['decisions'] <= 2 \
           and re.match(r'^(To|As|Map|From|Build|Hydrate|Rehydrate|Translate|Project|Shape|Row|Rows|Read)', m['name']):
            roles.append('mapper')
        if sig['callees'] >= 3 and sig['callee_types'] >= 2 and sig['decisions'] <= 1: roles.append('orchestration')
        if sig['decisions'] and not (set(roles) & {'save', 'load', 'send', 'command', 'orchestration'}) \
           and (vt.endswith('Boolean') or vt == 'bool' or re.match(r'^(Can|Is|Has|Ensure|Check|Validate|Must|Allow|Refuse)', m['name']) or sig['decisions'] >= 2):
            roles.append('policy')
        if returns_value and not (set(roles) & {'save', 'command', 'send'}): roles.append('query')
        if not roles: roles.append('procedure')
    flags = []
    if 'command' in roles and returns_value and not re.match(r'^(Try|Take)', m['name']): flags.append('command-and-query')
    member_roles[mid] = {'id': mid, 'type': t, 'name': m['name'], 'memberKind': kind, 'roles': roles,
                         'signals': {k: v for k, v in sig.items() if v}, 'flags': flags}
# entries are handlers too
for eid, e in E.items():
    if e['level'] == 'entry':
        member_roles[eid] = {'id': eid, 'type': None, 'name': e['name'], 'memberKind': 'entry', 'roles': ['handler'], 'signals': {}, 'flags': []}

def roles_of(t):
    c = collections.Counter()
    for mid in members_of[t]: c.update(member_roles[mid]['roles'])
    return c

# ---------------------------------------------------------------- cell: type kinds
repo_ifaces = set()
for t in types:
    if typekind(t) != 'interface': continue
    impl_infra = any(layer(i) in ('Infrastructure',) for i in implementors[t])
    touches_agg = any(r['type'] == 'references' and r['dst'] in aggregates for r in out_by[t])
    if impl_infra and (types[t]['name'].endswith('Repository') or touches_agg): repo_ifaces.add(t)
port_ifaces = {t for t in types if typekind(t) == 'interface' and t not in repo_ifaces
               and (layer(t) == 'Application' or '.Ports' in (types[t].get('namespace') or ''))}

route_owner = set()
for e in E.values():
    if e['level'] == 'entry' and e.get('entryKind') == 'http':
        o = E.get(e.get('declaredIn') or '')
        if o: route_owner.add(o['parent'])
        for r in out_by[e['id']]:
            if r.get('sub') == 'handler' and r['dst'] in members: route_owner.add(members[r['dst']]['parent'])

event_types = set()
for mid, m in members.items():
    if m['parent'] in aggregates and re.match(r'^(TakeEvents|Events|DomainEvents|PendingEvents)$', m['name']):
        for g in re.findall(r'<([\w.]+)>', m.get('valueType') or ''):
            if 'type:T:' + g in types: event_types.add('type:T:' + g)
for t, e in types.items():                         # subclasses of an event base
    if e.get('baseType') and 'type:T:' + e['baseType'] in event_types: event_types.add(t)
# event markers (used by learned rule L13 in rules.py): a Domain interface named I*Event, and its implementers/subtypes
marker_events = {t for t, e in types.items() if e.get('layer') == 'Domain' and e.get('typeKind') == 'interface' and re.match(r'^I\w*Event$', e['name'])}
for t, e in types.items():
    if any('type:T:' + i in marker_events for i in (e.get('interfaces') or [])) or ('type:T:' + (e.get('baseType') or '')) in marker_events:
        marker_events.add(t)

repo_returned = {r['dst'] for r in REL if r['type'] == 'references' and r.get('sub') == 'returns' and r['src'] in repo_ifaces}
def has_id(t): return any(members[m]['name'] == 'Id' for m in members_of[t] if members[m].get('memberKind') == 'property')
def data_only(t): return all(members[m].get('memberKind') in ('property', 'field', 'constructor') for m in members_of[t])
def sigs(t, *names): return any(any(n in (members[m].get('signature') or '') for n in names) for m in members_of[t])

def classify(t):
    e = types[t]; L = layer(t); tk = typekind(t); n = e['name']; base = e.get('baseType') or ''
    ifs = ' '.join(e.get('interfaces') or []); rc = roles_of(t)
    if 'DbContext' in base: return 'unit-of-work', None, 'baseType DbContext'
    if t in owned: return ('entity' if has_id(t) else 'value-object'), 'owned', 'stored inside its owner\'s row'
    if t in row_types and L != 'Domain': return 'persistence-model', None, 'maps-to a table, outside Domain'
    if 'BackgroundService' in base or 'IHostedService' in ifs: return 'driving-adapter', 'background-worker', 'BackgroundService / IHostedService'
    if n == 'Program' or sigs(t, 'IServiceCollection', 'WebApplicationBuilder'): return 'composition-root', None, 'registers services'
    if t in route_owner or sigs(t, 'IEndpointRouteBuilder', 'RouteGroupBuilder'): return 'driving-adapter', 'controller', 'declares HTTP routes'
    if tk == 'enum': return 'enumeration', None, 'enum'
    if 'Exception' in base: return 'exception', None, 'derives Exception'
    if re.search(r'(Options|Settings|Config)$', n) and data_only(t): return 'configuration', None, 'options/settings shape'
    if t in repo_ifaces: return 'repository', None, 'interface implemented in Infrastructure over an aggregate'
    if t in port_ifaces: return 'port', 'driven', 'interface in Application'
    impls = implements[t]
    if impls & repo_ifaces: return 'repository-implementation', None, 'implements a repository'
    if impls & port_ifaces:
        if L == 'Infrastructure' and (rc['save'] or rc['load']) and not rc['send']:
            return 'repository-implementation', 'port-store', 'implements a port; reads/writes storage'
        sub = 'notification' if re.search(r'(Send|Notif|Email|Sms|Mail|Resend|Twilio)', n) else 'gateway'
        return 'adapter', sub, 'implements a port'
    if L in ('Infrastructure', 'Adapters', 'Mirror', 'Sync', 'Api') and rc['send']: return 'adapter', 'http-client', 'calls an outside system'
    if L == 'Domain' and tk in ('record', 'struct') and re.search(r'(Id|Ref|Key)$', n): return 'value-object', 'identifier', 'record/struct named as an identifier'
    if t in aggregates and (has_id(t) or t in repo_returned): return 'aggregate-root', None, 'Row persists-as it, has Id or a repository returns it'
    if t in event_types: return 'domain-event', None, 'element type of the aggregate event list'
    if L == 'Domain':
        if e.get('isStatic'): return 'domain-service', None, 'static Domain class'
        if tk == 'interface': return 'unclassified', None, 'Domain interface with no Infrastructure implementation'
        if has_id(t): return 'entity', None, 'Domain type with Id'
        if tk in ('record', 'struct') or not any(members[m].get('setter') in ('public', 'internal') for m in members_of[t]):
            if rc['policy'] and not rc['state']: return 'domain-service', 'policy', 'stateless with decisions'
            return 'value-object', None, 'immutable Domain type without Id'
        return 'unclassified', None, 'mutable Domain class without Id'
    if L == 'Application':
        if tk in ('record', 'class', 'struct') and data_only(t):
            used_as = {r.get('sub') for r in in_by[t] if r['type'] == 'references'}
            if 'parameter' in used_as and 'returns' not in used_as: return 'command', None, 'data-only, taken as a parameter'
            if 'returns' in used_as and 'parameter' not in used_as: return 'read-model', None, 'data-only, returned'
            return 'dto', None, 'data-only'
        if tk == 'class':
            if rc['orchestration'] >= 1 and (rc['save'] or rc['command'] or rc['calls_save']): return 'application-service', 'process-manager', 'orchestrates several calls'
            if rc['save'] or rc['command'] or rc['orchestration']: return 'application-service', None, 'loads/asks/saves'
            if rc['load']: return 'query-handler', None, 'reads storage and shapes, never saves'
            if rc['policy']: return 'domain-service', None, 'decides; neither loads nor saves'
            if rc['mapper']: return 'mapper', None, 'builds one shape from another'
        return 'unclassified', None, f'Application {tk} matching no rule'
    if L == 'Presentation':
        if data_only(t): return 'dto', 'wire-shape', 'data-only in Presentation'
        calls_app = any(r['type'] == 'calls' and r['dst'] in members and layer(members[r['dst']]['parent']) == 'Application'
                        for m in members_of[t] for r in out_by[m])
        if calls_app: return 'driving-adapter', 'translator', 'Presentation class that drives Application'
        return 'unclassified', None, 'Presentation type without routes'
    if L == 'Infrastructure':
        if data_only(t): return 'dto', None, 'data-only in Infrastructure'
        if rc['save'] or rc['load']: return 'repository-implementation', 'unbound', 'reads/writes storage, implements no interface'
        if rc['mapper'] >= 1 and rc['mapper'] >= rc['query']: return 'mapper', None, 'builds one shape from another'
    if data_only(t): return 'dto', None, 'data-only'
    return 'unclassified', None, f'{L or "no layer"} {tk} matching no rule'

EXPECTED = {
    'aggregate-root': 'Domain', 'entity': 'Domain', 'value-object': 'Domain', 'domain-service': 'Domain', 'domain-event': 'Domain',
    'repository': 'Domain', 'application-service': 'Application', 'query-handler': 'Application', 'command': 'Application',
    'read-model': 'Application', 'port': 'Application', 'repository-implementation': 'Infrastructure', 'persistence-model': 'Infrastructure',
    'unit-of-work': 'Infrastructure', 'adapter': 'Infrastructure', 'mapper': 'Infrastructure', 'driving-adapter': 'Presentation',
    'composition-root': 'ModuleRoot'}
INFRA_LIKE = {'Infrastructure', 'Adapters', 'Mirror', 'Sync', 'Api', 'Service'}
def layer_match(kind, L):
    exp = EXPECTED.get(kind)
    if exp is None: return None
    if exp == 'Infrastructure': return L in INFRA_LIKE or (kind == 'adapter' and L == 'Host')
    if exp == 'ModuleRoot': return L in ('ModuleRoot', 'Host')
    if exp == 'Presentation': return L in ('Presentation', 'Host') or L in INFRA_LIKE
    return L == exp

# DI registrations with where they sit (E5): the if/else, if any, each is under
bindings = jl('map/facts/di-bindings.jsonl') if os.path.exists(os.path.join(R, 'map/facts/di-bindings.jsonl')) else []
bindings_of_impl = collections.defaultdict(list); bindings_of_service = collections.defaultdict(list)
for b in bindings: bindings_of_impl[b['impl']].append(b); bindings_of_service[b['service']].append(b)
enum_names = {e['name'] for e in types.values() if e.get('typeKind') == 'enum' and len(e['name']) > 3}
# ---------------------------------------------------------------- learned rules (all in rules.py, one place)
import sys, types as _pytypes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rules import RULES
ctx = _pytypes.SimpleNamespace(**{k: v for k, v in globals().items() if not k.startswith('_')})
def decide(t):
    k, sub, why = classify(t)
    for r in RULES:
        if not r.get('enabled', True) or k not in r.get('replaces', {'unclassified'}): continue
        try: hit = r['when'](t, ctx)
        except Exception: hit = False
        if hit: return r['kind'], r['sub'], f"{r['id']}: {r['doc']}" + (f' (base said {k})' if k != 'unclassified' else ''), r['id']
    return k, sub, why, 'base'

# fact: which types hold this one in a state member (property/field), and whether as a collection
held_by = collections.defaultdict(list)
for mid, m in members.items():
    if m.get('memberKind') not in ('property', 'field'): continue
    vt = m.get('valueType') or ''
    for g in set(re.findall(r'[\w.]+', vt)):
        tid = 'type:T:' + g
        if tid in types and tid != m['parent']:
            held_by[tid].append({'by': m['parent'], 'member': m['name'], 'collection': '<' in vt and vt.split('<')[0].split('.')[-1] != g.split('.')[-1]})

kinds = {}
decided = {t: decide(t) for t in types}

# fact: stubOnly. A type every user of which is a service stub (L15) or itself stubOnly: it exists only to serve
# the stand-ins. Users = types that reference it or call its members, other than itself and its own nested types.
users = collections.defaultdict(set)
for r in REL:
    if r['type'] not in ('references', 'calls'): continue
    dst = r['dst'] if r['dst'] in types else (members[r['dst']]['parent'] if r['dst'] in members else None)
    src = r['src'] if r['src'] in types else ((E.get(r['src']) or {}).get('in_type') or (members[r['src']]['parent'] if r['src'] in members else None))
    if dst and src and src != dst and (types.get(src) or {}).get('parent') != dst: users[dst].add(src)
stub_only = {t for t in types if decided[t][1] == 'service-stub'}
changed = True
while changed:
    changed = False
    for t in types:
        if t not in stub_only and users[t] and users[t] <= stub_only | {c for c in types if types[c].get('parent') == t}:
            stub_only.add(t); changed = True
for t, e in types.items():
    k, sub, why, rule_id = decided[t]
    rc = roles_of(t)
    nested = (e.get('parent') or '').startswith('type:')
    kinds[t] = {'id': t, 'name': e['name'], 'module': e.get('module'), 'layer': layer(t), 'file': e.get('file'),
                'kind': k, 'sub': sub, 'rule': why, 'rule_id': rule_id, 'nested': nested, 'stubOnly': t in stub_only,
                'boundWhen': sorted({f"{b['branch']} of if ({b['condition']}) at {b['guard']}" for b in bindings_of_impl[t] if b['guard']}),
                'heldBy': [dict(h, byKind=decided[h['by']][0]) for h in held_by[t] if h['by'] in decided][:10],
                'expected_layer': EXPECTED.get(k), 'layer_match': layer_match(k, layer(t)),
                'roles': dict(rc), 'lines': e.get('lines'),
                'cqs_flags': sum(1 for m in members_of[t] if 'command-and-query' in member_roles[m]['flags'])}

# ---------------------------------------------------------------- grouping: kinds per file
files = collections.defaultdict(list)
for k in kinds.values():
    if k['file'] and not k['nested']: files[k['file']].append(k)
file_rows = []
INCIDENTAL = {'enumeration', 'exception', 'dto', 'command', 'read-model', 'value-object', 'domain-event'}
for f, ks in sorted(files.items()):
    c = collections.Counter(k['kind'] for k in ks)
    substantive = {k for k in c if k not in INCIDENTAL}
    file_rows.append({'file': f, 'module': ks[0]['module'], 'layer': ks[0]['layer'], 'top_types': len(ks),
                      'kinds': dict(c), 'distinct_substantive_kinds': len(substantive)})

os.makedirs(os.path.join(R, 'map/derived'), exist_ok=True)
def write(p, rows):
    with open(os.path.join(R, p), 'w') as fh:
        for r in rows: fh.write(json.dumps(r, sort_keys=True) + '\n')
write('map/derived/member-roles.jsonl', sorted(member_roles.values(), key=lambda r: r['id']))
write('map/derived/kinds.jsonl', sorted(kinds.values(), key=lambda r: r['id']))
write('map/derived/file-kinds.jsonl', file_rows)

kc = collections.Counter(k['kind'] for k in kinds.values())
rc = collections.Counter(r for m in member_roles.values() for r in m['roles'])
print('types', len(kinds), '| unclassified', kc['unclassified'], f"({kc['unclassified']*100//len(kinds)}%)")
for k, n in kc.most_common(): print(f'  {k:28} {n}')
print('member roles:', dict(rc.most_common()))
print('members flagged command-and-query:', sum(1 for m in member_roles.values() if 'command-and-query' in m['flags']))
print('kind/layer mismatches:', dict(collections.Counter((k['kind'], k['layer']) for k in kinds.values() if k['layer_match'] is False).most_common(12)))
print('learned rules fired:', dict(collections.Counter(k['rule_id'] for k in kinds.values() if k['rule_id'] != 'base')))
print('files with 2+ substantive kinds:', sum(1 for f in file_rows if f['distinct_substantive_kinds'] >= 2), 'of', len(file_rows))
