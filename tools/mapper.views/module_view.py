#!/usr/bin/env python3
"""One group opened: every class of it, inside the layer it sits in, marked by what it does. Drawn from the facts.

  row         a layer of the project: the first folder under it, in the order of the whole-codebase picture
  chip        one class. Its fill says what it does (FUNCTIONS below): the function is read off its kind
              (map/derived/kinds.jsonl, decided by rules over the facts; each class carries the rule that settled it).
              Classes that only carry values (data) are small tiles with no name, so they take little room; point at
              one for its name. Within a row, chips are sorted by function in the order work usually passes, then name.
  wire        one class calls another (a call the compiler resolved to a member of that class; a call through an
              interface goes to the interface). All wires are drawn when there are few; pointing at a class always
              shows its own: what it calls and what calls it, and nothing else.
  shapes      in a chip: ways in that first arrive in that class (wiring.json arrives_at)
  left        other groups that call in, with a line to every class a call lands in (lands_at)
  right       other groups this one calls, with a line from the interface it calls through
  marks       at a chip's right end: the class touches stored data (filled circle writes, open only reads) or another
              program (square). Beneath: every schema and program; pointing at one lights the classes that touch it.

The function of a class is the only thing chosen here (FUNCTIONS): which kinds fall under which. A proposal until ruled.
Used by system_view, which embeds one of these per group:  MV.draw(m, rows, rowname, pair_id, frame, prefix, lcss)
"""
import json, os, collections, html
R = os.getcwd()
esc = html.escape

FUNCTIONS = [
    ('entry',     'entry',     'Code a way in is written in. It receives a request and passes it on.',                          ['driving-adapter']),
    ('sequence',  'sequence',  'Runs the steps of one piece of work in order, by calling other classes. Decides little itself.', ['application-service']),
    ('logic',     'logic',     'Decides. The rules of the business, and the things those rules are about.',                     ['domain-service', 'aggregate-root', 'entity', 'mapper']),
    ('interface', 'interface', 'A promise with no code behind it: what can be asked, not how it is done.',                      ['port', 'repository']),
    ('access',    'access',    'Touches stored data or another program.',                                                       ['repository-implementation', 'adapter', 'query-handler', 'unit-of-work']),
    ('other',     'other',     'Setup code that connects the parts at start, and classes no rule could sort.',                  ['composition-root', 'utility', 'unclassified']),
    ('data',      'data',      'Carries values from one place to another and does nothing itself.',                             ['dto', 'read-model', 'command', 'value-object', 'enumeration', 'persistence-model', 'domain-event', 'exception', 'configuration']),
]
FKEY = {k: f[0] for f in FUNCTIONS for k in f[3]}
FIDX = {f[0]: i for i, f in enumerate(FUNCTIONS)}
FCSS = {'entry': 'f-en', 'sequence': 'f-sq', 'logic': 'f-lg', 'interface': 'f-if', 'access': 'f-ac', 'other': 'f-ot', 'data': 'f-da'}
KINDS = [('operator', 'typed command', '■'), ('request', 'web path', '●'), ('schedule', 'timer', '▲')]
ALL_WIRES_UNDER = 0                                 # draw every wire at the start when there are at most this many; the switch under the picture draws them all

_D = {}
def data():
    if _D: return _D
    E = {}
    for l in open(os.path.join(R, 'map/model/elements.jsonl')):
        e = json.loads(l)
        if e['level'] in ('type', 'member', 'entry'): E[e['id']] = e
    def top(i):
        e = E.get(i)
        while e and e['level'] != 'type': e = E.get(e.get('in_type') or e.get('parent') or '')
        while e and (e.get('parent') or '').startswith('type:'): e = E.get(e['parent'])
        return e['id'] if e else None
    K = {}
    for l in open(os.path.join(R, 'map/derived/kinds.jsonl')):
        k = json.loads(l); K[k['id']] = k
    calls = collections.Counter()
    for l in open(os.path.join(R, 'map/model/relations.jsonl')):
        r = json.loads(l)
        if r['type'] == 'calls' and r.get('sub') in (None, 'direct', 'domain'):
            a, b = top(r['src']), top(r['dst'])
            if a and b and a != b and E[a].get('module') == E[b].get('module'): calls[(a, b)] += 1
    _D.update(E=E, K=K, top=top, calls=calls, W=json.load(open(os.path.join(R, 'map/derived/wiring.json'))))
    return _D

CSS = """.mv .band{fill:var(--mod);stroke:var(--bd);stroke-width:.5}.mv .ch rect{stroke-width:1}.mv .ch text{font-size:10.5px;pointer-events:none}
.mv .f-en rect{fill:var(--ru);stroke:var(--rus)}.mv .f-sq rect{fill:var(--uc);stroke:var(--ucs)}.mv .f-lg rect{fill:var(--en);stroke:var(--ens)}
.mv .f-if rect{fill:var(--bg);stroke:var(--ucs);stroke-dasharray:3 2}.mv .f-ac rect{fill:var(--rp);stroke:var(--rps)}.mv .f-ot rect{fill:var(--ad);stroke:var(--ads)}
.mv .f-da rect{fill:var(--ln);stroke:none;opacity:.5}.mv .f-en text{fill:var(--rut)}.mv .f-sq text,.mv .f-if text{fill:var(--uct)}.mv .f-lg text{fill:var(--ent)}.mv .f-ac text{fill:var(--rpt)}.mv .f-ot text{fill:var(--adt)}
.mv .cw{fill:none;stroke:var(--ln);stroke-width:1;opacity:.5}.mv .cw.on{stroke:var(--fg);opacity:.95;stroke-width:1.5}.mv .cw.in{stroke:var(--co)}
.mv .ch{transition:opacity .1s}.mv.focus .ch:not(.lg){opacity:.15}.mv.focus .ch.hi{opacity:1}.mv.focus .cw{opacity:.05}.mv.focus .cw.on{opacity:.95}.mv.focus .dl,.mv.focus .sl{opacity:.1}.mv.focus .dl.on,.mv.focus .sl.on{opacity:1}
.mv .dl{fill:none;stroke:var(--ucs);stroke-width:1.4;opacity:.85}.mv .dl.h{stroke:var(--ho)}.mv .sl{fill:none;stroke:var(--rps);stroke-width:1.1;opacity:.6}.mv .sl.rd{stroke-dasharray:4 3}.mv .sl.p{stroke:var(--ads)}
.mv .chip rect{fill:var(--bg);stroke:var(--ucs);stroke-width:1}.mv .chip.h rect{stroke:var(--ho)}.go{cursor:pointer}.go:hover rect{fill:var(--uc)}.go:hover text.h{text-decoration:underline}
.mv .cs{font-size:10px;fill:var(--mu)}.mv .lt2{font-size:12.5px;font-weight:500}.mv .mk.w{fill:var(--rps)}.mv .mk.r{fill:var(--bg);stroke:var(--rps);stroke-width:1.2}.mv .mk.p{fill:var(--bg);stroke:var(--ads);stroke-width:1.2}
.mv .gw{fill:var(--fg);font-size:9px}.mv .gw.h{fill:var(--ho)}.mv .fo ellipse,.mv .fo rect,.mv .fo path{stroke:var(--co)}.mv .lg text{font-size:11px;fill:var(--fg)}
#mvtip{position:fixed;display:none;z-index:10;max-width:420px;white-space:pre-line;font-size:12px;line-height:1.4;background:var(--bg);color:var(--fg);border:1px solid var(--bd);border-radius:6px;padding:6px 8px;pointer-events:none;box-shadow:0 2px 8px rgba(0,0,0,.15)}table.fn{max-width:1100px;margin:8px auto;border-collapse:collapse;font-size:13px}table.fn td,table.fn th{text-align:left;vertical-align:top;padding:4px 10px 4px 0;border-top:1px solid var(--bd)}table.fn th{font-weight:500;border-top:none;color:var(--mu)}"""

JS = r"""
document.querySelectorAll('svg.mv').forEach(svg=>{
  const W=JSON.parse(svg.querySelector('script.mvdata').textContent); const NS='http://www.w3.org/2000/svg';
  const layer=svg.querySelector('g.wires'); const chips={}; svg.querySelectorAll('g.ch[data-i]').forEach(g=>chips[g.dataset.i]=g);
  const out={}, inn={}; W.e.forEach(([a,b])=>{(out[a]=out[a]||[]).push(b);(inn[b]=inn[b]||[]).push(a)});
  const P=W.p; const path=(a,b)=>{const [ax,ay,aw,ah]=P[a],[bx,by,bw,bh]=P[b];
    if(Math.abs(ay-by)<4){const x1=ax+aw/2,x2=bx+bw/2,y=ay-1,lift=Math.min(26,8+Math.abs(x2-x1)*.08);return `M${x1} ${y}C${x1} ${y-lift} ${x2} ${y-lift} ${x2} ${y-3}`}
    const down=by>ay;const x1=ax+aw/2,x2=bx+bw/2,y1=down?ay+ah:ay,y2=down?by-2:by+bh+2,k=(y2-y1)*.45;return `M${x1} ${y1}C${x1} ${y1+k} ${x2} ${y2-k} ${x2} ${y2}`};
  const mk=(a,b,cls)=>{const p=document.createElementNS(NS,'path');p.setAttribute('d',path(a,b));p.setAttribute('class','cw '+cls);p.setAttribute('marker-end',`url(#${W.m})`);layer.appendChild(p);return p};
  let alls=[]; const drawAll=on=>{alls.forEach(p=>p.remove());alls=on?W.e.map(([a,b])=>mk(a,b,'')):[]}; drawAll(W.all);
  const sec=svg.closest('section'); const tg=sec&&sec.querySelector('input.mvall'); if(tg){tg.checked=W.all;tg.addEventListener('change',()=>drawAll(tg.checked))};
  let tmp=[]; const clear=()=>{tmp.forEach(p=>p.remove());tmp=[];svg.classList.remove('focus');svg.querySelectorAll('.hi,.on').forEach(x=>x.classList.remove('hi','on'))};
  const focus=(ids,lines)=>{clear();svg.classList.add('focus');ids.forEach(i=>chips[i]&&chips[i].classList.add('hi'));(lines||[]).forEach(l=>l.classList.add('on'))};
  Object.entries(chips).forEach(([i,g])=>{
    g.addEventListener('mouseenter',()=>{const o=out[i]||[],n=inn[i]||[];focus([i,...o,...n],[...svg.querySelectorAll(`[data-c~="${i}"]`)]);
      o.forEach(b=>tmp.push(mk(i,b,'on')));n.forEach(a=>tmp.push(mk(a,i,'on in')))});
    g.addEventListener('mouseleave',clear)});
  let tip=document.getElementById('mvtip'); if(!tip){tip=document.createElement('div');tip.id='mvtip';document.body.appendChild(tip)}
  svg.querySelectorAll('g.ch, g[data-hl]').forEach(g=>{const t=g.querySelector('title'); if(!t) return; const txt=t.textContent; t.remove(); g.dataset.tip=txt;
    g.addEventListener('mousemove',e=>{tip.textContent=g.dataset.tip;tip.style.display='block';tip.style.left=(e.clientX+14)+'px';tip.style.top=(e.clientY+14)+'px'});
    g.addEventListener('mouseleave',()=>{tip.style.display='none'})});
  svg.querySelectorAll('[data-hl]').forEach(g=>{g.addEventListener('mouseenter',()=>focus(g.dataset.hl.split(' '),[...svg.querySelectorAll(`[data-k="${g.dataset.k}"]`)]));g.addEventListener('mouseleave',clear)});
});
"""

def draw(m, rows, rowname, pair_id, frame, prefix, lcss):
    D = data(); E, K, top, W = D['E'], D['K'], D['top'], D['W']
    lay = lambda t: E[t].get('layer') or 'ModuleRoot'
    kind = lambda t: (K.get(t) or {}).get('kind') or 'unclassified'
    fn = lambda t: FKEY.get(kind(t), 'other')
    mine = [t for t, e in E.items() if e['level'] == 'type' and e.get('module') == m and not (e.get('parent') or '').startswith('type:')]
    rown = [n for n, _, _ in rows]
    layers = rown + sorted({lay(t) for t in mine} - set(rown))
    by_layer = {l: sorted([t for t in mine if lay(t) == l], key=lambda t: (FIDX[fn(t)], E[t]['name'])) for l in layers}
    idx = {t: str(i) for i, t in enumerate(sorted(mine))}
    def cof(t):
        t = t if t in idx else top(t)
        return t if t in idx else None

    # ---- geometry: chips flow left to right inside their row, wrapping; data tiles in a strip under them
    XL, LBL = 176, 118; GX = XL + LBL; GW = 760; CW, CH, CG = 144, 20, 8; DW, DH, DG = 11, 10, 3
    XR = GX + GW + 40; Wd = XR + 170; Y0 = 60
    pos = {}; bands = []; y = Y0
    for l in layers:
        ts = by_layer[l]; big = [t for t in ts if fn(t) != 'data']; small = [t for t in ts if fn(t) == 'data']
        y0 = y; y += 26                             # room above the chips for wires that run along a row
        per = GW // (CW + CG)
        for i, t in enumerate(big):
            if i and i % per == 0: y += CH + 16
            pos[t] = (GX + (i % per) * (CW + CG), y, CW, CH)
        if big: y += CH + 10
        perd = GW // (DW + DG)
        for i, t in enumerate(small):
            if i and i % perd == 0: y += DH + DG
            pos[t] = (GX + (i % perd) * (DW + DG), y, DW, DH)
        if small: y += DH + 4
        y = max(y + 8, y0 + 46)
        bands.append((l, y0, y - y0, len(ts)))
        y += 10
    GB = y

    head = []; bandsvg = []; back = []; o = []; front = []
    head.append(f'<defs><marker id="{prefix}a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto" markerUnits="userSpaceOnUse"><path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>')
    mk = f' marker-end="url(#{prefix}a)"'
    fcount = collections.Counter(fn(t) for t in mine); lx = GX
    for f in FUNCTIONS:
        if not fcount[f[0]]: continue
        w_ = 11 if f[0] == 'data' else 24; h_ = 10 if f[0] == 'data' else 14
        head.append(f'<g class="lg ch {FCSS[f[0]]}"><title>{esc(f[1])}: {esc(f[2])} Kinds: {esc(", ".join(f[3]))}.</title><rect x="{lx}" y="{26 + (14 - h_) / 2}" width="{w_}" height="{h_}" rx="3"/><text x="{lx + w_ + 6}" y="37">{esc(f[1])} {fcount[f[0]]}</text></g>')
        lx += w_ + 22 + (len(f[1]) + len(str(fcount[f[0]])) + 1) * 6.4
    for l, y0, h, n in bands:
        bandsvg.append(f'<rect class="band" x="{XL}" y="{y0}" width="{LBL + GW + 14}" height="{h}" rx="8"/><g class="lay {lcss.get(l, "ad")}"><text class="lt2" x="{XL + 10}" y="{y0 + 20}">{esc(rowname(m, l))}</text></g><text class="cs" x="{XL + 10}" y="{y0 + 34}">{n} class{"es" if n != 1 else ""}</text>')

    win = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0])); lost = collections.Counter()
    for wy in W.get(m, {}).get('ways', []):
        cs = {cof(t) for t in wy.get('arrives_at', [])} - {None}
        if not cs: lost[wy['kind']] += 1
        for c in cs: win[c][wy['kind']][0] += 1; win[c][wy['kind']][1] += frame in wy.get('written_in', {})
    items = collections.OrderedDict(); touch = collections.defaultdict(dict)
    for r in W.get(m, {}).get('reach', []):
        key = ('schema', r['schema']) if r['to'] == 'schema' else ('outside', r['name'])
        e = items.setdefault(key, {'cls': {}, 'owner': r.get('owner')})
        for t in r.get('class_ids', []):
            c = cof(t)
            if c: e['cls'][c] = e['cls'].get(c, False) or bool(r.get('write')); touch[c][key] = e['cls'][c]

    for t in sorted(pos, key=lambda t: (pos[t][1], pos[t][0])):
        x, y, w, h = pos[t]; f = fn(t); k = K.get(t) or {}
        ways = win.get(t, {}); glyph = ''.join(f'{g}{ways[kk][0] if ways[kk][0] > 1 else ""}' for kk, _, g in KINDS if kk in ways)
        hostw = any(v[1] for v in ways.values())
        tip = (f'{E[t]["name"]} ({kind(t)}, function: {f})\n{rowname(m, lay(t))} · {E[t].get("file", "")}'
               + (f'\nsorted by rule: {k.get("rule")}' if k.get('rule') else '')
               + ''.join(f'\n{v[0]} {long}{"s" if v[0] != 1 else ""} first arrive here' + (f' ({v[1]} written in {frame})' if v[1] else '') for kk, long, _ in KINDS for v in [ways.get(kk)] if v)
               + ''.join(f'\n{"writes" if wr else "reads"} the {n} schema' if typ == 'schema' else f'\ncalls {n}' for (typ, n), wr in touch.get(t, {}).items()))
        if f == 'data':
            o.append(f'<g class="ch {FCSS[f]}" data-i="{idx[t]}" data-tid="{t}"><title>{esc(tip)}</title><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2"/></g>'); continue
        name = E[t]['name']; room = int((w - 12 - (len(glyph) * 7 + 3 if glyph else 0) - 8 * len(touch.get(t, {}))) / 5.9)
        label = name if len(name) <= room else name[:max(3, room - 1)] + '…'
        marks = ''.join(f'<circle class="mk {"w" if wr else "r"}" cx="{x + w - 7 - 8 * j}" cy="{y + h / 2}" r="2.6"/>' if typ == 'schema' else f'<rect class="mk p" x="{x + w - 9.5 - 8 * j}" y="{y + h / 2 - 2.5}" width="5" height="5"/>'
                        for j, ((typ, n), wr) in enumerate(touch.get(t, {}).items()))
        gl = f'<text class="gw{" h" if hostw else ""}" x="{x + 5}" y="{y + 14}">{glyph}</text>' if glyph else ''
        o.append(f'<g class="ch {FCSS[f]}" data-i="{idx[t]}" data-tid="{t}"><title>{esc(tip)}</title><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4"/>{gl}'
                 f'<text x="{x + 6 + (len(glyph) * 7 + 3 if glyph else 0)}" y="{y + 14}">{esc(label)}</text>{marks}</g>')

    def chip(x, y, name, sub, host, go, tip, hl, key):
        return (f'<g class="chip go{" h" if host else ""}" data-go="{go}" data-hl="{hl}" data-k="{key}"><title>{esc(tip)}</title><rect x="{x}" y="{y}" width="150" height="34" rx="7"/>'
                f'<text class="h" x="{x + 10}" y="{y + 15}">{esc(name)}</text><text class="cs" x="{x + 10}" y="{y + 28}">{esc(sub)}</text></g>')
    ins = collections.OrderedDict()
    for d in W.get(m, {}).get('doors', []):
        e = ins.setdefault((d['from'], d['held_by'] == frame), {'n': 0, 'cls': collections.Counter(), 'ports': [], 'lost': 0}); e['n'] += 1; e['ports'].append(d['port'])
        cs = {cof(t) for t in d.get('lands_at', [])} - {None}
        if not cs: e['lost'] += 1
        for c in cs: e['cls'][c] += 1
    outs = collections.OrderedDict()
    for x_, w_ in W.items():
        for d in w_['doors']:
            if d['from'] != m: continue
            e = outs.setdefault((x_, d['held_by'] == frame), {'n': 0, 'cls': collections.Counter(), 'ports': []}); e['n'] += 1; e['ports'].append(d['port'])
            c = cof(d['portId'])
            if c: e['cls'][c] += 1
    for side, group in (('in', ins), ('out', outs)):
        for i, ((other, host), e) in enumerate(sorted(group.items())):
            yy = Y0 + 26 + i * 44; key = f'{side}-{other}-{int(host)}'; hl = ' '.join(idx[c] for c in e['cls'])
            sub = f'{e["n"]} door{"s" if e["n"] != 1 else ""} {side}' + (f' · via {frame}' if host else '')
            if side == 'in':
                tip = f'{other} calls {m} through {e["n"]} door{"s" if e["n"] != 1 else ""}: {", ".join(sorted(e["ports"]))}.' + (f' The connecting piece is in {frame}.' if host else '') + (f' {e["lost"]} not traced to a class.' if e['lost'] else '') + ' Click to open the two.'
                o.append(chip(6, yy, other, sub, host, pair_id(other, m), tip, hl, key))
                for c in e['cls']:
                    x, y, w, h = pos[c]; gy = y - 8
                    front.append(f'<path class="dl{" h" if host else ""}" data-k="{key}" data-c="{idx[c]}" d="M156 {yy + 17}C{XL} {yy + 17} {XL - 10} {gy} {XL + 20} {gy}H{x + 10}V{y - 2}"{mk}/>')
            else:
                tip = f'{m} calls {other} through {e["n"]} door{"s" if e["n"] != 1 else ""}: {", ".join(sorted(e["ports"]))}.' + (f' The connecting piece is in {frame}.' if host else '') + ' Click to open the two.'
                o.append(chip(XR, yy, other, sub, host, pair_id(m, other), tip, hl, key))
                for c in e['cls']:
                    x, y, w, h = pos[c]; gy = y + h + 5; xe = GX + GW + 18
                    front.append(f'<path class="dl{" h" if host else ""}" data-k="{key}" data-c="{idx[c]}" d="M{x + w - 14} {y + h}V{gy}H{xe}C{XR - 8} {gy} {xe + 6} {yy + 17} {XR - 2} {yy + 17}"{mk}/>')
    side_h = Y0 + 26 + max(len(ins), len(outs)) * 44

    keys = sorted(items, key=lambda k: (k[0] != 'schema', items[k]['owner'] != m, k[1]))
    BY = max(GB, side_h) + 36; step = min(120, (LBL + GW) / max(1, len(keys)))
    static = sum(len(items[k]['cls']) for k in keys) <= 30
    for i, key in enumerate(keys):
        e = items[key]; cx = XL + step * (i + .5); kk = f'st{i}'; hl = ' '.join(idx[c] for c in e['cls'])
        for c, wr in e['cls'].items():
            x, y, w, h = pos[c]; x1 = x + w - 7
            cls = ('sl' + ('' if wr else ' rd')) if key[0] == 'schema' else 'sl p'
            sty = '' if static else ' style="display:none"'
            back.append(f'<path class="{cls}" data-k="{kk}" data-c="{idx[c]}"{sty} d="M{x1} {y + h}C{x1} {y + h + (BY - y) * .5} {cx} {BY - (BY - y) * .35} {cx} {BY - 8}"/>')
        if key[0] == 'schema':
            own = e['owner'] == m; who = 'its own' if own else f"owned by {e['owner']}" if e['owner'] else 'no owner in the facts'
            o.append(f'<g class="exit schema{"" if own else " fo"}" data-hl="{hl}" data-k="{kk}"><title>{esc(key[1])} schema, {who}: {len(e["cls"])} class{"es" if len(e["cls"]) != 1 else ""} here touch it. Point to light them.</title><ellipse cx="{cx}" cy="{BY + 22}" rx="20" ry="6"/><rect x="{cx - 20}" y="{BY}" width="40" height="22" stroke="none"/><path d="M{cx - 20} {BY}V{BY + 22}M{cx + 20} {BY}V{BY + 22}" fill="none"/><ellipse cx="{cx}" cy="{BY}" rx="20" ry="6"/>'
                     f'<text class="cs" x="{cx}" y="{BY + 44}" text-anchor="middle">{esc(key[1])}</text>' + ('' if own else f'<text class="cs" x="{cx}" y="{BY + 56}" text-anchor="middle">{esc(e["owner"] or "no owner")}</text>') + '</g>')
        else:
            wd = len(key[1]) * 6 + 14
            o.append(f'<g data-hl="{hl}" data-k="{kk}"><title>{esc(key[1])}: another program; {len(e["cls"])} class{"es" if len(e["cls"]) != 1 else ""} here call it. Point to light them.</title><rect class="prog" x="{cx - wd / 2:.0f}" y="{BY}" width="{wd:.0f}" height="20" rx="6"/><text class="cs" style="fill:var(--fg)" x="{cx}" y="{BY + 14}" text-anchor="middle">{esc(key[1])}</text></g>')
    Ht = BY + 70

    edges = sorted({(idx[a], idx[b]) for (a, b) in D['calls'] if a in pos and b in pos and fn(b) != 'data' and fn(a) != 'data'})
    alls = len(edges) <= ALL_WIRES_UNDER
    wdata = json.dumps({'p': {idx[t]: [round(v, 1) for v in pos[t]] for t in pos}, 'e': [list(e) for e in edges], 'all': alls, 'm': f'{prefix}a'}, separators=(',', ':'))
    svg = (f'<svg class="mv" viewBox="0 0 {Wd} {Ht}" width="100%" role="img"><title>{esc(m)}, opened</title><desc>Every class of {esc(m)} in its layer, marked by what it does, with the calls between them and what crosses its edge.</desc>'
           f'<script type="application/json" class="mvdata">{wdata}</script>'
           + ''.join(head) + ''.join(bandsvg) + ''.join(back) + '<g class="wires"></g>' + ''.join(o) + ''.join(front) + '</svg>')

    kinds_in = collections.defaultdict(collections.Counter)
    for t in mine: kinds_in[fn(t)][kind(t)] += 1
    trs = ''.join(f'<tr><td><b>{esc(f[1])}</b></td><td>{fcount[f[0]]}</td><td>{esc(f[2])}</td><td>' + '; '.join(f'{n} {esc(k)}' for k, n in kinds_in[f[0]].most_common()) + '</td></tr>' for f in FUNCTIONS if fcount[f[0]])
    lost_t = ', '.join(f'{n} {long}{"s" if n != 1 else ""}' for k, long, g in KINDS for n in [lost[k]] if n)
    off = f'There are {len(edges)}; the switch under the picture draws them all.'
    note = (f'<p class="note"><label><input type="checkbox" class="mvall"> Show every call between classes ({len(edges)})</label></p>'
            f'<p class="note"><b>How to read it.</b> Each row is a layer of {esc(m)}, and every class in it is drawn. The fill says what the class does (legend at the top). Classes that only carry values are the small tiles at the bottom of a row; point at one for its name. '
            f'Calls between classes: {off} <b>Point at a class</b> to see only what it calls (dark) and what calls it (orange). '
            f'Shapes in a class (■ typed command, ● web path, ▲ timer): ways in that first arrive there, blue when written in {esc(frame)}. Marks at its right end: it writes (filled) or only reads (open) a schema, or calls another program (square). '
            f'Left: who calls in, with a line to each class a call lands in. Right: who {esc(m)} calls, from the interface it calls through. Blue: the connecting piece is in {esc(frame)}. Beneath: schemas and programs; point at one to light the classes that touch it. '
            '<b>Click a group at the side to open the two together.</b></p>'
            f'<table class="fn"><tr><th>Function</th><th>Classes</th><th>What it means</th><th>Kinds here</th></tr>{trs}</table>'
            '<p class="note"><b>Not drawn:</b> calls into data classes. A call through an interface goes to the interface, not to the class that fills it in.'
            + (f' {lost_t} could not be followed to a class.' if lost_t else '') + ' Which kind falls under which function is the one thing chosen by hand here, and is a proposal.</p>')
    return svg, note


# ===================================================================================================================
# How a group works: ways in -> jobs and their steps in order -> the domain they change, the stores and doors they use.
# Facts: map/derived/work.json (work_facts.py). Drawn before the class grid; a job's name opens it among the classes.
# ===================================================================================================================
STEP = {   # type -> (glyph, css, words in the hover box)
    'change': ('◆', 's-ch', 'changes the domain object'), 'ask': ('◇', 's-ak', 'asks the domain object, changes nothing'),
    'rule': ('◈', 's-ru', 'asks a domain service'), 'store': ('⬇', 's-st', 'loads or saves through the group’s own interface'),
    'out': ('→', 's-ou', 'calls another group'), 'other-group': ('→', 's-ou', 'calls another group’s class directly'),
    'job': ('↪', 's-jb', 'runs another job'), 'own': ('↳', 's-ow', 'continues in this job’s own method'),
    'value': ('·', 's-va', 'makes or reads a value'), 'other': ('·', 's-va', 'calls another class of the group')}
WCSS = """.wk .card{fill:var(--bg);stroke:var(--ucs);stroke-width:1}.wk .card.dim{opacity:.35}.wk .jt{font-size:13px;font-weight:500;fill:var(--uct)}.wk .jt.go:hover{text-decoration:underline}
.wk .st{font-size:11px;fill:var(--fg)}.wk .st .w{fill:var(--mu)}.wk .pm{font-size:10.5px;fill:var(--mu);font-style:italic}
.wk .s-ch{fill:var(--ens)}.wk .s-ak{fill:var(--ens);opacity:.8}.wk .s-ru{fill:var(--ens)}.wk .s-st{fill:var(--rps)}.wk .s-ou{fill:var(--ho)}.wk .s-jb{fill:var(--ucs)}.wk .s-ow{fill:var(--mu)}.wk .s-va{fill:var(--ln)}
.wk .hd{font-size:12px;font-weight:500;fill:var(--mu);letter-spacing:.04em}.wk .wy{font-size:11px;fill:var(--fg)}.wk .wy.nojob{fill:var(--mu)}.wk .wg{font-size:11.5px;font-weight:500;fill:var(--rut)}
.wk .dm{fill:var(--en);stroke:var(--ens);stroke-width:1}.wk .dt{font-size:12.5px;font-weight:500;fill:var(--ent)}.wk .dmm{font-size:11px;fill:var(--ent)}.wk .ds{fill:var(--bg);stroke:var(--ens);stroke-width:1;stroke-dasharray:3 2}
.wk .sb{fill:var(--rp);stroke:var(--rps);stroke-width:1}.wk .sbt{font-size:12px;font-weight:500;fill:var(--rpt)}.wk .sbm{font-size:10.5px;fill:var(--rpt)}
.wk .wl{fill:none;stroke:var(--ln);stroke-width:1;opacity:.6}.wk .k-change{stroke:var(--ens)}.wk .k-ask{stroke:var(--ens);stroke-dasharray:4 3}.wk .k-store,.wk .k-fills{stroke:var(--rps)}.wk .k-fills{stroke-dasharray:2 3}.wk .k-job{stroke:var(--ucs)}.wk .k-out{stroke:var(--ho)}.wk .k-skips{stroke:var(--co);stroke-dasharray:5 3}
.wk .pt rect{stroke-width:1}.wk .pn{font-size:12px;font-weight:500}.wk .ps{font-size:10.5px;fill:var(--mu)}.wk .p-entry rect{fill:var(--ru);stroke:var(--rus)}.wk .p-entry .pn{fill:var(--rut)}.wk .p-job rect{fill:var(--uc);stroke:var(--ucs)}.wk .p-job .pn{fill:var(--uct)}.wk .p-job{cursor:pointer}.wk .p-job:hover rect{stroke-width:2}
.wk .p-store rect{fill:var(--bg);stroke:var(--ucs);stroke-dasharray:3 2}.wk .p-store .pn{fill:var(--uct)}.wk .p-domain rect{fill:var(--en);stroke:var(--ens)}.wk .p-domain .pn{fill:var(--ent)}.wk .p-access rect{fill:var(--rp);stroke:var(--rps)}.wk .p-access .pn{fill:var(--rpt)}.wk .p-host rect{fill:var(--hof);stroke:var(--ho)}.wk .p-host .pn{fill:var(--ho)}
.wk .band{fill:var(--mod);stroke:var(--bd);stroke-width:.5}.wk .lt2{font-size:12.5px;font-weight:500}.wk .band.hb{fill:none;stroke:var(--ho);stroke-dasharray:4 3}.wk.focus .pt:not(.on),.wk.focus .chip:not(.on){opacity:.2}.wk .wl{opacity:0}.wk.focus .wl.on{opacity:.95}
.wkwrap{position:relative}.jobpanel{position:absolute;z-index:5;max-width:560px;background:var(--bg);border:1px solid var(--ucs);border-radius:10px;padding:10px 14px;box-shadow:0 4px 18px rgba(0,0,0,.18);font-size:12.5px;line-height:1.55}
.jobpanel .jh{margin-bottom:6px}.jobpanel .jh span{color:var(--mu)}.jobpanel .jh a{margin-left:10px;font-size:12px;color:var(--ucs);cursor:pointer;text-decoration:underline}.jobpanel .jm{font-style:italic;color:var(--mu);margin-top:4px}.jobpanel .js{padding-left:8px}.jobpanel .w{color:var(--mu)}.jobpanel .tg{color:var(--ho)}
.jobpanel .s-ch,.jobpanel .s-ak,.jobpanel .s-ru{color:var(--ens)}.jobpanel .s-st{color:var(--rps)}.jobpanel .s-ou{color:var(--ho)}.jobpanel .s-jb{color:var(--ucs)}.jobpanel .s-ow,.jobpanel .s-va{color:var(--mu)}.wk .xl{fill:none;stroke:var(--ens);stroke-width:1.3;opacity:0}.wk .ol{fill:none;stroke:var(--ho);stroke-width:1.3;opacity:.8}.wk .stl{fill:none;stroke:var(--rps);stroke-width:1.2;opacity:0}
.wk.focus .jc:not(.on),.wk.focus .wy:not(.on),.wk.focus .wl:not(.on){opacity:.18}.wk .xl.on,.wk .stl.on{opacity:.9}.wk .wl.on{opacity:1;stroke:var(--fg)}.wk .dmm.on,.wk .sbm.on{font-weight:600;text-decoration:underline}
.wk .skip{fill:var(--co);font-size:11px}.wk .lb{font-size:11.5px;fill:var(--fg)}.wk .lbn{font-weight:500}
.mvtabs{display:flex;gap:6px;margin:6px 0 10px}.mvtabs button{font:inherit;font-size:13px;padding:4px 12px;border-radius:14px;border:1px solid var(--bd);background:var(--bg);color:var(--fg);cursor:pointer}.mvtabs button.on{background:var(--uc);border-color:var(--ucs);color:var(--uct)}"""
CSS += WCSS
JS += r"""
document.querySelectorAll('section .mvtabs').forEach(tb=>{const sec=tb.closest('section');const show=v=>{sec.querySelectorAll('[data-view]').forEach(x=>x.hidden=x.dataset.view!==v);tb.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.v===v))};
  tb.querySelectorAll('button').forEach(b=>b.addEventListener('click',()=>show(b.dataset.v)));show('work');
  sec.querySelectorAll('[data-cls]').forEach(t=>t.addEventListener('click',e=>{e.stopPropagation();show('classes');const g=sec.querySelector(`svg.mv g.ch[data-tid="${t.dataset.cls}"]`);if(g){g.scrollIntoView({block:'center'});g.dispatchEvent(new MouseEvent('mouseenter'))}}))});
document.querySelectorAll('svg.wk').forEach(svg=>{
  const clear=()=>{svg.classList.remove('focus');svg.querySelectorAll('.on').forEach(x=>x.classList.remove('on'))};
  svg.querySelectorAll('[data-id]').forEach(g=>{g.addEventListener('mouseenter',()=>{clear();svg.classList.add('focus');const id=g.dataset.id;g.classList.add('on');
    svg.querySelectorAll('path.wl').forEach(p=>{if(p.dataset.a===id||p.dataset.b===id){p.classList.add('on');const o=p.dataset.a===id?p.dataset.b:p.dataset.a;svg.querySelectorAll(`[data-id="${o}"]`).forEach(x=>x.classList.add('on'))}})});
    g.addEventListener('mouseleave',clear)});
  const wrap=svg.closest('.wkwrap'),panel=wrap.querySelector('.jobpanel'),S=JSON.parse(wrap.querySelector('script.wkdata').textContent);
  svg.querySelectorAll('[data-job]').forEach(g=>g.addEventListener('click',e=>{e.stopPropagation();panel.innerHTML=S[g.dataset.job];panel.hidden=false;const tp=document.getElementById('mvtip');if(tp)tp.style.display='none';
    const r=g.getBoundingClientRect(),w=wrap.getBoundingClientRect();panel.style.left=Math.min(r.left-w.left,w.width-570)+'px';panel.style.top=(r.bottom-w.top+6)+'px';
    panel.querySelector('a.x').onclick=()=>panel.hidden=true;
    panel.querySelectorAll('[data-cls]').forEach(t=>t.addEventListener('click',ev=>{ev.stopPropagation();const sec=wrap.closest('section');sec.querySelector('.mvtabs button[data-v=classes]').click();const c=sec.querySelector(`svg.mv g.ch[data-tid="${t.dataset.cls}"]`);if(c){c.scrollIntoView({block:'center'});c.dispatchEvent(new MouseEvent('mouseenter'))}}))}));
  document.addEventListener('click',e=>{if(!panel.contains(e.target))panel.hidden=true});
  let tip=document.getElementById('mvtip'); if(!tip){tip=document.createElement('div');tip.id='mvtip';document.body.appendChild(tip)}
  svg.querySelectorAll('[data-tip]').forEach(g=>{g.addEventListener('mousemove',e=>{tip.textContent=g.dataset.tip;tip.style.display='block';tip.style.left=(e.clientX+14)+'px';tip.style.top=(e.clientY+14)+'px'});g.addEventListener('mouseleave',()=>{tip.style.display='none'})});
});
"""

def draw_work(m, rows, rowname, frame, pair_id, prefix, lcss):
    """How a group works, in its layers: the classes that take part in its work, one chip each, with lines for how work
    passes between them. A job's steps open when its chip is clicked."""
    V = json.load(open(os.path.join(R, 'map/derived/work.json'))).get(m)
    if not V or not V['jobs']: return None
    D = data(); E, K, W = D['E'], D['K'], D['W']
    kind = lambda t: (K.get(t) or {}).get('kind') or 'unclassified'
    lay = lambda t: E[t].get('layer') or 'ModuleRoot'
    byname = {E[t]['name']: t for t, e in E.items() if e['level'] == 'type' and e.get('module') == m and not (e.get('parent') or '').startswith('type:')}
    jobs = {j['id']: j for j in V['jobs']}
    # the parts: who is drawn, and what each one is
    part = collections.OrderedDict()                # class id -> {'role', 'label', 'tip', 'sub'}
    hostways = [w for w in V['ways'] if w['written_in_group'] != m]
    entry_ways = collections.defaultdict(list)
    for w in V['ways']:
        if w['written_in_group'] == m and w['written_in'] in byname: entry_ways[byname[w['written_in']]].append(w)
    for t, ws in entry_ways.items():
        n = collections.Counter(w['kind'] for w in ws)
        part[t] = {'role': 'entry', 'sub': ' '.join(f"{ {'http': chr(9679), 'background': chr(9650), 'operator': chr(9632)}.get(k, '')}{c}" for k, c in n.items()),
                   'tip': f'{E[t]["name"]}: {len(ws)} ways in are written here\n' + '\n'.join(w['name'].replace('{group}', '') or '/' for w in ws[:30])}
    for jid, j in jobs.items():
        lg = j['logic'].get('decision', 0); ch, ak, sv, ou = [], [], [], []
        for p_ in j['parts']:
            for s_ in p_['steps']:
                nm_ = s_['call'].split('.')[0]
                if s_['type'] == 'change' and nm_ not in ch: ch.append(nm_)
                elif s_['type'] in ('ask', 'rule') and nm_ not in ak: ak.append(nm_)
                elif s_['type'] == 'store' and nm_ not in sv: sv.append(nm_)
                elif s_['type'] in ('out', 'other-group') and s_['to_group'] not in ou: ou.append(s_['to_group'])
        sub = ' '.join([f'\u25C6{x}' for x in ch] + [f'\u2192{x}' for x in ou]) or ' '.join(f'\u25C7{x}' for x in ak[:2]) or ('\u2B07' + sv[0] if sv else '')
        part[jid] = {'role': 'job', 'sub': sub, 'tip': f'{j["name"]}: a job' + (f'\nchanges {", ".join(ch)}' if ch else '') + (f'\nasks {", ".join(ak)}' if ak else '')
                     + (f'\nloads or saves through {", ".join(sv)}' if sv else '') + (f'\ncalls {", ".join(ou)}' if ou else '') + (f'\n{lg} decisions in its own code' if lg else '') + '\nClick to see its steps.'}
    for d in V['domain']:
        if not d['used'] and d['kind'] != 'aggregate-root': continue
        ch = sum(1 for v in d['used'].values() if v == 'change')
        part[d['id']] = {'role': 'domain', 'sub': (f'{ch} change' if ch else '') + (f' · {len(d["used"]) - ch} ask' if len(d['used']) - ch else '') if d['kind'] != 'domain-service' else 'service',
                         'tip': f'{d["name"]} ({d["kind"].replace("-", " ")})' + (f'\njobs call: ' + ', '.join(f'{k} ({v})' for k, v in d['used'].items()) if d['used'] else '\nno job calls it')
                                + (f'\nholds ' + ', '.join(f'{v} {k}s' for k, v in d['logic'].items()) if d['logic'] else '')}
    for st in V['stores']:
        part[st['id']] = {'role': 'store', 'sub': f'{len(st["methods"])} methods', 'tip': f'{st["name"]}: an interface the jobs load and save through\n' + ', '.join(st['methods']) + f'\nfilled in by {", ".join(st["filled_by"]) or "none found"}'}
        for fb in st['filled_by']:
            if fb in byname and byname[fb] not in part: part[byname[fb]] = {'role': 'access', 'sub': '', 'tip': f'{fb}: fills in {st["name"]}'}
    skips = collections.defaultdict(set)
    for t, ws in entry_ways.items():
        for w in ws:
            for d in w['reached_directly']:
                if d in E and E[d].get('module') == m:
                    skips[t].add(d)
                    if d not in part: part[d] = {'role': 'access' if kind(d) in ('repository-implementation', 'adapter', 'query-handler') else 'domain', 'sub': '', 'tip': f'{E[d]["name"]} ({kind(d)})'}
    # lines: (from, to, kind, count)
    L = collections.Counter()
    for t, ws in entry_ways.items():
        for w in ws:
            for j in w['jobs']: L[(t, j, 'starts')] += 1
        for d in skips[t]: L[(t, d, 'skips')] += 1
    for jid, j in jobs.items():
        for p in j['parts']:
            for s in p['steps']:
                c = s['class']
                if s['type'] in ('change', 'ask', 'rule') and c in part: L[(jid, c, 'change' if s['type'] == 'change' else 'ask')] += 1
                elif s['type'] == 'store' and c in part: L[(jid, c, 'store')] += 1
                elif s['type'] == 'job' and c in part: L[(jid, c, 'job')] += 1
                elif s['type'] in ('out', 'other-group'): L[(jid, 'grp:' + s['to_group'], 'out')] += 1
    for st in V['stores']:
        for fb in st['filled_by']:
            if fb in byname: L[(byname[fb], st['id'], 'fills')] += 1
    for (a, b, k) in list(L):                       # a job that changes and asks the same object: one line, as a change
        if k == 'ask' and (a, b, 'change') in L: L[(a, b, 'change')] += L.pop((a, b, k))
    # rows: the group's layers in the order of the big picture; host on top when it holds ways in
    order = [n for n, _, _ in rows]; order += sorted({lay(t) for t in part} - set(order))
    rowsused = [l for l in order if any(lay(t) == l for t in part)]
    XL, LBL = 10, 120; GX = XL + LBL; GW = 900; CW, CH, CG = 168, 34, 14; XR = GX + GW + 30; Wd = XR + 160
    rank = {}
    for i, w in enumerate(V['ways']):
        for j in w['jobs']: rank.setdefault(j, i)
    pos = {}; bands = []; y = 64
    if hostways:
        bands.append(('host', y, 44)); pos['host'] = (GX, y + 6, CW, CH); y += 56
    for l in rowsused:
        ts = sorted([t for t in part if lay(t) == l], key=lambda t: ({'entry': 0, 'job': 1, 'store': 2, 'domain': 3, 'access': 4}[part[t]['role']], rank.get(t, 999), E[t]['name']))
        y0 = y; y += 22; per = GW // (CW + CG)
        for i, t in enumerate(ts):
            if i and i % per == 0: y += CH + 26
            pos[t] = (GX + (i % per) * (CW + CG), y, CW, CH)
        y += CH + 24; bands.append((l, y0, y - y0)); y += 12
    groups = sorted({b[4:] for (a, b, k) in L if b.startswith('grp:')})
    for i, g in enumerate(groups): pos['grp:' + g] = (XR, 64 + 22 + i * 46, 150, CH)
    Ht = max(y, 64 + 22 + len(groups) * 46) + 10
    if hostways:
        for w in hostways:
            for j in w['jobs']: L[('host', j, 'starts')] += 1
    o = [f'<defs><marker id="{prefix}a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto" markerUnits="userSpaceOnUse"><path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>']
    lb = V['logic_by_layer']
    o.append('<text class="hd" x="10" y="20">WHERE THE DECISIONS ARE</text>')
    x = 10
    for l, c in sorted(lb.items(), key=lambda kv: -kv[1].get('decision', 0)):
        t = f'{rowname(m, l)} {c.get("decision", 0)}' + (f' · {c["write"]} writes' if c.get('write') else '')
        o.append(f'<text class="lb" x="{x}" y="40">{esc(t)}</text>'); x += 22 + len(t) * 6.3
    for l, y0, h in bands:
        if l == 'host': o.append(f'<rect class="band hb" x="{XL}" y="{y0}" width="{LBL + GW}" height="{h}" rx="8"/><text class="lt2" style="fill:var(--ho)" x="{XL + 10}" y="{y0 + 27}">{esc(frame)}</text>')
        else: o.append(f'<rect class="band" x="{XL}" y="{y0}" width="{LBL + GW}" height="{h}" rx="8"/><g class="lay {lcss.get(l, "ad")}"><text class="lt2" x="{XL + 10}" y="{y0 + 20}">{esc(rowname(m, l))}</text></g>')
    # lines first, boxes on top
    mk = f' marker-end="url(#{prefix}a)"'; lines = []
    def anchor(a, b):
        ax, ay, aw, ah = pos[a]; bx, by, bw, bh = pos[b]
        if b.startswith('grp:'): return (ax + aw, ay + ah / 2), (bx - 2, by + bh / 2), 'h'
        if abs(ay - by) < 4: return (ax + aw / 2, ay), (bx + bw / 2, by - 2), 'arc'
        if by > ay: return (ax + aw / 2, ay + ah), (bx + bw / 2, by - 2), 'v'
        return (ax + aw / 2, ay), (bx + bw / 2, by + bh + 2), 'v'
    for (a, b, k), n in sorted(L.items(), key=lambda kv: str(kv[0])):
        if a not in pos or b not in pos: continue
        (x1, y1), (x2, y2), sh = anchor(a, b)
        if sh == 'arc': lift = 18 + min(30, abs(x2 - x1) * .05); d = f'M{x1} {y1}C{x1} {y1 - lift} {x2} {y2 - lift} {x2} {y2}'
        elif sh == 'h': d = f'M{x1} {y1}C{(x1 + x2) / 2} {y1} {(x1 + x2) / 2} {y2} {x2} {y2}'
        else: kk = (y2 - y1) * .45; d = f'M{x1} {y1}C{x1} {y1 + kk} {x2} {y2 - kk} {x2} {y2}'
        words = {'starts': 'starts', 'skips': 'reaches without a job', 'change': 'changes', 'ask': 'asks', 'store': 'loads or saves through', 'job': 'runs', 'out': 'calls', 'fills': 'fills in'}[k]
        nm = lambda t: frame if t == 'host' else t[4:] if t.startswith('grp:') else E[t]['name']
        lines.append(f'<g data-tip="{esc(nm(a) + " " + words + " " + nm(b) + (f" ({n})" if n > 1 else ""))}"><path class="wl k-{k}" data-a="{a}" data-b="{b}" style="stroke-width:{1 + min(3, (n - 1) * .35):.1f}" d="{d}"{"" if k == "fills" else mk}/></g>')
    o += lines
    for t, (x, y, w, h) in pos.items():
        if t == 'host':
            n = collections.Counter(w_['kind'] for w_ in hostways)
            o.append(f'<g class="pt p-host" data-id="host" data-tip="{esc(frame + chr(10) + chr(10).join(w_["name"] for w_ in hostways[:30]))}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/><text class="pn" x="{x + 10}" y="{y + 15}">{esc(frame)}</text><text class="ps" x="{x + 10}" y="{y + 28}">' + ' '.join(f"{ {'http': chr(9679), 'background': chr(9650), 'operator': chr(9632)}.get(k, '')}{c}" for k, c in n.items()) + ' ways in</text></g>'); continue
        if t.startswith('grp:'):
            g = t[4:]; held = any(d['held_by'] == frame for d in W.get(g, {}).get('doors', []) if d['from'] == m)
            o.append(f'<g class="chip go{" h" if held else ""}" data-go="{pair_id(m, g)}" data-id="{t}" data-tip="{esc(m + " calls " + g + (chr(10) + "the connecting piece is in " + frame if held else "") + chr(10) + "Click to open the two.")}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7"/><text class="h" x="{x + 10}" y="{y + 21}">{esc(g)}</text></g>'); continue
        p = part[t]; name = E[t]['name']; name = name if len(name) <= 24 else name[:23] + '…'
        o.append(f'<g class="pt p-{p["role"]}{" go" if p["role"] == "job" else ""}" data-id="{t}" data-tip="{esc(p["tip"])}"{f" data-job={chr(34)}{t}{chr(34)}" if p["role"] == "job" else ""}><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
                 f'<text class="pn" x="{x + 10}" y="{y + 15}">{esc(name)}</text><text class="ps" x="{x + 10}" y="{y + 28}">{esc(p["sub"])}</text></g>')
    # each job's steps, opened by a click
    steps = {}
    for jid, j in jobs.items():
        h = [f'<div class="jh"><b>{esc(j["name"])}</b> <span>{esc(", ".join(f"{v} {k}s" for k, v in j["logic"].items()))}</span> <a data-cls="{jid}">find among the classes</a> <a class="x">close</a></div>']
        for p in j['parts']:
            if len(j['parts']) > 1: h.append(f'<div class="jm">{esc(p["member"])}</div>')
            for s in p['steps']:
                g, css, words = STEP[s['type']]
                h.append(f'<div class="js" title="{esc(words)}"><span class="{css}">{g}</span> {esc(s["call"])}' + (f' <span class="tg">→ {esc(s["to_group"])}</span>' if s.get('to_group') else '') + (f' <span class="w">if {esc(s["when"])}</span>' if s.get('when') else '') + '</div>')
        steps[jid] = ''.join(h)
    data_js = json.dumps(steps, separators=(',', ':')).replace('</', '<\\/')
    svg = (f'<div class="wkwrap"><svg class="wk" viewBox="0 0 {Wd} {Ht}" width="100%" role="img"><title>How {esc(m)} works</title><desc>The classes that take part in the work of {esc(m)}, in their layers, and how work passes between them.</desc>'
           + ''.join(o) + f'</svg><div class="jobpanel" hidden></div><script type="application/json" class="wkdata">{data_js}</script></div>')
    return svg
WORK_NOTE = ('<p class="note"><b>How to read it.</b> Rows are the layers. Only the classes that take part in the work are drawn: where ways in are written (pink), '
             'the jobs (purple), the interfaces jobs load and save through (dashed), the domain objects and services they change or ask (tan), and the classes that fill the interfaces in (green). '
             'Lines: starts a job (gray), changes a domain object (solid tan), only asks one (dashed tan), loads or saves (green), runs another job (purple), calls another group (blue), reaches a class without going through a job (coral, dashed). '
             'Lines show when you <b>point at</b> a class; thicker means more calls. Under a job\u2019s name: \u25C6 the domain objects it changes, \u2192 other groups it calls. <b>Click a job</b> to open its steps in the order the code is written.</p>'
             '<p class="note"><b>What a job is.</b> A class whose own methods save something, change a domain object, or run calls on several other classes (the kind application-service in kinds.jsonl, found by a rule over its calls, not by its folder). '
             '<b>Limits.</b> Adding to a list is not counted as a change yet (so <code>Lead.Note</code> shows as asking). Where a store writes its schema is not traced through the database context yet. '
             'A decision is any condition that reads business data, including plain checks: it marks where to look.</p>')


# ===================================================================================================================
# The flow view: the group's layers as rows. Pick a way in, and the classes its work passes through open in their
# layers, each showing what it does there, in order, with lines to what each action reaches. Facts: work.json routes.
# ===================================================================================================================
FCSS2 = """.fl{display:grid;grid-template-columns:270px 1fr;gap:18px;position:relative;margin-top:6px}.fl .wl2{font-size:12px;max-height:80vh;overflow:auto;padding-right:6px}
.fl .wg2{font-weight:500;color:var(--rut);margin:10px 0 2px}.fl .wy2{padding:2px 6px;border-radius:6px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fl .wy2:hover{background:var(--uc)}.fl .wy2.pin{background:var(--uc);outline:1px solid var(--ucs)}.fl .wy2 .nj{color:var(--mu)}
.fl .rows{position:relative}.fl .lr{border:1px solid var(--bd);border-radius:10px;background:var(--mod);padding:8px 10px 10px;margin-bottom:10px;min-height:34px}.fl .lr>.ln2{font-size:12.5px;font-weight:500;margin-bottom:6px}
.fl .cs2{display:flex;flex-wrap:wrap;gap:8px;align-items:flex-start}.fl .cd{border:1px solid var(--bd);border-radius:7px;background:var(--bg);font-size:11.5px;padding:3px 8px;max-width:420px}
.fl .cd .cn2{font-weight:500}.fl .cd .ck{color:var(--mu);font-size:10.5px;margin-left:6px}.fl .cd .ar{display:none;padding-left:4px;line-height:1.5}.fl.sel .cd .ar{display:block}.fl.sel .cd{padding:6px 10px}
.fl.sel .cd.off{display:none}.fl .cd.r-entry{border-color:var(--rus);background:var(--ru)}.fl .cd.r-entry .cn2{color:var(--rut)}.fl .cd.r-job{border-color:var(--ucs);background:var(--uc)}.fl .cd.r-job .cn2{color:var(--uct)}
.fl .cd.r-store{border-color:var(--ucs);border-style:dashed}.fl .cd.r-store .cn2{color:var(--uct)}.fl .cd.r-domain{border-color:var(--ens);background:var(--en)}.fl .cd.r-domain .cn2{color:var(--ent)}.fl .cd.r-access{border-color:var(--rps);background:var(--rp)}.fl .cd.r-access .cn2{color:var(--rpt)}
.fl .cd.r-group{border-color:var(--ho);background:var(--hof)}.fl .cd.r-group .cn2{color:var(--ho)}.fl .a{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:400px}.fl .a .w{color:var(--mu)}.fl .a.pt{font-style:italic;color:var(--mu);margin-top:2px}.fl .a .lg2{color:var(--mu);font-size:10.5px}
.fl .s-ch,.fl .s-ak,.fl .s-ru{color:var(--ens)}.fl .s-st{color:var(--rps)}.fl .s-ou{color:var(--ho)}.fl .s-jb{color:var(--ucs)}.fl .s-ow,.fl .s-va{color:var(--mu)}.fl .s-fi{color:var(--rps)}
.fl svg.ov{position:absolute;left:0;top:0;pointer-events:none;overflow:visible}.fl svg.ov path{fill:none;stroke-width:1.3;opacity:.75}.fl .hint{color:var(--mu);font-size:12.5px;margin:2px 0 8px}"""
CSS += FCSS2
JS += r"""
document.querySelectorAll('.fl').forEach(fl=>{
  const D=JSON.parse(fl.querySelector('script.fldata').textContent); const rows=fl.querySelector('.rows'); const ov=fl.querySelector('svg.ov'); const hint=fl.querySelector('.hint');
  const G={change:['◆','s-ch'],ask:['◇','s-ak'],rule:['◈','s-ru'],store:['⬇','s-st'],out:['→','s-ou'],'other-group':['→','s-ou'],job:['↪','s-jb'],own:['↳','s-ow'],value:['·','s-va'],other:['·','s-va'],fills:['↧','s-fi']};
  const COL={change:'var(--ens)',ask:'var(--ens)',rule:'var(--ens)',store:'var(--rps)',out:'var(--ho)','other-group':'var(--ho)',job:'var(--ucs)',fills:'var(--rps)'};
  const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  let pinned=null;
  const draw=(only)=>{ov.innerHTML='';if(!fl.classList.contains('sel')||!only)return;const box=rows.getBoundingClientRect();ov.setAttribute('width',box.width);ov.setAttribute('height',box.height);ov.style.left=rows.offsetLeft+'px';ov.style.top=rows.offsetTop+'px';
    const src=only.classList.contains('a')?[only]:[...only.querySelectorAll('.a[data-to]'),...[...rows.querySelectorAll('.cd:not(.off) .a[data-to]')].filter(a=>a.dataset.to===only.dataset.id)];
    src.forEach(a=>{if(!a.dataset.to||a.dataset.t==='own')return;const t=rows.querySelector(`.cd:not(.off)[data-id="${CSS.escape(a.dataset.to)}"]`);if(!t||t.contains(a))return;
      const tm=a.dataset.m?t.querySelector(`.a[data-m="${CSS.escape(a.dataset.m)}"]`):null;const tgt=(tm&&tm.offsetParent)?tm:t;
      const r1=a.getBoundingClientRect(),r2=tgt.getBoundingClientRect();if(!r1.width||!r2.width)return;
      const x1=r1.left-box.left+Math.min(r1.width,a.scrollWidth)+4,y1=r1.top-box.top+r1.height/2,x2=r2.left-box.left-3,y2=r2.top-box.top+r2.height/2;
      const p=document.createElementNS('http://www.w3.org/2000/svg','path');const dx=Math.max(30,Math.abs(x2-x1)*.35);
      p.setAttribute('d',`M${x1} ${y1}C${x1+dx} ${y1} ${x2-dx} ${y2} ${x2} ${y2}`);p.setAttribute('stroke-width','2');p.setAttribute('stroke',COL[a.dataset.t]||'var(--ln)');ov.appendChild(p)})};
  const show=w=>{rows.querySelectorAll('.cd').forEach(c=>{c.classList.add('off');c.querySelector('.ar').innerHTML=''});
    if(!w){fl.classList.remove('sel');rows.querySelectorAll('.cd').forEach(c=>c.classList.remove('off'));rows.querySelectorAll('.lr').forEach(r=>r.hidden=false);hint.textContent=D.hint;ov.innerHTML='';return}
    fl.classList.add('sel');hint.innerHTML=`<b>${esc(w.name)}</b>: ${w.route.cards.length} classes in ${new Set(w.route.cards.map(c=>c.layer)).size} layers`+(w.route.groups.length?`, calls ${esc(w.route.groups.join(', '))}`:'');
    w.route.cards.forEach((c,i)=>{const el=rows.querySelector(`.cd[data-id="${CSS.escape(c.id)}"]`);if(!el)return;el.classList.remove('off');el.style.order=i;
      let h='';c.rows.forEach(r=>{if(r.type==='part'){h+=`<div class="a pt">${esc(r.call)}</div>`;return}const [g,cl]=G[r.type]||['·','s-va'];
        const tgt=(r.type==='out'||r.type==='other-group')?'grp:'+r.to_group:r.to;
        h+=`<div class="a" data-t="${r.type}" data-to="${esc(tgt||'')}" data-m="${esc(r.member||'')}" title="${esc(r.call+(r.when?'  if '+r.when:''))}"><span class="${cl}">${g}</span> ${esc(r.call)}${r.when?` <span class="w">if ${esc(r.when)}</span>`:''}</div>`});
      c.members.forEach(x=>{const [g,cl]=G[x.type]||['·','s-va'];const lg=Object.entries(x.logic||{}).map(([k,v])=>v+' '+k+(v>1?'s':'')).join(', ');
        h+=`<div class="a" data-m="${esc(x.member)}"><span class="${cl}">${g}</span> ${esc(x.member)}${lg?` <span class="lg2">${esc(lg)}</span>`:''}</div>`});
      el.querySelector('.ar').innerHTML=h});
    w.route.groups.forEach(g=>{const el=rows.querySelector(`.cd[data-id="grp:${CSS.escape(g)}"]`);if(el)el.classList.remove('off')});
    rows.querySelectorAll('.lr').forEach(r=>r.hidden=!r.querySelector('.cd:not(.off)'));
    rows.querySelectorAll('.cd:not(.off), .cd:not(.off) .a').forEach(e=>{e.onmouseenter=ev=>{ev.stopPropagation();draw(e)};e.onmouseleave=()=>draw(null)})};
  fl.querySelectorAll('.wy2').forEach(e=>{const w=D.ways[e.dataset.w];
    e.addEventListener('mouseenter',()=>{if(!pinned)show(w)});e.addEventListener('mouseleave',()=>{if(!pinned)show(null)});
    e.addEventListener('click',()=>{if(pinned===e){pinned=null;e.classList.remove('pin');show(null);return}fl.querySelectorAll('.wy2.pin').forEach(x=>x.classList.remove('pin'));pinned=e;e.classList.add('pin');show(w)})});
  rows.querySelectorAll('.cd[data-cls]').forEach(c=>c.querySelector('.cn2').addEventListener('click',ev=>{ev.stopPropagation();const sec=fl.closest('section');const b=sec.querySelector('.mvtabs button[data-v=classes]');if(b)b.click();const g=sec.querySelector(`svg.mv g.ch[data-tid="${c.dataset.cls}"]`);if(g){g.scrollIntoView({block:'center'});g.dispatchEvent(new MouseEvent('mouseenter'))}}));
  show(null);
});
"""

def draw_flow(m, rows, rowname, frame, pair_id, lcss):
    V = json.load(open(os.path.join(R, 'map/derived/work.json'))).get(m)
    if not V or not any(w.get('route', {}).get('cards') for w in V['ways']): return None
    order = [n for n, _, _ in rows]
    cards = collections.OrderedDict(); groups = []
    for w in V['ways']:
        for c in w['route']['cards']:
            if c['group'] != m: c = dict(c, layer='__host')
            cards.setdefault(c['id'], c)
        for g in w['route']['groups']:
            if g not in groups: groups.append(g)
    layers = (['__host'] if any(c['layer'] == '__host' for c in cards.values()) else []) + [l for l in order if any(c['layer'] == l for c in cards.values())]
    layers += sorted({c['layer'] for c in cards.values()} - set(layers))
    rank = {'entry': 0, 'job': 1, 'store': 2, 'domain': 3, 'access': 4}
    html = []
    for l in layers:
        cs = sorted([c for c in cards.values() if c['layer'] == l], key=lambda c: (rank.get(c['role'], 5), c['name']))
        label = frame if l == '__host' else rowname(m, l)
        html.append(f'<div class="lr"><div class="ln2 lay {lcss.get(l, "ad")}"><span class="lt">{esc(label)}</span></div><div class="cs2">'
                    + ''.join(f'<div class="cd r-{c["role"]}" data-id="{esc(c["id"])}" data-cls="{esc(c["id"])}"><span class="cn2" style="cursor:pointer">{esc(c["name"])}</span><span class="ck">{esc(c["kind"].replace("-", " "))}</span><div class="ar"></div></div>' for c in cs)
                    + '</div></div>')
    if groups:
        html.append('<div class="lr"><div class="ln2">Other groups</div><div class="cs2">' + ''.join(f'<div class="cd r-group" data-id="grp:{esc(g)}"><span class="cn2">{esc(g)}</span><div class="ar"></div></div>' for g in groups) + '</div></div>')
    ways = {}; wl = []; byw = collections.OrderedDict()
    for i, w in enumerate(V['ways']):
        ways[str(i)] = {'name': w['name'].replace('{group}', '') or '/', 'route': w['route']}
        byw.setdefault(w['written_in'] or '?', []).append((i, w))
    for grp, ws in byw.items():
        wl.append(f'<div class="wg2">{esc(grp)}</div>')
        for i, w in ws:
            g = {'http': '●', 'background': '▲', 'operator': '■'}.get(w['kind'], '·'); nm = w['name'].replace('{group}', '') or '/'
            wl.append(f'<div class="wy2" data-w="{i}" title="{esc(nm)}">{g} {esc(nm)}' + ('' if w['jobs'] else ' <span class="nj">(no job)</span>') + '</div>')
    hint = f'Point at a way in to open the classes its work passes through; click to keep it open. {len(cards)} classes take part in the work of {m}.'
    data_js = json.dumps({'ways': ways, 'hint': hint}, separators=(',', ':')).replace('</', '<\\/')
    return (f'<div class="fl"><div class="wl2"><div class="hd2" style="font-weight:500;color:var(--mu);font-size:12px">WAYS IN</div>{"".join(wl)}</div>'
            f'<div><div class="hint"></div><div class="rows">{"".join(html)}</div></div><svg class="ov"></svg><script type="application/json" class="fldata">{data_js}</script></div>')

FLOW_NOTE = ('<p class="note"><b>How to read it.</b> Rows are the layers of the group (and the host on top when it holds ways in). Each row lists the classes that take part in the work. '
             '<b>Point at a way in</b> on the left and only the classes its work passes through stay, each opened to show what it does there, in the order the code is written: '
             '◆ changes a domain object, ◇ asks one, ◈ asks a domain service, ⬇ loads or saves through the group’s own interface, ↧ the method that fills that interface in, → calls another group, ↪ runs a job, ↳ continues in its own method, · makes or reads a value. '
             'A domain object lists the methods this route calls on it, with the decisions and field writes inside each. Point at an action or a class to draw the lines to what it reaches. Click a way in to keep it open; click a class name to find it among the classes.</p>'
             '<p class="note"><b>Limits.</b> A job is a class of kind application-service, found by a rule over its calls (it saves, changes a domain object, or runs calls on several classes), not by its folder. '
             'Adding to a list is not counted as a change yet. Where a store writes its schema is not traced through the database context yet.</p>')


# ===================================================================================================================
# The flow diagram (replaces the flow list). Every class that takes part in the group's work is always on screen, as a
# collapsed chip in its layer. Picking a way in opens, in place, the chips of the classes its work passes through: each
# becomes a small diagram of its steps in order (what each takes and gives), and arrows run from each step to the
# method of the class it triggers. Facts: work.json routes.
# ===================================================================================================================
FXCSS = """.fx{display:grid;grid-template-columns:260px 1fr;gap:16px;margin-top:6px}.fx .wl2{font-size:12px;max-height:85vh;overflow:auto;padding-right:6px;position:sticky;top:6px;align-self:start}
.fx .wg2{font-weight:500;color:var(--rut);margin:10px 0 2px}.fx .wy2{padding:2px 6px;border-radius:6px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fx .wy2:hover{background:var(--uc)}.fx .wy2.pin{background:var(--uc);outline:1px solid var(--ucs)}.fx .wy2 .nj{color:var(--mu)}
.fx .rows{position:relative}.fx .lr{border:1px solid var(--bd);border-radius:10px;background:var(--mod);padding:8px 10px 12px;margin-bottom:14px}.fx .lr>.ln2{font-size:12.5px;font-weight:500;margin-bottom:8px}
.fx .cs2{display:flex;flex-wrap:wrap;gap:10px 26px;align-items:flex-start}.fx .cd{border:1px solid var(--bd);border-radius:7px;background:var(--bg);font-size:11.5px;padding:3px 8px;transition:opacity .15s}
.fx.sel .cd:not(.open){opacity:.35}.fx .cd .cn2{font-weight:500;cursor:pointer}.fx .cd .ck{color:var(--mu);font-size:10px;margin-left:6px}.fx .cd .dg{display:none}.fx .cd.open .dg{display:block;margin-top:6px}.fx .cd.open{padding:6px 10px 8px;max-width:460px}
.fx .r-entry{border-color:var(--rus);background:var(--ru)}.fx .r-entry>.cn2{color:var(--rut)}.fx .r-job{border-color:var(--ucs);background:var(--uc)}.fx .r-job>.cn2{color:var(--uct)}.fx .r-store{border-color:var(--ucs);border-style:dashed}.fx .r-store>.cn2{color:var(--uct)}
.fx .r-domain{border-color:var(--ens);background:var(--en)}.fx .r-domain>.cn2{color:var(--ent)}.fx .r-access{border-color:var(--rps);background:var(--rp)}.fx .r-access>.cn2{color:var(--rpt)}.fx .r-group{border-color:var(--ho);background:var(--hof)}.fx .r-group>.cn2{color:var(--ho)}
.fx .nd{position:relative;background:var(--bg);border:1px solid var(--bd);border-radius:6px;padding:3px 7px;margin:0 0 10px 0;max-width:420px}.fx .nd:not(:last-child)::after{content:'';position:absolute;left:14px;bottom:-10px;height:9px;border-left:1.5px solid var(--ln)}
.fx .nd.hdr{background:transparent;border:none;padding:0 2px;margin-bottom:6px;font-style:italic;color:var(--mu)}.fx .nd.hdr::after{display:none}.fx .nd.faint{border-style:dotted;opacity:.75}
.fx .nd .c{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fx .nd .d{font-size:10.5px;color:var(--mu);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fx .nd .d b{font-weight:500;color:var(--fg)}.fx .nd .if{font-size:10.5px;color:var(--co);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fx .nd.t-change,.fx .nd.t-ask,.fx .nd.t-rule{border-color:var(--ens)}.fx .nd.t-store,.fx .nd.t-fills{border-color:var(--rps)}.fx .nd.t-out,.fx .nd.t-other-group{border-color:var(--ho)}.fx .nd.t-job{border-color:var(--ucs)}
.fx .s-ch,.fx .s-ak,.fx .s-ru{color:var(--ens)}.fx .s-st,.fx .s-fi{color:var(--rps)}.fx .s-ou{color:var(--ho)}.fx .s-jb{color:var(--ucs)}.fx .s-ow,.fx .s-va{color:var(--mu)}
.fx svg.ov{position:absolute;left:0;top:0;pointer-events:none;overflow:visible}.fx svg.ov path{fill:none;stroke-width:1.5;stroke-linejoin:round}.fx svg.ov path.dash{stroke-dasharray:4 3}.fx .hint{color:var(--mu);font-size:12.5px;margin:2px 0 8px;min-height:18px}"""
CSS += FXCSS
JS += r"""
document.querySelectorAll('.fx').forEach(fx=>{
  const D=JSON.parse(fx.querySelector('script.fxdata').textContent); const rows=fx.querySelector('.rows'); const ov=fx.querySelector('svg.ov'); const hint=fx.querySelector('.hint');
  const G={change:['◆','s-ch'],ask:['◇','s-ak'],rule:['◈','s-ru'],store:['⬇','s-st'],out:['→','s-ou'],'other-group':['→','s-ou'],job:['↪','s-jb'],own:['↳','s-ow'],value:['·','s-va'],other:['·','s-va'],fills:['↧','s-fi']};
  const COL={change:'var(--ens)',ask:'var(--ens)',rule:'var(--ens)',store:'var(--rps)',out:'var(--ho)','other-group':'var(--ho)',job:'var(--ucs)',fills:'var(--rps)'};
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const data=(tk,gv)=>(tk&&tk.length?`takes <b>${esc(tk.join(', '))}</b>`:'')+(gv?`${tk&&tk.length?' · ':''}gives <b>${esc(gv)}</b>`:'');
  let pinned=null, arrows=[];
  const node=(r,isMember)=>{const [g,cl]=G[r.type]||['·','s-va'];const faint=(r.type==='value'||r.type==='other')?' faint':'';
    const lg=isMember?Object.entries(r.logic||{}).map(([k,v])=>v+' '+k+(v>1?'s':'')).join(', '):'';const tgt=(r.type==='out'||r.type==='other-group')?'grp:'+r.to_group:(r.to||'');
    return `<div class="nd t-${r.type}${faint}" data-m="${esc(r.member)}" data-t="${r.type}" data-to="${esc(isMember?'':tgt)}" title="${esc((r.call||r.member)+(r.when?'\nonly if '+r.when:''))}"><div class="c"><span class="${cl}">${g}</span> ${esc(isMember?r.member:r.call)}${lg?` <span class="d">${esc(lg)}</span>`:''}</div>`+
      (data(r.takes,r.gives)?`<div class="d">${data(r.takes,r.gives)}</div>`:'')+(r.when?`<div class="if">if ${esc(r.when)}</div>`:'')+'</div>'};
  const draw=()=>{ov.innerHTML='';if(!pinned&&!fx.classList.contains('sel'))return;const box=rows.getBoundingClientRect();ov.setAttribute('width',box.width);ov.setAttribute('height',box.height);ov.style.left='0px';ov.style.top='0px';
    const NS='http://www.w3.org/2000/svg';const defs=document.createElementNS(NS,'defs');defs.innerHTML=Object.entries(COL).map(([k,c])=>`<marker id="fxa-${k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M1 1L9 5L1 9z" fill="${c}"/></marker>`).join('');ov.appendChild(defs);
    const R=e=>{const r=e.getBoundingClientRect();return {l:r.left-box.left,r:r.right-box.left,t:r.top-box.top,b:r.bottom-box.top}};const used={};
    arrows.forEach(([a,t,type],k)=>{const ca=a.closest('.cd'),ct=t.closest('.cd'),rt=t.closest('.lr');if(ca===ct)return;
      const A=R(a),T=R(t),CA=R(ca),CT=R(ct),RT=R(rt);const x1=A.r,y1=(A.t+A.b)/2,y2=(T.t+T.b)/2;
      const gk=used[ca.dataset.id]=(used[ca.dataset.id]||0)+1;const gx=CA.r+6+gk*5;const tk=used['t'+ct.dataset.id]=(used['t'+ct.dataset.id]||0)+1;
      const tx=CT.l-6-tk*4;const gy=CT.t-5-((k%5)*3);
      const p=document.createElementNS(NS,'path');p.setAttribute('d',`M${x1} ${y1}H${gx}V${gy}H${tx}V${y2}H${T.l-2}`);p.setAttribute('stroke',COL[type]||'var(--ln)');
      if(type==='fills')p.classList.add('dash');p.setAttribute('marker-end',`url(#fxa-${type})`);ov.appendChild(p)})};
  const show=w=>{rows.querySelectorAll('.cd').forEach(c=>{c.classList.remove('open');c.querySelector('.dg').innerHTML=''});arrows=[];
    if(!w){fx.classList.remove('sel');hint.textContent=D.hint;ov.innerHTML='';return}
    fx.classList.add('sel');hint.innerHTML=`<b>${esc(w.name)}</b>: ${w.route.cards.length} classes in ${new Set(w.route.cards.map(c=>c.layer)).size} layers`+(w.route.groups.length?`, and ${esc(w.route.groups.join(', '))}`:'');
    w.route.cards.forEach(c=>{const el=rows.querySelector(`.cd[data-id="${CSS.escape(c.id)}"]`);if(!el)return;el.classList.add('open');
      let h='';c.rows.forEach(r=>{if(r.type==='part'){h+=`<div class="nd hdr" data-m="${esc(r.member)}"><div class="c">${esc(r.call)}</div>${data(r.takes,r.gives)?`<div class="d">${data(r.takes,r.gives)}</div>`:''}</div>`;return}h+=node(r,false)});
      c.members.forEach(x=>h+=node(x,true));el.querySelector('.dg').innerHTML=h;el.dataset.fills=c.fills_for||''});
    w.route.groups.forEach(g=>{const el=rows.querySelector(`.cd[data-id="grp:${CSS.escape(g)}"]`);if(el)el.classList.add('open')});
    rows.querySelectorAll('.cd.open .nd[data-to]').forEach(a=>{const t=a.dataset.to,type=a.dataset.t;if(!t||!COL[type])return;const tc=rows.querySelector(`.cd.open[data-id="${CSS.escape(t)}"]`);if(!tc)return;
      const tn=tc.querySelector(`.nd[data-m="${CSS.escape(a.dataset.m)}"]`)||tc;arrows.push([a,tn,type])});
    rows.querySelectorAll('.cd.open[data-fills]').forEach(ac=>{const f=ac.dataset.fills;if(!f)return;const sc=rows.querySelector(`.cd.open[data-id="${CSS.escape(f)}"]`);if(!sc)return;
      ac.querySelectorAll('.nd[data-m]').forEach(n=>{const s=sc.querySelector(`.nd[data-m="${CSS.escape(n.dataset.m)}"]`);if(s)arrows.push([s,n,'fills'])})});
    requestAnimationFrame(draw)};
  fx.querySelectorAll('.wy2').forEach(e=>{const w=D.ways[e.dataset.w];
    e.addEventListener('mouseenter',()=>{if(!pinned)show(w)});e.addEventListener('mouseleave',()=>{if(!pinned)show(null)});
    e.addEventListener('click',()=>{if(pinned===e){pinned=null;e.classList.remove('pin');show(null);return}fx.querySelectorAll('.wy2.pin').forEach(x=>x.classList.remove('pin'));pinned=e;e.classList.add('pin');show(w)})});
  rows.querySelectorAll('.cd[data-cls] .cn2').forEach(n=>n.addEventListener('click',ev=>{ev.stopPropagation();const c=n.closest('.cd');const sec=fx.closest('section');const b=sec.querySelector('.mvtabs button[data-v=classes]');if(b)b.click();const g=sec.querySelector(`svg.mv g.ch[data-tid="${c.dataset.cls}"]`);if(g){g.scrollIntoView({block:'center'});g.dispatchEvent(new MouseEvent('mouseenter'))}}));
  new ResizeObserver(()=>draw()).observe(rows); show(null);
});
"""

def draw_flow2(m, rows, rowname, frame, pair_id, lcss):
    V = json.load(open(os.path.join(R, 'map/derived/work.json'))).get(m)
    if not V or not any(w.get('route', {}).get('cards') for w in V['ways']): return None
    order = [n for n, _, _ in rows]; cards = collections.OrderedDict(); groups = []
    for w in V['ways']:
        for c in w['route']['cards']:
            cards.setdefault(c['id'], dict(c, layer='__host') if c['group'] != m else c)
        for g in w['route']['groups']:
            if g not in groups: groups.append(g)
    layers = (['__host'] if any(c['layer'] == '__host' for c in cards.values()) else []) + [l for l in order if any(c['layer'] == l for c in cards.values())]
    layers += sorted({c['layer'] for c in cards.values()} - set(layers))
    rank = {'entry': 0, 'job': 1, 'store': 2, 'domain': 3, 'access': 4}
    html = []
    for l in layers:
        cs = sorted([c for c in cards.values() if c['layer'] == l], key=lambda c: (rank.get(c['role'], 5), c['name']))
        html.append(f'<div class="lr"><div class="ln2 lay {lcss.get(l, "ad")}"><span class="lt">{esc(frame if l == "__host" else rowname(m, l))}</span></div><div class="cs2">'
                    + ''.join(f'<div class="cd r-{c["role"]}" data-id="{esc(c["id"])}" data-cls="{esc(c["id"])}"><span class="cn2">{esc(c["name"])}</span><span class="ck">{esc(c["kind"].replace("-", " "))}</span><div class="dg"></div></div>' for c in cs)
                    + '</div></div>')
    if groups:
        html.append('<div class="lr"><div class="ln2">Other groups</div><div class="cs2">' + ''.join(f'<div class="cd r-group" data-id="grp:{esc(g)}"><span class="cn2">{esc(g)}</span><div class="dg"></div></div>' for g in groups) + '</div></div>')
    ways = {}; wl = []; byw = collections.OrderedDict()
    for i, w in enumerate(V['ways']):
        ways[str(i)] = {'name': w['name'].replace('{group}', '') or '/', 'route': w['route']}
        byw.setdefault(w['written_in'] or '?', []).append((i, w))
    for grp, ws in byw.items():
        wl.append(f'<div class="wg2">{esc(grp)}</div>')
        for i, w in ws:
            g = {'http': '●', 'background': '▲', 'operator': '■'}.get(w['kind'], '·'); nm = w['name'].replace('{group}', '') or '/'
            wl.append(f'<div class="wy2" data-w="{i}" title="{esc(nm)}">{g} {esc(nm)}' + ('' if w['jobs'] else ' <span class="nj">(no job)</span>') + '</div>')
    hint = f'Point at a way in to open what happens, in place; click to keep it open. {len(cards)} classes take part in the work of {m}.'
    data_js = json.dumps({'ways': ways, 'hint': hint}, separators=(',', ':')).replace('</', '<\\/')
    return (f'<div class="fx"><div class="wl2"><div style="font-weight:500;color:var(--mu);font-size:12px">WAYS IN</div>{"".join(wl)}</div>'
            f'<div><div class="hint"></div><div class="rows">{"".join(html)}<svg class="ov"></svg></div></div><script type="application/json" class="fxdata">{data_js}</script></div>')

FX_NOTE = ('<p class="note"><b>How to read it.</b> Rows are the layers. Every class that takes part in the work of this group is always shown, as a small chip. '
           '<b>Point at a way in</b> (click to keep it open) and the classes its work passes through open in place; the rest fade. Inside each, its steps run top to bottom in the order the code is written, each saying what it takes and gives, and the condition it sits under in coral. '
           'Arrows run from a step to the method it triggers in another class: ◆ changes a domain object, ◇ asks one, ◈ asks a domain service, ⬇ loads or saves through the group’s own interface, '
           'dashed green from the interface to the method that fills it in, ↪ runs a job, → calls another group. Dotted steps make or read a value and trigger nothing else in the picture. '
           'A domain object, an interface or the class that fills it in lists the methods this way in reaches, with the decisions and writes inside each. Click a class name to find it among the classes.</p>'
           '<p class="note"><b>Limits.</b> A job is a class of kind application-service, found by a rule over its calls, not by its folder. Loading through a helper (such as <code>LeadKey.In</code>) shows as a plain step. '
           'Adding to a list is not counted as a change yet. Where a store writes its schema is not traced through the database context yet.</p>')
