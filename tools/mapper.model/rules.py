"""Learned kind rules: the one place for every rule added after the base rules in kinds.py.

Each rule came from an S4 rule suggestion or a ruling by a person. Each has an id, where it came from, the kind
it gives, which base results it may replace, and an `enabled` switch. kinds.py records the id of the rule that
decided each type (field `rule_id`), so a wrong label leads straight back here:
  - to see what one rule decided:  grep '"rule_id": "L06"' map/derived/kinds.jsonl
  - to switch one off:             set enabled=False and rerun kinds.py; its types fall back to the base result.

A rule replaces only the base kinds named in `replaces` (default: unclassified). Rules are tried in order; the
first that matches wins.

`when(t, c)` gets the type id and `c`, the kinds.py context (types, members, members_of, in_by, out_by, implements,
implementors, layer, typekind, roles_of, sigs, data_only, aggregates, event_types, port_ifaces, repo_ifaces).
"""
import re

def _name(c, t): return c.types[t]['name']
def _ifs(c, t): return ' '.join(c.types[t].get('interfaces') or [])
def _returned_by(c, t): return [r['src'] for r in c.in_by[t] if r['type'] == 'references' and r.get('sub') == 'returns']
def _owner_type(c, src):
    e = c.E.get(src) or {}
    return e.get('parent') if e.get('level') == 'member' else e.get('id')
def _io_free(c, t):
    """No storage, no outside system, and no call into another module (building another module's data shapes does not count)."""
    rc = c.roles_of(t)
    if rc['load'] or rc['save'] or rc['send']: return False
    mod = c.types[t].get('module')
    for m in c.members_of[t]:
        for r in c.out_by[m]:
            if r['type'] == 'calls-external': return False
            d = c.E.get(r['dst']) or {}
            if r['type'] == 'calls' and r.get('sub') != 'construct' and d.get('name') != '.ctor' \
               and 'factory' not in (c.member_roles.get(r['dst']) or {}).get('roles', []) \
               and d.get('level') == 'member' and d.get('module') not in (None, mod): return False
    return True
def _callers(c, t):
    out = set()
    for m in c.members_of[t]:
        for r in c.in_by[m]:
            if r['type'] == 'calls': out.add(r['src'])
    return out

RULES = [
    dict(id='L01', source='S4 2026-12-10', kind='composition-root', sub='design-time',
         doc='Implements IDesignTimeDbContextFactory<T>: builds a DbContext for the EF tools.',
         when=lambda t, c: 'IDesignTimeDbContextFactory' in _ifs(c, t)),
    dict(id='L02', source='S4 2026-12-10', kind='dto', sub='outcome',
         doc='Abstract record whose cases are nested records inheriting it (a closed set of outcomes), returned by an Application or Domain type.',
         when=lambda t, c: c.typekind(t) == 'record' and c.types[t].get('isAbstract')
              and any(c.layer(o) in ('Application', 'Domain') for o in [_owner_type(c, s) for s in _returned_by(c, t)] if o in c.types)
              and any(c.types[s].get('parent') == t and (c.types[s].get('baseType') or '').endswith(_name(c, t)) for s in c.types)),
    dict(id='L03', source='S4 2026-12-10', kind='dto', sub='outcome',
         doc='Record named *Answer, *Result or *Outcome that something returns.',
         when=lambda t, c: c.typekind(t) == 'record' and re.search(r'(Answer|Result|Outcome)$', _name(c, t)) and _returned_by(c, t)),
    dict(id='L04', source='S4 2026-12-10', kind='mapper', sub='to-text',
         doc='Static class whose methods all return text and each take a first-party enum or refusal: case to code or text.',
         when=lambda t, c: c.types[t].get('isStatic') and (ms := [m for m in c.members_of[t] if c.members[m].get('memberKind') == 'method'])
              and all((c.members[m].get('valueType') or '') in ('string', 'System.String', 'string?') for m in ms)
              and all('Refus' in (c.members[m].get('signature') or '') or any(n in (c.members[m].get('signature') or '').split('(', 1)[-1] for n in c.enum_names) for m in ms)),
    dict(id='L05', source='S4 2026-12-10, confirmed by Carter 2026-12-10', kind='port', sub='provided',
         doc='Interface a module offers: one implementer in the same module, called from another module or an entry.',
         when=lambda t, c: c.typekind(t) == 'interface' and len(impl := c.implementors[t]) == 1
              and c.types[next(iter(impl))].get('module') == c.types[t].get('module')
              and any((c.E.get(src) or {}).get('level') == 'entry' or (c.E.get(src) or {}).get('module') != c.types[t].get('module')
                      for src in [r['src'] for r in c.in_by[t] if r['type'] == 'references'] + list(_callers(c, t)))),
    dict(id='L06', source='S4 2026-12-10', kind='adapter', sub='gateway',
         doc='Class implementing a first-party interface that uses IonSession, QboServiceClient or HttpClient.',
         when=lambda t, c: c.typekind(t) == 'class' and c.implements[t] and c.sigs(t, 'IonSession', 'QboServiceClient', 'HttpClient')),
    dict(id='L07', source='S4 2026-12-10', kind='driving-adapter', sub='cli',
         doc='Host class (not data-only, not reading storage) whose members are called only from entries.',
         when=lambda t, c: c.layer(t) == 'Host' and c.typekind(t) == 'class' and not c.data_only(t) and not c.roles_of(t)['load'] and (cs := _callers(c, t))
              and all((c.E.get(s) or {}).get('level') == 'entry' or (c.E.get(s) or {}).get('in_type') == t for s in cs)
              and any((c.E.get(s) or {}).get('level') == 'entry' for s in cs)),
    dict(id='L08', source='S4 2026-12-10', kind='driving-adapter', sub='middleware',
         doc='HTTP middleware or endpoint filter.',
         when=lambda t, c: 'IEndpointFilter' in _ifs(c, t) or c.sigs(t, 'RequestDelegate')),
    dict(id='L09', source='S4 2026-12-10', kind='persistence-model', sub='json',
         doc='Record nested in a *Json class, named *Json or *Wire: the stored shape of a JSON column.',
         when=lambda t, c: c.typekind(t) == 'record' and re.search(r'(Json|Wire)$', _name(c, t))
              and (p := c.types[t].get('parent') or '').startswith('type:') and p in c.types and c.types[p]['name'].endswith('Json')),
    dict(id='L10', source='S4 2026-12-10', kind='read-model', sub=None,
         doc='Application record named *Shown or *View.',
         when=lambda t, c: c.layer(t) == 'Application' and c.typekind(t) == 'record' and re.search(r'(Shown|View)$', _name(c, t))),
    dict(id='L11', source='S4 2026-12-10', kind='utility', sub='json-converter',
         doc='Derives from JsonConverter<T>.',
         when=lambda t, c: 'JsonConverter' in (c.types[t].get('baseType') or '')),
    dict(id='L12', source='S4 2026-12-10', kind='utility', sub='clock',
         doc='Derives from TimeProvider, or a time-zone helper.',
         when=lambda t, c: 'TimeProvider' in (c.types[t].get('baseType') or '') or re.search(r'(Eastern|TimeZone)', _name(c, t))),
    dict(id='L15', source='Carter 2026-12-10 (general rule behind the onboarding stand-ins)', kind='adapter', sub='service-stub',
         replaces={'adapter', 'unclassified'},
         doc='Service Stub (Fowler, PoEAA): registered under an if/else on configuration as one of two or more '
             'implementations of the same interface, and it reaches nothing: no storage, no outside system, no other module.',
         when=lambda t, c: c.typekind(t) == 'class' and _io_free(c, t)
              and any(b['branch'] in ('then', 'else') for b in c.bindings_of_impl[t])
              and any(o['impl'] not in (t, i) for i in c.implements[t] | {t} for o in c.bindings_of_service[i])),
    dict(id='L16', source='Carter 2026-12-10 (general rule behind InterimSeed)', kind='repository-implementation', sub='port-store',
         doc='Implements a first-party interface in an infrastructure-like layer and reads or writes storage '
             '(the base rule only looked at interfaces in Application).',
         when=lambda t, c: c.typekind(t) == 'class' and c.implements[t] and c.layer(t) in c.INFRA_LIKE
              and (c.roles_of(t)['load'] or c.roles_of(t)['save'])),
    dict(id='L13', source='S4 2026-12-10 (found the bug), d012', kind='domain-event', sub=None, replaces={'value-object', 'unclassified'},
         doc='Domain marker interface named I*Event, and every type implementing or inheriting it.',
         when=lambda t, c: t in c.marker_events),
    dict(id='L14', source='Carter 2026-12-10 (general rule behind the LeadEvent ruling)', kind='domain-event', sub=None, replaces={'aggregate-root', 'entity'},
         doc="An aggregate's own event list holds it. The event list wins over 'has a table and an Id': an event log "
             "is stored too. Where it is held is reported as the fact heldBy.",
         when=lambda t, c: t in c.event_types),
]
