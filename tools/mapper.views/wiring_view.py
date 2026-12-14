#!/usr/bin/env python3
"""Draw one module's wiring from map/derived/wiring.json: the doors another module uses, the exits they lead to, and
the typed stops on the way. Nothing here is placed by hand and nothing is named by a model.

What each property means (anything not listed means nothing):
  left to right          the order of the chain of calls: door, then each stop, then the exit
  up and down            nothing; rows are ordered only to keep lines from crossing
  thick bar              a door: a place where something crosses the module's border
  pill                   a stop: one class on the way; its word is the class's kind (kinds.jsonl)
  line                   the code behind the left end can reach the right end
  last line into an exit dashed = only reads or asks; solid = writes or tells; dotted = direction not known
  coral                  a schema another module owns
  a line ending on an entity pill: the stop before it calls that entity's commands

  python3 tools/mapper.views/wiring_view.py Billing Operations   -> map/view/wiring-Billing-from-Operations.html
"""
import json, sys, html, collections

REPO = 'https://github.com/jeffspoolspa/jpsinternal/blob/4cf614d/'
TAG = {'application-service': 'use case', 'query-handler': 'query', 'repository-implementation': 'repository',
       'repository': 'repository', 'mapper': 'repository', 'adapter': 'adapter', 'domain-service': 'rule',
       'aggregate-root': 'entity', 'entity': 'entity'}
CSS_OF = {'use case': 'uc', 'query': 'uc', 'repository': 'rp', 'adapter': 'ad', 'rule': 'ru', 'entity': 'en'}


def door_type(d):
    """Three facts about a door, nothing else: does it reach a table, does it write one, does it call an entity's changes."""
    tables = [l for l in d['lines'] if l['to'] == 'schema']; writes = any(l['how'] == 'write' for l in tables)
    entity = any(e['commands'] for e in d['entities'])
    if not tables: return 'relay'
    if not writes: return 'lookup'
    return 'changes an entity' if entity else 'changes rows'


def build(W, home, caller, plain=False):
    doors = [d for d in W[home]['doors'] if d['from'] == caller and (d['lines'] or d['entities'])]
    N = {}; Ed = collections.OrderedDict()          # node id -> node ; (u, v) -> {'doors': set, 'how': set}
    def node(i, **kw):
        n = N.setdefault(i, {'id': i, 'doors': set(), **kw}); return n
    def edge(u, v, di, how=None):
        e = Ed.setdefault((u, v), {'doors': set(), 'how': set()}); e['doors'].add(di)
        if how: e['how'].add(how)
        N[u]['doors'].add(di); N[v]['doors'].add(di)
    for di, d in enumerate(doors):
        din = ('door', d['port'])
        node(din, t='door', name=d['port'][1:] if d['port'].startswith('I') else d['port'], tip=f"{d['port']}: {', '.join(d['methods'])}\nanswered by {d['adapter']}", sub=door_type(d))
        for l in d['lines']:
            chain = [din]
            for s in ([] if plain else l['stops'][1:]):
                sid = ('stop', s['id'])
                node(sid, t='stop', name=s['name'], kind=s['kind'], tag=TAG.get(s['kind'], s['kind']), file=s['file'], line=s['line'])
                chain.append(sid)
            if l['to'] == 'schema':
                x = ('exit', 'schema', l['schema']); node(x, t='exit', sort='schema', name=l['schema'], sub=(l['owner'] + ("' schema" if l['owner'].endswith('s') else "'s schema")) if l['owner'] else 'schema', foreign=l['owner'] != home, tables=set())
                N[x]['tables'].add(l['table'])
            elif l['to'] == 'port':
                x = ('exit', 'port', l['module'], l['port']); node(x, t='exit', sort='port', name=l['port'][1:] if l['port'].startswith('I') else l['port'], sub=f"answered by {l['module']}", foreign=False, tables=set())
                N[x]['tables'].add(l['method'])
            else:
                x = ('exit', 'outside', l['name']); node(x, t='exit', sort='outside', name=l['name'], sub='outside the codebase', foreign=False, tables=set())
            chain.append(x)
            for u, v in zip(chain, chain[1:]): edge(u, v, di, l['how'] if v == x else None)
        for e in ([] if plain else d['entities']):
            u = ('stop', e['fromId'])
            if u not in N: continue
            v = ('stop', e['id'], 'decides')
            node(v, t='stop', name=e['name'], kind=e['kind'], tag='entity', file=e['file'], line=e['line'], commands=e['commands'])
            N[v].setdefault('commands', e['commands'])
            edge(u, v, di)
    # layers: a door is 0, a stop is one more than the furthest thing that leads to it, exits share the last column
    layer = {i: 0 for i in N}
    for _ in range(len(N)):
        for (u, v) in Ed:
            if N[v]['t'] != 'exit': layer[v] = max(layer[v], layer[u] + 1)
    last = max([layer[i] for i in N if N[i]['t'] == 'stop'] or [0]) + 1
    for i in N:
        if N[i]['t'] == 'exit': layer[i] = last
    # a line that skips a column gets a waypoint in it, so it is given its own row and does not run under a pill
    Sg = collections.OrderedDict()
    for (u, v), e in Ed.items():
        hops = [u] + [('way', u, v, L) for L in range(layer[u] + 1, layer[v])] + [v]
        for w in hops[1:-1]: N[w] = {'id': w, 't': 'way', 'doors': set(e['doors'])}; layer[w] = w[3]
        for a, b in zip(hops, hops[1:]): Sg[(a, b)] = {**e, 'end': v, 'final': b == v}
    cols = collections.defaultdict(list)
    for i in N: cols[layer[i]].append(i)
    for c in cols.values(): c.sort(key=str)
    pos = {}
    def place():
        for c in cols.values():
            for k, i in enumerate(c): pos[i] = (k + 0.5) / len(c)
    place()
    pred = collections.defaultdict(list); succ = collections.defaultdict(list)
    for (u, v) in Sg: pred[v].append(u); succ[u].append(v)
    def crossings():
        n = 0; es = list(Sg)
        for x in range(len(es)):
            a, b = es[x]
            for y in range(x + 1, len(es)):
                c, d = es[y]
                if layer[a] == layer[c] and (pos[a] - pos[c]) * (pos[b] - pos[d]) < 0: n += 1
        return n
    for _ in range(6):                              # rows are ordered only to keep lines from crossing
        for L in range(1, last + 1):
            cols[L].sort(key=lambda i: sum(pos[p] for p in pred[i]) / max(1, len(pred[i]))); place()
        for L in range(last - 1, -1, -1):
            cols[L].sort(key=lambda i: sum(pos[s] for s in succ[i]) / max(1, len(succ[i])) if succ[i] else pos[i]); place()
    best = crossings(); better = True
    while better:
        better = False
        for L in sorted(cols):
            c = cols[L]
            for k in range(len(c) - 1):
                c[k], c[k + 1] = c[k + 1], c[k]; place(); n = crossings()
                if n < best: best = n; better = True
                else: c[k], c[k + 1] = c[k + 1], c[k]; place()
    Ed = Sg
    return doors, N, Ed, layer, cols, last


def draw(W, home, caller, plain=False):
    doors, N, Ed, layer, cols, last = build(W, home, caller, plain)
    rows = max(len(c) for c in cols.values()); H = max(rows * 46, 240)
    XL, XR, TOP = 250, 640, 96; XP = 860; Wd = 1060     # XP: the edge of the running program
    def xy(i):
        c = cols[layer[i]]; k = c.index(i)
        return XL + (XR - XL) * layer[i] / last, TOP + H * (k + 0.5) / len(c)
    def half(i):
        n = N[i]
        return 0 if n['t'] == 'way' else 3 if n['t'] != 'stop' else (len(n['tag']) * 6.4 + 16) / 2
    esc = html.escape; o = []
    o.append(f'<svg viewBox="0 0 {Wd} {TOP + H + 120}" width="100%" role="img"><title>{esc(home)} wiring: doors {esc(caller)} uses</title>'
             f'<desc>Each door {esc(caller)} uses on {esc(home)}, the exits it can reach, and the kinds of class on the way.</desc>'
             '<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>')
    o.append(f'<rect class="prog" x="30" y="{TOP - 76}" width="{XP - 30}" height="{H + 106}" rx="16"/>'
             f'<text class="s" x="46" y="{TOP - 54}">One running program: every module is inside it, and a call between modules never leaves it</text>'
             f'<text class="s" x="{XP + 16}" y="{TOP - 54}">Outside the program</text>')
    o.append(f'<rect class="mod" x="{XL}" y="{TOP - 34}" width="{XR - XL}" height="{H + 44}" rx="12"/>'
             f'<text class="h" x="{XL + 16}" y="{TOP - 12}">{esc(home)} code</text>'
             f'<text class="s" x="{XL - 12}" y="{TOP - 12}" text-anchor="end">doors {esc(caller)} uses</text>'
             f'<text class="s" x="{XR + 14}" y="{TOP - 12}">what they lead to</text>')
    for (u, v), e in Ed.items():                    # an exit that leaves the program: its line goes on to the program's own door
        n = N[v]
        if n['t'] == 'exit' and e.get('final', True) and n['sort'] != 'port' and not n.get('ext'):
            n['ext'] = True; _, y = xy(v); how = set().union(*[x['how'] for (a, b), x in Ed.items() if b == v])
            cls = 'ln' + (' wr' if how & {'write'} else ' rd' if how & {'read'} else '') + (' fo' if n.get('foreign') else '')
            o.append(f'<path class="{cls}" data-d="{" ".join(map(str, sorted(n["doors"])))}" d="M{XR + 5} {y:.0f}H{XP - 9}" marker-end="url(#ah)"/>')
    for (u, v), e in Ed.items():
        x1, y1 = xy(u); x2, y2 = xy(v); x1 += half(u) + (2 if N[u]['t'] != 'way' else 0); x2 -= half(v) + (7 if N[v]['t'] == 'exit' else 2 if N[v]['t'] != 'way' else 0)
        dx = (x2 - x1) / 2; how = e['how']; cls = 'ln'; end = N[e['end']]
        if end['t'] == 'exit':
            cls += ' wr' if how & {'write', 'tell', 'tell+reply'} else ' rd' if how & {'read', 'ask'} else ' un' if how == {'maps'} else ''
            if end.get('foreign'): cls += ' fo'
        mk = ' marker-end="url(#ah)"' if N[v]['t'] == 'exit' else ''
        o.append(f'<path class="{cls}" data-d="{" ".join(map(str, sorted(e["doors"])))}" d="M{x1:.0f} {y1:.0f}C{x1 + dx:.0f} {y1:.0f} {x2 - dx:.0f} {y2:.0f} {x2:.0f} {y2:.0f}"{mk}/>')
    for i, n in N.items():
        x, y = xy(i); dd = ' '.join(map(str, sorted(n['doors'])))
        if n['t'] == 'way': continue
        if n['t'] == 'door':
            o.append(f'<g class="door" data-d="{dd}" data-own="{dd}"><title>{esc(n["tip"])}</title><rect class="bar" x="{x - 3}" y="{y - 11}" width="6" height="22"/>'
                     f'<text class="t" x="{x - 12}" y="{y - 1}" text-anchor="end">{esc(n["name"])}</text><text class="s" x="{x - 12}" y="{y + 13}" text-anchor="end">{esc(n["sub"])}</text></g>')
        elif n['t'] == 'stop':
            w = half(i) * 2; tip = f"{n['name']} ({n['kind']})" + (f"\ncommands called: {', '.join(n['commands'])}" if n.get('commands') else '')
            link = REPO + (n.get('file') or '') + (f"#L{n['line']}" if n.get('line') else '')
            o.append(f'<a href="{esc(link)}" target="_blank"><g class="stop {CSS_OF.get(n["tag"], "ot")}" data-d="{dd}"><title>{esc(tip)}</title>'
                     f'<rect x="{x - w / 2:.0f}" y="{y - 10:.0f}" width="{w:.0f}" height="20" rx="10"/><text x="{x:.0f}" y="{y + 4:.0f}" text-anchor="middle">{esc(n["tag"])}</text></g></a>')
        else:
            tip = ', '.join(sorted(n['tables'])); fo = ' fo' if n.get('foreign') else ''
            if n['sort'] != 'port':                 # the label sits past the program's edge, behind a door of the program
                o.append(f'<rect class="bar" data-d="{dd}" x="{x - 3}" y="{y - 11}" width="6" height="22"/>'); x = XP
            glyph = (f'<ellipse cx="{x + 26}" cy="{y + 7}" rx="10" ry="3.5"/><rect x="{x + 16}" y="{y - 7}" width="20" height="14" stroke="none"/>'
                     f'<path d="M{x + 16} {y - 7}V{y + 7}M{x + 36} {y - 7}V{y + 7}" fill="none"/><ellipse cx="{x + 26}" cy="{y - 7}" rx="10" ry="3.5"/>') if n['sort'] == 'schema' else \
                    (f'<rect x="{x + 16}" y="{y - 9}" width="20" height="18" rx="4"' + (' stroke-dasharray="3 2"' if n['sort'] == 'outside' else '') + '/>')
            o.append(f'<g class="exit {n["sort"]}{fo}" data-d="{dd}"><title>{esc(tip)}</title><rect class="bar" x="{x - 3}" y="{y - 11}" width="6" height="22"/>{glyph}'
                     f'<text class="t" x="{x + 44}" y="{y - 1}">{esc(n["name"])}</text><text class="s" x="{x + 44}" y="{y + 13}">{esc(n["sub"])}</text></g>')
    ly = TOP + H + 56
    leg = [('uc', 'use case'), ('rp', 'repository'), ('ad', 'adapter'), ('ru', 'rule'), ('en', 'entity')]
    x = 40
    if not plain: o.append(f'<text class="s" x="{x}" y="{ly + 4}">Stops, by kind of class:</text>'); x += 150
    for c, t in ([] if plain else leg):
        w = len(t) * 6.4 + 16
        o.append(f'<g class="stop {c}"><rect x="{x}" y="{ly - 10}" width="{w:.0f}" height="20" rx="10"/><text x="{x + w / 2:.0f}" y="{ly + 4}" text-anchor="middle">{t}</text></g>'); x += w + 10
    if plain:
        o.append(f'<text class="s" x="40" y="{ly + 4}">A line means: starting at the door on the left, the code can reach the exit on the right. The code in between is one click in.</text>')
        o.append(f'<text class="s" x="40" y="{ly + 22}">Dashed reads or asks, solid writes or tells. Coral: a schema another module owns. An exit past the dashed outline is a network call.</text>')
        o.append(f'<text class="s" x="40" y="{ly + 40}">Under each door: relay = reaches no table; lookup = only reads tables; changes an entity = calls an entity and writes; changes rows = writes with no entity.</text>')
    else:
        o.append(f'<text class="s" x="40" y="{ly + 30}">Left to right is the order of the calls. A line means the code can get from its left end to its right end.</text>')
        o.append(f'<text class="s" x="40" y="{ly + 48}">Into an exit: dashed reads or asks, solid writes or tells. Coral: a schema another module owns. A line that ends on an entity: its commands are called.</text>')
    o.append('</svg>')
    return '\n'.join(o)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s</title><style>
:root{--bg:#fff;--fg:#1f1f1f;--mu:#6b6b6b;--bd:#c9c9c9;--mod:#f4f4f2;--ln:#8a8a8a;--co:#D85A30;
--uc:#EEEDFE;--ucs:#534AB7;--uct:#3C3489;--rp:#E1F5EE;--rps:#0F6E56;--rpt:#085041;--ad:#EFEFEF;--ads:#5E5E5E;--adt:#444;
--ru:#FBEAF0;--rus:#993556;--rut:#72243E;--en:#FAEEDA;--ens:#854F0B;--ent:#633806}
@media (prefers-color-scheme:dark){:root{--bg:#1b1b1a;--fg:#ececec;--mu:#a3a3a3;--bd:#555;--mod:#262624;--ln:#9a9a9a;--co:#F0997B;
--uc:#3C3489;--ucs:#AFA9EC;--uct:#EEEDFE;--rp:#085041;--rps:#5DCAA5;--rpt:#E1F5EE;--ad:#444;--ads:#B3B3B3;--adt:#EFEFEF;
--ru:#72243E;--rus:#ED93B1;--rut:#FBEAF0;--en:#633806;--ens:#EF9F27;--ent:#FAEEDA}}
body{margin:0;padding:16px;background:var(--bg);color:var(--fg);font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
svg{max-width:1100px;display:block;margin:0 auto}text{fill:var(--fg);font-size:13px}.h{font-weight:500;font-size:14px}.s{fill:var(--mu);font-size:12px}
.mod{fill:var(--mod);stroke:var(--bd);stroke-width:.5}.prog{fill:none;stroke:var(--mu);stroke-width:.8;stroke-dasharray:6 4}.bar{fill:var(--fg)}
.ln{fill:none;stroke:var(--ln);stroke-width:1.3}.ln.rd{stroke-dasharray:5 4}.ln.un{stroke-dasharray:1 4}.ln.fo{stroke:var(--co)}
.stop rect{stroke-width:.6}.stop text{font-size:11.5px}a{cursor:pointer}
.uc rect{fill:var(--uc);stroke:var(--ucs)}.uc text{fill:var(--uct)}.rp rect{fill:var(--rp);stroke:var(--rps)}.rp text{fill:var(--rpt)}
.ad rect,.ot rect{fill:var(--ad);stroke:var(--ads)}.ad text,.ot text{fill:var(--adt)}.ru rect{fill:var(--ru);stroke:var(--rus)}.ru text{fill:var(--rut)}
.en rect{fill:var(--en);stroke:var(--ens)}.en text{fill:var(--ent)}
.exit ellipse,.exit rect:not(.bar),.exit path{fill:var(--rp);stroke:var(--rps);stroke-width:.6}.exit.port rect:not(.bar),.exit.outside rect:not(.bar){fill:var(--mod);stroke:var(--ads)}
.exit.fo ellipse,.exit.fo rect:not(.bar),.exit.fo path{stroke:var(--co)}.door{cursor:default}
svg.pick [data-d]{opacity:.13}svg.pick [data-d].on{opacity:1}
</style></head><body>%(svg)s<script>
const svg=document.querySelector('svg');
document.querySelectorAll('.door').forEach(g=>{const d=g.dataset.own;
g.addEventListener('mouseenter',()=>{svg.classList.add('pick');svg.querySelectorAll('[data-d]').forEach(e=>e.classList.toggle('on',e.dataset.d.split(' ').includes(d)))});
g.addEventListener('mouseleave',()=>{svg.classList.remove('pick')})});
</script></body></html>"""

if __name__ == '__main__':
    home = sys.argv[1] if len(sys.argv) > 1 else 'Billing'; caller = sys.argv[2] if len(sys.argv) > 2 else 'Operations'
    W = json.load(open('map/derived/wiring.json'))
    plain = 'plain' in sys.argv[3:]
    out = f'map/view/wiring-{home}-from-{caller}{"-doors-only" if plain else ""}.html'
    open(out, 'w').write(PAGE % {'title': f'{home} wiring: doors {caller} uses', 'svg': draw(W, home, caller, plain)})
    print(out)
