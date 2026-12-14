#!/usr/bin/env python3
"""S3 / D12: the high-level pattern as numbers, before any drawing.

One row and one column per module. Four matrices, cell [A][B] = what A does to B:
  asks      port methods A uses on B that return data and change nothing
  changes   port methods A uses on B that change something
  reads     tables B owns that A reads directly
  writes    tables B owns that A writes or maps directly
And one row of measures per module (the columns a drawing may bind to a visual property; see
skills/codemap/encoding.yaml). Nothing here is a judgment: every number is a count over the facts.

  python3 tools/mapper.model/matrices.py
Writes map/derived/matrices.json and map/derived/matrices.md (the same, readable)
"""
import json, collections
F = json.load(open('map/derived/factory-facts.json')); I = json.load(open('map/derived/inside.json'))
CX = json.load(open('map/derived/context.json')); L = json.load(open('map/derived/layers.json'))
mods = sorted((m for m in L['modules']), key=lambda m: (-(L['modules'][m]['depth'] if L['modules'][m]['depth'] is not None else -1), m))
Z = lambda: {a: {b: 0 for b in mods} for a in mods}
asks, changes, reads, writes = Z(), Z(), Z(), Z()
for p in L['pairs']: asks[p['from']][p['to']] = p['ask']; changes[p['from']][p['to']] = p['change']
for l in CX['moduleStore']:
    o = CX['owners'].get(l['store'])
    if l['module'] in asks and o in asks and o != l['module']:
        reads[l['module']][o] += len(set(l['read']) - set(l['write']) - set(l['maps'])); writes[l['module']][o] += len(set(l['write']) | set(l['maps']))
measures = {}
for m in mods:
    v = I.get(m, {}); t = collections.Counter()
    for g in CX['triggers']:
        if g['module'] == m and not g['label'].startswith('GET '): t[g['kind']] += len(g['entries']) if g['kind'] != 'schedule' else 1
    own = {x for l in CX['moduleStore'] if l['module'] == m and CX['owners'].get(l['store']) == m for x in l['write'] + l['maps']}
    measures[m] = {'depth': L['modules'][m]['depth'], 'role': L['modules'][m]['role'], 'uses': L['modules'][m]['uses'], 'used_by': L['modules'][m]['used_by'],
                   'web_routes': t['request'], 'commands': t['operator'], 'timed_jobs': t['schedule'], 'tables_owned': len(own),
                   'aggregates': sum(1 for x in v.get('things', []) if x['basis'] == 'aggregate'), 'machines': sum(1 for x in v.get('machines', []) if x['named_by'] == 'model'),
                   'work_classes': len(v.get('classes', [])), 'work_classes_that_change': sum(1 for c in v.get('classes', []) if c['changes']),
                   'outside_systems': sum(1 for o in CX['moduleOutside'] if o['module'] == m), 'classes': F['modules'][m]['classes'], 'decisions': F['modules'][m]['decisions']}
json.dump({'modules': mods, 'asks': asks, 'changes': changes, 'reads_tables_of': reads, 'writes_tables_of': writes, 'measures': measures}, open('map/derived/matrices.json', 'w'), indent=1)
def table(title, M):
    w = max(len(m) for m in mods) + 1
    out = [f'### {title}', '', '| ' + ' ' * w + '| ' + ' | '.join(m[:6].ljust(6) for m in mods) + ' |', '|' + '-' * (w + 1) + '|' + '|'.join(['-' * 8] * len(mods)) + '|']
    for a in mods: out.append('| ' + a.ljust(w) + '| ' + ' | '.join((str(M[a][b]) if M[a][b] else '.').ljust(6) for b in mods) + ' |')
    return '\n'.join(out) + '\n'
keys = list(next(iter(measures.values())))
md = ['# The system as numbers', '', 'Row acts on column. Modules ordered by depth (deepest caller first).', '',
      table('asks: methods used that return data and change nothing', asks), table('changes: methods used that change something', changes),
      table('reads: tables of the column module read directly', reads), table('writes: tables of the column module written directly', writes),
      '### measures per module', '', '| module | ' + ' | '.join(keys) + ' |', '|---|' + '---|' * len(keys)]
md += ['| ' + m + ' | ' + ' | '.join(str(measures[m][k]) for k in keys) + ' |' for m in mods]
open('map/derived/matrices.md', 'w').write('\n'.join(md) + '\n'); print('\n'.join(md))
