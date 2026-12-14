#!/usr/bin/env python3
"""The top level for two modules, drawn from map/derived/wiring.json. Nothing placed by hand, nothing named by a model.

  gray box            a module's code
  dashed outline      the running program: both modules, and every other module, are inside it
  thick bar           a door: where something crosses a module's border
  tube                a pipe: one port one module uses on the other; the chevron points at the code being called
  word by a door      what that door does, from three facts (wiring_view.door_type)
  left / right edge   ways in from outside the program, grouped by kind
  top edge            doors to other modules (inside the program) and to other programs (above, each a dashed outline like ours)
  bottom edge         doors to stored data (the database below; a different shape because it only holds data)
  thin line inside    from this door the code can reach that exit; faint until its door is pointed at
  dashed / solid      only reads or asks / writes or tells
  coral               a schema another module owns

  python3 tools/mapper.views/pair_view.py Billing Operations   -> map/view/pair-Billing-Operations.html
"""
import json, sys, os, html, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wiring_view as WV

KIND = {'operator': 'typed commands', 'request': 'web paths', 'schedule': 'timed jobs'}
STRONG = {'write', 'tell', 'tell+reply'}
short = lambda p: p[1:] if p.startswith('I') and p[1:2].isupper() else p


def gather(W, M, O):
    """Sources of M (ways in by kind, doors O uses) and for each the exits it can reach: {exit key: set of how}"""
    def exits(items):
        ex = collections.OrderedDict()
        for it in items:
            for l in it['lines']:
                k = ('schema', l['schema'], l.get('owner')) if l['to'] == 'schema' else \
                    (('pipe', l['port']) if l['module'] == O else ('module', l['module'])) if l['to'] == 'port' else ('outside', l['name'])
                ex.setdefault(k, set()).add(l['how'])
        return ex
    src = collections.OrderedDict()
    for k in ('operator', 'request', 'schedule'):
        ws = [w for w in W[M]['ways'] if w['kind'] == k]
        if ws: src[(M, 'way', k)] = {'t': 'way', 'label': f"{len(ws)} {KIND[k] if len(ws) > 1 else KIND[k][:-1]}", 'tip': ', '.join(w['label'] for w in ws), 'exits': exits(ws)}
    for d in W[M]['doors']:
        if d['from'] == O:
            src[(M, 'in', d['port'])] = {'t': 'in', 'port': d['port'], 'word': WV.door_type(d), 'tip': f"{d['port']}: {', '.join(d['methods'])}", 'exits': exits([d])}
    return src


def compress(steps):
    """For the top level: steps that touch stored data one after another are one step, and so is the same call repeated.
    The condition kept is the part every merged step shares."""
    out = []
    def common(a, b):
        c = []
        for x, y in zip(a, b):
            if x != y: break
            c.append(x)
        return c
    for s in steps:
        last = out[-1] if out else None
        if last and s['to'] == 'data' and last['to'] == 'data':
            for x in s['schemas']:
                cur = next((y for y in last['schemas'] if y['schema'] == x['schema']), None)
                if not cur: last['schemas'].append(dict(x))
                else:
                    kinds = set(cur['how'].split('+')) | set(x['how'].split('+'))
                    if kinds - {'maps'}: kinds.discard('maps')
                    cur['how'] = 'read+write' if {'read', 'write'} <= kinds else sorted(kinds)[0]
            last['conds'] = common(last['conds'], s['conds'])
        elif last and s['to'] == 'port' and last['to'] == 'port' and (last['modules'], last['port'], last['method']) == (s['modules'], s['port'], s['method']):
            last['conds'] = common(last['conds'], s['conds'])
        else:
            out.append({**s, 'schemas': [dict(x) for x in s.get('schemas', [])], 'conds': list(s['conds'])})
    for i, s in enumerate(out): s['n'] = i + 1
    return out


def steps_html(flow, steps, labels):
    M = flow['module']; esc = html.escape; verb = {'write': 'writes', 'read': 'reads', 'read+write': 'reads and writes', 'maps': 'loads or saves', 'ask': 'asks', 'tell': 'tells', 'tell+reply': 'tells'}
    o = [f'<h2>Following one way in: the typed command <code>{esc(flow["label"])}</code>, in the order the code is written</h2><ol class="steps">']
    for s in steps:
        cond = ' &rsaquo; '.join(f'{esc(u)} <code>{esc(c)}</code>' for u, c in s['conds'])
        if s['to'] == 'port':
            lab = labels.get((M, f"{s['port']}.{s['method']}")); who = ' and '.join(s['modules'])
            t = f"<b>{esc(M)} {verb[s['how']]} {esc(who)}</b> through <code>{esc(short(s['port']))}.{esc(s['method'])}</code>."
            if lab: t += f" {esc(lab[0].upper() + lab[1:])}."
            for other, rs in s['then'].items():
                if rs: t += f" There, {esc(other)} can reach: " + ', '.join(f"{esc(r.get('schema') or r.get('module') or r.get('name'))}" + (f" ({verb[r['how']]})" if r.get('how') in verb else '') for r in rs) + '.'
        elif s['to'] == 'data':
            t = f"<b>{esc(M)} uses stored data</b>: " + ', '.join(f"{verb[x['how']]} {esc(x['schema'])}" + ('' if x['owner'] == M else f" ({esc(x['owner'] or 'no owner')}' schema)" if (x['owner'] or 's').endswith('s') else f" ({esc(x['owner'])}'s schema)") for x in s['schemas']) + '.'
        else:
            t = f"<b>{esc(M)} calls another program</b>: {esc(s['name'])}."
        o.append(f'<li><span class="num">{s["n"]}</span><div>{t}' + (f'<div class="cond">{cond}</div>' if cond else '') + '</div></li>')
    o.append('</ol>')
    return '\n'.join(o)


def draw(W, A, B, flow=None, fsteps=None):
    S = {A: gather(W, A, B), B: gather(W, B, A)}
    rows = [(A, B, d['port']) for d in W[B]['doors'] if d['from'] == A] + [(B, A, d['port']) for d in W[A]['doors'] if d['from'] == B]
    sid = {k: i for i, k in enumerate(list(S[A]) + list(S[B]))}
    esc = html.escape; o = []
    X = {A: (180, 470), B: (730, 1020)}; Y0 = 214; RH = 28; YO = 112; YC = 156    # YO: top of the program's outline, YC: row of other modules
    H = max(len(rows) * RH + 70, 330); Y1 = Y0 + H; YD = Y1 + 96; Wd = 1200
    rowy = {r: Y0 + 50 + i * RH for i, r in enumerate(rows)}
    inner = {A: X[A][1], B: X[B][0]}; outer = {A: X[A][0], B: X[B][1]}; sign = {A: 1, B: -1}
    # what sits outside the modules: other modules above (inside the program), data and outside systems below
    mods = collections.OrderedDict(); data = collections.OrderedDict()
    loose = {M: collections.OrderedDict() for M in (A, B)}  # table reaches no door was traced to
    for M in (A, B):
        for x in W[M].get('loose', []): loose[M].setdefault(('schema', x['schema'], x.get('owner')), set()).add(x['how'])
        for s in S[M].values():
            for k in s['exits']:
                if k[0] == 'module': mods.setdefault(k, set()).add(M)
                elif k[0] == 'schema': data.setdefault(k, set()).add(M)
        for k in loose[M]: data.setdefault(k, set()).add(M)
    def lane(items, y, own):
        pos = {}
        groups = {A: [k for k in items if own(k) == A], 'mid': [k for k in items if own(k) not in (A, B)], B: [k for k in items if own(k) == B]}
        for g, ks in groups.items():
            cx = (X[A][0] + X[A][1]) / 2 if g == A else (X[B][0] + X[B][1]) / 2 if g == B else 600
            pitch = 78
            for i, k in enumerate(sorted(ks, key=str)): pos[k] = (cx + (i - (len(ks) - 1) / 2) * pitch, y)
        return pos
    dpos = lane(data, YD, lambda k: k[2] if k[0] == 'schema' else None)
    mpos = lane(mods, YC, lambda k: (A if mods[k] == {A} else B if mods[k] == {B} else None))
    # other programs: one box per module that reaches any, holding the names the facts give them
    def outside_of(mod):
        return sorted({l['name'] for it in W[mod]['doors'] + W[mod]['ways'] for l in it['lines'] if l['to'] == 'outside'})
    gates = []                                      # [key, x of the module that reaches them, names]
    for M in (A, B):
        if outside_of(M): gates.append([('self', M), X[M][0] + 46 if M == A else X[M][1] - 46, outside_of(M)])
    for k, (x, _) in mpos.items():
        if outside_of(k[1]): gates.append([k, x, outside_of(k[1])])
    gates.sort(key=lambda g: g[1]); bw = lambda g: max(len(n) for n in g[2]) * 7.3 + 24
    for i in range(1, len(gates)): gates[i][1] = max(gates[i][1], gates[i - 1][1] + (bw(gates[i]) + bw(gates[i - 1])) / 2 + 14)
    xpos = {g[0]: (g[1], g[2]) for g in gates}
    # door points on each module's border
    P = {}
    for M in (A, B):
        ways = [k for k in S[M] if k[1] == 'way']
        for i, k in enumerate(ways): P[k] = (outer[M], Y0 + H * (i + 1) / (len(ways) + 1))
        for k in S[M]:
            if k[1] == 'in': P[k] = (inner[M], rowy[(B if M == A else A, M, k[2])])
        ex = collections.OrderedDict()
        for s in S[M].values():
            for k in s['exits']: ex.setdefault(k, 0)
        for k in loose[M]: ex.setdefault(k, 0)
        tx_of = lambda k: dpos[k][0] if k[0] == 'schema' else mpos[k][0] if k[0] == 'module' else xpos[('self', M)][0]
        for group, y in ((('schema',), Y1), (('module', 'outside'), Y0)):
            ks = sorted([k for k in ex if k[0] in group], key=tx_of)
            for i, k in enumerate(ks): P[(M, 'x', k)] = (X[M][0] + 36 + (X[M][1] - X[M][0] - 72) * (i + 0.5) / max(1, len(ks)), y)
        for k in ex:
            if k[0] == 'pipe' and (M, B if M == A else A, k[1]) in rowy: P[(M, 'x', k)] = (inner[M], rowy[(M, B if M == A else A, k[1])])
    reach = collections.defaultdict(set)            # exit door or outside thing -> source ids that reach it
    hows = collections.defaultdict(set)
    for M in (A, B):
        for sk, s in S[M].items():
            for k, hw in s['exits'].items():
                if (M, 'x', k) not in P: continue
                reach[(M, 'x', k)].add(sid[sk]); hows[(M, 'x', k)] |= hw
                if k[0] == 'pipe': reach[('pipe', M, k[1])].add(sid[sk])
        for k, hw in loose[M].items(): hows[(M, 'x', k)] |= hw
    dd = lambda ids: ' '.join(map(str, sorted(ids)))
    o.append(f'<svg viewBox="0 0 {Wd} {YD + 120}" width="100%" role="img"><title>{esc(A)} and {esc(B)}: doors, pipes, data</title>'
             f'<desc>The two modules inside one running program, the pipes between them, the ways in, the other modules they use and the stored data they reach.</desc>'
             '<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>')
    dx0 = min(x for x, _ in dpos.values()) - 62; dx1 = max(x for x, _ in dpos.values()) + 62
    o.append(f'<rect class="prog" x="150" y="{YO}" width="900" height="{Y1 + 22 - YO}" rx="16"/><text class="s" x="166" y="{YO + 20}">One running program</text>'
             f'<rect class="store" x="{dx0:.0f}" y="{YD - 44}" width="{dx1 - dx0:.0f}" height="132" rx="14"/><text class="s" x="{dx0 - 10:.0f}" y="{YD + 4}" text-anchor="end">Stored data: one database</text>'
             f'<text class="s" x="30" y="40">Other programs</text>')
    for key, (x, names) in xpos.items():            # another program is drawn like ours, a dashed outline, because it is the same kind of thing
        w = max(len(n) for n in names) * 7.3 + 24; h = 12 + 16 * len(names); y = 84 - h
        o.append(f'<g class="ext"><rect class="prog" x="{x - w / 2:.0f}" y="{y}" width="{w:.0f}" height="{h}" rx="8"/>' +
                 ''.join(f'<text class="t" x="{x:.0f}" y="{y + 18 + 16 * i}" text-anchor="middle">{esc(n)}</text>' for i, n in enumerate(names)) + '</g>')
        if key[0] == 'module':                      # from the module that reaches them, through a door in our program's outline
            cx, cy = mpos[key]; xd = cx + (x - cx) * (cy - 12 - YO) / (cy - 12 - 86)
            o.append(f'<path class="ln wr" d="M{cx:.0f} {cy - 13}L{x:.0f} 90" marker-end="url(#ah)"/><rect class="bar" x="{xd - 9:.0f}" y="{YO - 3}" width="18" height="6"/>')
    for M in (A, B):
        o.append(f'<rect class="mod" x="{X[M][0]}" y="{Y0}" width="{X[M][1] - X[M][0]}" height="{H}" rx="12"/><text class="h" x="{(X[M][0] + X[M][1]) / 2}" y="{Y0 + 24}" text-anchor="middle">{esc(M)} code</text>')
    # thin lines inside each module
    for M in (A, B):
        cxm = (X[M][0] + X[M][1]) / 2
        for sk, s in S[M].items():
            x1, y1 = P[sk]; d1 = 1 if x1 < cxm else -1
            for k, hw in s['exits'].items():
                if (M, 'x', k) not in P: continue
                x2, y2 = P[(M, 'x', k)]
                c2 = (x2, y2 - 70) if y2 == Y1 else (x2, y2 + 70) if y2 == Y0 else (x2 + (70 if x2 < cxm else -70), y2)
                cls = 'ln in' + (' wr' if hw & STRONG else ' rd') + (' fo' if k[0] == 'schema' and k[2] != M else '')
                o.append(f'<path class="{cls}" data-d="{sid[sk]}" d="M{x1 + 4 * d1:.0f} {y1:.0f}C{x1 + 80 * d1:.0f} {y1:.0f} {c2[0]:.0f} {c2[1]:.0f} {x2:.0f} {y2 + (-4 if y2 == Y1 else 4 if y2 == Y0 else 0):.0f}"/>')
    # pipes
    for (fr, to, port), y in rowy.items():
        xa, xb = X[A][1] + 5, X[B][0] - 5; ids = reach[('pipe', fr, port)] | ({sid[(to, 'in', port)]} if (to, 'in', port) in sid else set())
        ch = f'M{xb - 16} {y - 5}L{xb - 10} {y}L{xb - 16} {y + 5}' if to == B else f'M{xa + 16} {y - 5}L{xa + 10} {y}L{xa + 16} {y + 5}'
        o.append(f'<g class="pipe" data-d="{dd(ids)}"><rect class="tube" x="{xa}" y="{y - 10}" width="{xb - xa}" height="20" rx="10"/><path class="chev" d="{ch}"/>'
                 f'<text class="t" x="{(xa + xb) / 2}" y="{y + 4}" text-anchor="middle">{esc(short(port))}</text>'
                 f'<rect class="bar" x="{X[A][1] - 3}" y="{y - 10}" width="6" height="20"/><rect class="bar" x="{X[B][0] - 3}" y="{y - 10}" width="6" height="20"/></g>')
    # sources: ways in and the word beside each door the other module uses
    for M in (A, B):
        for sk, s in S[M].items():
            x, y = P[sk]; i = sid[sk]
            if s['t'] == 'way':
                out = x - 40 * sign[M]; anchor = 'end' if M == A else 'start'
                o.append(f'<g class="door" data-d="{i}" data-own="{i}"><title>{esc(s["tip"])}</title><path class="ln" d="M{out} {y:.0f}H{x - 7 * sign[M]}" marker-end="url(#ah)"/>'
                         f'<rect class="bar" x="{x - 3}" y="{y - 11:.0f}" width="6" height="22"/><rect class="hit" x="{min(out - 150 * sign[M], x)}" y="{y - 14:.0f}" width="{abs(150 + 40)}" height="28"/>'
                         f'<text class="t" x="{out - 8 * sign[M]}" y="{y + 4:.0f}" text-anchor="{anchor}">{esc(s["label"])}</text></g>')
            else:
                anchor = 'end' if M == A else 'start'
                o.append(f'<g class="door" data-d="{i}" data-own="{i}"><title>{esc(s["tip"])}</title><rect class="hit" x="{x - (96 if M == A else 0)}" y="{y - 12:.0f}" width="96" height="24"/>'
                         f'<text class="s" x="{x - 10 * sign[M]}" y="{y + 4:.0f}" text-anchor="{anchor}">{esc(s["word"])}</text></g>')
    # exits on the top and bottom edges, and what they lead to
    for (M, _, k), (x, y) in [(kk, v) for kk, v in P.items() if kk[1] == 'x' and kk[2][0] != 'pipe']:
        ids = dd(reach[(M, 'x', k)]); hw = hows[(M, 'x', k)]
        nodoor = k in loose[M] and not reach[(M, 'x', k)]   # the module touches it, and no door is known to lead there
        o.append(f'<rect class="bar{" lo" if nodoor else ""}" data-d="{ids}" x="{x - 11:.0f}" y="{y - 3}" width="22" height="6"/>')
        if k[0] == 'outside':
            tx = xpos[('self', M)][0]; xd = x + (tx - x) * (y - YO) / (y - 86)
            o.append(f'<path class="ln wr" data-d="{ids}" d="M{x:.0f} {y - 5}L{tx:.0f} 90" marker-end="url(#ah)"/><rect class="bar" data-d="{ids}" x="{xd - 9:.0f}" y="{YO - 3}" width="18" height="6"/>')
        elif k[0] == 'module':
            tx, ty = mpos[k]; o.append(f'<path class="ln{" wr" if hw & STRONG else " rd"}" data-d="{ids}" d="M{x:.0f} {y - 5}C{x:.0f} {y - 26} {tx:.0f} {ty + 40} {tx:.0f} {ty + 15}" marker-end="url(#ah)"/>')
        else:
            tx, ty = dpos[k]; fo = ' fo' if k[0] == 'schema' and k[2] != M else ''
            o.append(f'<path class="ln{" wr" if "write" in hw else " rd"}{fo}" data-d="{ids}" d="M{x:.0f} {y + 5}C{x:.0f} {y + 50} {tx:.0f} {ty - 62} {tx:.0f} {ty - 18}" marker-end="url(#ah)"/>')
    for k, (x, y) in mpos.items():
        ids = dd(set().union(*[reach[(M, 'x', k)] for M in (A, B)])); w = len(k[1]) * 7.4 + 22
        o.append(f'<g class="chip" data-d="{ids}"><rect x="{x - w / 2:.0f}" y="{y - 12}" width="{w:.0f}" height="24" rx="6"/><text class="t" x="{x:.0f}" y="{y + 4}" text-anchor="middle">{esc(k[1])}</text></g>')
    for i, (k, (x, y)) in enumerate(sorted(dpos.items(), key=lambda kv: kv[1][0])):
        ids = dd(set().union(*[reach[(M, 'x', k)] for M in (A, B)])); ly = y + 34 + (i % 2) * 30
        if k[0] == 'schema':
            sub = (k[2] + ("' schema" if k[2].endswith('s') else "'s schema")) if k[2] else 'no owner in the facts'
            o.append(f'<g class="exit schema" data-d="{ids}"><ellipse cx="{x:.0f}" cy="{y + 14}" rx="24" ry="6"/><rect x="{x - 24:.0f}" y="{y - 12}" width="48" height="26" stroke="none"/>'
                     f'<path d="M{x - 24:.0f} {y - 12}V{y + 14}M{x + 24:.0f} {y - 12}V{y + 14}" fill="none"/><ellipse cx="{x:.0f}" cy="{y - 12}" rx="24" ry="6"/>'
                     f'<text class="t" x="{x:.0f}" y="{ly}" text-anchor="middle">{esc(k[1])}</text><text class="s" x="{x:.0f}" y="{ly + 14}" text-anchor="middle">{esc(sub)}</text></g>')
    if flow:                                        # one way in, lit on the standing picture, with the number of each step where it lands
        M = flow['module']; O = B if M == A else A; acc = []; drawn = set(); badges = collections.OrderedDict()
        sx, sy = P[(M, 'way', flow['kind'])]
        def inside(Mm, p1, key):
            cxm = (X[Mm][0] + X[Mm][1]) / 2; x1, y1 = p1; d1 = 1 if x1 < cxm else -1; x2, y2 = P[(Mm, 'x', key)]
            c2 = (x2, y2 - 70) if y2 == Y1 else (x2, y2 + 70) if y2 == Y0 else (x2 + (70 if x2 < cxm else -70), y2)
            return f'M{x1 + 4 * d1:.0f} {y1:.0f}C{x1 + 80 * d1:.0f} {y1:.0f} {c2[0]:.0f} {c2[1]:.0f} {x2:.0f} {y2 + (-4 if y2 == Y1 else 4 if y2 == Y0 else 0):.0f}'
        def outer(Mm, key):
            x, y = P[(Mm, 'x', key)]
            if key[0] == 'schema': tx, ty = dpos[key]; pts = ((x, y + 5), (x, y + 50), (tx, ty - 62), (tx, ty - 18))
            elif key[0] == 'module': tx, ty = mpos[key]; pts = ((x, y - 5), (x, y - 26), (tx, ty + 40), (tx, ty + 15))
            else: tx = xpos[('self', Mm)][0]; pts = ((x, y - 5), (x, y - 5), (tx, 90), (tx, 90))
            bz = lambda t, i: (1 - t) ** 3 * pts[0][i] + 3 * (1 - t) ** 2 * t * pts[1][i] + 3 * (1 - t) * t * t * pts[2][i] + t ** 3 * pts[3][i]
            return 'M{:.0f} {:.0f}C{:.0f} {:.0f} {:.0f} {:.0f} {:.0f} {:.0f}'.format(*[v for pt in pts for v in pt]), (bz(.5, 0), bz(.5, 1))
        def line(d):
            if d not in drawn: drawn.add(d); acc.append(f'<path class="fl" d="{d}"/>')
        def badge(k, x, y, n):
            b = badges.setdefault(k, [x, y, []])
            if n not in b[2]: b[2].append(n)
        def leave(Mm, p1, key, n):
            if (Mm, 'x', key) not in P: return
            line(inside(Mm, p1, key)); d, pt = outer(Mm, key); line(d); badge((Mm, key), pt[0], pt[1], n)
        for st in fsteps:
            n = st['n']
            if st['to'] == 'port':
                for other in st['modules']:
                    if other == O and (M, O, st['port']) in rowy:
                        y = rowy[(M, O, st['port'])]; xa, xb = X[A][1] + 5, X[B][0] - 5
                        if (M, 'x', ('pipe', st['port'])) in P: line(inside(M, (sx, sy), ('pipe', st['port'])))
                        tube = f'<rect class="fl" x="{xa}" y="{y - 10}" width="{xb - xa}" height="20" rx="10"/>'
                        if tube not in drawn: drawn.add(tube); acc.append(tube)
                        badge(('pipe', st['port']), xa + 40 if M == A else xb - 40, y, n)
                        for r in st['then'].get(O, []):
                            k2 = ('schema', r['schema'], r['owner']) if r['to'] == 'schema' else ('module', r['module']) if r['to'] == 'module' else ('outside', r['name'])
                            if (O, 'in', st['port']) in P: leave(O, P[(O, 'in', st['port'])], k2, n)
                    elif other != M: leave(M, (sx, sy), ('module', other), n)
            elif st['to'] == 'data':
                for x in st['schemas']: leave(M, (sx, sy), ('schema', x['schema'], x['owner']), n)
            else: leave(M, (sx, sy), ('outside', st['name']), n)
        o.extend(acc)
        o.append(f'<rect class="flbar" x="{sx - 4}" y="{sy - 12:.0f}" width="8" height="24"/><text class="flt" x="{sx - 48 * sign[M]}" y="{sy + 22:.0f}" text-anchor="{"end" if M == A else "start"}">following: {esc(flow["label"])}</text>')
        for (x, y, ns) in badges.values():
            t = ' '.join(map(str, ns)); w = len(t) * 6.6 + 11
            o.append(f'<g class="bdg"><rect x="{x - w / 2:.0f}" y="{y - 9:.0f}" width="{w:.0f}" height="18" rx="9"/><text x="{x:.0f}" y="{y + 4:.0f}" text-anchor="middle">{t}</text></g>')
    o.append('</svg>')
    return '\n'.join(o)


EXTRA = """<style>.tube{fill:var(--bg);stroke:var(--fg);stroke-width:1.1}.chev{fill:none;stroke:var(--fg);stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.ln.in{opacity:.13;stroke-width:1}.bar.lo{fill:var(--bg);stroke:var(--fg);stroke-width:1.2}.hit{fill:transparent;stroke:none}.chip rect{fill:var(--mod);stroke:var(--ads);stroke-width:.6}.store{fill:none;stroke:var(--rps);stroke-width:.8}.door{cursor:pointer}
svg.pick .ln.in.on{opacity:1;stroke-width:1.5}.fl{fill:none;stroke:var(--ucs);stroke-width:2.2;stroke-linecap:round}.flbar{fill:var(--ucs)}.flt{fill:var(--ucs);font-size:12px;font-weight:500}.bdg rect{fill:var(--ucs)}.bdg text{fill:#fff;font-size:11px;font-weight:500}h2{font-size:15px;font-weight:500;max-width:1100px;margin:18px auto 6px}.steps{max-width:1100px;margin:0 auto;padding:0;list-style:none}.steps li{display:flex;gap:10px;margin:7px 0;font-size:13.5px}.num{flex:none;width:22px;height:22px;border-radius:11px;background:var(--ucs);color:#fff;font-size:12px;font-weight:500;display:flex;align-items:center;justify-content:center}.cond{color:var(--mu);font-size:12px}code{font-family:ui-monospace,Menlo,monospace;font-size:12px}.note{max-width:1100px;margin:6px auto;color:var(--mu);font-size:13px}</style>"""
NOTE = """<p class="note">Point at a door (a way in on the outer edge, or a word beside a pipe) to see where it leads.
Inside a module a thin line means: from that door the code can reach that exit. Dashed reads or asks, solid writes or tells.
Coral is a schema another module owns. A hollow bar on the bottom edge: the module touches that data, and the facts do not say which door leads there. A tube is one port; the chevron points at the code being called.
Above the outline are other programs, each drawn under the name the code gives its client; a line to one starts at the module that reaches it. Below is the database. The word beside a pipe says what answering it does: relay reaches no table, lookup only reads, changes an entity calls an entity and writes, changes rows writes with no entity.</p>"""

if __name__ == '__main__':
    A = sys.argv[1] if len(sys.argv) > 1 else 'Billing'; B = sys.argv[2] if len(sys.argv) > 2 else 'Operations'
    W = json.load(open('map/derived/wiring.json'))
    fl = next((a.split('=', 1)[1] for a in sys.argv[3:] if a.startswith('flow=')), None)      # flow=Billing:issue
    flow = fsteps = None; listing = ''
    if fl:
        import yaml
        flow = json.load(open('map/derived/flows.json'))[fl]; fsteps = compress(flow['steps'])
        labels = {(e['from'], e['code']): e['text'] for e in yaml.safe_load(open('map/model/wire-labels.yaml'))['labels']}
        listing = steps_html(flow, fsteps, labels)
    page = WV.PAGE % {'title': f'{A} and {B}', 'svg': draw(W, A, B, flow, fsteps) + listing + NOTE}
    out = f'map/view/pair-{A}-{B}.html' if not fl else f'map/view/flow-{fl.replace(":", "-")}.html'
    open(out, 'w').write(page.replace('</head>', EXTRA + '</head>'))
    print(out)
