// ============================================================ factory: the whole codebase as a working floor
// Facts: DATA.factory.facts (factory_facts.py). Meaning: DATA.factory.read (factory.yaml, draft) when present.
const FF = (DATA.factory || {}).facts || {modules: {}, conveyors: []};
const FR = (DATA.factory || {}).read || {modules: {}, conveyors: {}};
const SVGNS = 'http://www.w3.org/2000/svg';
const ROLE_LABEL = {station: 'station', registry: 'registry', gateway: 'gateway', workshop: 'workshop', clock: 'clock', wiring: 'wiring'};
function roleOf(m) {
  const r = (FR.modules[m] || {}).role; if (r) return r;
  const f = FF.modules[m]; if (!f) return 'station';
  if (f.wiring) return 'wiring';
  if ((f.clockWakes || []).length) return 'clock';
  const touches = FF.conveyors.some(c => c.owner === m || c.other === m);
  if (!touches) return 'workshop';
  if (Object.keys(f.outside || {}).length && (f.commands || []).length === 0) return 'gateway';
  return 'station';
}
function flowOf(c) {             // a fact, from the ports: 'pull' (goods other->owner), 'push' (owner->other), 'both'
  if (!c.ports.length) return 'push';                       // direct calls: the caller acts on the other
  if (c.push >= 2 * c.pull) return 'push';
  if (c.pull >= 2 * c.push) return 'pull';
  return 'both';
}
function goodsOf(c) { const g = (FR.conveyors[c.id] || {}).goods || (c.goods || []).slice(0, 2).join(', ') || 'calls'; return g.length > 28 ? g.slice(0, 27) + '…' : g; }
function wrap(text, max) {
  const words = String(text || '').split(/\s+/), lines = []; let cur = '';
  for (const w of words) { if ((cur + ' ' + w).trim().length > max) { if (cur) lines.push(cur); cur = w; } else cur = (cur + ' ' + w).trim(); }
  if (cur) lines.push(cur); return lines;
}
function clockBadge(g, x, y, r = 8) {
  g.append('circle').attr('cx', x).attr('cy', y).attr('r', r).attr('class', 'clockb');
  g.append('path').attr('d', `M${x} ${y - r * 0.65}V${y}H${x + r * 0.5}`).attr('class', 'clockb');
}
const wakes = new Set(Object.values(FF.modules).flatMap(f => f.clockWakes || []));

let floor = null;
function drawFactory() {
  root.selectAll('*').remove(); sel = null; layout = null;
  const mods = Object.keys(FF.modules);
  const by = r => mods.filter(m => roleOf(m) === r);
  const stations = by('station'), registry = by('registry'), gateways = by('gateway'), shops = by('workshop'), clocks = by('clock');
  // line order: net flow of goods out of a station (upstream first)
  const net = Object.fromEntries(stations.map(m => [m, 0]));
  for (const c of FF.conveyors) {
    if (!(c.owner in net) || !(c.other in net)) continue;
    const f = flowOf(c), w = Math.log2(c.weight + 1);
    if (f === 'push') { net[c.owner] += w; net[c.other] -= w; } else if (f === 'pull') { net[c.other] += w; net[c.owner] -= w; }
  }
  const lineOrder = ((FR.line || {}).order || []);
  stations.sort((a, b) => {
    const ia = lineOrder.indexOf(a), ib = lineOrder.indexOf(b);
    if (ia >= 0 && ib >= 0) return ia - ib; if (ia >= 0) return -1; if (ib >= 0) return 1;
    return net[b] - net[a] || a.localeCompare(b); });
  const SW = 300, GAP = 190, X0 = 70, SY = 340;
  const pos = {};
  const capsOf = m => ((FR.modules[m] || {}).capabilities || []);
  const SH = m => 112 + Math.max(capsOf(m).length, 1) * 19;
  const sh = Math.max(...stations.map(SH), 150);
  stations.forEach((m, i) => pos[m] = {x: X0 + i * (SW + GAP), y: SY, w: SW, h: sh, kind: 'station'});
  const lineW = stations.length ? stations.length * (SW + GAP) - GAP : 600;
  const regY = SY + sh + 150;
  registry.forEach((m, i) => pos[m] = {x: X0, y: regY + i * 90, w: lineW, h: 60, kind: 'registry'});
  // docks: above the station they trade with most
  const DW = 200, DY = 170, OY = 40;
  const above = {};
  for (const g of gateways) {
    let best = null, bw = -1;
    for (const c of FF.conveyors) { const o = c.owner === g ? c.other : c.other === g ? c.owner : null; if (o && pos[o] && pos[o].kind === 'station' && c.weight > bw) { bw = c.weight; best = o; } }
    (above[best || stations[stations.length - 1]] = above[best || stations[stations.length - 1]] || []).push(g);
  }
  for (const [m, gs] of Object.entries(above)) {
    const p = pos[m] || {x: X0 + lineW + 80, w: DW};
    const total = gs.length * DW + (gs.length - 1) * 16, x = p.x + p.w / 2 - total / 2;
    gs.forEach((g, i) => pos[g] = {x: x + i * (DW + 16), y: DY, w: DW, h: 44, kind: 'gateway'});
  }
  const shopY = regY + Math.max(registry.length, 1) * 90 + 90;
  shops.concat(clocks).forEach((m, i) => pos[m] = {x: X0 + i * (SW + 40), y: shopY, w: SW, h: 116, kind: roleOf(m)});
  floor = {pos, stations, net};

  const gL = root.append('g'), gN = root.append('g');
  // ---- conveyors
  const lw = c => 1.2 + Math.log2(c.weight + 1) * 0.9;
  const pairs = {};
  const convs = FF.conveyors.filter(c => pos[c.owner] && pos[c.other]);
  const rightX = Math.max(...Object.values(pos).map(p => p.x + p.w)) + 60;
  let arcIdx = 0, margin = 0;
  for (const c of convs) {
    const a = pos[c.owner], b = pos[c.other], f = flowOf(c);
    const k = [c.owner, c.other].sort().join('|'); const n = pairs[k] = (pairs[k] || 0) + 1;
    let d, lx, ly;
    if (a.kind === 'station' && b.kind === 'station') {
      const ia = stations.indexOf(c.owner), ib = stations.indexOf(c.other);
      if (Math.abs(ia - ib) === 1) {
        const L = ia < ib ? a : b, Rr = ia < ib ? b : a, y = SY + 46 + (n - 1) * 40;
        d = `M${L.x + L.w + 4},${y}H${Rr.x - 4}`; if (ia > ib) d = `M${Rr.x - 4},${y}H${L.x + L.w + 4}`;
        lx = (L.x + L.w + Rr.x) / 2; ly = y - 7;
      } else {
        const y = SY + sh + 40 + (arcIdx++) * 26;
        d = `M${a.x + a.w / 2},${a.y + a.h + 4}V${y}H${b.x + b.w / 2}V${b.y + b.h + 4}`;
        lx = (a.x + b.x + b.w) / 2; ly = y - 6;
      }
    } else if (b.kind === 'gateway' || a.kind === 'gateway') {
      const s = a.kind === 'gateway' ? b : a, g = a.kind === 'gateway' ? a : b;
      if (s.kind === 'registry') {
        const x = rightX + (margin++) * 18;
        d = `M${s.x + s.w + 4},${s.y + 20 + (n - 1) * 8}H${x}V${g.y + g.h / 2}H${g.x + g.w + 4}`;
        lx = x + 6; ly = (s.y + g.y) / 2 + (margin - 1) * 16;
      } else {
        const slot = (s.slots = (s.slots || 0) + 1) - 1;
        const sx = s.x + 24 + slot * Math.min(56, (s.w - 48) / 4);
        d = `M${sx},${s.y - 4}C${sx},${s.y - 60} ${g.x + g.w / 2},${g.y + g.h + 60} ${g.x + g.w / 2},${g.y + g.h + 4}`;
        lx = sx + 5; ly = s.y - 12 - slot * 15;
      }
      if (a.kind === 'gateway') d = null;            // gateway-owned port: drawn from the station side below
      if (!d) { const s2 = b, g2 = a; const slot = (s2.slots = (s2.slots || 0) + 1) - 1; const sx = s2.x + 24 + slot * Math.min(56, (s2.w - 48) / 4); d = `M${g2.x + g2.w / 2},${g2.y + g2.h + 4}C${g2.x + g2.w / 2},${g2.y + 100} ${sx},${s2.y - 60} ${sx},${s2.y - 4}`; lx = sx + 5; ly = s2.y - 12 - slot * 15; }
    } else if (a.kind === 'registry' || b.kind === 'registry') {
      const s = a.kind === 'registry' ? b : a, r = a.kind === 'registry' ? a : b;
      const x = s.x + 40 + (n - 1) * 46 + (s === a ? 0 : 0);
      d = `M${x},${s.y + s.h + 4}V${r.y - 4}`; if (a.kind === 'registry') d = `M${x},${r.y - 4}V${s.y + s.h + 4}`;
      lx = x + 6; ly = r.y - 22 - (n - 1) * 0;
    } else continue;
    // orientation: path drawn owner->other; arrow follows the goods
    const p = gL.append('path').attr('class', 'conv').attr('d', d).attr('stroke-width', lw(c)).datum(c)
      .attr('marker-end', f === 'pull' ? null : 'url(#ah)').attr('marker-start', f === 'push' ? null : 'url(#ahs)')
      .on('click', (ev) => { ev.stopPropagation(); panelConveyor(c); })
      .on('mouseenter', () => hot([c.owner, c.other], c)).on('mouseleave', () => hot(null));
    p.append('title').text(`${c.owner} ${f === 'pull' ? '⟵' : f === 'push' ? '⟶' : '⟷'} ${c.other}: ${goodsOf(c)}`);
    gL.append('text').attr('class', 'clabel').attr('x', lx).attr('y', ly).text(goodsOf(c)).datum(c)
      .on('click', (ev) => { ev.stopPropagation(); panelConveyor(c); });
  }
  // ---- outside systems above docks and stations that call them
  const outsideOf = m => Object.keys((FF.modules[m] || {}).outside || {});
  for (const m of Object.keys(pos)) {
    const p = pos[m], outs = outsideOf(m); if (!outs.length) continue;
    outs.forEach((o, i) => {
      const w = 200, x = p.kind === 'gateway' ? p.x + (p.w - w) / 2 : (p.kind === 'registry' ? p.x + p.w + 30 + i * 160 : p.x + p.w - w - i * (w + 8)),
            y = p.kind === 'gateway' ? OY - i * 44 : (p.kind === 'registry' ? p.y + 10 : p.y - 112);
      if (p.kind === 'station' && above[m]) return;   // the station's dock row is taken; list it in the panel instead
      const g = gN.append('g').attr('class', 'outside');
      g.append('rect').attr('x', x).attr('y', y).attr('width', w).attr('height', 36);
      g.append('text').attr('x', x + w / 2).attr('y', y + 22).attr('text-anchor', 'middle').text('outside · via ' + o);
      const fx = p.kind === 'registry' ? x - 4 : x + w / 2;
      if (p.kind === 'registry') gL.append('path').attr('class', 'conv ext').attr('d', `M${p.x + p.w + 4},${y + 18}H${x - 4}`).attr('marker-end', 'url(#ah)');
      else gL.append('path').attr('class', 'conv ext').attr('d', `M${fx},${p.y - 4}V${y + 40}`).attr('marker-end', 'url(#ah)');
    });
  }
  // ---- parts
  for (const m of Object.keys(pos)) {
    const p = pos[m], f = FF.modules[m], r = FR.modules[m] || {}, role = roleOf(m);
    const g = gN.append('g').attr('class', 'part ' + role).attr('transform', `translate(${p.x},${p.y})`).datum(m)
      .on('click', (ev) => { ev.stopPropagation(); role === 'clock' || role === 'workshop' || role === 'gateway' || role === 'station' || role === 'registry' ? go('station', m) : null; })
      .on('mouseenter', () => hot([m])).on('mouseleave', () => hot(null));
    if (role === 'gateway') {
      g.append('rect').attr('class', 'pill').attr('width', p.w).attr('height', p.h).attr('rx', p.h / 2);
      g.append('text').attr('class', 'pn').attr('x', p.w / 2).attr('y', 19).attr('text-anchor', 'middle').text(m);
      g.append('text').attr('class', 'pp').attr('x', p.w / 2).attr('y', 34).attr('text-anchor', 'middle').text((r.plate || 'gateway').length > 30 ? r.plate.slice(0, 29) + '…' : (r.plate || 'gateway'));
    } else if (role === 'registry') {
      g.append('rect').attr('class', 'box').attr('width', p.w).attr('height', p.h);
      g.append('text').attr('class', 'pn').attr('x', 16).attr('y', 25).text(m);
      g.append('text').attr('class', 'pp').attr('x', 16).attr('y', 45).text((r.plate || 'the shared record') + ' · read by ' + FF.conveyors.filter(c => c.other === m).map(c => c.owner).filter((v, i, a) => a.indexOf(v) === i).join(', '));
      g.append('text').attr('class', 'pc').attr('x', 16 + Math.max(m.length * 9, 80) + 20).attr('y', 25).text((r.capabilities || []).map(c => c.name).join(' · '));
    } else if (role === 'clock') {
      g.append('rect').attr('class', 'box clock').attr('width', p.w).attr('height', p.h);
      clockBadge(g, 24, 26);
      g.append('text').attr('class', 'pn').attr('x', 42).attr('y', 31).text(m);
      g.append('text').attr('class', 'pp').attr('x', 16).attr('y', 56).text(r.plate || 'wakes scheduled work');
      g.append('text').attr('class', 'pc').attr('x', 16).attr('y', 80).text('wakes: ' + (f.clockWakes || []).join(', '));
      g.append('text').attr('class', 'pc').attr('x', 16).attr('y', 100).text('badge = woken by this clock');
    } else {
      const shop = role === 'workshop';
      g.append('rect').attr('class', 'box' + (shop ? ' shop' : '')).attr('width', p.w).attr('height', p.h);
      g.append('text').attr('class', 'pn').attr('x', 16).attr('y', 27).text(m);
      g.append('text').attr('class', 'role').attr('x', p.w - 14).attr('y', 26).attr('text-anchor', 'end').text(ROLE_LABEL[role]);
      wrap(r.plate || (shop ? 'self-contained: own doors and storage' : 'no reading yet'), 38).slice(0, 2).forEach((l, i) =>
        g.append('text').attr('class', 'pp').attr('x', 16).attr('y', 48 + i * 16).text(l));
      const caps = r.capabilities || [];
      if (!shop) caps.slice(0, 7).forEach((c, i) => {
        const t = g.append('text').attr('class', 'cap').attr('x', 26).attr('y', 92 + i * 19).text(`${c.name}`);
        g.append('circle').attr('cx', 18).attr('cy', 88 + i * 19).attr('r', 3).attr('class', 'capdot');
        g.append('text').attr('class', 'capn').attr('x', p.w - 14).attr('y', 92 + i * 19).attr('text-anchor', 'end').text((c.commands || []).length || '');
      });
      const doors = Object.values(f.doors || {}).reduce((a, v) => a + v.length, 0) + (f.doorsViaWiring || []).length;
      const stor = Object.keys(f.storage || {});
      g.append('text').attr('class', 'pc').attr('x', 16).attr('y', p.h - 14)
        .text(`${doors} doors · ${(f.commands || []).length} commands · ${f.decisions} decisions · ${stor.length ? stor.join(', ') : 'no tables'}`);
      // door notch on the left edge
      g.append('path').attr('class', 'door').attr('d', `M0,${p.h / 2 - 16}h-14v32h14`);
      g.append('text').attr('class', 'pc').attr('x', -18).attr('y', p.h / 2 + 4).attr('text-anchor', 'end').text(doors ? doors + ' ⟶' : '');
    }
    if (wakes.has(m)) clockBadge(g, p.w - (role === 'gateway' ? 14 : 22), role === 'gateway' ? -10 : (role === 'registry' ? 22 : 46));
  }
  svg.on('click', () => { hot(null); panelFactory(); });
  const all = Object.values(pos);
  const W = Math.max(...all.map(p => p.x + p.w)) + 180, H = Math.max(...all.map(p => p.y + p.h)) + 40;
  fit(W, H, 20);
  document.getElementById('hint').textContent = 'Arrows follow the goods. Click a station to go inside, a conveyor to see its ports, a badge-marked part is woken by the clock.';
  panelFactory();
}
function hot(mods, conv) {
  if (!mods) { root.classed('dimf', false); root.selectAll('.conv,.clabel,.part').classed('on', false); return; }
  root.classed('dimf', true);
  root.selectAll('.part').classed('on', m => mods.includes(m));
  root.selectAll('.conv,.clabel').classed('on', c => c && c.owner && (conv ? c === conv : mods.includes(c.owner) || mods.includes(c.other)));
}
function panelFactory() {
  const P = document.getElementById('panel');
  const by = r => Object.keys(FF.modules).filter(m => roleOf(m) === r);
  const row = m => `<li><a data-st="${esc(m)}">${esc(m)}</a> <span class="muted">${esc((FR.modules[m] || {}).plate || '')}</span></li>`;
  P.innerHTML = `<h2>jpsinternal</h2><div class="full">commit ${esc(DATA.meta.commit || '?')} · ${FR.status ? 'readings: ' + esc(FR.status) : 'no factory reading yet'}</div>
  <p>The codebase drawn as a factory. Stations do the company's work; conveyors are the ports one module declares and another serves, wired by <code>${esc(FF.wiring)}</code>; docks talk to systems we don't own. Everything drawn is a fact from the code; plates, capability names and goods names are a model's draft reading of those facts.</p>
  <h3>The line, in the order goods move</h3><ul>${stationsOnTop().map(row).join('')}</ul>
  ${by('registry').length ? `<h3>Registry</h3><ul>${by('registry').map(row).join('')}</ul>` : ''}
  <h3>Docks</h3><ul>${by('gateway').map(row).join('')}</ul>
  <h3>Workshops and clock</h3><ul>${by('workshop').concat(by('clock')).map(row).join('')}</ul>
  <h3>Wiring</h3><p><code>${esc(FF.wiring)}</code> holds every conveyor's adapter, the startup code, and ${((FF.modules[FF.wiring] || {}).doors || {}).cli ? FF.modules[FF.wiring].doors.cli.length : 0} CLI commands that open doors into the stations.</p>
  ${(FR.questions || []).length ? `<h3>Open questions from the reading</h3><ul>${FR.questions.map(q => `<li>${esc(q)}</li>`).join('')}</ul>` : ''}`;
  P.querySelectorAll('[data-st]').forEach(a => a.onclick = () => go('station', a.dataset.st));
}
function panelConveyor(c) {
  hot([c.owner, c.other], c);
  const r = FR.conveyors[c.id] || {}, f = flowOf(c);
  const P = document.getElementById('panel');
  P.innerHTML = `<h2>${esc(c.owner)} ${f === 'pull' ? '⟵' : f === 'push' ? '⟶' : '⟷'} ${esc(c.other)}</h2>
  <div class="full">conveyor · port owned by ${esc(c.owner)}, served by ${esc(c.other)}</div>
  ${r.goods ? `<div class="box model"><b>Goods (draft reading)</b>${esc(r.goods)}${r.summary ? '<br>' + esc(r.summary) : ''}</div>` : ''}
  <p class="muted">${f === 'pull' ? esc(c.owner) + ' pulls goods from ' + esc(c.other) : f === 'push' ? esc(c.owner) + ' sends work to ' + esc(c.other) : 'goods move both ways'} · weight ${c.weight}</p>
  <p class="muted">Each method typed from facts: does it return data, and does the side that serves it change state (writes a store, runs a command, or sends a POST/PUT/PATCH/DELETE), itself or through what it calls.</p>
  <h3>Ports (${c.ports.length})</h3>${c.ports.map(p => `<div class="nb"><a data-id="${esc(p.portId)}">${esc(p.port)}</a><span>via <a data-id="${esc(p.viaId)}">${esc(p.viaModule)}.${esc(p.via)}</a></span></div>
    <table class="wt">${(p.methods || []).map(m => `<tr title="${esc(m.signature || '')}"><td><span class="wk ${m.kind === 'tell+reply' ? 'tellr' : m.kind}">${m.kind === 'ask' ? '?' : m.kind === 'tell' ? '!' : '!↩'}</span></td><td>${esc(m.name)}</td><td class="muted">accepts ${esc((m.accepts || []).join(', ') || 'nothing')}</td><td class="muted">${m.gives && m.gives.length ? 'gives ' + esc(m.gives.join(', ')) : 'gives nothing'}</td></tr>`).join('')}</table>`).join('') || '<p class="muted">none</p>'}
  ${c.direct.length ? `<h3>Direct calls (no port)</h3>${c.direct.map(d => `<div class="nb"><code>${esc(d.from)} → ${esc(d.to)}</code><span>×${d.n}</span></div>`).join('')}` : ''}
  <h3>Types that cross</h3><div>${c.goods.map(g => `<span class="tag">${esc(g)}</span>`).join('')}</div>
  ${(r.evidence || []).length ? `<h3>Evidence the reading cites</h3><ul>${r.evidence.map(e => `<li><code>${esc(e)}</code></li>`).join('')}</ul>` : ''}`;
  P.querySelectorAll('[data-id]').forEach(a => a.onclick = () => { const i = byId.get(a.dataset.id); if (i != null) select(i); });
}

// ============================================================ inside one station: doors, machines, conveyors, storerooms
function drawStation(m) {
  root.selectAll('*').remove(); sel = null; layout = null;
  const f = FF.modules[m] || {}, r = FR.modules[m] || {}, role = roleOf(m);
  const nodeOf = name => N.find(n => n.g === 'type' && n.m === m && n.n === name && !n.p);
  let caps = (r.capabilities || []).map(c => ({...c, chips: (c.commands || []).map(nodeOf).filter(Boolean)}));
  const tg = Object.values(G).filter(g => g.level === 'tissue' && g.id.startsWith(`tissue:${m}/`));
  if (role === 'gateway' && tg.length) caps = tg.map(g => ({name: g.id.split('/')[1], summary: g.summary, chips: N.filter(n => n.g === 'type' && n.m === m && !n.p && n.t === g.id.split('/')[1]), purpose: (g.purpose || []).join(' + '), tissue: g}));
  if (!caps.length) {   // no reading: one machine per folder, so the station still opens
    const byT = d3.group(N.filter(n => n.g === 'type' && n.m === m && !n.p && !n.so), n => n.t);
    caps = [...byT].map(([t, v]) => ({name: t, summary: 'folder (no reading yet)', chips: v}));
  }
  const assigned = new Set(caps.flatMap(c => c.doors || []));
  const allDoors = Object.entries(f.doors || {}).flatMap(([k, v]) => v.map(d => ({...d, kind: k}))).concat((f.doorsViaWiring || []).map(d => ({...d, via: true})));
  const MX = 300, MW = 760, CW = 176, CH = 24, CG = 6, cols = 4;
  let y = 110;
  const gM = root.append('g'), gL = root.append('g');
  // materials: what the machines work on (aggregate roots and entities)
  const mats = N.filter(n => n.g === 'type' && n.m === m && !n.p && (n.k === 'aggregate-root' || n.k === 'entity'));
  if (mats.length) {
    const g = gM.append('g').attr('class', 'mats').attr('transform', `translate(${MX},20)`);
    g.append('text').attr('class', 'sec2').attr('x', 0).attr('y', 14).text(`what it works on · ${mats.length} aggregates and entities`);
    mats.slice(0, 16).forEach((n, i) => {
      const cg = g.append('g').attr('class', 'chip mat').attr('transform', `translate(${(i % 8) * 96},${24 + Math.floor(i / 8) * 26})`).on('click', (ev) => { ev.stopPropagation(); panelNode(n); });
      cg.append('rect').attr('width', 90).attr('height', 22); cg.append('text').attr('x', 6).attr('y', 15).text(n.n.length > 12 ? n.n.slice(0, 11) + '…' : n.n);
      cg.append('title').text(`${n.n} · ${n.k}`);
    });
    y = 30 + 24 + Math.ceil(Math.min(mats.length, 16) / 8) * 26 + 30;
  }
  const machineY = {};
  for (const c of caps) {
    const rows = Math.max(1, Math.ceil(c.chips.length / cols)), sum = wrap(c.summary, 100).slice(0, 2);
    const h = 44 + sum.length * 16 + rows * (CH + CG) + 8;
    const g = gM.append('g').attr('class', 'machine').attr('transform', `translate(${MX},${y})`);
    g.append('rect').attr('class', 'mbox').attr('width', MW).attr('height', h);
    g.append('text').attr('class', 'mn').attr('x', 16).attr('y', 24).text(c.name + (c.purpose ? ' · ' + c.purpose : ''));
    g.append('text').attr('class', 'pc').attr('x', MW - 14).attr('y', 24).attr('text-anchor', 'end').text(`${c.chips.length} classes`);
    sum.forEach((l, i) => g.append('text').attr('class', 'pp').attr('x', 16).attr('y', 44 + i * 16).text(l));
    c.chips.forEach((n, i) => {
      const cg = g.append('g').attr('class', 'chip' + (n.k === 'unclassified' ? ' un' : '')).attr('transform', `translate(${16 + (i % cols) * (CW + CG)},${36 + sum.length * 16 + Math.floor(i / cols) * (CH + CG)})`)
        .on('click', (ev) => { ev.stopPropagation(); panelNode(n); });
      cg.append('rect').attr('width', CW).attr('height', CH);
      cg.append('rect').attr('class', 'stripe').attr('width', 4).attr('height', CH).attr('fill', css(FAM[n.k] || 'other'));
      cg.append('text').attr('x', 10).attr('y', 16).text(n.n.length > 22 ? n.n.slice(0, 21) + '…' : n.n);
      cg.append('title').text(`${n.n} · ${n.k}`);
    });
    if (c.tissue) g.on('click', () => { const L = {t: c.name, title: c.name, cells: c.chips, group: c.tissue, sub: c.purpose}; layout = {m, lanes: [L]}; selectLane(L); });
    machineY[c.name] = {y, h, c};
    y += h + 16;
  }
  const H = Math.max(y, 400);
  // doors: left, grouped by the machine they start (from the reading), the rest stacked below
  const gD = root.append('g');
  gD.append('text').attr('class', 'sec2').attr('x', 0).attr('y', 100).text(`doors · ${allDoors.length}`);
  let dy = 110;
  for (const c of caps) {
    const ds = (c.doors || []).filter(d => allDoors.some(x => x.name === d)); if (!ds.length) continue;
    const my = machineY[c.name]; const yy = Math.max(dy, my.y + 6);
    const g = gD.append('g').attr('class', 'doorg').attr('transform', `translate(0,${yy})`).on('click', (ev) => { ev.stopPropagation(); panelDoors(m, c.name, allDoors.filter(x => ds.includes(x.name))); });
    g.append('rect').attr('width', 250).attr('height', 26);
    g.append('text').attr('x', 10).attr('y', 17).text(`${ds.length} door${ds.length > 1 ? 's' : ''}: ${ds[0].replace('{group}', '').slice(0, 26)}${ds.length > 1 ? '…' : ''}`);
    gL.append('path').attr('class', 'conv').attr('d', `M254,${yy + 13}H${MX - 4}`).attr('marker-end', 'url(#ah)');
    dy = yy + 34;
  }
  const rest = allDoors.filter(d => !assigned.has(d.name));
  if (rest.length) {
    const groups = d3.groups(rest, d => d.via ? 'commands via ' + FF.wiring : (d.kind === 'http' ? 'web routes' : d.kind === 'background' ? 'background workers' : d.kind));
    for (const [k, v] of groups) {
      const g = gD.append('g').attr('class', 'doorg other').attr('transform', `translate(0,${dy})`).on('click', (ev) => { ev.stopPropagation(); panelDoors(m, k, v); });
      g.append('rect').attr('width', 250).attr('height', 26);
      g.append('text').attr('x', 10).attr('y', 17).text(`${v.length} ${k}`);
      dy += 34;
    }
  }
  // conveyors: right, one per partner
  const RX = MX + MW + 70;
  const mine = FF.conveyors.filter(c => c.owner === m || c.other === m).sort((a, b) => b.weight - a.weight);
  root.append('text').attr('class', 'sec2').attr('x', RX).attr('y', 100).text(`conveyors · ${mine.length}`);
  mine.forEach((c, i) => {
    const partner = c.owner === m ? c.other : c.owner, f = flowOf(c);
    const inbound = (c.owner === m && f === 'pull') || (c.other === m && f === 'push');
    const yy = 110 + i * 58;
    const g = root.append('g').attr('class', 'partner ' + roleOf(partner)).attr('transform', `translate(${RX},${yy})`)
      .on('click', (ev) => { ev.stopPropagation(); panelConveyor(c); }).on('dblclick', () => go('station', partner));
    g.append('rect').attr('width', 230).attr('height', 48).attr('rx', roleOf(partner) === 'gateway' ? 24 : 6);
    g.append('text').attr('class', 'pn').attr('x', 14).attr('y', 20).text(partner);
    g.append('text').attr('class', 'pp').attr('x', 14).attr('y', 37).text((f === 'both' ? '⟷ ' : inbound ? '⟵ ' : '⟶ ') + goodsOf(c));
    gL.append('path').attr('class', 'conv').attr('stroke-width', 1.2 + Math.log2(c.weight + 1) * 0.7)
      .attr('d', `M${MX + MW + 4},${Math.min(110 + i * 58 + 24, H - 20)}H${RX - 4}`)
      .attr('marker-end', inbound && f !== 'both' ? null : 'url(#ah)').attr('marker-start', inbound || f === 'both' ? 'url(#ahs)' : null);
  });
  // storerooms: below
  const SY2 = Math.max(H, dy, 110 + mine.length * 58) + 40;
  root.append('text').attr('class', 'sec2').attr('x', MX).attr('y', SY2).text('storerooms');
  const own = Object.entries(f.storage || {}), reads = Object.entries(f.readsTables || {});
  own.concat(reads.map(([s, t]) => [s, t, true])).forEach(([s, t, isRead], i) => {
    const x = MX + i * 150, yy = SY2 + 18, g = root.append('g').attr('class', 'store' + (isRead ? ' read' : '')).attr('transform', `translate(${x},${yy})`)
      .on('click', (ev) => { ev.stopPropagation(); panelStore(m, s, t, isRead); });
    g.append('path').attr('d', 'M0,10 v40 a60,10 0 0 0 120,0 v-40');
    g.append('ellipse').attr('cx', 60).attr('cy', 10).attr('rx', 60).attr('ry', 10);
    g.append('text').attr('class', 'pn').attr('x', 60).attr('y', 38).attr('text-anchor', 'middle').text(s);
    g.append('text').attr('class', 'pc').attr('x', 60).attr('y', 74).attr('text-anchor', 'middle').text(`${Object.keys(t).length} tables${isRead ? ' · reads' : ''}`);
  });
  if (!own.length && !reads.length) root.append('text').attr('class', 'pc').attr('x', MX).attr('y', SY2 + 30).text('no tables of its own');
  // outside systems this module calls
  const outs = Object.keys(f.outside || {});
  outs.forEach((o, i) => {
    const g = root.append('g').attr('class', 'outside').attr('transform', `translate(${RX},${SY2 + 18 + i * 46})`);
    g.append('rect').attr('width', 230).attr('height', 36); g.append('text').attr('x', 115).attr('y', 23).attr('text-anchor', 'middle').text('outside · via ' + o);
  });
  if (wakes.has(m)) { const g = root.append('g'); clockBadge(g, MX + MW - 16, 70); g.append('text').attr('class', 'pc').attr('x', MX + MW - 30).attr('y', 74).attr('text-anchor', 'end').text('woken by the clock'); }
  svg.on('click', () => panelStation(m));
  const W = RX + 240, HH = SY2 + 110 + outs.length * 46, VW = svg.node().clientWidth, VH = svg.node().clientHeight;
  const k = Math.max(0.6, Math.min(1, (VW - 40) / W));
  svg.call(zoom.transform, d3.zoomIdentity.translate(20, 16).scale(k));
  document.getElementById('hint').textContent = 'Click a class for its facts · a conveyor for its ports (double-click to walk to that station) · a storeroom for its tables.';
  panelStation(m);
}
function panelStation(m) {
  const f = FF.modules[m] || {}, r = FR.modules[m] || {}, P = document.getElementById('panel');
  P.innerHTML = `<h2>${esc(m)}</h2><div class="full">${esc(roleOf(m))}${r.confidence ? ' · reading ' + esc(r.confidence) + ', draft' : ''}</div>
  ${r.plate ? `<div class="box model"><b>${esc(r.plate)}</b>${esc(r.purpose || '')}</div>` : ''}
  <div class="stats"><div><b>${f.classes}</b>classes</div><div><b>${(f.commands || []).length}</b>commands</div><div><b>${f.decisions}</b>decisions</div><div><b>${Object.values(f.doors || {}).reduce((a, v) => a + v.length, 0)}</b>own doors</div></div>
  <p><a id="micro">Open the microscope: every class in its folder lanes →</a></p>
  ${(r.capabilities || []).length ? `<h3>Machines</h3><ul>${r.capabilities.map(c => `<li><b>${esc(c.name)}</b> <span class="muted">${(c.commands || []).length ? (c.commands || []).length + ' commands' : ''}</span><br><span class="muted">${esc(c.summary)}</span></li>`).join('')}</ul>` : ''}
  ${(r.evidence || []).length ? `<h3>Evidence the reading cites</h3><ul>${r.evidence.map(e => `<li><code>${esc(e)}</code></li>`).join('')}</ul>` : ''}
  ${(f.clockWakes || []).length ? `<h3>Wakes</h3><p>${f.clockWakes.map(esc).join(', ')}</p>` : ''}`;
  P.querySelector('#micro').onclick = () => go('module', m);
}
function panelDoors(m, title, ds) {
  const P = document.getElementById('panel');
  P.innerHTML = `<h2>${esc(m)} · ${esc(title)}</h2><div class="full">${ds.length} doors</div>
  <ul>${ds.map(d => `<li><a data-id="${esc(d.id)}">${esc(d.name)}</a> <span class="muted">${esc(d.via ? 'via ' + FF.wiring : d.kind)}</span></li>`).join('')}</ul>`;
  P.querySelectorAll('[data-id]').forEach(a => a.onclick = () => { const i = byId.get(a.dataset.id); if (i != null) panelNode(N[i]); });
}
function panelStore(m, s, t, isRead) {
  const P = document.getElementById('panel');
  P.innerHTML = `<h2>${esc(s)}</h2><div class="full">${isRead ? esc(m) + ' reads these tables by SQL; another module owns the schema' : 'tables ' + esc(m) + ' maps or writes'}</div>
  <ul>${Object.entries(t).sort((a, b) => b[1] - a[1]).map(([tb, n]) => `<li><a data-id="tbl:${esc(tb)}">${esc(tb)}</a> <span class="muted">${n} links</span></li>`).join('')}</ul>`;
  P.querySelectorAll('[data-id]').forEach(a => a.onclick = () => { const i = byId.get(a.dataset.id); if (i != null) panelNode(N[i]); });
}
