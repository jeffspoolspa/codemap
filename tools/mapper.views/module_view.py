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
            o.append(f'<g class="ch {FCSS[f]}" data-i="{idx[t]}"><title>{esc(tip)}</title><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2"/></g>'); continue
        name = E[t]['name']; room = int((w - 12 - (len(glyph) * 7 + 3 if glyph else 0) - 8 * len(touch.get(t, {}))) / 5.9)
        label = name if len(name) <= room else name[:max(3, room - 1)] + '…'
        marks = ''.join(f'<circle class="mk {"w" if wr else "r"}" cx="{x + w - 7 - 8 * j}" cy="{y + h / 2}" r="2.6"/>' if typ == 'schema' else f'<rect class="mk p" x="{x + w - 9.5 - 8 * j}" y="{y + h / 2 - 2.5}" width="5" height="5"/>'
                        for j, ((typ, n), wr) in enumerate(touch.get(t, {}).items()))
        gl = f'<text class="gw{" h" if hostw else ""}" x="{x + 5}" y="{y + 14}">{glyph}</text>' if glyph else ''
        o.append(f'<g class="ch {FCSS[f]}" data-i="{idx[t]}"><title>{esc(tip)}</title><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4"/>{gl}'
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
