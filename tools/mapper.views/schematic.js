// ============================================================ schematic sheets (rules: skills/codemap/schematic.yaml)
// Layout by ELK (layered, left to right, orthogonal wires, fixed pin sides). Rails, taps and off-sheet flags are
// drawn by the rules below, never as wires. Every part, pin, wire and direction is a fact; names marked draft are
// the factory reading.
const UC = (DATA.factory || {}).usecases || [];
const ucById = new Map(UC.map(u => [u.id, u]));
const elk = typeof ELK !== 'undefined' ? new ELK() : null;
const ROOT_OPTS = {
  'elk.algorithm': 'layered', 'elk.direction': 'RIGHT', 'elk.edgeRouting': 'ORTHOGONAL',
  'elk.hierarchyHandling': 'INCLUDE_CHILDREN', 'elk.json.edgeCoords': 'ROOT',
  'elk.layered.spacing.nodeNodeBetweenLayers': '90', 'elk.spacing.nodeNode': '40', 'elk.spacing.edgeEdge': '14',
  'elk.layered.spacing.edgeNodeBetweenLayers': '24', 'elk.spacing.edgeLabel': '6',
  'elk.layered.crossingMinimization.strategy': 'LAYER_SWEEP', 'elk.layered.nodePlacement.strategy': 'NETWORK_SIMPLEX',
  'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES', 'elk.padding': '[top=20,left=20,bottom=20,right=20]'};
const tw = (s, px = 7) => Math.ceil(String(s || '').length * px);
let sheetToken = 0, SPEC = new Map();

// node specs: {id, sym, title, lines[], w, h, ports[], onClick, cls, children[]}
function node(id, sym, title, lines = [], extra = {}) {
  const w = extra.w || Math.max(150, tw(title, 8) + 34, ...lines.map(l => tw(l, 6.6) + 28));
  const h = extra.h || (sym === 'store' ? 78 : sym === 'flag' || sym === 'door' || sym === 'outside' ? 34 + Math.max(0, lines.length) * 14 : 40 + lines.length * 16);
  const n = {id, sym, title, lines, w, h, ...extra};
  SPEC.set(id, n);
  return {id, width: w, height: h, layoutOptions: {'elk.portConstraints': 'FIXED_SIDE'}, ports: n.ports || [],
          ...(n.children ? {children: n.children, layoutOptions: {'elk.padding': '[top=44,left=18,bottom=18,right=18]', 'elk.portConstraints': 'FIXED_SIDE'}} : {})};
}
const port = (id, side) => ({id, width: 6, height: 6, layoutOptions: {'elk.port.side': side}});
function edge(id, s, t, label, opts = {}) {
  const e = {id, sources: [s], targets: [t]};
  if (label) e.labels = [{text: label, width: tw(label, 6.4) + 8, height: 16}];
  SPEC.set(id, {s, t, ...opts, label});
  return e;
}

async function renderSheet(graph, after) {
  const my = ++sheetToken;
  root.selectAll('*').remove(); sel = null; layout = null;
  if (!elk) { root.append('text').attr('x', 20).attr('y', 40).text('Layout engine (ELK) did not load.'); return; }
  const res = await elk.layout({id: 'root', layoutOptions: graph.layoutOptions || ROOT_OPTS, children: graph.children, edges: graph.edges});
  if (my !== sheetToken) return;
  const gF = root.append('g'), gE = root.append('g'), gN = root.append('g'), gL = root.append('g');
  const abs = new Map();
  const walk = (n, ox, oy, depth) => {
    for (const c of n.children || []) {
      const a = {...c, x: c.x + ox, y: c.y + oy}; abs.set(c.id, a);
      const s = SPEC.get(c.id) || {};
      drawSym(c.children && c.children.length ? gF : gN, a, s, depth);
      walk(c, a.x, a.y, depth + 1);
    }
  };
  walk(res, 0, 0, 0);
  res.abs = abs;
  const allEdges = [];
  const collect = n => { for (const e of n.edges || []) allEdges.push(e); for (const c of n.children || []) collect(c); };
  collect(res);
  for (const e of allEdges) {
    const s = SPEC.get(e.id) || {};
    const off = e.container && e.container !== 'root' && abs.get(e.container) ? abs.get(e.container) : {x: 0, y: 0};
    for (const sec0 of e.sections || []) {
      const sh = p => ({x: p.x + off.x, y: p.y + off.y});
      const sec = {startPoint: sh(sec0.startPoint), endPoint: sh(sec0.endPoint), bendPoints: (sec0.bendPoints || []).map(sh)};
      const pts = [sec.startPoint, ...(sec.bendPoints || []), sec.endPoint];
      const d = 'M' + pts.map(p => `${p.x},${p.y}`).join('L');
      gE.append('path').attr('class', 'wire ' + (s.cls || '')).attr('d', d).attr('data-s', s.s).attr('data-t', s.t)
        .attr('stroke-width', s.width || 1.6)
        .attr('marker-end', s.arrow === 'none' || s.arrow === 'back' ? null : 'url(#ah)')
        .attr('marker-start', s.arrow === 'both' || s.arrow === 'back' ? 'url(#ahs)' : null)
        .on('click', ev => { ev.stopPropagation(); s.onClick && s.onClick(); })
        .append('title').text(s.title || s.label || '');
    }
    for (const lb of e.labels || []) {
      gL.append('text').attr('class', 'wlabel' + (s.cls ? ' ' + s.cls : '')).attr('x', lb.x + off.x + 4).attr('y', lb.y + off.y + 12).text(lb.text)
        .on('click', ev => { ev.stopPropagation(); s.onClick && s.onClick(); });
    }
  }
  const W = res.width, H = res.height;
  if (after) after(res, {gF, gE, gN, gL});
  return res;
}
function drawSym(g0, c, s, depth) {
  const g = g0.append('g').attr('class', 'sym ' + (s.sym || '') + ' ' + (s.cls || '')).attr('data-id', c.id).attr('transform', `translate(${c.x},${c.y})`)
    .on('click', ev => { ev.stopPropagation(); s.onClick && s.onClick(); });
  const w = c.width, h = c.height;
  if (s.sym === 'frame') {
    g.append('rect').attr('class', 'frame').attr('width', w).attr('height', h);
    g.append('text').attr('class', 'ft').attr('x', 14).attr('y', 22).text(s.title);
    if (s.lines[0]) g.append('text').attr('class', 'fs').attr('x', 14 + tw(s.title, 8.4) + 10).attr('y', 22).text(s.lines[0]);
  } else if (s.sym === 'store') {
    g.append('path').attr('d', `M0,10 v${h - 20} a${w / 2},10 0 0 0 ${w},0 v-${h - 20}`);
    g.append('ellipse').attr('cx', w / 2).attr('cy', 10).attr('rx', w / 2).attr('ry', 10);
    g.append('text').attr('class', 'st').attr('x', w / 2).attr('y', 36).attr('text-anchor', 'middle').text(s.title);
    s.lines.forEach((l, i) => g.append('text').attr('class', 'ss').attr('x', w / 2).attr('y', 52 + i * 13).attr('text-anchor', 'middle').text(l));
  } else if (s.sym === 'flag' || s.sym === 'outside' || s.sym === 'door') {
    const tip = 12;
    g.append('path').attr('d', s.sym === 'door' ? `M0,0H${w - tip}L${w},${h / 2}L${w - tip},${h}H0Z` : `M0,0H${w - tip}L${w},${h / 2}L${w - tip},${h}H0Z`);
    g.append('text').attr('class', 'st').attr('x', 10).attr('y', 21).text(s.title);
    s.lines.forEach((l, i) => g.append('text').attr('class', 'ss').attr('x', 10).attr('y', 35 + i * 14).text(l));
  } else {
    g.append('rect').attr('class', 'body').attr('width', w).attr('height', h);
    if (s.sym === 'gateway') { g.append('line').attr('class', 'bar').attr('x1', w - 6).attr('x2', w - 6).attr('y1', 0).attr('y2', h); g.append('line').attr('class', 'bar').attr('x1', w - 10).attr('x2', w - 10).attr('y1', 0).attr('y2', h); }
    g.append('text').attr('class', 'st').attr('x', 12).attr('y', 22).text(s.title);
    if (s.tag) g.append('text').attr('class', 'tag2').attr('x', w - (s.sym === 'gateway' ? 16 : 10)).attr('y', 21).attr('text-anchor', 'end').text(s.tag);
    s.lines.forEach((l, i) => g.append('text').attr('class', i === 0 && s.plateFirst ? 'sp' : 'ss').attr('x', 12).attr('y', 42 + i * 16).text(l));
  }
  if (s.title) g.append('title').text([s.title, ...(s.lines || [])].join('\n'));
}
function fitBox(b) {               // b = {x, y, w, h} in sheet coordinates
  const VW = svg.node().clientWidth, VH = svg.node().clientHeight;
  const k = Math.max(0.35, Math.min(1.1, (VW - 30) / b.w, (VH - 30) / b.h));
  const tx = (VW - b.w * k) / 2 > 15 ? (VW - b.w * k) / 2 - b.x * k : 15 - b.x * k;
  svg.call(zoom.transform, d3.zoomIdentity.translate(tx, 15 - b.y * k).scale(k));
}
function fitSheet(res) { fitBox({x: 0, y: 0, w: res.width, h: res.height}); }

// ------------------------------------------------------------ rules: what is a rail, what is a flag
const mods = Object.keys(FF.modules);
const stationsOnTop = () => {
  const order = (FR.line || {}).order || [];
  return mods.filter(m => roleOf(m) === 'station').sort((a, b) => (order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99));
};
function touches(m, set) { return [...new Set(FF.conveyors.filter(c => c.owner === m && set.includes(c.other) || c.other === m && set.includes(c.owner)).map(c => c.owner === m ? c.other : c.owner))]; }
function railsFor(set) {          // schematic.yaml connections.rail
  return mods.filter(m => !set.includes(m) && roleOf(m) !== 'wiring' && roleOf(m) !== 'workshop' &&
    (roleOf(m) === 'registry' || roleOf(m) === 'clock' || touches(m, set).length >= 3));
}
const railColor = m => roleOf(m) === 'clock' ? '#ba7517' : roleOf(m) === 'registry' ? css('domain') : css('adapter');

// ------------------------------------------------------------ top sheet
async function drawTop() {
  SPEC = new Map();
  const st = stationsOnTop(), rails = railsFor(st);
  const flagsOf = m => touches(m, mods.filter(x => !st.includes(x) && !rails.includes(x) && roleOf(x) !== 'wiring'));
  const children = [], edges = [];
  st.forEach((m, i) => {
    const r = FR.modules[m] || {}, f = FF.modules[m];
    const ps = [];
    const caps = (r.capabilities || []).map(c => `▸ ${c.name}`);
    children.push(node(m, 'station', m, [r.plate || '', ...caps, `${(f.commands || []).length} commands · ${Object.keys(f.storage || {}).join(', ') || 'no tables'}`],
      {w: 280, tag: 'station', plateFirst: true, onClick: () => go('station', m), ports: ps, cls: 'main'}));
  });
  // wires: only between parts on this sheet (stations)
  for (const c of FF.conveyors) {
    if (!st.includes(c.owner) || !st.includes(c.other)) continue;
    const f = flowOf(c), from = f === 'pull' ? c.other : c.owner, to = f === 'pull' ? c.owner : c.other;
    const nf = children.find(n => n.id === from), nt = children.find(n => n.id === to);
    nf.ports.push(port(`${c.id}:o`, 'EAST')); nt.ports.push(port(`${c.id}:i`, 'WEST'));
    edges.push(edge(`w:${c.id}`, `${c.id}:o`, `${c.id}:i`, goodsOf(c),
      {arrow: f === 'both' ? 'both' : 'end', width: 1.4 + Math.log2(c.weight + 1) * 0.8, onClick: () => panelConveyor(c), title: `${c.owner} ⟷ ${c.other}`}));
  }
  const res = await renderSheet({children, edges});
  if (!res) return;
  // rails over the sheet, taps down into each station that uses them
  const top = Math.min(...res.children.map(c => c.y)), RG = 30, R0 = top - 30 - rails.length * RG;
  const x0 = Math.min(...res.children.map(c => c.x)) - 320, x1 = Math.max(...res.children.map(c => c.x + c.width)) + 40;
  const gR = root.insert('g', ':first-child');
  rails.forEach((m, ri) => {
    const y = R0 + ri * RG, col = railColor(m);
    const g = gR.append('g').attr('class', 'rail').on('click', ev => { ev.stopPropagation(); go('station', m); });
    g.append('line').attr('x1', x0).attr('x2', x1).attr('y1', y).attr('y2', y).attr('stroke', col).attr('stroke-dasharray', roleOf(m) === 'clock' ? '7 5' : null);
    g.append('text').attr('class', 'rl').attr('x', x0).attr('y', y - 7).attr('fill', col).text(`${m.toUpperCase()} · ${(FR.modules[m] || {}).plate || roleOf(m)}`);
    const users = roleOf(m) === 'clock' ? (FF.modules[m].clockWakes || []).filter(x => st.includes(x)) : touches(m, st);
    for (const u of users) {
      const c = res.children.find(n => n.id === u); if (!c) continue;
      const x = c.x + 24 + ri * 16;
      const conv = FF.conveyors.find(k => (k.owner === u && k.other === m) || (k.owner === m && k.other === u));
      const tg = g.append('g').on('click', ev => { ev.stopPropagation(); conv ? panelConveyor(conv) : go('station', m); });
      tg.append('line').attr('class', 'tap').attr('x1', x).attr('x2', x).attr('y1', y).attr('y2', c.y).attr('stroke', col).attr('stroke-dasharray', roleOf(m) === 'clock' ? '4 3' : null);
      tg.append('circle').attr('cx', x).attr('cy', y).attr('r', 3.5).attr('fill', col);
      tg.append('title').text(conv ? `${u} ⟷ ${m}: ${goodsOf(conv)}` : `${m} wakes ${u}`);
    }
  });
  // off-sheet flags under each station for parts that are neither on the sheet nor a rail
  const gG = root.append('g');
  for (const c of res.children) {
    const fl = flagsOf(c.id);
    fl.forEach((m, i) => {
      const fx = c.x + 10 + i * 118, fy = res.height + 30;
      const conv = FF.conveyors.find(k => (k.owner === c.id && k.other === m) || (k.owner === m && k.other === c.id));
      const g = gG.append('g').attr('class', 'sym flag offsheet').attr('transform', `translate(${fx},${fy})`).on('click', ev => { ev.stopPropagation(); go('station', m); });
      g.append('line').attr('class', 'tap').attr('x1', 20).attr('x2', 20).attr('y1', c.y + c.height - fy).attr('y2', 0).attr('stroke', css('adapter'));
      g.append('path').attr('d', 'M0,0H98L110,14L98,28H0Z');
      g.append('text').attr('class', 'st').attr('x', 8).attr('y', 18).text(m);
      g.append('title').text(conv ? `${c.id} ⟷ ${m}: ${goodsOf(conv)} (opens ${m}'s sheet)` : m);
    });
  }
  // loose blocks: workshops (own doors, own storage, no conveyors)
  const shops = mods.filter(m => roleOf(m) === 'workshop'), by = res.height + 110;
  shops.forEach((m, i) => {
    const g = gG.append('g').attr('class', 'sym station workshop').attr('transform', `translate(${20 + i * 300},${by})`).on('click', ev => { ev.stopPropagation(); go('station', m); });
    g.append('rect').attr('class', 'body').attr('width', 280).attr('height', 64);
    g.append('text').attr('class', 'st').attr('x', 12).attr('y', 22).text(m);
    g.append('text').attr('class', 'tag2').attr('x', 270).attr('y', 21).attr('text-anchor', 'end').text('workshop');
    g.append('text').attr('class', 'sp').attr('x', 12).attr('y', 42).text((FR.modules[m] || {}).plate || '');
    g.append('text').attr('class', 'ss').attr('x', 12).attr('y', 57).text('no conveyors: own doors, own tables');
  });
  fitBox({x: x0 - 10, y: R0 - 24, w: x1 - x0 + 30, h: by + 80 - (R0 - 24)});
  root.attr('data-x0', x0);
  svg.on('click', () => panelFactory());
  document.getElementById('hint').textContent = 'Rails: used by three or more stations, tapped where a dot meets a line (a crossing without a dot is not a connection). Flags open another sheet.';
  panelFactory();
  renderPicker();
}

// ------------------------------------------------------------ station sheet: one module's machines
async function drawStationSheet(m) {
  SPEC = new Map();
  const r = FR.modules[m] || {}, f = FF.modules[m] || {};
  const caps = r.capabilities || [];
  if (roleOf(m) === 'gateway' || !caps.some(c => (c.commands || []).length)) return drawStation(m);   // no machines with commands: the interior view
  const children = [], edges = [], seen = new Set();
  const add = n => { if (!seen.has(n.id)) { seen.add(n.id); children.push(n); } return children.find(x => x.id === n.id); };
  const uOf = c => ucById.get(`${m}/${c.name}`) || {steps: [], reaches: [], tables: [], outside: [], doors: []};
  const allDoors = Object.values(f.doors || {}).flat().concat(f.doorsViaWiring || []);
  const assigned = new Set();
  for (const c of caps) {
    const u = uOf(c), id = `mc:${c.name}`;
    add(node(id, 'machine', c.name, [...wrap(c.summary, 46).slice(0, 2), `${(c.commands || []).length} commands`], {w: 300, cls: 'main',
      onClick: () => panelMachine(m, c), ports: []}));
    if (u.doors.length) {
      u.doors.forEach(d => assigned.add(d.name));
      const did = `dr:${c.name}`;
      add(node(did, 'door', `${u.doors.length} door${u.doors.length > 1 ? 's' : ''}`, [u.doors[0].name.replace('{group}', '').slice(0, 30)], {onClick: () => panelDoors(m, c.name, u.doors)}));
      edges.push(edge(`e:${did}`, did, id, '', {arrow: 'end'}));
    }
  }
  const rest = allDoors.filter(d => !assigned.has(d.name));
  if (rest.length) add(node('dr:rest', 'door', `${rest.length} other doors`, ['not matched to a machine'], {cls: 'dim', onClick: () => panelDoors(m, 'other doors', rest)}));
  const agg = new Map(), push = (k, v) => { const x = agg.get(k) || {n: 0, ports: new Set(), how: new Set(), tables: new Set()}; x.n += v.n || 1; (v.ports || []).forEach(p => x.ports.add(p)); if (v.how) x.how.add(v.how); if (v.table) x.tables.add(v.table); agg.set(k, x); };
  for (const c of caps) {
    const u = uOf(c), id = `mc:${c.name}`;
    for (const s of u.steps) {
      if (s.from[0] !== m || s.from[1] !== c.name) continue;
      if (s.to[0] === m) push(`${id}|mc:${s.to[1]}`, s);
      else push(`${id}|pt:${s.to[0]}`, s);
    }
    for (const x of u.reaches) if (x.from[0] === m && x.from[1] === c.name) push(`${id}|pt:${x.module}`, {n: x.n, ports: x.ports});
    for (const t of u.tables) if (t.from[0] === m && t.from[1] === c.name) push(`${id}|db:${t.table.split('.')[0]}`, {how: t.how, table: t.table});
    for (const o of u.outside) if (o.from[0] === m && o.from[1] === c.name) push(`${id}|ex:${o.system}`, o);
  }
  const users = new Map();
  for (const k of agg.keys()) { const [a, b] = k.split('|'); if (!b.startsWith('mc:')) users.set(b, (users.get(b) || new Set()).add(a)); }
  const railed = new Set([...users].filter(([b, us]) => us.size >= 3).map(([b]) => b));
  const railTaps = [];
  for (const [k, v] of agg) {
    const [a, b] = k.split('|');
    if (railed.has(b)) { railTaps.push({a, b, v}); continue; }
    if (b.startsWith('pt:')) { const pm = b.slice(3); add(node(b, roleOf(pm) === 'gateway' ? 'flag' : 'flag', pm, [(FR.modules[pm] || {}).plate || roleOf(pm)].map(x => x.slice(0, 34)), {cls: roleOf(pm), onClick: () => go('station', pm)})); }
    if (b.startsWith('db:')) { const sc = b.slice(3), own = (f.storage || {})[sc]; add(node(b, 'store', sc, [own ? 'owned' : 'another module\'s'], {w: 120, cls: own ? '' : 'read', onClick: () => panelStore(m, sc, Object.fromEntries([...v.tables].map(t => [t, 1])), !own)})); }
    if (b.startsWith('ex:')) add(node(b, 'outside', b.slice(3), ['outside system']));
    const label = b.startsWith('db:') ? [...v.how].sort().join('/') + ` ${v.tables.size}` : b.startsWith('pt:') ? ([...v.ports][0] || '') + (v.ports.size > 1 ? ` +${v.ports.size - 1}` : '') : '';
    edges.push(edge(`e:${k}`, a, b, label, {arrow: 'end', cls: b.startsWith('db:') ? 'db' : '', width: 1.2 + Math.log2(v.n + 1) * 0.5,
      title: b.startsWith('pt:') ? [...v.ports].join(', ') : [...v.tables].join(', ')}));
  }
  const res = await renderSheet({children, edges});
  if (!res) return;
  // rails: partners and outside systems along the top, storerooms along the bottom (schematic.yaml connections.rail)
  const tops = [...railed].filter(b => !b.startsWith('db:')), bots = [...railed].filter(b => b.startsWith('db:'));
  const xs = [...res.abs.values()], minY = Math.min(...xs.map(c => c.y)), maxY = Math.max(...xs.map(c => c.y + c.height));
  const x0 = Math.min(...xs.map(c => c.x)) - 230, x1 = Math.max(...xs.map(c => c.x + c.width)) + 30, RG = 26;
  const gR = root.insert('g', ':first-child');
  const drawRail = (b, y, i, below) => {
    const nm = b.slice(3), kind = b.slice(0, 3), col = kind === 'db:' ? css('store') : kind === 'ex:' ? css('muted') : railColor(nm);
    const g = gR.append('g').attr('class', 'rail').on('click', ev => { ev.stopPropagation(); kind === 'pt:' ? go('station', nm) : kind === 'db:' ? panelStore(m, nm, (f.storage || {})[nm] || (f.readsTables || {})[nm] || {}, !(f.storage || {})[nm]) : null; });
    g.append('line').attr('x1', x0).attr('x2', x1).attr('y1', y).attr('y2', y).attr('stroke', col).attr('stroke-dasharray', kind === 'ex:' ? '5 4' : null);
    const lab = kind === 'db:' ? `${nm} tables${(f.storage || {})[nm] ? '' : ' (another module\'s)'}` : kind === 'ex:' ? `outside: ${nm}` : `${nm} · ${(FR.modules[nm] || {}).plate || roleOf(nm)}`;
    g.append('text').attr('class', 'rl').attr('x', x0).attr('y', y - 6).attr('fill', col).text(lab);
    railTaps.filter(t => t.b === b).forEach(t => {
      const c = res.abs.get(t.a); if (!c) return;
      const x = c.x + 18 + i * 12 % Math.max(c.width - 36, 12);
      const tg = g.append('g');
      tg.append('line').attr('class', 'tap').attr('x1', x).attr('x2', x).attr('y1', y).attr('y2', below ? c.y + c.height : c.y).attr('stroke', col)
        .attr('stroke-dasharray', kind === 'db:' && ![...t.v.how].includes('write') ? '4 3' : null);
      tg.append('circle').attr('cx', x).attr('cy', y).attr('r', 3.5).attr('fill', col);
      tg.append('title').text(kind === 'db:' ? `${[...t.v.how].join('/')}: ${[...t.v.tables].join(', ')}` : `${[...t.v.ports].join(', ') || 'calls'}`);
    });
  };
  tops.forEach((b, i) => drawRail(b, minY - 30 - (tops.length - 1 - i) * RG, i, false));
  bots.forEach((b, i) => drawRail(b, maxY + 30 + i * RG, i, true));
  const ty = minY - 30 - Math.max(tops.length - 1, 0) * RG - 24, by2 = maxY + 30 + Math.max(bots.length - 1, 0) * RG + 16;
  fitBox({x: x0 - 10, y: ty, w: x1 - x0 + 30, h: by2 - ty});
  svg.on('click', () => panelStation(m));
  document.getElementById('hint').textContent = 'Left: doors. Middle: machines. Rails: other modules (top) and storerooms (bottom) that three or more machines use; a dot is a tap, a dashed tap only reads. Flags and wires: used by fewer.';
  panelStation(m);
  renderPicker(m);
}
function panelMachine(m, c) {
  const u = ucById.get(`${m}/${c.name}`) || {};
  const P = document.getElementById('panel');
  const chip = name => { const n = N.find(x => x.g === 'type' && x.m === m && x.n === name && !x.p); return n ? `<a data-i="${n.i}" class="tag">${esc(name)}</a>` : `<span class="tag">${esc(name)}</span>`; };
  P.innerHTML = `<h2>${esc(c.name)}</h2><div class="full">machine in ${esc(m)} · name and grouping are a draft reading</div>
  <p>${esc(c.summary || '')}</p>
  <p><a id="openuc">Open this use case's sheet →</a></p>
  <div class="stats"><div><b>${(c.commands || []).length}</b>commands</div><div><b>${u.reached || 0}</b>classes reached</div><div><b>${(u.tables || []).length}</b>tables</div><div><b>${(u.modules || []).length}</b>modules</div></div>
  <h3>Commands</h3><div>${(c.commands || []).map(chip).join('')}</div>`;
  P.querySelector('#openuc').onclick = () => go('usecase', `${m}/${c.name}`);
  P.querySelectorAll('[data-i]').forEach(a => a.onclick = () => panelNode(N[+a.dataset.i]));
}

// ------------------------------------------------------------ use-case sheet: one machine's trace
async function drawUseCase(id) {
  SPEC = new Map();
  const u = ucById.get(id); if (!u) return go('factory');
  const frames = new Map(), edges = [], loose = [];
  const frame = mm => { if (!frames.has(mm)) frames.set(mm, {kids: [], ids: new Set()}); return frames.get(mm); };
  const putIn = (mm, n) => { const f = frame(mm); if (!f.ids.has(n.id)) { f.ids.add(n.id); f.kids.push(n); } };
  const mid = (mm, name) => `mc:${mm}/${name}`;
  const capOf = (mm, name) => ((FR.modules[mm] || {}).capabilities || []).find(c => c.name === name) || {name};
  const machine = (mm, name, start) => putIn(mm, node(mid(mm, name), 'machine', name, start ? [(capOf(mm, name).commands || []).length + ' commands · start'] : [], {w: Math.max(180, tw(name, 8) + 40), cls: start ? 'start' : '',
    onClick: () => panelMachine(mm, capOf(mm, name))}));
  machine(u.module, u.machine, true);
  if (u.doors.length) {
    const first = u.doors.slice(0, 3).map(d => d.name.replace('{group}', '').slice(0, 30));
    loose.push(node('doors', 'door', `${u.doors.length} door${u.doors.length > 1 ? 's' : ''}`, first.concat(u.doors.length > 3 ? [`+${u.doors.length - 3} more`] : []), {onClick: () => panelDoors(u.module, u.machine, u.doors)}));
    edges.push(edge('e:doors', 'doors', mid(u.module, u.machine), '', {arrow: 'end'}));
  }
  const stepAgg = new Map();
  for (const s of u.steps) {
    machine(s.from[0], s.from[1]); machine(s.to[0], s.to[1]);
    const k = `${mid(...s.from)}>${mid(...s.to)}`;
    const x = stepAgg.get(k) || {n: 0, ports: new Set()}; x.n += s.n; s.ports.forEach(p => x.ports.add(p)); stepAgg.set(k, x);
  }
  for (const [k, x] of stepAgg) { const [a, b] = k.split('>'); edges.push(edge(`e:${k}`, a, b, [...x.ports][0] || '', {arrow: 'end', width: 1.4 + Math.log2(x.n + 1) * 0.6, title: [...x.ports].join(', ')})); }
  for (const r of u.reaches) {
    const nid = `cl:${r.from[0]}/${r.from[1]}>${r.module}`;
    machine(r.from[0], r.from[1]);
    putIn(r.module, node(nid, roleOf(r.module) === 'gateway' ? 'gateway' : 'machine', `${r.n} classes`, [r.classes.slice(0, 2).join(', ').slice(0, 34)], {cls: 'parts', w: 200, tag: roleOf(r.module) === 'gateway' ? 'gateway' : '',
      onClick: () => panelReach(r)}));
    edges.push(edge(`e:${nid}`, mid(...r.from), nid, r.ports[0] || '', {arrow: 'end', cls: 'thin', title: r.ports.join(', ')}));
  }
  const tAgg = new Map();
  for (const t of u.tables) { const k = `${mid(...t.from)}|${t.table.split('.')[0]}`; const x = tAgg.get(k) || {how: new Set(), tables: []}; x.how.add(t.how); x.tables.push(t); tAgg.set(k, x); machine(t.from[0], t.from[1]); }
  const schemas = new Set();
  for (const [k, x] of tAgg) {
    const [a, sc] = k.split('|'); const id2 = `db:${sc}`;
    if (!schemas.has(sc)) { schemas.add(sc); loose.push(node(id2, 'store', sc, [`${u.tables.filter(t => t.table.startsWith(sc + '.')).length} tables`], {w: 130, onClick: () => panelUseTables(u, sc)})); }
    const w = x.tables.filter(t => t.how === 'write').length, r2 = x.tables.length - w;
    edges.push(edge(`e:${k}`, a, id2, [w ? `writes ${w}` : '', r2 ? `reads ${r2}` : ''].filter(Boolean).join(' · '), {arrow: 'end', cls: 'db' + (w ? ' w' : '')}));
  }
  for (const o of u.outside) {
    const id2 = `ex:${o.system}`;
    if (!loose.some(n => n.id === id2)) loose.push(node(id2, 'outside', o.system, ['outside system']));
    machine(o.from[0], o.from[1]);
    edges.push(edge(`e:${mid(...o.from)}>${id2}`, mid(...o.from), id2, '', {arrow: 'end', cls: 'ext'}));
  }
  const children = [...frames].map(([mm, f]) => node(`fr:${mm}`, 'frame', mm, [(FR.modules[mm] || {}).plate || roleOf(mm)], {children: f.kids, w: 10, h: 10, cls: roleOf(mm)})).concat(loose);
  const res = await renderSheet({children, edges});
  if (!res) return;
  fitSheet(res);
  svg.on('click', () => panelUseCase(u));
  document.getElementById('hint').textContent = 'One use case, traced call by call from its doors: frames are modules, wires are hand-offs (label = port crossed), cylinders are the tables it reads and writes.';
  panelUseCase(u);
  renderPicker(u.module, u.id);
}
function panelUseCase(u) {
  const P = document.getElementById('panel');
  const ws = u.tables.filter(t => t.how === 'write'), rs = u.tables.filter(t => t.how !== 'write');
  P.innerHTML = `<h2>${esc(u.machine)}</h2><div class="full">use case · ${esc(u.module)} · traced from the code; the machine's name and its commands are a draft reading</div>
  <p>${esc(u.summary || '')}</p>
  <div class="stats"><div><b>${u.doors.length}</b>doors</div><div><b>${u.reached}</b>classes</div><div><b>${u.modules.length}</b>modules</div><div><b>${ws.length}</b>tables written</div><div><b>${rs.length}</b>read</div></div>
  <h3>Starts at</h3><ul>${u.doors.map(d => `<li><code>${esc(d.name)}</code> <span class="muted">${esc(d.module)}</span></li>`).join('') || '<li class="muted">its commands (no door matched by name)</li>'}</ul>
  <h3>Hands off to</h3><ul>${u.steps.map(s => `<li>${esc(s.from[1])} → <b>${esc(s.to[0])}</b> ${esc(s.to[1])} <span class="muted">${esc(s.ports.join(', '))}</span></li>`).join('') || '<li class="muted">no other machine</li>'}</ul>
  <h3>Writes</h3><ul>${ws.map(t => `<li><code>${esc(t.table)}</code> <span class="muted">from ${esc(t.from[1])}</span></li>`).join('') || '<li class="muted">none found by SQL or column writes</li>'}</ul>
  <h3>Reads</h3><ul>${rs.slice(0, 40).map(t => `<li><code>${esc(t.table)}</code> <span class="muted">${esc(t.how)}</span></li>`).join('')}</ul>
  <h3>Outside systems</h3><ul>${u.outside.map(o => `<li><code>${esc(o.system)}</code> <span class="muted">from ${esc(o.from[1])}</span></li>`).join('') || '<li class="muted">none</li>'}</ul>`;
}
function panelReach(r) {
  const P = document.getElementById('panel');
  P.innerHTML = `<h2>${esc(r.module)}: ${r.n} classes</h2><div class="full">reached from ${esc(r.from[1])} without entering one of ${esc(r.module)}'s machines</div>
  <h3>Through ports</h3><div>${r.ports.map(p => `<span class="tag">${esc(p)}</span>`).join('') || '<span class="muted">direct calls</span>'}</div>
  <h3>Classes</h3><div>${r.classes.map(nm => { const n = N.find(x => x.g === 'type' && x.m === r.module && x.n === nm && !x.p); return n ? `<a data-i="${n.i}" class="tag">${esc(nm)}</a>` : `<span class="tag">${esc(nm)}</span>`; }).join('')}</div>
  <p><a id="openst">Open ${esc(r.module)}'s sheet →</a></p>`;
  P.querySelectorAll('[data-i]').forEach(a => a.onclick = () => panelNode(N[+a.dataset.i]));
  P.querySelector('#openst').onclick = () => go('station', r.module);
}
function panelUseTables(u, sc) {
  const P = document.getElementById('panel');
  const ts = u.tables.filter(t => t.table.startsWith(sc + '.'));
  P.innerHTML = `<h2>${esc(sc)}</h2><div class="full">tables this use case touches</div><ul>${ts.map(t => `<li><a data-id="tbl:${esc(t.table)}">${esc(t.table)}</a> <span class="muted">${esc(t.how)} · ${esc(t.from[1])}</span></li>`).join('')}</ul>`;
  P.querySelectorAll('[data-id]').forEach(a => a.onclick = () => { const i = byId.get(a.dataset.id); if (i != null) panelNode(N[i]); });
}

// ------------------------------------------------------------ use-case picker (the filter)
function renderPicker(m, current) {
  const sel2 = document.getElementById('uc');
  if (!sel2) return;
  const groups = d3.groups(UC.filter(u => u.reached > 0 && roleOf(u.module) !== 'gateway'), u => u.module);
  const order = stationsOnTop();
  groups.sort((a, b) => (order.indexOf(a[0]) + 1 || 99) - (order.indexOf(b[0]) + 1 || 99));
  sel2.innerHTML = `<option value="">Use case: whole system</option>` + groups.map(([mm, us]) => `<optgroup label="${esc(mm)}">${us.map(u => `<option value="${esc(u.id)}" ${u.id === current ? 'selected' : ''}>${esc(u.machine)}</option>`).join('')}</optgroup>`).join('');
}

// ============================================================ system context: every high-level element and its real connections
// (map/derived/context.json). Triggers -> modules -> stores and outside systems; module-to-module conveyors on demand.
const CX = (DATA.factory || {}).context || null;
let showConv = false;
async function drawContext() {
  SPEC = new Map();
  if (!CX) return drawTop();
  const children = [], edges = [], has = new Set();
  const add = n => { if (!has.has(n.id)) { has.add(n.id); children.push(n); } };
  const part = (n, p) => { n.layoutOptions = {...(n.layoutOptions || {}), 'elk.partitioning.partition': String(p)}; return n; };
  // triggers: one door panel per (module, kind), listing its groups
  const panels = d3.groups(CX.triggers, g => g.module, g => g.kind);
  const KL = {request: 'web routes', operator: 'commands', schedule: 'scheduled jobs'};
  for (const [m, byKind] of panels) for (const [kind, gs] of byKind) {
    const id = `tp:${m}:${kind}`, total = d3.sum(gs, g => g.entries.length);
    const lines = gs.slice().sort((a, b) => b.entries.length - a.entries.length).map(g =>
      kind === 'schedule' ? `${g.label} · ${g.schedule || ''}` : kind === 'operator' ? `${g.label} · ${g.entries.length}` : `/${g.label} · ${g.entries.length}`);
    const shown = lines.slice(0, 9).concat(lines.length > 9 ? [`+${lines.length - 9} more`] : []);
    add(part(node(id, 'door', `${total} ${KL[kind]}`, shown, {w: 230, h: 34 + shown.length * 14, cls: 'trig ' + kind,
      onClick: () => { focusOn(id); panelTriggers(m, kind, gs); }}), 0));
    edges.push(edge(`e:${id}`, id, `md:${m}`, '', {arrow: 'end', cls: 'trig ' + kind, s: id, t: `md:${m}`}));
  }
  // modules
  const used = new Set(CX.triggers.map(g => g.module).concat(CX.moduleStore.map(x => x.module), CX.moduleOutside.map(x => x.module)));
  for (const m of CX.modules) {
    if (!used.has(m)) continue;
    const r = FR.modules[m] || {}, role = roleOf(m);
    add(part(node(`md:${m}`, role === 'gateway' ? 'gateway' : 'station', m, [r.plate || role], {w: 230, tag: role, plateFirst: true, cls: 'main',
      onClick: () => { focusOn(`md:${m}`); panelContextModule(m); }}), 1));
  }
  // stores and outside systems
  for (const s of CX.stores) add(part(node(`st:${s}`, 'store', s, [], {w: 110, onClick: () => { focusOn(`st:${s}`); panelContextStore(s); }}), 2));
  for (const x of CX.outside) add(part(node(`ox:${x}`, 'outside', x, ['outside system'], {onClick: () => { focusOn(`ox:${x}`); panelContextOutside(x); }}), 2));
  for (const l of CX.moduleStore) {
    const how = l.write.length ? 'write' : l.maps.length ? 'maps' : 'read';
    edges.push(edge(`e:md:${l.module}>st:${l.store}`, `md:${l.module}`, `st:${l.store}`, '', {arrow: how === 'read' ? 'back' : 'end', cls: 'st ' + how,
      width: 1.2 + Math.log2(l.write.length + l.read.length + l.maps.length + 1) * 0.6,
      title: `${l.module} → ${l.store}: writes ${l.write.length}, reads ${l.read.length}, mapped through EF ${l.maps.length}`}));
  }
  for (const l of CX.moduleOutside) edges.push(edge(`e:md:${l.module}>ox:${l.system}`, `md:${l.module}`, `ox:${l.system}`, '', {arrow: 'end', cls: 'ox', title: `${l.module} calls ${l.system}`}));
  if (showConv) for (const c of CX.moduleModule) {
    if (!has.has(`md:${c.owner}`) || !has.has(`md:${c.other}`)) continue;
    edges.push(edge(`e:cv:${c.id}`, `md:${c.owner}`, `md:${c.other}`, '', {arrow: 'end', cls: 'cv', title: `conveyor ${c.owner} → ${c.other}`}));
  }
  const res = await renderSheet({children, edges, layoutOptions: {...ROOT_OPTS, 'elk.partitioning.activate': 'true', 'elk.layered.spacing.nodeNodeBetweenLayers': '160', 'elk.spacing.nodeNode': '22'}});
  if (!res) return;
  const VW = svg.node().clientWidth, VH = svg.node().clientHeight;
  const k = Math.max(0.55, Math.min(1, (VW - 30) / res.width, (VH - 30) / res.height));
  svg.call(zoom.transform, d3.zoomIdentity.translate(Math.max(15, (VW - res.width * k) / 2), 15).scale(k));
  svg.on('click', () => { focusOn(null); panelContext(); });
  document.getElementById('hint').textContent = 'Left: what sets code running (routes, commands, scheduled jobs). Middle: modules. Right: data stores and outside systems. Click anything to light up its connections.';
  panelContext();
  renderPicker();
}
function focusOn(id) {
  if (!id) { root.classed('dimf', false); root.selectAll('.wire,.sym').classed('on', false); return; }
  const nb = new Set([id]);
  root.selectAll('.wire').classed('on', function () { const s = this.dataset.s, t = this.dataset.t; const on = s === id || t === id; if (on) { nb.add(s); nb.add(t); } return on; });
  root.selectAll('.sym').classed('on', function () { return nb.has(this.dataset.id); });
  root.classed('dimf', true);
}
function panelContext() {
  const P = document.getElementById('panel'), k = d3.rollup(CX.triggers, v => d3.sum(v, g => g.entries.length), g => g.kind);
  P.innerHTML = `<h2>jpsinternal</h2><div class="full">system context · commit ${esc((DATA.meta.commit || '').slice(0, 7))}</div>
  <p>Every element here is a fact from the code, with only the connections the code proves. Triggers set code running; modules decide and read and write the stores; some modules call outside systems.</p>
  <div class="stats"><div><b>${k.get('request') || 0}</b>web routes</div><div><b>${k.get('operator') || 0}</b>commands</div><div><b>${k.get('schedule') || 0}</b>scheduled jobs</div><div><b>${CX.stores.length}</b>stores</div><div><b>${CX.outside.length}</b>outside systems</div></div>
  <p>${view.level === 'context' ? `<a id="tglc">${showConv ? 'Hide' : 'Show'} conveyors between modules</a> · ` : ''}<a id="ctx">Context sheet (laid out by ELK)</a> · <a id="line">Production line sheet</a></p>
  <h3>Scheduled jobs (no caller waiting)</h3><ul>${CX.triggers.filter(g => g.kind === 'schedule').map(g => `<li><a data-f="${esc(g.id)}">${esc(g.label)}</a> <span class="muted">${esc(g.schedule || '')} · runs ${esc(g.module)}</span></li>`).join('')}</ul>
  <p class="muted">${view.level === 'context' ? 'Store links: solid = writes by SQL, dotted = mapped through EF (read and/or written; direction not extracted yet), dashed = reads only.' : 'Stores: a solid pipe writes by SQL, a dotted pipe is access through EF (direction not extracted yet); reads are tags under each module and each store.'}</p>`;
  const tg = P.querySelector('#tglc'); if (tg) tg.onclick = () => { showConv = !showConv; drawContext(); };
  P.querySelector('#ctx').onclick = () => go('context');
  P.querySelector('#line').onclick = () => go('line');
  P.querySelectorAll('[data-f]').forEach(a => a.onclick = () => { const g = CX.triggers.find(x => x.id === a.dataset.f); focusOn(`tp:${g.module}:schedule`); panelTrigger(g); });
}
function panelTriggers(m, kind, gs) {
  const P = document.getElementById('panel');
  P.innerHTML = `<h2>${esc(m)} · ${esc(kind === 'schedule' ? 'scheduled jobs' : kind === 'operator' ? 'commands' : 'web routes')}</h2>
  <div class="full">${d3.sum(gs, g => g.entries.length)} entries that run ${esc(m)}'s code</div><p><a id="mo">Open ${esc(m)}'s sheet →</a></p>
  ${gs.map(g => `<h3>${esc(kind === 'request' ? '/' + g.label : g.label)}${g.schedule ? ' · ' + esc(g.schedule) : ''}</h3><ul>${g.entries.map(e => `<li><a data-id="${esc(e.id)}">${esc(e.name)}</a></li>`).join('')}</ul>`).join('')}`;
  P.querySelector('#mo').onclick = () => go('station', m);
  P.querySelectorAll('[data-id]').forEach(a => a.onclick = () => { const i = byId.get(a.dataset.id); if (i != null) panelNode(N[i]); });
}
function panelTrigger(g) {
  const P = document.getElementById('panel');
  P.innerHTML = `<h2>${esc(g.kind === 'schedule' ? g.label : g.kind === 'operator' ? g.label + ' commands' : '/' + g.label)}</h2>
  <div class="full">${esc(g.kind)} → ${esc(g.module)}${g.schedule ? ' · ' + esc(g.schedule) : ''}</div>
  <p><a id="mo">Open ${esc(g.module)}'s sheet →</a></p>
  <h3>Entries (${g.entries.length})</h3><ul>${g.entries.map(e => `<li><a data-id="${esc(e.id)}">${esc(e.name)}</a>${e.schedule ? ` <span class="muted">${esc(e.schedule)}</span>` : ''}</li>`).join('')}</ul>`;
  P.querySelector('#mo').onclick = () => go('station', g.module);
  P.querySelectorAll('[data-id]').forEach(a => a.onclick = () => { const i = byId.get(a.dataset.id); if (i != null) panelNode(N[i]); });
}
function panelContextModule(m) {
  const P = document.getElementById('panel'), r = FR.modules[m] || {};
  const st = CX.moduleStore.filter(l => l.module === m), ox = CX.moduleOutside.filter(l => l.module === m), tg = CX.triggers.filter(g => g.module === m);
  P.innerHTML = `<h2>${esc(m)}</h2><div class="full">${esc(roleOf(m))}${r.plate ? ' · ' + esc(r.plate) + ' (draft)' : ''}</div>
  <p><a id="mo">Open ${esc(m)}'s sheet →</a></p>
  <h3>Set running by</h3><ul>${tg.map(g => `<li>${esc(g.kind)}: ${esc(g.kind === 'schedule' ? g.label + ' (' + (g.schedule || '') + ')' : g.label)} <span class="muted">${g.entries.length}</span></li>`).join('') || '<li class="muted">nothing directly: other modules call it</li>'}</ul>
  <h3>Stores</h3><ul>${st.map(l => `<li><code>${esc(l.store)}</code> <span class="muted">writes ${l.write.length} · reads ${l.read.length} · EF ${l.maps.length}</span></li>`).join('') || '<li class="muted">none</li>'}</ul>
  <h3>Outside systems</h3><ul>${ox.map(l => `<li><code>${esc(l.system)}</code></li>`).join('') || '<li class="muted">none</li>'}</ul>
  <h3>Conveyors</h3><ul>${CX.moduleModule.filter(c => c.owner === m || c.other === m).map(c => `<li>${esc(c.owner)} → ${esc(c.other)}</li>`).join('')}</ul>`;
  P.querySelector('#mo').onclick = () => go('station', m);
}
function panelContextStore(s) {
  const P = document.getElementById('panel'), ls = CX.moduleStore.filter(l => l.store === s);
  const all = [...new Set(ls.flatMap(l => l.write.concat(l.read, l.maps)))].sort();
  P.innerHTML = `<h2>${esc(s)}</h2><div class="full">data store (schema) · ${all.length} tables seen</div>
  <h3>Who touches it</h3><ul>${ls.map(l => `<li><b>${esc(l.module)}</b> <span class="muted">writes ${l.write.length} · reads ${l.read.length} · EF ${l.maps.length}</span></li>`).join('')}</ul>
  <h3>Scheduled jobs that run a module writing it</h3><p class="muted">Module-level: the job runs some of that module's code, not necessarily the part that writes. Tracing each job to its own writes is the next instrument.</p><ul>${CX.triggers.filter(g => g.kind === 'schedule' && ls.some(l => l.module === g.module && (l.write.length || l.maps.length))).map(g => `<li>${esc(g.label)} <span class="muted">${esc(g.schedule || '')} via ${esc(g.module)}</span></li>`).join('') || '<li class="muted">none</li>'}</ul>
  <h3>Tables</h3><ul>${all.map(t => `<li><a data-id="tbl:${esc(t)}">${esc(t)}</a> <span class="muted">${ls.filter(l => l.write.includes(t)).map(l => 'w:' + l.module).concat(ls.filter(l => l.read.includes(t)).map(l => 'r:' + l.module), ls.filter(l => l.maps.includes(t)).map(l => 'ef:' + l.module)).join(' ')}</span></li>`).join('')}</ul>`;
  P.querySelectorAll('[data-id]').forEach(a => a.onclick = () => { const i = byId.get(a.dataset.id); if (i != null) panelNode(N[i]); });
}
function panelContextOutside(x) {
  const P = document.getElementById('panel');
  P.innerHTML = `<h2>${esc(x)}</h2><div class="full">outside system (named after the class that calls it)</div>
  <h3>Called from</h3><ul>${CX.moduleOutside.filter(l => l.system === x).map(l => `<li>${esc(l.module)}</li>`).join('')}</ul>
  <h3>Scheduled jobs that reach it</h3><ul>${CX.triggers.filter(g => g.kind === 'schedule' && CX.moduleOutside.some(l => l.system === x && l.module === g.module)).map(g => `<li>${esc(g.label)} <span class="muted">${esc(g.schedule || '')}</span></li>`).join('') || '<li class="muted">none directly</li>'}</ul>`;
}
