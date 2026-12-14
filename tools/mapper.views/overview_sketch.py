#!/usr/bin/env python3
"""Two quick sketches of the whole-system overview, from map/derived/wiring.json: lines and a grid.
One bundle per pair of modules (caller -> the module whose code answers); its size is the number of ports used.
A sketch to choose between, not a finished view.   -> map/view/overview-sketches.html"""
import json, sys, os, html, collections, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wiring_view as WV
W = json.load(open('map/derived/wiring.json'))
P = collections.Counter()
for m, w in W.items():
    for d in w['doors']: P[(d['from'], m)] += 1
callers = {a for a, _ in P}; called = {b for _, b in P}
esc = html.escape
HEAD = '<defs><marker id="ah{0}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto" markerUnits="userSpaceOnUse"><path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>'

def lines():
    left = ['Leads', 'Billing', 'Operations']; right = ['Qbo', 'Accounts', 'Ion', 'IonService', 'Comms']
    idx = {m: i for i, m in enumerate(left + right)}
    y = {m: 110 + i * 110 for i, m in enumerate(left)}; y.update({m: 55 + i * 72 for i, m in enumerate(right)})
    xl, xr, bw, bh = 150, 560, 130, 40; o = ['<svg viewBox="0 0 860 420" width="100%" role="img"><title>Overview as lines</title>' + HEAD.format('a')]
    def side(m): return 'L' if m in left else 'R'
    ends = collections.defaultdict(list)            # spread the ends of a module's bundles along its edge
    for (a, b), n in P.items():
        if a in idx and b in idx: ends[(a, side(b) != side(a))].append((y[b], a, b)); ends[(b, side(b) != side(a))].append((y[a], a, b))
    def at(m, a, b, cross):
        ks = sorted(ends[(m, cross)]); i = [(k[1], k[2]) for k in ks].index((a, b))
        return y[m] + (i - (len(ks) - 1) / 2) * min(7, 30 / max(1, len(ks)))
    for (a, b), n in sorted(P.items()):
        if a not in idx or b not in idx: continue
        sw = 1 + n * 0.75; dd = f'{idx[a]} {idx[b]}'; cross = side(a) != side(b)
        ya, yb = at(a, a, b, cross), at(b, a, b, cross)
        if cross:
            x1, x2 = (xl + bw, xr) if side(a) == 'L' else (xr, xl + bw); pad = -9 if x2 > x1 else 9
            d = f'M{x1} {ya:.0f}C{(x1 + x2) / 2:.0f} {ya:.0f} {(x1 + x2) / 2:.0f} {yb:.0f} {x2 + pad} {yb:.0f}'
        else:
            x0 = xl if side(a) == 'L' else xr + bw; out = (-1 if side(a) == 'L' else 1) * (40 + abs(y[a] - y[b]) * 0.28)
            d = f'M{x0} {ya:.0f}C{x0 + out:.0f} {ya:.0f} {x0 + out:.0f} {yb:.0f} {x0 + (-9 if side(a) == "L" else 9)} {yb:.0f}'
        o.append(f'<path class="ln wr" data-d="{dd}" style="stroke-width:{sw:.1f}" d="{d}" marker-end="url(#aha)"><title>{esc(a)} uses {n} door{"s" if n > 1 else ""} of {esc(b)}</title></path>')
    for m in left + right:
        x = xl if m in left else xr
        o.append(f'<g class="door" data-d="{idx[m]}" data-own="{idx[m]}"><rect class="mod" x="{x}" y="{y[m] - bh / 2}" width="{bw}" height="{bh}" rx="8"/><text class="h" x="{x + bw / 2}" y="{y[m] + 5}" text-anchor="middle">{esc(m)}</text></g>')
    o.append('<text class="s" x="40" y="400">A line runs from the module that calls to the module that answers. Thicker means more doors used.</text></svg>')
    return '\n'.join(o)

def grid():
    rows = [m for m in ['Leads', 'Billing', 'Operations', 'Accounts', 'Ion'] if m in callers]
    cols = [m for m in ['Billing', 'Operations', 'Accounts', 'Ion', 'IonService', 'Qbo', 'Comms'] if m in called]
    x0, y0, cw, rh = 230, 120, 86, 52; o = [f'<svg viewBox="0 0 860 {y0 + len(rows) * rh + 60}" width="100%" role="img"><title>Overview as a grid</title>' + HEAD.format('b')]
    xe = x0 + (len(cols) - 1) * cw; ye = y0 + (len(rows) - 1) * rh
    o.append(f'<text class="s" x="40" y="60">calls</text><text class="s" x="{x0 - 43}" y="34">answers</text>')
    for j, c in enumerate(cols):
        x = x0 + j * cw
        o.append(f'<path class="ln" data-d="c{j}" d="M{x} 86V{ye + 16}"/><g class="door" data-d="c{j}" data-own="c{j}"><rect class="mod" x="{x - 39}" y="46" width="78" height="38" rx="8"/><text class="h" x="{x}" y="70" text-anchor="middle">{esc(c)}</text></g>')
    for i, r in enumerate(rows):
        yy = y0 + i * rh
        o.append(f'<path class="ln" data-d="r{i}" d="M172 {yy}H{xe + 16}"/><g class="door" data-d="r{i}" data-own="r{i}"><rect class="mod" x="40" y="{yy - 19}" width="130" height="38" rx="8"/><text class="h" x="105" y="{yy + 5}" text-anchor="middle">{esc(r)}</text></g>')
    for i, r in enumerate(rows):
        for j, c in enumerate(cols):
            n = P.get((r, c))
            if not n: continue
            rad = 5 + 2.6 * math.sqrt(n)
            o.append(f'<g class="dot" data-d="r{i} c{j}"><title>{esc(r)} uses {n} door{"s" if n > 1 else ""} of {esc(c)}</title><circle cx="{x0 + j * cw}" cy="{y0 + i * rh}" r="{rad:.1f}"/><text x="{x0 + j * cw}" y="{y0 + i * rh + 4}" text-anchor="middle">{n}</text></g>')
    o.append(f'<text class="s" x="40" y="{ye + 62}">A dot: the module on its row calls the module on its column. The number is how many doors it uses.</text></svg>')
    return '\n'.join(o)

css = WV.PAGE.split('<style>')[1].split('</style>')[0] + """.ln.wr{stroke-linecap:round}.door{cursor:pointer}.dot circle{fill:var(--ucs)}.dot text{fill:#fff;font-size:11px;font-weight:500}
h2{font-size:16px;font-weight:500;max-width:1100px;margin:22px auto 4px}svg.pick .ln[data-d].on{opacity:1}"""
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Overview: two sketches</title><style>{css}</style></head><body>
<h2>Sketch 1: lines</h2>{lines()}<h2>Sketch 2: grid</h2>{grid()}
<script>document.querySelectorAll('svg').forEach(svg=>{{svg.querySelectorAll('.door').forEach(g=>{{const d=g.dataset.own;
g.addEventListener('mouseenter',()=>{{svg.classList.add('pick');svg.querySelectorAll('[data-d]').forEach(e=>e.classList.toggle('on',e.dataset.d.split(' ').includes(d)))}});
g.addEventListener('mouseleave',()=>svg.classList.remove('pick'))}})}});</script></body></html>"""
open('map/view/overview-sketches.html', 'w').write(page); print('map/view/overview-sketches.html', dict(P) and len(P), 'pairs')
