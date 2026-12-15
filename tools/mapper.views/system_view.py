#!/usr/bin/env python3
"""The whole codebase on one picture, drawn from the facts. Nothing is placed by hand and nothing is named by a model.

  box                 a group: one project the build enforces
  open dot or shape   on a box's name row: something connects to this project, and which layer could not be traced
  rows inside a box   the project's layers: the first folder under the project, named as the folder is named. Files that
                      sit directly in the project folder get a row when they are 5% of the project or something
                      connects to them; one file is named by its file name. Each row has a bar as long as its share of the
                      project's classes. Top to bottom follows the work: a layer sits higher the more ways in arrive in
                      it, lower the more it touches stored data and other programs, and above the layers it calls.
                      A layer name several projects share has a colour; one only this project has is gray.
  line above a box    its ways in, counted by kind (each way in belongs to one group). Each kind has a shape. Inside
                      the box, down the left, the shape sits on every layer where a way in of that kind first arrives
                      (wiring.json arrives_in: the entry's own layer, or the first class of this project that the
                      assembling project hands it to).
  cylinder under it   a schema it owns
  dashed chip under   another program it reaches (each is reached by one group)
  marks at the right  one thin line per schema or program, out through the bottom edge to it, with a mark on every layer
                      whose own classes touch it (wiring.json reach). Filled circle: writes. Open circle: only reads.
                      Small square: calls the other program. A dotted stem: no class was found that touches it.
  gray line between   two groups joined by doors whose connecting piece lives in one of the groups (wiring.json held_by is
  boxes               not the host): a call goes from one to the other without passing the host. One line per pair; width
                      is the number of doors. It leaves from the layer the door is declared in and lands on the layers
                      the call is handed to (declared_in, lands_in). A line that lands on two layers forks.
  dot on a layer row  where every line that connects to that layer meets the box: one dot per layer and side, however
                      many lines. Black: doors a group connects. Blue: doors the host connects. An arrowhead at a dot:
                      calls from another group land on that layer. An open dot on the name row: layer not traced.
  blue layer on top   the host: the project the build files mark as a runnable program (map/facts/projects.json). It
                      loads every other project. One blue line runs down from it to each group it reaches, in its own
                      lane beside the group's column. It branches into the top of the box for the ways in the host holds
                      (written in the host; the host calls into the group; their rail and shapes inside are blue, a blue
                      ring when only some are) and into each layer row that a door connected by the host leaves from
                      or lands on. A call through such a door goes asker -> host -> answerer.
  blue link in host   joins the lines of two groups: the host connects a door between them. Arrowhead at the answering
                      group's line. Width is the number of doors. Click it like a gray line.
  gray arrow above    ways in that reach the group from outside the program
  gray band at bottom a project other projects use directly, with no door
  left to right       a group sits to the left of the groups it uses
  click a line        opens the picture of those two groups (pair_view), kept in the same page

The add-up checks at the bottom are the balancing rule: the parts must hold exactly what the whole showed from outside.

  python3 tools/mapper.views/system_view.py     -> map/view/system.html
"""
import json, sys, os, html, collections, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wiring_view as WV, pair_view as PV
W = json.load(open('map/derived/wiring.json')); CX = json.load(open('map/derived/context.json'))
L = json.load(open('map/derived/layers.json'))['modules']; T = json.load(open('map/derived/traffic.json'))
# the layers of each project that something from outside it connects to: a door, a way in, a store, another program
CONN = collections.defaultdict(set)
for _m, _w in W.items():
    for _d in _w['doors']: CONN[_d['from']].add(_d['declared_in']); CONN[_m].update(_d['lands_in'])
    for _x in _w['ways']: CONN[_m].update(l for l in _x.get('arrives_in', {}) if l != '?')
    for _r in _w.get('reach', []):
        if _r['to'] == 'outside' or CX.get('owners', {}).get(_r.get('schema')) == _m: CONN[_m].add(_r['layer'])
FRAME = json.load(open('map/derived/factory-facts.json'))['wiring']
esc = html.escape
KIND = [('operator', 'typed'), ('request', 'web'), ('schedule', 'timer')]
LONG = {'typed': 'typed command', 'web': 'web path', 'timer': 'timer'}

# ---- facts per project: layers, where ways in arrive, where data is touched, who calls whom inside, who uses whom directly
E = {}
for l in open('map/model/elements.jsonl'):
    e = json.loads(l); E[e['id']] = e
lay = lambda e: e.get('layer') or 'ModuleRoot'
def holder(i):
    e = E.get(i)
    if e and e['level'] not in ('member', 'type', 'entry'): e = E.get(e.get('in_member') or e.get('in_type') or '')
    return e
size = collections.defaultdict(collections.Counter); arrive = collections.defaultdict(collections.Counter)
touch = collections.defaultdict(collections.Counter); inner = collections.defaultdict(collections.Counter); direct = collections.defaultdict(set)
for e in E.values():
    if e['level'] == 'type' and not (e.get('parent') or '').startswith('type:'): size[e.get('module')][lay(e)] += 1
    if e['level'] == 'entry': arrive[e.get('module')][lay(e)] += 1
for l in open('map/model/relations.jsonl'):
    r = json.loads(l); a = holder(r['src'])
    if not a: continue
    if r['type'] in ('reads-table', 'writes-column', 'inserts', 'updates', 'deletes', 'calls-external'): touch[a.get('module')][lay(a)] += 1
    elif r['type'] in ('calls', 'references'):
        b = E.get(r['dst'])
        if not b: continue
        if b.get('module') == a.get('module'):
            if r['type'] == 'calls' and lay(a) != lay(b): inner[a.get('module')][(lay(a), lay(b))] += 1
        elif b.get('module') and a.get('module'): direct[b['module']].add(a['module'])

ROOTFILES = collections.defaultdict(set)
for _e in E.values():
    if _e['level'] == 'type' and lay(_e) == 'ModuleRoot' and _e.get('file'): ROOTFILES[_e.get('module')].add(_e['file'].rsplit('/', 1)[-1])
def rowname(m, n):
    """A layer is named by its folder. Files that sit directly in the project folder have no folder: one file is named
    by its file name, several are called what they are."""
    if n != 'ModuleRoot': return n
    fs = sorted(ROOTFILES.get(m, ())); return fs[0] if len(fs) == 1 else 'project folder'
def rows_of(m):
    """The layers of a project, in the order work passes through them (RANK, below)."""
    ls = size.get(m, {}); tot = sum(ls.values()) or 1
    keep = [n for n in ls if n != 'ModuleRoot' or ls[n] / tot >= 0.05 or len(ls) == 1 or n in CONN[m]]     # files directly in the project folder get a row when they are a real share of it or something connects to them
    keep.sort(key=lambda n: RANK[n])
    return [(n, ls[n], ls[n] / tot) for n in keep]
# one order for the whole codebase, so that projects built the same way look the same: measured over every project together
_names = {n for m in size for n in size[m]}
_ta = sum(sum(v.values()) for v in arrive.values()) or 1; _td = sum(sum(v.values()) for v in touch.values()) or 1
_arr = lambda n: sum(arrive[m][n] for m in arrive if m != FRAME) / _ta; _tch = lambda n: sum(touch[m][n] for m in touch if m != FRAME) / _td
_net = lambda n: sum(c for m in inner for (a, b), c in inner[m].items() if a == n) - sum(c for m in inner for (a, b), c in inner[m].items() if b == n)
RANK = {n: i for i, n in enumerate(sorted(_names, key=lambda n: (-(_arr(n) - _tch(n)), -_net(n), n)))}
shared_names = {n for n, c in collections.Counter(n for m in size for n in size[m] if n != 'ModuleRoot').items() if c >= 3}
PAL = ['ru', 'uc', 'en', 'rp']; order_seen = []
for m in sorted(size, key=lambda m: -sum(size[m].values())):
    for n, _, _ in rows_of(m):
        if n in shared_names and n not in order_seen: order_seen.append(n)
LCSS = {n: PAL[i % len(PAL)] for i, n in enumerate(order_seen)}

ways = {m: collections.Counter(x['kind'] for x in w['ways']) for m, w in W.items()}
outside = {m: sorted({l['name'] for it in w['doors'] + w['ways'] for l in it['lines'] if l['to'] == 'outside'}) for m, w in W.items()}
owns = collections.defaultdict(list)
for s_, m in sorted(CX.get('owners', {}).items()): owns[m].append(s_)
depth = {m: (L.get(m) or {}).get('depth') for m in W}
top = max(d for d in depth.values() if d is not None)
cols = collections.defaultdict(list)
for m in sorted(W):
    if depth[m] is not None: cols[top - depth[m]].append(m)
lone = [m for m in sorted(W) if depth[m] is None and m != FRAME]
SHARED = [m for m in lone if len(direct.get(m, set()) - {m}) >= 2]      # used directly by several projects, through no door
alone = [m for m in lone if m not in SHARED]

# ---- which pairs of groups are joined, and how much travels between them
col_of = {m: c for c, ms in cols.items() for m in ms}
directed = {(e['from'], e['to']) for e in T['edge']}
pairs = collections.OrderedDict()
for (a, b) in sorted(directed):
    if a not in col_of or b not in col_of: continue
    k = (a, b) if (col_of[a], a) < (col_of[b], b) else (b, a)
    pairs[k] = sum(1 for r in T['routes'] if [k[0], k[1]] in r['edges'] or [k[1], k[0]] in r['edges'])
# A door's connecting piece lives either in the host or in one of the groups (wiring.json held_by). When it lives in the
# host, a call goes asker -> host -> answerer: it is drawn up to the host and down again, never as a line between the two.
ALLPAIRS = pairs
def doors_of(x, y, host): return [d for d in W[y]['doors'] if d['from'] == x and (d['held_by'] == FRAME) == host]      # x asks y
both = lambda k, host: doors_of(k[0], k[1], host) + doors_of(k[1], k[0], host)
pairs = collections.OrderedDict((k, len(both(k, False))) for k in ALLPAIRS if both(k, False))     # lines between boxes; the number is doors
VIA = collections.OrderedDict((k, len(both(k, True))) for k in ALLPAIRS if both(k, True))          # joined inside the host
HEND = collections.defaultdict(dict)                # group -> layer row -> [doors, calls land here, calls leave here], for doors the host connects

# ---- layout. Lines are routed like wiring: each one has a lane of its own in every channel between columns and in
# every row it passes between boxes, so no two ever run on top of each other. Channels and rows are made as wide as
# the lanes they must hold. The order of lanes is then searched for the fewest crossings.
UW, X0, PITCH = 224, 46, 9
ROWS = {m: rows_of(m) for m in W}
# where a line meets each of its two groups: the layer rows it really connects to. It leaves from the layer the door is
# declared in, and arrives on the layers the connecting piece hands the call to.
for _m in ROWS: assert CONN[_m] <= {n for n, _, _ in ROWS[_m]} | {'Host'} or _m in (FRAME,), (_m, CONN[_m])
def row_or_top(m, layer): return layer if any(n == layer for n, _, _ in ROWS[m]) else None      # None: not traced to a layer -> the name row
ENDS = {}                                           # (pair, group) -> [(row, doors, calls arrive here)], the row with most doors first
for (a, b) in pairs:
    for me, other in ((a, b), (b, a)):
        rows = collections.OrderedDict()
        for d in doors_of(me, other, False):
            e = rows.setdefault(row_or_top(me, d['declared_in']), [0, False]); e[0] += 1
        for d in doors_of(other, me, False):
            for ly in (d['lands_in'] or [None]):
                e = rows.setdefault(row_or_top(me, ly) if ly else None, [0, False]); e[0] += 1; e[1] = True
        ENDS[((a, b), me)] = sorted(((r, n, arr) for r, (n, arr) in rows.items()), key=lambda t: (-t[1], str(t[0])))
for _m, _w in W.items():
    for _d in _w['doors']:
        if _d['held_by'] != FRAME: continue
        e = HEND[_d['from']].setdefault(row_or_top(_d['from'], _d['declared_in']), [0, False, False]); e[0] += 1; e[2] = True
        for ly in (_d['lands_in'] or [None]):
            e = HEND[_m].setdefault(row_or_top(_m, ly) if ly else None, [0, False, False]); e[0] += 1; e[1] = True
side_of = lambda k, m: 'L' if (col_of[k[0]] == col_of[k[1]] or m == k[1]) else 'R'
PORTS = collections.defaultdict(list)               # (group, side, row) -> the pairs with an end there
for (k, m), rs in ENDS.items():
    for r, n, arr in rs: PORTS[(m, side_of(k, m), r)].append(k)
RH = {m: {n: 17 for n, _, _ in ROWS[m]} for m in W}    # every line that meets a layer meets it at one dot, so a row needs one height
BH = {m: 30 + sum(RH[m].values()) for m in W}
def row_y(m, r):
    """Centre of a layer row, measured from the top of its box. The name row is where an end goes that could not be traced to a layer."""
    y = 29
    for n, _, _ in ROWS[m]:
        if n == r: return y + RH[m][n] / 2
        y += RH[m][n]
    return 15
# the ways in that belong to a group but are written in the host (wiring.json written_in): group -> kind -> how many
HOSTN = {m: collections.Counter(x['kind'] for x in w['ways'] if FRAME in x.get('written_in', {})) for m, w in W.items() if m != FRAME}
def hosted(m): return bool(sum(HOSTN.get(m, {}).values())) or bool(HEND.get(m))      # the host has a line down to this group
def below(m): return 30 + max(48 if owns.get(m) else 0, 24 * len(outside.get(m) or []))
UHT = {m: 20 + BH[m] + below(m) for m in W}
NC = len(cols)
def solve(perm, gapsel):
    """Lay the groups out for one order of each column and one choice of rows, and search the order of lanes."""
    cols = {c: list(v) for c, v in perm.items()}
    def place(space, chan_w, top_pad):
        colx = {}; x = X0 + chan_w.get(-1, 0)
        for c in range(NC): colx[c] = x; x += UW + chan_w.get(c, 0)
        colh = {c: sum(UHT[m] for m in ms) + sum(space[(c, i)] for i in range(1, len(ms))) for c, ms in cols.items()}; tall = max(colh.values())
        P = {}
        for c, ms in cols.items():
            y = TOP + top_pad + (tall - colh[c]) / 2
            for i, m in enumerate(ms):
                if i: y += space[(c, i)]
                P[m] = (colx[c], y + 20); y += UHT[m]
        return P, colx, tall
    TOP = 112
    base_space = collections.defaultdict(lambda: 26)
    pos, colx, tall = place(base_space, {c: 78 for c in range(-1, NC)}, 0)
    ctr = lambda m: pos[m][1] + BH[m] / 2
    def gap_centers(c):
        ms = cols[c]; g = [pos[ms[0]][1] - 44]
        for a, b in zip(ms, ms[1:]): g.append((pos[a][1] + BH[a] + below(a) + pos[b][1] - 22) / 2)
        return g + [pos[ms[-1]][1] + BH[ms[-1]] + below(ms[-1]) + 20]
    route = {}                                          # pair -> the channels it uses and the row it takes through each column it skips
    for (a, b) in pairs:
        ca, cb = col_of[a], col_of[b]
        if ca == cb: route[(a, b)] = {'chan': [ca - 1], 'gaps': []}; continue
        gs = []
        for c in range(ca + 1, cb):
            want = ctr(a) + (ctr(b) - ctr(a)) * (c - ca) / (cb - ca); cen = gap_centers(c)
            gs.append((c, gapsel.get((a, b, c), min(range(len(cen)), key=lambda i: abs(cen[i] - want)))))
        route[(a, b)] = {'chan': list(range(ca, cb)), 'gaps': gs}
    in_chan = collections.defaultdict(list); in_gap = collections.defaultdict(list)
    for k, r in route.items():
        for c in r['chan']: in_chan[c].append(k)
        for g in r['gaps']: in_gap[g].append(k)
    chan_w = {c: max(56, 30 + len(in_chan[c]) * PITCH) for c in range(-1, NC)}
    if not in_chan[-1]: chan_w[-1] = 0
    chan_w[NC - 1] = 0
    RIS = {c: (13 + PITCH * sum(1 for m in cols.get(c, []) if hosted(m))) if any(hosted(m) for m in cols.get(c, [])) else 0 for c in range(NC + 1)}     # one lane per group for the host's line down
    for c in range(-1, NC - 1): chan_w[c] += RIS[c + 1]      # the lanes keep to the left; the host's line runs next to the column it feeds
    space = collections.defaultdict(lambda: 26)
    for (c, g), ks in in_gap.items():
        if 0 < g < len(cols[c]): space[(c, g)] = max(26, 16 + len(ks) * PITCH)
    top_pad = max([len(ks) * PITCH for (c, g), ks in in_gap.items() if g == 0] or [0])
    bot_pad = max([len(ks) * PITCH for (c, g), ks in in_gap.items() if g == len(cols[c])] or [0])
    pos, colx, tall = place(space, chan_w, top_pad)
    ya = TOP + top_pad + tall + bot_pad + 62
    for i, m in enumerate(alone): pos[m] = (X0 + i * (UW + 78), ya)
    yb = (ya + max([UHT[m] for m in alone] or [0]) + 6) if alone else ya - 30
    Wd = max(colx[NC - 1] + UW + X0, X0 * 2 + max(len(alone), 1) * (UW + 78) - 78); Ht = yb + (44 if SHARED else 0) + 16
    idx = {m: i for i, m in enumerate(pos)}
    # ---- lanes: every line gets its own, then the order of lanes is searched for the fewest crossings
    SW = {k: 1 + n * 0.2 for k, n in pairs.items()}
    sides = PORTS                                       # (group, side, layer row) -> the pairs with an end there
    order = {('chan', c): list(ks) for c, ks in in_chan.items()}
    order.update({('gap', g): list(ks) for g, ks in in_gap.items()}); order.update({('side', sd): list(ks) for sd, ks in sides.items()})
    def lane(kind, key, k, n=None):
        ks = order[(kind, key)]; return ks.index(k) - (len(ks) - 1) / 2
    def port_y(m, side, r, k): return pos[m][1] + row_y(m, r)        # one dot for the whole layer row: every line there ends at the same point
    def chan_x(c, k): return ((colx[c] + UW + colx[c + 1]) / 2 - RIS[c + 1] / 2 if c >= 0 else colx[0] - RIS[0] - (chan_w[-1] - RIS[0]) / 2) + lane('chan', c, k) * PITCH
    def gap_y(c, g, k):
        ms = cols[c]; ks = order[('gap', (c, g))]; i = ks.index(k)
        if g == 0: return pos[ms[0]][1] - 30 - i * PITCH
        if g == len(ms): return pos[ms[-1]][1] + BH[ms[-1]] + below(ms[-1]) + 14 + i * PITCH
        u, v = ms[g - 1], ms[g]; mid = (pos[u][1] + BH[u] + below(u) + 4 + pos[v][1] - 24) / 2
        return mid + (i - (len(ks) - 1) / 2) * PITCH
    def points(k):
        a, b = k; r = route[k]; ra = ENDS[(k, a)][0][0]; rb = ENDS[(k, b)][0][0]
        if col_of[a] == col_of[b]:
            x0 = pos[a][0]; y1, y2 = port_y(a, 'L', ra, k), port_y(b, 'L', rb, k); tx = chan_x(col_of[a] - 1, k)
            return [(x0 - 8, y1), (tx, y1), (tx, y2), (x0 - 8, y2)]
        y = port_y(a, 'R', ra, k); pts = [(pos[a][0] + UW + 8, y)]
        for n, c in enumerate(r['chan']):
            tx = chan_x(c, k); ny = gap_y(*r['gaps'][n], k) if n < len(r['gaps']) else port_y(b, 'L', rb, k)
            pts += [(tx, y), (tx, ny)]; y = ny
        return pts + [(pos[b][0] - 8, y)]
    def stubs(k):
        """A line that meets a group on more than one layer forks at its last lane: one short branch to each further row."""
        a, b = k; r = route[k]; same = col_of[a] == col_of[b]; out = []
        txa = chan_x(col_of[a] - 1, k) if same else chan_x(r['chan'][0], k); txb = txa if same else chan_x(r['chan'][-1], k)
        for m, tx, side, xe in ((a, txa, 'L' if same else 'R', pos[a][0] - 8 if same else pos[a][0] + UW + 8), (b, txb, 'L', pos[b][0] - 8)):
            y0 = port_y(m, side, ENDS[(k, m)][0][0], k)
            for (rw, n, arr) in ENDS[(k, m)][1:]:
                ys = port_y(m, side, rw, k); out.append(([(tx, y0), (tx, ys), (xe, ys)], arr, m, rw))
        return out
    def crossings():
        segs = []
        for k in pairs:
            for pi, p in enumerate([points(k)] + [st[0] for st in stubs(k)]):
                for si, ((x1, y1), (x2, y2)) in enumerate(zip(p, p[1:])):
                    dot = p[-1] if si == len(p) - 2 else p[0] if (si == 0 and pi == 0) else None       # the dot this stretch ends in, if it is the last stretch before one
                    if abs(x1 - x2) > .01 or abs(y1 - y2) > .01: segs.append((k, min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2), abs(y1 - y2) < .01, dot))
        n = 0; over = 0
        for i in range(len(segs)):
            k1, ax, ay, bx, by, h1, d1 = segs[i]
            for j in range(i + 1, len(segs)):
                k2, cx, cy, dx, dy, h2, d2 = segs[j]
                if k1 == k2: continue
                if d1 is not None and d1 == d2: continue
                if h1 != h2:
                    hx1, hy, hx2 = (ax, ay, bx) if h1 else (cx, cy, dx); vx, vy1, vy2 = (cx, cy, dy) if h1 else (ax, ay, by)
                    if hx1 < vx < hx2 and vy1 < hy < vy2: n += 1
                elif h1 and abs(ay - cy) < 3 and min(bx, dx) - max(ax, cx) > 1: over += 1
                elif not h1 and abs(ax - cx) < 3 and min(by, dy) - max(ay, cy) > 1: over += 1
        return n + 50 * over, n, over
    for key in order:                                   # a sensible start: lanes in the order of where their lines come from
        order[key].sort(key=lambda k: (ctr(k[0]) + ctr(k[1]), k))
    best = crossings(); improved = True; sweeps = 0
    while improved and sweeps < 12:
        improved = False; sweeps += 1
        for key, ks in order.items():
            for i in range(len(ks) - 1):
                ks[i], ks[i + 1] = ks[i + 1], ks[i]; c = crossings()
                if c[0] < best[0]: best = c; improved = True
                else: ks[i], ks[i + 1] = ks[i + 1], ks[i]
            for i in range(len(ks)):                    # and try moving one lane to either end
                for to in (0, len(ks) - 1):
                    if i == to: continue
                    k_ = ks.pop(i); ks.insert(to, k_); c = crossings()
                    if c[0] < best[0]: best = c; improved = True
                    else: ks.remove(k_); ks.insert(i, k_)
    N_CROSS, N_OVER = best[1], best[2]
    return dict(locals())

import itertools
perms = [dict(zip(sorted(cols), combo)) for combo in itertools.product(*[list(itertools.permutations(cols[c])) for c in sorted(cols)])]
sol = min((solve(pm, {}) for pm in perms), key=lambda ns: ns['best'][0])                 # which order of each column crosses least
sel = {}; better = True; rounds = 0
while better and rounds < 3:                        # then, for each line that skips a column, which row through it crosses least
    better = False; rounds += 1
    for (a_, b_), r_ in list(sol['route'].items()):
        for (c_, g_) in r_['gaps']:
            for alt in range(len(sol['cols'][c_]) + 1):
                if alt == g_: continue
                trial = solve(sol['cols'], {**sel, (a_, b_, c_): alt})
                if trial['best'][0] < sol['best'][0]: sol = trial; sel[(a_, b_, c_)] = alt; better = True; break
for name in ('cols', 'pos', 'colx', 'tall', 'route', 'in_chan', 'in_gap', 'chan_w', 'space', 'top_pad', 'bot_pad', 'ya', 'yb', 'Wd', 'Ht', 'idx', 'order', 'SW', 'sides',
             'points', 'stubs', 'port_y', 'chan_x', 'gap_y', 'crossings', 'RIS', 'N_CROSS', 'N_OVER', 'TOP', 'ctr', 'below'):
    if name in sol: globals()[name] = sol[name]

# ---- what crosses each box's edge from outside the code, by the layer it meets (wiring.json: arrives_in, reach)
INX = {k: 10 + 8 * i for i, (k, _) in enumerate(KIND)}       # each kind of way in comes down its own rail, in the same place on every box
GLYPH = {'operator': '■', 'request': '●', 'schedule': '▲'}
N_LOST = 0; N_NOREACH = []
def in_mark(kind, cx, cy, open_=False, host=''):
    c = 'im q' if open_ else 'im ' + host
    if kind == 'operator': return f'<rect class="{c}" x="{cx - 3:.1f}" y="{cy - 3:.1f}" width="6" height="6"/>'
    if kind == 'request': return f'<circle class="{c}" cx="{cx:.1f}" cy="{cy:.1f}" r="3.3"/>'
    return f'<path class="{c}" d="M{cx:.1f} {cy - 3.8:.1f}L{cx + 3.8:.1f} {cy + 2.9:.1f}L{cx - 3.8:.1f} {cy + 2.9:.1f}Z"/>'
def unit(m):
    global N_LOST
    x, y = pos[m]; bh = BH[m]; by = y + bh; g = [f'<g class="unit door" data-d="{idx[m]}" data-own="{idx[m]}">']
    g.append(f'<rect class="mod" x="{x}" y="{y}" width="{UW}" height="{bh}" rx="10"/><g class="go" data-go="module-{m}"><title>Open {esc(m)}: its layers, what its classes do, and the calls between them</title><text class="h" x="{x + 36}" y="{y + 20}">{esc(m)}</text></g>')
    for (n, cnt, share) in ROWS[m]:
        cy = y + row_y(m, n); label = rowname(m, n); track = 38
        bar = '' if len(label) > 14 else f'<rect class="trk" x="{x + 122}" y="{cy - 4:.0f}" width="{track}" height="8" rx="2"/><rect x="{x + 122}" y="{cy - 4:.0f}" width="{max(track * share, 2):.1f}" height="8" rx="2"/>'      # a long file name takes the bar's place
        g.append(f'<g class="lay {LCSS.get(n, "ad")}"><title>{esc(m)} · {esc(label)}: {cnt} class{"es" if cnt != 1 else ""}, {share:.0%} of the project</title>'
                 f'<text class="lt" x="{x + 36}" y="{cy + 4:.0f}">{esc(label)}</text>{bar}</g>')
    name = lambda r: rowname(m, r) if r else 'not traced to a layer'
    # ways in: one rail per kind from the top edge, a mark on every layer where a way in of that kind first arrives
    w = ways.get(m, {}); arr = collections.defaultdict(collections.Counter); harr = collections.defaultdict(collections.Counter); lost = collections.Counter(); hn = HOSTN.get(m, {})
    for wy in W[m]['ways']:
        ls = [l for l in wy.get('arrives_in', {}) if l != '?']
        if not ls: lost[wy['kind']] += 1
        for r in {row_or_top(m, l) for l in ls}:
            arr[wy['kind']][r] += 1; harr[wy['kind']][r] += FRAME in wy.get('written_in', {})
    N_LOST += sum(lost.values())
    if w:
        lt = ('; ' + ', '.join(f'{c} {LONG[dict(KIND)[k]]}{"s" if c > 1 else ""}' for k, c in lost.items()) + ' could not be followed to a layer') if lost else ''
        t = ' <tspan class="sep">·</tspan> '.join(f'<tspan class="gl">{GLYPH[k]}</tspan> {w[k]} {n}' for k, n in KIND if w.get(k))
        own = sum(w.values()) - sum(hn.values())            # ways in that are not written in the host: they come from outside the program
        arrow = f'<path class="ln" d="M{x + 36} {y - 20}V{y - 5}" marker-end="url(#ah)"/>' if own else ''
        g.append(f'<g><title>{esc(m)}: ways in{esc(lt)}</title>{arrow}<rect class="bar" x="{x + 5}" y="{y - 3}" width="{36 if own else 26}" height="6"/><text class="s" x="{x + 48}" y="{y - 9}">{t}</text></g>')
    for k, nm in KIND:
        if not arr[k] and not lost[k]: continue
        cx = x + INX[k]; ys = {r: y + row_y(m, r) for r in arr[k]}
        allh = hn.get(k, 0) == w.get(k, 0) and hn.get(k, 0) > 0
        g.append(f'<path class="rail{" h" if allh else ""}" d="M{cx} {y + 3}V{max(list(ys.values()) + [y + 15]):.1f}"/>')
        if lost[k]: g.append(f'<g><title>{esc(m)}: {lost[k]} {LONG[nm]}{"s" if lost[k] > 1 else ""} could not be followed to a layer</title>{in_mark(k, cx, y + 15, True)}</g>')
        for r, c in sorted(arr[k].items(), key=lambda kv: ys[kv[0]]):
            hc = harr[k][r]; hcls = 'h' if hc == c else 'hm' if hc else ''
            via = f' ({hc} of them written in {FRAME})' if 0 < hc < c else f' (written in {FRAME})' if hc else ''
            g.append(f'<g><title>{esc(m)} · {esc(name(r))}: {c} {LONG[nm]}{"s" if c > 1 else ""} arrive{"" if c > 1 else "s"} here first{esc(via)}</title>{in_mark(k, cx, ys[r], host=hcls)}</g>')
    # stored data and other programs: one rail per schema or program, out through the bottom edge, a mark on every layer whose own classes touch it
    reach = W[m].get('reach', []); stores = list(owns.get(m, [])); progs = sorted(outside.get(m, []), key=lambda n: (len(n), n))
    tgt = {}                                            # column -> (x of its top, y of its top)
    for i, s_ in enumerate(stores):
        cx = x + UW - 22 - 62 * i; tgt[('schema', s_)] = (cx, by + 20)
        g.append(f'<g class="exit schema"><ellipse cx="{cx}" cy="{by + 48}" rx="20" ry="6"/><rect x="{cx - 20}" y="{by + 26}" width="40" height="22" stroke="none"/><path d="M{cx - 20} {by + 26}V{by + 48}M{cx + 20} {by + 26}V{by + 48}" fill="none"/><ellipse cx="{cx}" cy="{by + 26}" rx="20" ry="6"/></g>'
                 f'<text class="s" x="{cx}" y="{by + 70}" text-anchor="middle">{esc(s_)}</text>')
    right = None
    for i, n in enumerate(progs):
        wd = len(n) * 6.2 + 14; ox = x + 2 if right is None else max(x + 2, right + 16 - wd); right = ox + wd; oy = by + 20 + 24 * i
        tgt[('outside', n)] = (right - 10, oy)
        g.append(f'<rect class="prog" x="{ox:.0f}" y="{oy}" width="{wd:.0f}" height="20" rx="6"/><text class="s" style="fill:var(--fg)" x="{ox + wd / 2:.0f}" y="{oy + 14}" text-anchor="middle">{esc(n)}</text>')
    cols = [('schema', s_) for s_ in stores] + [('outside', n) for n in reversed(progs)]         # right to left
    rails = []
    for j, key in enumerate(cols):
        rx = x + UW - 22 - 11 * j; rows = {}
        for r in reach:
            if r['to'] == key[0] and (r.get('schema') if key[0] == 'schema' else r.get('name')) == key[1]:
                e = rows.setdefault(row_or_top(m, r['layer']), {'write': False, 'classes': []}); e['write'] |= bool(r.get('write')); e['classes'] += r['classes']
        rails.append((rx, key, rows))
    lvl = 0
    for rx, key, rows in sorted(rails):                 # left to right: the leftmost rail turns first, so no two cross under the box
        tx, ty = tgt[key]; what = f'the {key[1]} schema' if key[0] == 'schema' else key[1]
        if not rows:                                    # owned or reached, but no class of this project was found touching it
            N_NOREACH.append(f'{m}: {key[1]}'); g.append(f'<path class="ln un" d="M{tx:.1f} {by + 3}V{ty}"/>'); continue
        ys = {r: y + row_y(m, r) for r in rows}
        d = f'M{rx:.1f} {min(ys.values()):.1f}V{by + 5 + 4 * lvl}H{tx:.1f}V{ty}' if abs(rx - tx) > .5 else f'M{rx:.1f} {min(ys.values()):.1f}V{ty}'
        lvl += abs(rx - tx) > .5
        g.append(f'<path class="rail" d="{d}"/><rect class="bar" x="{rx - 4:.1f}" y="{by - 2.5}" width="8" height="5"/>')
        for r, e in rows.items():
            cs = sorted(set(e['classes'])); tip = f'{m} · {name(r)}: {len(cs)} class{"es" if len(cs) != 1 else ""} here ' + (('write' if e['write'] else 'only read') if key[0] == 'schema' else 'call') + f' {what} ({", ".join(cs[:4])}{", ..." if len(cs) > 4 else ""})'
            mk = (f'<circle class="om {"w" if e["write"] else "r"}" cx="{rx:.1f}" cy="{ys[r]:.1f}" r="3.3"/>' if key[0] == 'schema' else f'<rect class="om p" x="{rx - 3:.1f}" y="{ys[r] - 3:.1f}" width="6" height="6" rx="1.5"/>')
            g.append(f'<g><title>{esc(tip)}</title>{mk}</g>')
    g.append('</g>'); return ''.join(g)

o = [f'<svg viewBox="0 0 {Wd} {Ht}" width="100%" role="img"><title>The whole codebase</title><desc>Every group with its layers, ways in, schemas and other programs, and one line for each pair of groups that use each other.</desc>']
o.append('<defs><marker id="at" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse" markerUnits="userSpaceOnUse"><path d="M1 1L8 5L1 9" fill="none" stroke="context-stroke" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></marker>'
         '<marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>')
all_doors = [d for w in W.values() for d in w['doors']]; n_host = sum(1 for d in all_doors if d['held_by'] == FRAME)
fw = ways.get(FRAME, {}); ft = ', '.join(f"{fw[k]} {LONG[n]}{'s' if fw[k] > 1 else ''}" for k, n in KIND if fw.get(k))
def rounded(p, r=7):
    d = f'M{p[0][0]:.0f} {p[0][1]:.0f}'
    for i in range(1, len(p) - 1):
        (x0, y0), (x1, y1), (x2, y2) = p[i - 1], p[i], p[i + 1]
        l1 = abs(x1 - x0) + abs(y1 - y0); l2 = abs(x2 - x1) + abs(y2 - y1); rr = min(r, l1 / 2, l2 / 2)
        if rr < 1: d += f'L{x1:.0f} {y1:.0f}'; continue
        ux, uy = (x1 - x0) / l1, (y1 - y0) / l1; vx, vy = (x2 - x1) / l2, (y2 - y1) / l2
        d += f'L{x1 - ux * rr:.1f} {y1 - uy * rr:.1f}Q{x1:.1f} {y1:.1f} {x1 + vx * rr:.1f} {y1 + vy * rr:.1f}'
    return d + f'L{p[-1][0]:.0f} {p[-1][1]:.0f}'
HT = collections.Counter(); [HT.update(c) for c in HOSTN.values()]
held = ', '.join(f"{HT[k]} {LONG[n]}{'s' if HT[k] > 1 else ''}" for k, n in KIND if HT.get(k))
# one line down from the host for each group it reaches, in its own lane beside the group's column; the top group's lane is nearest the boxes
TX = {}
for c in sorted(cols):
    for j, m in enumerate([m for m in cols[c] if hosted(m)]): TX[m] = colx[c] - 22 - PITCH * j
# inside the host: one link for each pair of groups it joins. Short links sit lowest, so a link's ends never cut through another link.
LV = {}; placed = []
for k in sorted(VIA, key=lambda k: (abs(TX[k[0]] - TX[k[1]]), k)):
    lo, hi = sorted((TX[k[0]], TX[k[1]])); lv = 0
    while any(l == lv and not (hi <= a_ or lo >= b_) for a_, b_, l in placed): lv += 1
    LV[k] = lv; placed.append((lo, hi, lv))
NLV = max(LV.values()) + 1 if LV else 0
BAND = 70 + (10 + 8 * NLV if NLV else 0)            # the bottom edge of the host layer
_dy = BAND - 70                                     # everything below moves down by what the links need
for _m in pos: pos[_m] = (pos[_m][0], pos[_m][1] + _dy)
ya += _dy; yb += _dy; TOP += _dy
o[0] = o[0].replace(f'viewBox="0 0 {Wd} {Ht}"', f'viewBox="0 0 {Wd} {Ht + _dy}"'); Ht += _dy
o.append(f'<rect class="frame" x="{X0 - 14}" y="24" width="{Wd - 2 * X0 + 28}" height="{BAND - 24}" rx="10"/><text class="t" x="{X0}" y="43"><tspan style="font-weight:500">{esc(FRAME)}</tspan> is the program that is started. It loads every group below.</text>'
         f'<text class="s" x="{X0}" y="61">Blue is {esc(FRAME)}. It holds {held} for the groups, and the connecting piece for {n_host} of the {len(all_doors)} doors between them: those calls go up to {esc(FRAME)} and down again.' + (f' Its own: {ft}.' if ft else '') + '</text>')
DOTS = {}; hostlines = []
for k, n in VIA.items():
    a, b = k; xa, xb = TX[a], TX[b]; yl = BAND - 7 - 8 * LV[k]; ab, ba = doors_of(a, b, True), doors_of(b, a, True)
    tip = ' '.join(f'{x} asks {y} through {len(ds)} door{"s" if len(ds) != 1 else ""} ({", ".join(sorted(d["port"] for d in ds)[:6])}{", ..." if len(ds) > 6 else ""}).' for x, y, ds in ((a, b, ab), (b, a, ba)) if ds) \
          + f' The connecting piece is in {FRAME}: the call goes up to {FRAME} and down again. Click to open the two.'
    d = rounded([(xa, BAND), (xa, yl), (xb, yl), (xb, BAND)], 5)
    mk = (' marker-end="url(#at)"' if ab else '') + (' marker-start="url(#at)"' if ba else '')
    hostlines.append(f'<g class="pairline" data-pair="{a}-{b}" data-d="{idx[a]} {idx[b]}"><title>{esc(tip)}</title><path class="hitl" d="{d}"/><path class="ha" style="stroke-width:{1 + n * .3:.1f}" d="{d}"{mk}/></g>')
def tap(m, rx):
    x, y = pos[m]; hn = HOSTN[m]; xs = [x + INX[k] for k, _ in KIND if hn.get(k)]
    tip = f"{FRAME} holds " + ', '.join(f"{hn[k]} {LONG[n]}{'s' if hn[k] > 1 else ''}" for k, n in KIND if hn.get(k)) + f" that belong to {m}: they are written in {FRAME}, and {FRAME} calls into {m}."
    d = f'M{rx:.1f} {y - 12}H{max(xs)}' + ''.join(f'M{xx} {y - 12}V{y - 5}' for xx in xs)
    return f'<g class="hostline" data-d="{idx[m]}"><title>{esc(tip)}</title><path class="hl" d="{d}"/>' + ''.join(f'<path class="hl" d="M{xx} {y - 9}V{y - 5}" marker-end="url(#ah)"/>' for xx in xs) + '</g>'
for m, tx in TX.items():
    x, y = pos[m]; ys = [y - 12] if sum(HOSTN.get(m, {}).values()) else []; g = []
    if ys: g.append(tap(m, tx))
    for r, (n, lands, leaves) in HEND.get(m, {}).items():
        ry = y + row_y(m, r); ys.append(ry)
        what = ' and '.join(w_ for w_, on in ((f'calls from other groups land here through {FRAME}', lands), (f'calls to other groups leave here through {FRAME}', leaves)) if on)
        g.append(f'<g><title>{esc(m)} · {esc(rowname(m, r) if r else "not traced to a layer")}: {esc(what)} ({n} door{"s" if n != 1 else ""})</title><path class="hl" style="stroke-width:{1.2 + n * .12:.1f}" d="M{tx:.1f} {ry:.1f}H{x - (9 if lands else 5)}"' + (' marker-end="url(#at)"' if lands else '') + '/></g>')
        e = DOTS.setdefault((m, r, x, ry), {'held': 0, 'doors': 0, 'with': [], 'lands': False, 'host': 0}); e['doors'] += n; e['held'] += n; e['host'] = n; e['lands'] |= lands
    hostlines.append(f'<path class="hl" style="stroke-width:1.8" d="M{tx:.1f} {BAND}V{max(ys):.1f}"/>' + ''.join(g))
am = [m for m in alone if hosted(m)]
if am:                                              # groups in the bottom row: down the left edge, along above that row, and in
    rx = X0 - 10; yy = ya - 34
    hostlines.append(f'<path class="hl" d="M{rx} {BAND}V{yy}H{max(pos[m][0] for m in am) - 22}"/>' + ''.join(f'<path class="hl" d="M{pos[m][0] - 22} {yy}V{pos[m][1] - 12}"/>' + tap(m, pos[m][0] - 22) for m in am))
o.extend(hostlines)
if alone: o.append(f'<text class="s" x="{X0}" y="{ya - 48}">Groups that use no other group and are used by none</text>')

doorbars = []
for (a, b), n in sorted(pairs.items(), key=lambda kv: -kv[1]):
    k = (a, b); sw = SW[k]; fwd, back = (a, b) in directed, (b, a) in directed; same = col_of[a] == col_of[b]
    ds = both(k, False); nd = lambda x, y: len(doors_of(x, y, False)); holders = sorted({d['held_by'] for d in ds})
    tip = (f'{a} and {b}, joined without {FRAME}: ' + ' '.join(f'{x} asks {y} through {nd(x, y)} door{"s" if nd(x, y) != 1 else ""}.' for x, y in ((a, b), (b, a)) if nd(x, y))
           + f' The connecting piece is in {", ".join(holders)}.' + (f' {VIA[k]} more door{"s" if VIA[k] != 1 else ""} between the two go through {FRAME} (blue).' if k in VIA else '') + ' Click to open the two.')
    p = points(k); d = rounded(p); ea, eb = ENDS[(k, a)], ENDS[(k, b)]; sts = stubs(k)
    lands = ' '.join(f'On {m} the calls land on ' + ', '.join(f'{rowname(m, r) if r else "a layer that could not be traced"} ({c})' for r, c, arr in ENDS[(k, m)] if arr) + '.' for m in (a, b) if any(arr for _, _, arr in ENDS[(k, m)]))
    tip = tip.replace(' Click to open', ' ' + lands + ' Click to open')
    mk = (' marker-end="url(#at)"' if eb[0][2] else '') + (' marker-start="url(#at)"' if ea[0][2] else '')
    extra = ''.join(f'<path class="tr" style="stroke-width:{sw:.1f}" d="{rounded(sp)}"' + (' marker-end="url(#at)"' if arr else '') + '/>' for sp, arr, _, _ in sts)
    o.append(f'<g class="pairline" data-pair="{a}-{b}" data-d="{idx[a]} {idx[b]}"><title>{esc(tip)}</title><path class="hitl" d="{d}"/><path class="tr" style="stroke-width:{sw:.1f}" d="{d}"{mk}/>{extra}</g>')
    edge = {a: pos[a][0] if same else pos[a][0] + UW, b: pos[b][0]}
    for m, row, by, arr in [(a, ea[0][0], p[0][1], ea[0][2]), (b, eb[0][0], p[-1][1], eb[0][2])] + [(m, rw, sp[-1][1], arr) for sp, arr, m, rw in sts]:
        e = DOTS.setdefault((m, row, edge[m], by), {'held': 0, 'doors': 0, 'with': [], 'lands': False, 'host': 0})
        for dd in ds:                                   # the doors of this pair that touch this layer of this group
            here = (dd['from'] == m and row_or_top(m, dd['declared_in']) == row) or (dd['from'] != m and row in [row_or_top(m, ly) if ly else None for ly in (dd['lands_in'] or [None])])
            if here: e['doors'] += 1; e['held'] += dd['held_by'] == FRAME
        e['with'].append(b if m == a else a); e['lands'] |= arr
for (m, row, bx, by), e in sorted(DOTS.items(), key=lambda kv: str(kv[0])):
    f = e['held'] / max(1, e['doors']); R = 5; others = sorted(set(e['with']))
    tip = (f"{m} · {rowname(m, row) if row else 'not traced to a layer'}: " + ' '.join(t_ for t_ in ((f"the line{'s' if len(others) != 1 else ''} to {', '.join(others)} meet here, {e['doors'] - e['host']} door{'s' if e['doors'] - e['host'] != 1 else ''}." if others else ''),
           (f"{e['host']} door{'s' if e['host'] != 1 else ''} here go through {FRAME} (blue)." if e['host'] else '')) if t_)
           + (' Calls from other groups land on this layer.' if e['lands'] else ' Calls leave from this layer; none land on it.'))
    wedge = ''
    if f >= .999: wedge = f'<circle class="hb" cx="{bx:.1f}" cy="{by:.1f}" r="{R}"/>'
    elif f > .001:
        ang = 2 * math.pi * f; ex, ey = bx + R * math.sin(ang), by - R * math.cos(ang)
        wedge = f'<path class="hb" d="M{bx:.1f} {by:.1f}L{bx:.1f} {by - R:.1f}A{R} {R} 0 {1 if f > .5 else 0} 1 {ex:.2f} {ey:.2f}Z"/>'
    if row is None: wedge = ''
    doorbars.append(f'<g class="dot" data-d="{" ".join(str(idx[x]) for x in [m] + others)}"><title>{esc(tip)}</title><circle class="{"bar" if row is not None else "bar q"}" cx="{bx:.1f}" cy="{by:.1f}" r="{R if row is not None else R - .8}"/>{wedge}</g>')
for m in pos: o.append(unit(m))
o.extend(doorbars)
if SHARED:
    for i, m in enumerate(SHARED):
        w = ways.get(m, {}); t = ', '.join(f"{w[k]} {LONG[n]}{'s' if w[k] > 1 else ''}" for k, n in KIND if w.get(k)); users = sorted(direct[m] - {m})
        o.append(f'<rect class="base" x="{X0 - 14}" y="{yb + i * 40}" width="{Wd - 2 * X0 + 28}" height="32" rx="10"/><text class="t" x="{X0}" y="{yb + i * 40 + 21}"><tspan style="font-weight:500">{esc(m)}</tspan>: '
                 f'{sum(size[m].values())} classes of shared code that {esc(", ".join(users))} use directly, with no door.' + (f' It has {t} of its own.' if t else '') + '</text>')
o.append('</svg>')

# ---- balancing: the parts must add up to what the whole showed from outside
tw = collections.Counter(); [tw.update(v) for v in ways.values()]
n_ways = sum(tw.values()); n_trig = len(CX['triggers']); n_out = sum(len(v) for v in outside.values()); n_sch = sum(len(v) for v in owns.values())
assert n_ways == n_trig, (n_ways, n_trig)
assert all(m in pos for m in owns), [m for m in owns if m not in pos]
assert {frozenset(k) for k in ALLPAIRS} == {frozenset(k) for k in directed if k[0] in col_of and k[1] in col_of}, 'a pair with a door is missing'
assert sum(pairs.values()) + sum(VIA.values()) == len(all_doors) and set(pairs) | set(VIA) == set(ALLPAIRS), 'a door is on neither a line between boxes nor a link in the host'
assert all(m in pos or m == FRAME or m in SHARED for m in W), 'a project is missing from the picture'
keys = ''.join(f'<span class="key {c}"></span> {esc(n)} ' for n, c in LCSS.items())
NOTE_IO = (f'{N_LOST} of the {n_ways} ways in could not be followed to a layer: an open shape on the name row. ' if N_LOST else '') + (('A dotted stem means no class was found that touches it: ' + ', '.join(N_NOREACH) + '.') if N_NOREACH else '')
note = (f'<p class="note"><b>Adds up.</b> {n_ways} ways in on the groups = {n_trig} ways in to the whole system '
        f'({tw["operator"]} typed commands, {tw["request"]} web paths, {tw["schedule"]} timers). {n_out} other programs, each under the one group that reaches it. '
        f'{n_sch} schemas, each under the group that owns it. {len(all_doors)} doors between groups = {sum(pairs.values())} on the {len(pairs)} gray lines between boxes + {sum(VIA.values())} on the {len(VIA)} blue links inside {esc(FRAME)}; {len(ALLPAIRS)} pairs of groups are joined one way or the other. Every project is on the picture. Lines join only where they run into the same dot' + ('' if not N_OVER else f', and share a lane in {N_OVER} other places') + f'; gray lines cross each other in {N_CROSS} places. Where a blue line crosses a gray one is not counted.</p>'
        f'<p class="note"><b>Inside a box:</b> one row per layer of the project, which is the first folder under it, named as the folder is named; the bar is its share of the project\'s classes. A file that sits directly in the project folder gets a row under its own file name when something connects to it. {keys}<span class="key ad"></span> a layer only that project has. '
        'A layer sits higher the more ways in arrive in it, lower the more it touches stored data and other programs, and above the layers it calls.</p>'
        '<p class="note"><b>Around a box:</b> above, its ways in. Beneath, a cylinder is a schema it owns and a dashed chip is another program it reaches, named as the code names its client.</p>'
        '<p class="note"><b>Which layer each one meets:</b> down the left of a box, a shape sits on every layer where a way in first arrives: <span class="gk">\u25A0</span> typed command, <span class="gk">\u25CF</span> web path, <span class="gk">\u25B2</span> timer. '
        'Down the right, each schema and each other program has its own thin line out through the bottom edge, with a mark on every layer whose own classes touch it: a filled circle writes, an open circle only reads, a small square calls the other program. An open dot or open shape on the name row means the layer could not be traced. '
        f'Blue means {esc(FRAME)}: a blue line into the top of a box carries the ways in that are written in {esc(FRAME)} and not in the group, and their shapes are blue (a blue ring when only some of them are). The gray arrow is for ways in that reach the group from outside the program. '
        'Layers run top to bottom in the order work passes, so a way in that stops at the top row and a store reached only from the bottom row make the shortest lines. ' + NOTE_IO + '</p>'
        f'<p class="note"><b>Between boxes:</b> a door between two groups has a connecting piece, and that piece lives either in one of the groups or in {esc(FRAME)}. '
        f'<b>Gray line:</b> the piece lives in a group, so the call goes from one box to the other ({sum(pairs.values())} doors, {len(pairs)} lines). '
        f'<b>Blue:</b> the piece lives in {esc(FRAME)}, so the call goes up one group\'s blue line, across a link inside {esc(FRAME)}, and down the other group\'s blue line ({sum(VIA.values())} doors, {len(VIA)} links). '
        'Each layer has one dot per side where everything that connects to it meets the box: a line leaves from the layer where the door is declared, and an arrowhead means calls land on that layer. Thicker means more doors. '
        'A group sits to the left of the groups it uses. '
        '<b>Click a gray line or a blue link to open the two groups it joins. Click a group\'s name to open it.</b></p>')
sections = []; failed = []
for (a, b) in ALLPAIRS:
    try:
        k = len(sections); svg = PV.draw(W, a, b).replace('id="ah"', f'id="ah{k}"').replace('url(#ah)', f'url(#ah{k})')   # an arrowhead defined in a hidden section would not draw
        sections.append(f'<section class="pair" id="pair-{a}-{b}" hidden><p class="back"><a href="#" data-back="1">&larr; The whole codebase</a></p><h2>{esc(a)} and {esc(b)}</h2>{svg}{PV.NOTE}</section>')
    except Exception as ex: failed.append((a, b, repr(ex)[:90]))
css = WV.PAGE.split('<style>')[1].split('</style>')[0] + PV.EXTRA.replace('<style>', '').replace('</style>', '') + """
:root{--ho:#185FA5;--hof:#E6F1FB}@media (prefers-color-scheme:dark){:root{--ho:#85B7EB;--hof:#0C447C}}
.frame{fill:var(--hof);stroke:var(--ho);stroke-width:.8}.base{fill:var(--mod);stroke:var(--ads);stroke-width:.8}.hb{fill:var(--ho)}
.tr{fill:none;stroke:var(--ln);opacity:.8;stroke-linecap:round;stroke-linejoin:round}.hitl{fill:none;stroke:transparent;stroke-width:10}.pairline{cursor:pointer}.pairline:hover .tr{stroke:var(--ucs);opacity:1}
svg.pick .pairline.on .tr{opacity:.95}.unit{cursor:default}.gk{font-size:10px}.rail{fill:none;stroke:var(--ln);stroke-width:1}.rail.h{stroke:var(--ho)}.hl{fill:none;stroke:var(--ho);stroke-width:1.5;stroke-linejoin:round}.ha{fill:none;stroke:var(--ho);opacity:.9;stroke-linecap:round;stroke-linejoin:round}.pairline:hover .ha{stroke:var(--ucs);opacity:1}.im.h{fill:var(--ho)}.im.hm{fill:var(--fg);stroke:var(--ho);stroke-width:1.6}.im{fill:var(--fg)}.im.q{fill:var(--mod);stroke:var(--fg);stroke-width:1.1}.bar.q{fill:var(--mod);stroke:var(--fg);stroke-width:1.6}.om{stroke:var(--rps);stroke-width:1.2}.om.w{fill:var(--rps)}.om.r{fill:var(--mod)}.om.p{fill:var(--mod);stroke:var(--ads)}.gl{font-size:8.5px;fill:var(--fg)}.sep{fill:var(--bd)}.lt{font-size:11.5px;fill:var(--fg)}.lay rect{stroke:none}.lay .trk{fill:var(--bd);opacity:.45}
.lay.uc rect:not(.trk){fill:var(--ucs)}.lay.en rect:not(.trk){fill:var(--ens)}.lay.rp rect:not(.trk){fill:var(--rps)}.lay.ru rect:not(.trk){fill:var(--rus)}.lay.ad rect:not(.trk){fill:var(--ads)}
.key{display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 3px 0 8px}.key.uc{background:var(--ucs)}.key.en{background:var(--ens)}.key.rp{background:var(--rps)}.key.ru{background:var(--rus)}.key.ad{background:var(--ads)}
.note b{color:var(--fg);font-weight:500}.back{max-width:1100px;margin:0 auto 4px;font-size:13px}.back a{color:var(--ucs);text-decoration:none}"""
js = """document.querySelectorAll('svg').forEach(svg=>{svg.querySelectorAll('.door').forEach(g=>{const d=g.dataset.own;
g.addEventListener('mouseenter',()=>{svg.classList.add('pick');svg.querySelectorAll('[data-d]').forEach(e=>e.classList.toggle('on',e.dataset.d.split(' ').includes(d)))});
g.addEventListener('mouseleave',()=>svg.classList.remove('pick'))})});
const sys=document.getElementById('sys');function show(id){document.querySelectorAll('section.pair').forEach(s=>s.hidden=s.id!==id);sys.hidden=!!id&&!!document.getElementById(id);window.scrollTo(0,0)}
document.querySelectorAll('.pairline').forEach(g=>g.addEventListener('click',()=>{location.hash='pair-'+g.dataset.pair}));
document.querySelectorAll('[data-go]').forEach(g=>g.addEventListener('click',e=>{e.stopPropagation();location.hash=g.dataset.go}));
document.querySelectorAll('[data-back]').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();location.hash=''}));
window.addEventListener('hashchange',()=>show(location.hash.slice(1)));show(location.hash.slice(1));"""
import module_view as MV
pid = lambda a, b: 'pair-' + '-'.join(next(k for k in ALLPAIRS if set(k) == {a, b}))
mods_ok = []
for m in pos:
    try:
        svg, mnote = MV.draw(m, ROWS[m], rowname, pid, FRAME, f'mv{idx[m]}', LCSS)
        wk = MV.draw_work(m, ROWS[m], rowname, FRAME, pid, f'wk{idx[m]}', LCSS)
        tabs = ('<div class="mvtabs"><button data-v="work">How it works</button><button data-v="classes">Classes</button></div>'
                f'<div data-view="work">{wk}{MV.WORK_NOTE}</div><div data-view="classes" hidden>{svg}{mnote}</div>') if wk else f'{svg}{mnote}'
        sections.append(f'<section class="pair" id="module-{m}" hidden><p class="back"><a href="#" data-back="1">&larr; The whole codebase</a></p><h2>{esc(m)}, opened</h2>{tabs}</section>'); mods_ok.append(m)
    except Exception as ex: failed.append((m, repr(ex)))
css += MV.CSS
js += MV.JS
page = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>The whole codebase</title><style>{css}</style></head><body><section id="sys">' + '\n'.join(o) + note + '</section>' + '\n'.join(sections) + f'<script>{js}</script></body></html>'
open('map/view/system.html', 'w').write(page)
print('map/view/system.html', {'ways': n_ways, 'outside': n_out, 'schemas': n_sch, 'lines between boxes': len(pairs), 'links in host': len(VIA), 'pair pictures': len(sections), 'failed': failed, 'crossings': N_CROSS, 'overlaps': N_OVER, 'shared': SHARED, 'alone': alone,
                               'doors held by frame': f'{n_host}/{len(all_doors)}', 'layer colours': LCSS})
for m in ('Billing', 'Comms', 'Qbo', 'Ion'): print(' ', m, [(n, c) for n, c, _ in ROWS[m]])
