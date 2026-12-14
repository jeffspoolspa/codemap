#!/usr/bin/env python3
"""One group opened: its layers as rows, and inside each row its classes sorted by what they do. Drawn from the facts.

  row        a layer of the project: the first folder under it, in the same order as on the whole-codebase picture
  column     a function: what a class does, read off its kind (map/derived/kinds.jsonl, decided by rules over the facts,
             each class carrying the rule that settled it). The table FUNCTIONS below says which kinds fall under which
             function and is the only thing chosen here; it is a proposal until ruled.
  cell       the classes of one layer with one function: how many, and the two with the most members by name
  wire       classes of one cell call classes of another (calls the compiler resolved to a member of that class;
             a call made through an interface is drawn to the interface, where the code points). Width: how many
             class-to-class pairs. A dashed wire: classes of one cell implement interfaces of the other.
  shapes     above a cell: ways in that first arrive in a class of that cell (wiring.json arrives_at)
  left       other groups that call in, with a line to every cell a call lands in (lands_at)
  right      other groups this one calls, with a line from the cell that holds the interface it calls through
  beneath    every schema and other program a class of this group touches, with a line from the cell (reach)

Not drawn: calls into the data column (a call to a method of a value), and calls inside one cell beyond their count.
Used by system_view, which embeds one of these per group:  MV.draw(m, rows, rowname, pair_id, frame, prefix)
"""
import json, os, collections, html, math
R = os.getcwd()
esc = html.escape

# what a class does -> the kinds that fall under it. Order is the order of the columns: the way work usually passes.
FUNCTIONS = [
    ('entry',     'entry',     'Code a way in is written in. It receives a request and passes it on.',                          ['driving-adapter']),
    ('sequence',  'sequence',  'Runs the steps of one piece of work in order, by calling other classes. Decides little itself.', ['application-service']),
    ('logic',     'logic',     'Decides. The rules of the business, and the things those rules are about.',                     ['domain-service', 'aggregate-root', 'entity', 'mapper']),
    ('interface', 'interface', 'A promise with no code behind it: what can be asked, not how it is done.',                      ['port', 'repository']),
    ('access',    'access',    'Touches stored data or another program.',                                                       ['repository-implementation', 'adapter', 'query-handler', 'unit-of-work']),
    ('data',      'data',      'Carries values from one place to another and does nothing itself.',                             ['dto', 'read-model', 'command', 'value-object', 'enumeration', 'persistence-model', 'domain-event', 'exception', 'configuration']),
    ('other',     'other',     'Setup code that connects the parts at start, and classes no rule could sort.',                  ['composition-root', 'utility', 'unclassified']),
]
FKEY = {k: f[0] for f in FUNCTIONS for k in f[3]}
FIDX = {f[0]: i for i, f in enumerate(FUNCTIONS)}
QUIET = {'data', 'other'}                           # columns that are not wired: data does not call, and "other" is not a function

_D = {}
def data():
    if _D: return _D
    E = {}; member_top = {}; nmem = collections.Counter()
    for l in open(os.path.join(R, 'map/model/elements.jsonl')):
        e = json.loads(l)
        if e['level'] in ('type', 'member', 'entry'): E[e['id']] = e
    def top(i):
        e = E.get(i)
        while e and e['level'] != 'type': e = E.get(e.get('in_type') or e.get('parent') or '')
        while e and (e.get('parent') or '').startswith('type:'): e = E.get(e['parent'])
        return e['id'] if e else None
    for i, e in E.items():
        if e['level'] == 'member':
            t = top(i)
            if t: nmem[t] += 1
    K = {}
    for l in open(os.path.join(R, 'map/derived/kinds.jsonl')):
        k = json.loads(l); K[k['id']] = k
    calls = set(); impl = set()
    for l in open(os.path.join(R, 'map/model/relations.jsonl')):
        r = json.loads(l)
        if r['type'] == 'calls' and r.get('sub') in (None, 'direct', 'domain'):
            a, b = top(r['src']), top(r['dst'])
            if a and b and a != b and E[a].get('module') == E[b].get('module'): calls.add((a, b))
        elif r['type'] == 'implements':
            a, b = top(r['src']), top(r['dst'])
            if a and b and a != b and E[a].get('module') == E[b].get('module'): impl.add((a, b))
    _D.update(E=E, K=K, top=top, nmem=nmem, calls=calls, impl=impl,
              W=json.load(open(os.path.join(R, 'map/derived/wiring.json'))), CX=json.load(open(os.path.join(R, 'map/derived/context.json'))))
    return _D

KINDS = [('operator', 'typed command', '■'), ('request', 'web path', '●'), ('schedule', 'timer', '▲')]
CSS = """.mv .band{fill:var(--mod);stroke:var(--bd);stroke-width:.5}.mv .cell{fill:var(--bg);stroke:var(--ads);stroke-width:.9}.mv .cell.q{stroke:var(--bd);stroke-dasharray:3 3}
.mv .cn{font-size:15px;font-weight:500}.mv .cc{font-size:9.5px;fill:var(--mu)}.mv .ch{font-size:12px;fill:var(--fg);font-weight:500}.mv .cs{font-size:10px;fill:var(--mu)}
.mv .w{fill:none;stroke:var(--ln);opacity:.75}.mv .w.im{stroke-dasharray:4 4;opacity:.6}.mv .wi{fill:none;stroke:var(--ucs);opacity:.7}.mv .wo{fill:none;stroke:var(--ucs);opacity:.7}
.mv .wh{stroke:var(--ho)}.mv .ws{fill:none;stroke:var(--rps);opacity:.7;stroke-width:1.2}.mv .ws.rd{stroke-dasharray:4 3}.mv .wp{fill:none;stroke:var(--ads);opacity:.7;stroke-width:1.2}
.mv .chip rect{fill:var(--bg);stroke:var(--ucs);stroke-width:1}.mv .chip.h rect{stroke:var(--ho)}.go{cursor:pointer}.go:hover rect{fill:var(--uc)}.go:hover text.h{text-decoration:underline}
.mv .bd{font-size:10px;fill:var(--fg)}.mv .bd .hb{fill:var(--ho)}.mv .lay text{font-size:12px}.mv .self{font-size:9.5px;fill:var(--mu)}
.mv .fo ellipse,.mv .fo rect,.mv .fo path{stroke:var(--co)}table.fn{max-width:1100px;margin:8px auto;border-collapse:collapse;font-size:13px}table.fn td,table.fn th{text-align:left;vertical-align:top;padding:4px 10px 4px 0;border-top:1px solid var(--bd)}table.fn th{font-weight:500;border-top:none;color:var(--mu)}"""

def draw(m, rows, rowname, pair_id, frame, prefix, lcss):
    """rows: the layers of the group in order [(name, classes, share)], as the whole-codebase picture has them."""
    D = data(); E, K, top, W, CX = D['E'], D['K'], D['top'], D['W'], D['CX']
    lay = lambda t: E[t].get('layer') or 'ModuleRoot'
    fn = lambda t: FKEY.get((K.get(t) or {}).get('kind') or 'unclassified', 'other')
    mine = [t for t, e in E.items() if e['level'] == 'type' and e.get('module') == m and not (e.get('parent') or '').startswith('type:')]
    rown = [n for n, _, _ in rows]
    layers = rown + sorted({lay(t) for t in mine} - set(rown))          # a layer with classes but no row on the big picture still gets one here
    cell_of = {t: (lay(t), fn(t)) for t in mine}
    cells = collections.defaultdict(list)
    for t in mine: cells[cell_of[t]].append(t)
    def cof(t):
        t = top(t) if t not in cell_of else t
        return cell_of.get(t)
    wires = collections.Counter(); selfc = collections.Counter(); impls = collections.Counter()
    for a, b in sorted(D['calls']):
        if a in cell_of and b in cell_of:
            ca, cb = cell_of[a], cell_of[b]
            if cb[1] in QUIET or ca[1] in QUIET: continue
            if ca == cb: selfc[ca] += 1
            else: wires[(ca, cb)] += 1
    for a, b in sorted(D['impl']):
        if a in cell_of and b in cell_of and cell_of[a] != cell_of[b] and cell_of[a][1] not in QUIET: impls[(cell_of[a], cell_of[b])] += 1

    # ---- geometry
    XL, LW, CW, CH, CWD = 168, 104, 100, 48, 88     # left zone for callers, layer label, column pitch, cell height, cell width
    RG = 46                                         # gap above each row of cells: room for the shapes and for wires that run along a row
    cols = [f for f in FUNCTIONS]
    GX = XL + LW; GW = CW * len(cols); XR = GX + GW + 34; Wd = XR + 170
    Y0 = 46; rowy = {l: Y0 + i * (CH + RG) + RG for i, l in enumerate(layers)}
    GB = Y0 + len(layers) * (CH + RG) + 10          # bottom of the grid
    def box(c): l, f = c; return (GX + FIDX[f] * CW + (CW - CWD) / 2, rowy[l], CWD, CH)
    def ctr(c): x, y, w, h = box(c); return x + w / 2, y + h / 2
    o = []; back = []; bands = []; front = []                   # drawn in this order: the rows, then every line, then the boxes on top
    o.append(f'<defs><marker id="{prefix}a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="9" markerHeight="9" orient="auto" markerUnits="userSpaceOnUse"><path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>')
    mk = f' marker-end="url(#{prefix}a)"'
    for f in cols:
        o.append(f'<g><title>{esc(f[1])}: {esc(f[2])} Kinds: {esc(", ".join(f[3]))}.</title><text class="ch" x="{GX + FIDX[f[0]] * CW + CW / 2}" y="{Y0 + 6}" text-anchor="middle">{esc(f[1])}</text></g>')
    for l in layers:
        y = rowy[l]; n = sum(len(v) for c, v in cells.items() if c[0] == l)
        bands.append(f'<rect class="band" x="{XL}" y="{y - 6}" width="{LW + GW}" height="{CH + 12}" rx="8"/><g class="lay {lcss.get(l, "ad")}"><text class="lt" x="{XL + 10}" y="{y + CH / 2 - 2}">{esc(rowname(m, l))}</text></g><text class="cs" x="{XL + 10}" y="{y + CH / 2 + 12}">{n} class{"es" if n != 1 else ""}</text>')
    # ---- wires between cells
    def wire(ca, cb, n, cls, tip, arrow=True):
        (ax, ay, aw, ah), (bx, by, bw, bh) = box(ca), box(cb); sw = 1 + math.log2(n) * .7
        if ca[0] == cb[0]:                           # along one row: over the top when the work moves right, under when it moves back
            fwd = FIDX[cb[1]] > FIDX[ca[1]]; x1 = ax + aw / 2 + (10 if fwd else -10); x2 = bx + bw / 2 + (-10 if fwd else 10)
            if abs(FIDX[cb[1]] - FIDX[ca[1]]) == 1 and fwd: d = f'M{ax + aw} {ay + ah / 2 - 8}L{bx - 2} {by + bh / 2 - 8}'
            elif abs(FIDX[cb[1]] - FIDX[ca[1]]) == 1: d = f'M{ax} {ay + ah / 2 + 8}L{bx + bw + 2} {by + bh / 2 + 8}'
            else:
                yy = ay - 4 if fwd else ay + ah + 4; bend = (-16 - 3 * abs(FIDX[cb[1]] - FIDX[ca[1]])) if fwd else (16 + 3 * abs(FIDX[cb[1]] - FIDX[ca[1]]))
                d = f'M{x1} {yy + (4 if fwd else -4)}C{x1} {yy + bend} {x2} {yy + bend} {x2} {yy + (2 if fwd else -2)}'
        else:
            down = rowy[cb[0]] > rowy[ca[0]]; dx = (FIDX[cb[1]] - FIDX[ca[1]]); sh = max(-26, min(26, dx * 9))
            x1 = ax + aw / 2 + sh; x2 = bx + bw / 2 - sh; y1 = ay + ah if down else ay; y2 = by - 2 if down else by + bh + 2; k = (y2 - y1) * .5
            d = f'M{x1} {y1}C{x1} {y1 + k} {x2} {y2 - k} {x2} {y2}'
        back.append(f'<g><title>{esc(tip)}</title><path class="{cls}" style="stroke-width:{sw:.1f}" d="{d}"{mk if arrow else ""}/></g>')
    nm = lambda c: f'{rowname(m, c[0])} {c[1]}'
    for (ca, cb), n in sorted(wires.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        wire(ca, cb, n, 'w', f'{nm(ca)} calls {nm(cb)}: {n} class-to-class pair{"s" if n != 1 else ""}')
    for (ca, cb), n in sorted(impls.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        wire(ca, cb, n, 'w im', f'{nm(ca)} fills in {nm(cb)}: {n} class{"es" if n != 1 else ""} there implement an interface here', arrow=False)
    # ---- cells
    for c in sorted(cells, key=lambda c: (layers.index(c[0]), FIDX[c[1]])):
        ts = sorted(cells[c], key=lambda t: (-D['nmem'][t], E[t]['name'])); x, y, w, h = box(c)
        kc = collections.Counter((K.get(t) or {}).get('kind') or 'unclassified' for t in ts)
        tip = f'{nm(c)}: {len(ts)} class{"es" if len(ts) != 1 else ""} (' + ', '.join(f'{n} {k}' for k, n in kc.most_common()) + '). ' + ', '.join(E[t]['name'] for t in ts[:14]) + (', ...' if len(ts) > 14 else '')
        cut = lambda s_: s_ if len(s_) <= 13 else s_[:12] + '…'
        o.append(f'<g><title>{esc(tip)}</title><rect class="cell{" q" if c[1] in QUIET else ""}" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/><text class="cn" x="{x + 8}" y="{y + 18}">{len(ts)}</text>'
                 + (f'<text class="self" x="{x + w - 6}" y="{y + 14}" text-anchor="end">⟲ {selfc[c]}</text>' if selfc[c] else '')
                 + ''.join(f'<text class="cc" x="{x + 8}" y="{y + 31 + 11 * i}">{esc(cut(E[t]["name"]))}</text>' for i, t in enumerate(ts[:2])) + '</g>')
    # ---- ways in: shapes above the cell they first arrive in
    arr = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0])); lost = collections.Counter()
    for wy in W[m]['ways']:
        cs = {cof(t) for t in wy.get('arrives_at', [])} - {None}
        if not cs: lost[wy['kind']] += 1
        for c in cs: arr[c][wy['kind']][0] += 1; arr[c][wy['kind']][1] += frame in wy.get('written_in', {})
    for c, by_kind in arr.items():
        x, y, w, h = box(c); parts = []
        for k, long, g in KINDS:
            if k in by_kind:
                n, hn = by_kind[k]; parts.append((f'<tspan{" class=\"hb\"" if hn == n else ""}>{g} {n}</tspan>', f'{n} {long}{"s" if n != 1 else ""}' + (f' ({hn} written in {frame})' if hn else '')))
        o.append(f'<g><title>{esc(nm(c))}: {esc(", ".join(t for _, t in parts))} first arrive here</title><text class="bd" x="{x + 2}" y="{y - 5}">{"  ".join(p for p, _ in parts)}</text></g>')
    # ---- other groups: callers on the left, the called on the right
    def chip(x, y, name, sub, host, go, tip):
        return (f'<g class="chip go{" h" if host else ""}" data-go="{go}"><title>{esc(tip)}</title><rect x="{x}" y="{y}" width="150" height="34" rx="7"/>'
                f'<text class="h" x="{x + 10}" y="{y + 15}">{esc(name)}</text><text class="cs" x="{x + 10}" y="{y + 28}">{esc(sub)}</text></g>')
    ins = collections.OrderedDict()
    for d in W[m]['doors']:
        e = ins.setdefault((d['from'], d['held_by'] == frame), {'n': 0, 'cells': collections.Counter(), 'ports': [], 'lost': 0}); e['n'] += 1; e['ports'].append(d['port'])
        cs = {cof(t) for t in d.get('lands_at', [])} - {None}
        if not cs: e['lost'] += 1
        for c in cs: e['cells'][c] += 1
    outs = collections.OrderedDict()
    for x_, w_ in W.items():
        for d in w_['doors']:
            if d['from'] != m: continue
            e = outs.setdefault((x_, d['held_by'] == frame), {'n': 0, 'cells': collections.Counter(), 'ports': []}); e['n'] += 1; e['ports'].append(d['port'])
            c = cof(d['portId'])
            if c: e['cells'][c] += 1
    for i, ((other, host), e) in enumerate(sorted(ins.items())):
        y = Y0 + RG + i * 42; sub = f'{e["n"]} door{"s" if e["n"] != 1 else ""} in' + (f' · through {frame}' if host else '')
        tip = f'{other} calls {m} through {e["n"]} door{"s" if e["n"] != 1 else ""}: {", ".join(sorted(e["ports"]))}.' + (f' The connecting piece is in {frame}.' if host else '') + (f' {e["lost"]} could not be traced to a class.' if e['lost'] else '') + ' Click to open the two.'
        o.append(chip(6, y, other, sub, host, pair_id(other, m), tip))
        for c, n in sorted(e['cells'].items(), key=str):
            x, cy_, w, h = box(c); gy = cy_ - 24; x2 = x + w / 2 - 22
            front.append(f'<path class="wi{" wh" if host else ""}" style="stroke-width:{1 + math.log2(n) * .7:.1f}" d="M156 {y + 17}C{XL - 4} {y + 17} {156} {gy} {XL + 14} {gy}H{x2 - 8}Q{x2} {gy} {x2} {gy + 8}V{cy_ - 2}"{mk}/>')
    for i, ((other, host), e) in enumerate(sorted(outs.items())):
        y = Y0 + RG + i * 42; sub = f'{e["n"]} door{"s" if e["n"] != 1 else ""} out' + (f' · through {frame}' if host else '')
        tip = f'{m} calls {other} through {e["n"]} door{"s" if e["n"] != 1 else ""}: {", ".join(sorted(e["ports"]))}.' + (f' The connecting piece is in {frame}.' if host else '') + ' Click to open the two.'
        o.append(chip(XR, y, other, sub, host, pair_id(m, other), tip))
        for c, n in sorted(e['cells'].items(), key=str):
            x, cy_, w, h = box(c); gy = cy_ + h + 22; x1 = x + w / 2 + 22; xe = GX + GW + 6
            front.append(f'<path class="wo{" wh" if host else ""}" style="stroke-width:{1 + math.log2(n) * .7:.1f}" d="M{x1} {cy_ + h}V{gy - 8}Q{x1} {gy} {x1 + 8} {gy}H{xe - 10}C{XR - 4} {gy} {xe} {y + 17} {XR - 2} {y + 17}"{mk}/>')
    side_h = Y0 + RG + max(len(ins), len(outs)) * 42
    # ---- stored data and other programs, beneath
    items = collections.OrderedDict()
    for r in W[m].get('reach', []):
        key = ('schema', r['schema']) if r['to'] == 'schema' else ('outside', r['name'])
        e = items.setdefault(key, {'cells': {}, 'owner': r.get('owner')})
        for t in r.get('class_ids', []):
            c = cof(t)
            if c: e['cells'][c] = e['cells'].get(c, False) or bool(r.get('write'))
    keys = sorted(items, key=lambda k: (k[0] != 'schema', items[k]['owner'] != m, k[1]))
    BY = max(GB, side_h) + 44; step = min(118, (LW + GW) / max(1, len(keys)))
    for i, key in enumerate(keys):
        e = items[key]; cx = XL + step * (i + .5)
        for c, wr in sorted(e['cells'].items(), key=str):
            x, y, w, h = box(c); x1, y1 = x + w / 2 + 18, y + h
            cls = ('ws' + ('' if wr else ' rd')) if key[0] == 'schema' else 'wp'
            back.append(f'<path class="{cls}" d="M{x1} {y1}C{x1} {y1 + (BY - y1) * .5} {cx} {BY - (BY - y1) * .4} {cx} {BY - 8}"/>')
        if key[0] == 'schema':
            own = e['owner'] == m; who = 'its own' if own else f"owned by {e['owner']}" if e['owner'] else 'no owner in the facts'
            o.append(f'<g class="exit schema{"" if own else " fo"}"><title>{esc(key[1])} schema, {who}. Solid line: a class there writes it. Dashed: only reads.</title><ellipse cx="{cx}" cy="{BY + 22}" rx="20" ry="6"/><rect x="{cx - 20}" y="{BY}" width="40" height="22" stroke="none"/><path d="M{cx - 20} {BY}V{BY + 22}M{cx + 20} {BY}V{BY + 22}" fill="none"/><ellipse cx="{cx}" cy="{BY}" rx="20" ry="6"/></g>'
                     f'<text class="cs" x="{cx}" y="{BY + 44}" text-anchor="middle">{esc(key[1])}</text>' + ('' if own else f'<text class="cs" x="{cx}" y="{BY + 56}" text-anchor="middle">{esc(e["owner"] or "no owner")}</text>'))
        else:
            wd = len(key[1]) * 6 + 14
            o.append(f'<g><title>{esc(key[1])}: another program</title><rect class="prog" x="{cx - wd / 2:.0f}" y="{BY}" width="{wd:.0f}" height="20" rx="6"/><text class="cs" style="fill:var(--fg)" x="{cx}" y="{BY + 14}" text-anchor="middle">{esc(key[1])}</text></g>')
    Ht = BY + 70
    svg = f'<svg class="mv" viewBox="0 0 {Wd} {Ht}" width="100%" role="img"><title>{esc(m)}, opened</title><desc>The layers of {esc(m)} as rows, its classes sorted by what they do as columns, the calls between them, and what crosses its edge.</desc>' + ''.join(bands) + ''.join(back) + ''.join(o) + ''.join(front) + '</svg>'
    # ---- the words: what each function means here, and what could not be drawn
    present = collections.Counter(); kinds_in = collections.defaultdict(collections.Counter); rule_in = collections.defaultdict(collections.Counter)
    for t in mine:
        f = fn(t); k = (K.get(t) or {}).get('kind') or 'unclassified'; present[f] += 1; kinds_in[f][k] += 1; rule_in[(f, k)][(K.get(t) or {}).get('rule') or 'no rule'] += 1
    trs = ''.join(f'<tr><td><b>{esc(f[1])}</b></td><td>{present[f[0]]}</td><td>{esc(f[2])}</td><td>'
                  + '; '.join(f'{n} {esc(k)} <span style="color:var(--mu)">({esc(rule_in[(f[0], k)].most_common(1)[0][0])})</span>' for k, n in kinds_in[f[0]].most_common()) + '</td></tr>' for f in FUNCTIONS if present[f[0]])
    lost_t = ', '.join(f'{n} {long}{"s" if n != 1 else ""}' for k, long, g in KINDS for n in [lost[k]] if n)
    note = (f'<p class="note"><b>How to read it.</b> Rows are the layers of {esc(m)}. Columns are what a class does. A box holds the classes of one layer that do one thing: the number, and the two largest by name. '
            'A gray wire: classes of one box call classes of the other; thicker means more pairs; ⟲ counts calls inside one box. A dashed wire: classes of one box fill in interfaces of the other. '
            f'Shapes above a box: ways in that first arrive there (blue: written in {esc(frame)}). Left: who calls in, and the box each call lands in. Right: who this group calls, from the box that holds the interface it calls through. '
            f'Blue edge: the connecting piece is in {esc(frame)}. Beneath: every schema and other program a class here touches (orange outline: another group owns it). <b>Click a group at the side to open the two together.</b></p>'
            f'<table class="fn"><tr><th>Function</th><th>Classes</th><th>What it means</th><th>Kinds here, and the rule that sorted most of them</th></tr>{trs}</table>'
            '<p class="note"><b>Not drawn:</b> calls into the data column, and a call made through an interface is drawn to the interface, not to the class that fills it in (follow the dashed wire for that).'
            + (f' {lost_t} could not be followed to a class.' if lost_t else '') + ' The seven functions are a proposal: which kind falls under which is the one thing chosen by hand here.</p>')
    return svg, note
