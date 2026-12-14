// ============================================================ the plant floor (map/research/spatial-encodings.md, section 3)
// Fixed zones, each with one meaning. x = causation (who calls us | us | who we call); y = layer (time | work | state).
// Lines: door -> module (left), job rack -> module (top), conveyor owner -> server (centre, chevrons give data
// direction), gateway -> outside (right). Module -> store is never a line: it is a cell in the access grid.
// Arrowheads always mean "who acts". Multi-step paths appear only as metro lines from traced use cases.
let plantGeo = null, metro = null;
function drawPlant() {
  root.selectAll('*').remove(); sel = null; layout = null; SPEC = new Map();
  if (!CX) return drawTop();
  const order = (FR.line || {}).order || stationsOnTop();
  const stations = order.filter(m => roleOf(m) === 'station');
  const gateways = mods.filter(m => roleOf(m) === 'gateway');
  const shops = mods.filter(m => roleOf(m) === 'workshop');
  const registry = mods.filter(m => roleOf(m) === 'registry');
  const clockMods = mods.filter(m => roleOf(m) === 'clock'), wiringM = FF.wiring;
  // gateways ordered by the station that uses them most (keeps lines short)
  const useOf = g => { let best = 99, w = 0; for (const c of FF.conveyors) { const o = c.owner === g ? c.other : c.other === g ? c.owner : null; const i = stations.indexOf(o); if (i >= 0 && (i < best || (i === best && c.weight > w))) { best = i; w = c.weight; } } return best; };
  gateways.sort((a, b) => useOf(a) - useOf(b) || a.localeCompare(b));

  // ---------------------------------------------------------------- geometry: a staircase of lanes, one per station
  const DW = 250, X0 = DW + 90, SW = 290, SG = 170, GW = 140, GAP = 14;     // GAP: minimum margin between parallel wires
  const RAILY = 50, capsN = m => ((FR.modules[m] || {}).capabilities || []).length;
  const SH = Math.max(200, ...stations.map(m => 96 + capsN(m) * 17)) + 124;   // + room for what the station is fed and hands on
  const best = g => { let bi = -1, w = -1; for (const c of FF.conveyors) { const o = c.owner === g ? c.other : c.other === g ? c.owner : null; const i = stations.indexOf(o); if (i >= 0 && c.weight > w) { w = c.weight; bi = i; } } return bi < 0 ? stations.length - 1 : bi; };
  const laneOf = m => stations.includes(m) ? stations.indexOf(m) : roleOf(m) === 'gateway' ? best(m) : -1;
  // door panels per lane (stations and gateways), the rest (registry, workshops) below the lanes
  const doorPanels = [];
  for (const m of mods) {
    const kind = 'request', gs = CX.triggers.filter(g => g.module === m && g.kind === kind); if (!gs.length || roleOf(m) === 'wiring' || roleOf(m) === 'clock') continue;
    const top3 = gs.slice().sort((x, y) => y.entries.length - x.entries.length).slice(0, 3).map(g => '/' + g.label).join('  ');
    doorPanels.push({m, kind, gs, n: d3.sum(gs, g => g.entries.length), shown: [top3], h: 40, lane: laneOf(m)});
  }
  const pos = {}, laneTop = [], laneH = [];
  let y0 = 290;
  stations.forEach((m, i) => {
    const doorsH = d3.sum(doorPanels.filter(d => d.lane === i), d => d.h + 12);
    const gwH = gateways.filter(g => best(g) === i).length * 64;
    const h = Math.max(SH, doorsH, gwH) + 40;
    laneTop[i] = y0; laneH[i] = h;
    pos[m] = {x: X0 + 60 + i * (SW + SG), y: y0 + 30, w: SW, h: SH, kind: 'station', lane: i};
    y0 += h + 70;
  });
  const lastS = stations.length ? pos[stations[stations.length - 1]] : {x: X0, w: 0};
  const WALL = lastS.x + lastS.w + 240;
  stations.forEach((m, i) => gateways.filter(g => best(g) === i).forEach((g, k) => pos[g] = {x: WALL - GW / 2, y: laneTop[i] + 30 + k * 64, w: GW, h: 46, kind: 'gateway', lane: i}));
  const floorBottom = y0 - 40;
  const BUSY = floorBottom + 60;
  registry.forEach((m, i) => pos[m] = {x: X0 + 20, y: BUSY + i * 30, w: WALL - GW / 2 - X0 - 50, h: 18, kind: 'bus'});
  const ROOMY = BUSY + registry.length * 30 + 70;
  shops.forEach((m, i) => pos[m] = {x: X0 + 60 + i * 250, y: ROOMY + 30, w: 220, h: 62, kind: 'shop'});
  const roomBottom = shops.length ? ROOMY + 30 + 62 + 30 : ROOMY;
  // the ground: one tank per store, under the modules that own or write it
  const cx = m => { const p = pos[m]; if (!p) return null; return p.kind === 'bus' ? p.x + 120 : p.kind === 'gateway' ? p.x + p.w / 2 : p.x + p.w / 2; };
  const TANKY = roomBottom + 150;
  const tw2 = s2 => Math.min(150, 70 + 2 * new Set(CX.moduleStore.filter(l => l.store === s2).flatMap(l => l.write.concat(l.read, l.maps))).size);
  const want = CX.stores.map(s2 => { const w = CX.moduleStore.filter(l => l.store === s2 && (l.write.length || l.maps.length)).map(l => cx(l.module)).filter(x => x != null); return {s: s2, x: w.length ? d3.mean(w) : X0 + 300, w: tw2(s2)}; }).sort((a2, b2) => a2.x - b2.x);
  let cur = X0 + 20;
  const tank = {};
  for (const t of want) { const x = Math.max(t.x - t.w / 2, cur); tank[t.s] = {x, y: TANKY, w: t.w, h: 56}; cur = x + t.w + 22; }
  const GROUND = TANKY + 90, GRIDY = TANKY, CELL = 22, colX = {}, rowY = {};
  plantGeo = {pos, tank, stations, WALL, BUSY, TANKY};

  const gZ = root.append('g'), gLn = root.append('g'), gN = root.append('g'), gM = root.append('g').attr('id', 'metro');
  const tagLine = (sel2, a, b) => sel2.attr('data-a', a).attr('data-b', b || a);
  // slots: every wire meets a box at its own slot on a fixed side, GAP apart
  const slots = {};
  const slot = (m, side) => { const k = m + side; slots[k] = (slots[k] || 0) + 1; return slots[k] - 1; };
  const sideY = (m, side) => { const p = pos[m], k = slot(m, side); return p.y + 16 + k * GAP; };
  const sideX = (m, side) => { const p = pos[m], k = slot(m, side); return p.x + 18 + k * GAP; };

  // ---------------------------------------------------------------- zones and rulers
  const FX0 = X0, FX1 = WALL, FY0 = RAILY - 20, FY1 = GROUND + 20;
  gZ.append('rect').attr('class', 'pframe').attr('x', FX0).attr('y', FY0).attr('width', FX1 - FX0).attr('height', FY1 - FY0);
  gZ.append('text').attr('class', 'pzone').attr('x', FX0 + 10).attr('y', FY1 - 8).text(`jpsinternal · wired by ${wiringM}`);
  const band = (y, h, label) => { gZ.append('rect').attr('class', 'pband').attr('x', FX0).attr('y', y).attr('width', FX1 - FX0).attr('height', h); gZ.append('text').attr('class', 'pzone').attr('x', FX1 - 10).attr('y', y + 16).attr('text-anchor', 'end').text(label); };
  band(FY0, 230 - FY0, 'TIME · scheduled work, no caller waiting');
  band(250, roomBottom - 250, 'WORK · modules, one lane per station');
  band(TANKY - 90, GROUND - TANKY + 110, 'STATE · the stores, under the modules that write them');
  stations.forEach((m, i) => gZ.append('rect').attr('class', 'plane').attr('x', FX0 + 6).attr('y', laneTop[i]).attr('width', FX1 - FX0 - 12).attr('height', laneH[i]));
  gZ.append('text').attr('class', 'pruler').attr('x', DW / 2).attr('y', 18).attr('text-anchor', 'middle').text('← who calls us');
  gZ.append('text').attr('class', 'pruler').attr('x', (FX0 + FX1) / 2).attr('y', 18).attr('text-anchor', 'middle').text('us');
  gZ.append('text').attr('class', 'pruler').attr('x', WALL + 190).attr('y', 18).attr('text-anchor', 'middle').text('who we call →');
  if (shops.length) { gZ.append('rect').attr('class', 'proom').attr('x', X0 + 40).attr('y', ROOMY).attr('width', shops.length * 250 + 10).attr('height', roomBottom - ROOMY - 10); gZ.append('text').attr('class', 'pzone').attr('x', X0 + 50).attr('y', ROOMY + 18).text('side room: no conveyors'); }

  // ---------------------------------------------------------------- clock rail and job racks
  const jobs = CX.triggers.filter(g => g.kind === 'schedule' && !clockMods.includes(g.module) && pos[g.module]);
  const racks = d3.groups(jobs, g => g.module);
  gZ.append('line').attr('class', 'prail').attr('x1', FX0 + 10).attr('x2', FX1 - 10).attr('y1', RAILY).attr('y2', RAILY);
  const clk = clockMods[0];
  gN.append('text').attr('class', 'prl').attr('x', FX0 + 14).attr('y', RAILY - 8).text(`${clk || 'clock'} · ${(FR.modules[clk] || {}).plate || 'wakes scheduled work'}`)
    .on('click', ev => { ev.stopPropagation(); clk && go('station', clk); });
  const dropX = m => { const p = pos[m]; return p.kind === 'bus' ? X0 + 40 : p.kind === 'gateway' ? p.x + 16 : p.x + p.w - 24; };
  racks.sort((a, b) => dropX(a[0]) - dropX(b[0]));
  let rackRight = FX0 + 12;
  for (const [m, gs] of racks) {
    const p = pos[m], lines = gs.slice().sort((a, b) => cadence(a.schedule) - cadence(b.schedule));
    const w = 230, h = 26 + lines.length * 15, y = RAILY + 14, dx = dropX(m);
    const x = Math.min(Math.max(dx - w / 2, rackRight), FX1 - w - 12); rackRight = x + w + 14;
    const g = gN.append('g').attr('class', 'prack').attr('data-m', m).attr('transform', `translate(${x},${y})`)
      .on('click', ev => { ev.stopPropagation(); plantFocus(m); panelTriggers(m, 'schedule', gs); });
    g.append('line').attr('x1', w / 2).attr('x2', w / 2).attr('y1', RAILY - y).attr('y2', 0).attr('class', 'ptap');
    g.append('rect').attr('width', w).attr('height', h);
    g.append('text').attr('class', 'pt').attr('x', 10).attr('y', 17).text(`${gs.length} job${gs.length > 1 ? 's' : ''} → ${m}`);
    lines.forEach((j, i) => { clockBadge(g, 14, 29 + i * 15, 5); g.append('text').attr('class', 'pl').attr('x', 26).attr('y', 33 + i * 15).text(`${j.label} · ${j.schedule || ''}`.slice(0, 36)); });
    const tx = Math.min(Math.max(dx, x + 12), x + w - 12);
    tagLine(gLn.append('path').attr('class', 'pline job').attr('d', `M${tx},${y + h}V${y + h + 12}H${dx}V${p.y - 4}`).attr('marker-end', 'url(#ah)'), m);
  }

  // ---------------------------------------------------------------- door wall: each panel level with its lane
  const laneCursor = stations.map((m, i) => laneTop[i] + 20);
  let lowCursor = BUSY - 10;
  doorPanels.sort((a, b) => (a.lane - b.lane) || (roleOf(a.m) === 'station' ? -1 : 1) || b.n - a.n);
  doorPanels.forEach((d, i) => {
    const x = 14, w = DW - 28, h = d.h;
    let y;
    if (d.lane >= 0) { y = laneCursor[d.lane]; laneCursor[d.lane] += h + 12; } else { y = lowCursor; lowCursor += h + 12; }
    const g = gN.append('g').attr('class', 'pdoor ' + d.kind).attr('data-m', d.m).attr('transform', `translate(${x},${y})`)
      .on('click', ev => { ev.stopPropagation(); plantFocus(d.m); panelTriggers(d.m, d.kind, d.gs); });
    g.append('path').attr('d', `M0,0H${w - 12}L${w},${h / 2}L${w - 12},${h}H0Z`);
    g.append('text').attr('class', 'pt').attr('x', 10).attr('y', 16).text(`web · ${d.n} routes → ${d.m}`);
    d.shown.forEach((l, k) => g.append('text').attr('class', 'pl').attr('x', 10).attr('y', 30 + k * 13).text(l));
    const p = pos[d.m], sy = y + h / 2, wd = 1 + Math.log2(d.n + 1) * 0.4;
    let path;
    const xin = FX0 - 16 - (i % 6) * GAP;
    if (p.kind === 'station') { const ty = sideY(d.m, 'L'); path = `M${x + w + 2},${sy}H${xin}V${ty}H${p.x - 4}`; }
    else if (p.kind === 'gateway') { const ty = p.y + 10 + slot(d.m, 'top') * 8, my = laneTop[p.lane] + 8 + slot('lane' + p.lane, 'top') * GAP; path = `M${x + w + 2},${sy}H${xin}V${my}H${p.x + 20 + (ty - p.y)}V${p.y - 4}`; }
    else if (p.kind === 'bus') { path = `M${x + w + 2},${sy}H${xin}V${p.y + p.h / 2}H${p.x - 4}`; }
    else { path = `M${x + w + 2},${sy}H${xin}V${p.y + p.h / 2}H${p.x - 4}`; }
    tagLine(gLn.append('path').attr('class', 'pline door ' + d.kind).attr('stroke-width', wd).attr('d', path).attr('marker-end', 'url(#ah)'), d.m);
  });

  // ---------------------------------------------------------------- conveyors
  const gTok = root.append('g').attr('class', 'ptoks' + (window.MOTION === false ? ' off' : ''));
  let wallLane = 0;
  for (const c of FF.conveyors) {
    const A = pos[c.owner], B = pos[c.other]; if (!A || !B) continue;
    const f = flowOf(c), w = 1.2 + Math.log2(c.weight + 1) * 0.7;
    let d = null, fromOwner = true;
    const S = (A.kind === 'station' || A.kind === 'shop') ? c.owner : (B.kind === 'station' ? c.other : c.owner);
    if (A.kind === 'bus' || B.kind === 'bus') {
      const sm = A.kind === 'bus' ? c.other : c.owner, s = pos[sm], bus = A.kind === 'bus' ? A : B;
      if (s.kind === 'gateway') {
        const x = WALL + GW / 2 + 22 + (wallLane++) * GAP;
        d = `M${bus.x + bus.w + 4},${bus.y + bus.h / 2}H${x}V${s.y + s.h - 10}H${s.x + s.w + 4}`;
      } else {
        const x = sideX(sm, 'B'); d = `M${x},${s.y + s.h + 4}V${bus.y - 3}`;
      }
      fromOwner = A.kind !== 'bus';
      if (!fromOwner) d = reversePath(d);
    } else if (A.kind === 'station' && B.kind === 'station') {
      const ia = stations.indexOf(c.owner), ib = stations.indexOf(c.other), up = ia < ib ? c.owner : c.other, dn = ia < ib ? c.other : c.owner;
      const U = pos[up], D = pos[dn];
      if (Math.abs(ia - ib) === 1) {
        const y1 = sideY(up, 'R'), y2 = sideY(dn, 'L'), mx = U.x + U.w + 30 + slot('gap' + up, 'x') * GAP;
        d = `M${U.x + U.w + 4},${y1}H${mx}V${y2}H${D.x - 4}`;
      } else {
        const x = sideX(up, 'B'), y2 = sideY(dn, 'L');
        d = `M${x},${U.y + U.h + 4}V${y2}H${D.x - 4}`;
      }
      if (up !== c.owner) d = reversePath(d);
    } else if (A.kind === 'gateway' || B.kind === 'gateway') {
      const sm = A.kind === 'gateway' ? c.other : c.owner, gm = A.kind === 'gateway' ? c.owner : c.other, s = pos[sm], g = pos[gm];
      if (s.kind !== 'station') continue;
      const y1 = sideY(sm, 'R'), gy = g.y + 10 + slot(gm, 'L') * 8, x = g.x - 24 - slot('wallgap', 'x') * 6;
      d = `M${s.x + s.w + 4},${y1}H${x}V${gy}H${g.x - 4}`;
      if (sm !== c.owner) d = reversePath(d);
    } else continue;
    const p = gLn.append('path').attr('class', 'pline conv').attr('stroke-width', w).attr('d', d).attr('marker-end', 'url(#ah)')
      .on('click', ev => { ev.stopPropagation(); plantFocus(c.owner, c.other); panelConveyor(c); });
    tagLine(p, c.owner, c.other);
    const K = c.kinds || {}, nA = K.ask || 0, nT = K.tell || 0, nR = K['tell+reply'] || 0;
    p.append('title').text(`${c.owner} → ${c.other}: asks ${nA} (data back, nothing changes) · tells ${nT} (changes something, nothing back) · tells and hears back ${nR}`);
    const node2 = p.node(), L = node2.getTotalLength(), mp = node2.getPointAtLength(L / 2);
    // badge: one coloured segment per wire type present, with its method count
    const segs = [['ask', nA, '?'], ['tellr', nR, '!↩'], ['tell', nT, '!']].filter(x => x[1]);
    const bw = segs.reduce((a, x) => a + 10 + String(x[1]).length * 6 + x[2].length * 6, 0);
    const bg = gLn.append('g').attr('class', 'pwire').attr('transform', `translate(${mp.x - bw / 2},${mp.y - 8})`)
      .on('click', ev => { ev.stopPropagation(); plantFocus(c.owner, c.other); panelConveyor(c); });
    tagLine(bg, c.owner, c.other);
    let bx = 0;
    for (const [k, n, g2] of segs) {
      const sw2 = 10 + String(n).length * 6 + g2.length * 6;
      bg.append('rect').attr('class', 'pwseg ' + k).attr('x', bx).attr('width', sw2).attr('height', 16).attr('rx', 3);
      bg.append('text').attr('x', bx + sw2 / 2).attr('y', 12).attr('text-anchor', 'middle').text(g2 + n);
      bx += sw2;
    }
    // motion: the token's trip says the wire type. ask: empty out, loaded back. tell: loaded out, nothing back.
    // tell and hear back: loaded out, a receipt back. Paths start at the caller.
    const dur = 2.4 + L / 260, tokens = [];
    if (nA) tokens.push(['ask', '0;1;0', '0;.5;1']);
    if (nR) tokens.push(['tellr', '0;1;0', '0;.5;1']);
    if (nT) tokens.push(['tell', '0;1', '0;1']);
    tokens.forEach(([k, kp, kt], i) => {
      const t = gTok.append('circle').attr('class', 'ptok ' + k).attr('r', k === 'tellr' ? 4.5 : 4);
      tagLine(t, c.owner, c.other);
      const begin = (i * dur / tokens.length + (c.weight % 7) * 0.3).toFixed(2) + 's';
      t.append('animateMotion').attr('dur', dur + 's').attr('repeatCount', 'indefinite').attr('begin', begin).attr('calcMode', 'linear')
        .attr('keyPoints', kp).attr('keyTimes', kt).attr('path', d);
      if (k !== 'tell') {   // the return leg changes the token: goods coming back (ask) or a receipt (tell and hear back)
        const bgc = getComputedStyle(document.body).getPropertyValue('--bg').trim() || '#fff';
        t.append('animate').attr('attributeName', 'fill').attr('dur', dur + 's').attr('repeatCount', 'indefinite').attr('begin', begin)
          .attr('calcMode', 'discrete').attr('keyTimes', '0;.5').attr('values', k === 'ask' ? `${bgc};#378add` : '#d85a30;#378add');
        if (k === 'tellr') t.append('animate').attr('attributeName', 'r').attr('dur', dur + 's').attr('repeatCount', 'indefinite').attr('begin', begin)
          .attr('calcMode', 'discrete').attr('keyTimes', '0;.5').attr('values', '4.5;2.5');
      } else {
        t.append('animate').attr('attributeName', 'opacity').attr('dur', dur + 's').attr('repeatCount', 'indefinite').attr('begin', begin).attr('values', '1;1;0').attr('keyTimes', '0;.9;1');
      }
    });
  }
  // pipes: module -> the stores it writes (solid) or reaches through EF (dotted); reads are tags on the module
  let pipeLane = 0;
  for (const l of CX.moduleStore) {
    if (!l.write.length && !l.maps.length) continue;
    const p = pos[l.module], t = tank[l.store]; if (!p || !t) continue;
    const kind = l.write.length ? 'w' : 'm';
    const sx = p.kind === 'bus' ? Math.min(Math.max(t.x + t.w / 2, p.x + 30), p.x + p.w - 30) : p.kind === 'gateway' ? p.x + p.w - 20 - slot(l.module, 'Bp') * GAP : sideX(l.module, 'B');
    const sy = p.y + p.h + 4, ty = t.y - 4, tx = Math.min(Math.max(sx, t.x + 12), t.x + t.w - 12);
    const chy = TANKY - 40 - (pipeLane++ % 8) * 6;
    const d = Math.abs(tx - sx) < 2 ? `M${sx},${sy}V${ty}` : `M${sx},${sy}V${chy}H${tx}V${ty}`;
    tagLine(gLn.append('path').attr('class', 'pline pipe ' + kind).attr('d', d).attr('marker-end', 'url(#ah)')
      .on('click', ev => { ev.stopPropagation(); plantFocus(l.module, null, l.store); panelCell(l); }), l.module, 'st:' + l.store)
      .append('title').text(`${l.module} → ${l.store}: writes ${l.write.length} by SQL, ${l.maps.length} mapped through EF, reads ${l.read.length}`);
  }

  // ---------------------------------------------------------------- parts
  for (const [m, p] of Object.entries(pos)) {
    const r = FR.modules[m] || {}, f = FF.modules[m] || {};
    const g = gN.append('g').attr('class', 'ppart ' + p.kind).attr('data-m', m).attr('transform', `translate(${p.x},${p.y})`)
      .on('click', ev => { ev.stopPropagation(); plantFocus(m); panelContextModule(m); }).on('dblclick', () => go('station', m));
    if (p.kind === 'gateway') {
      g.append('rect').attr('width', p.w).attr('height', p.h).attr('rx', 6);
      g.append('line').attr('class', 'pwall').attr('x1', p.w / 2 - 3).attr('x2', p.w / 2 - 3).attr('y1', -4).attr('y2', p.h + 4);
      g.append('line').attr('class', 'pwall').attr('x1', p.w / 2 + 3).attr('x2', p.w / 2 + 3).attr('y1', -4).attr('y2', p.h + 4);
      g.append('text').attr('class', 'pt').attr('x', 8).attr('y', 19).text(m);
      g.append('text').attr('class', 'pl').attr('x', 8).attr('y', 35).text('gateway');
      const outs = CX.moduleOutside.filter(l => l.module === m);
      outs.forEach((o, i) => {
        const ox = p.w + 120, oy = -2 + i * 24;
        g.append('path').attr('class', 'pline out').attr('d', `M${p.w + 4},${p.h / 2 - 8}H${p.w + 90}V${oy + 10}H${ox - 4}`).attr('marker-end', 'url(#ah)');
        const og = g.append('g').attr('class', 'poutside').attr('transform', `translate(${ox},${oy})`);
        og.append('rect').attr('width', 170).attr('height', 20); og.append('text').attr('x', 8).attr('y', 14).text(o.system);
      });
    } else if (p.kind === 'bus') {
      g.append('rect').attr('class', 'pbus').attr('width', p.w).attr('height', p.h).attr('rx', 9);
      g.append('text').attr('class', 'pt').attr('x', 12).attr('y', 13).text(`${m} · ${r.plate || 'registry'} · the bar others tap`);
      const outs = CX.moduleOutside.filter(l => l.module === m);
      outs.forEach((o, i) => {
        const ox = WALL - p.x + 190, oy = 30 + i * 24;
        g.append('path').attr('class', 'pline out').attr('d', `M${p.w - 60 - i * 14},${p.h + 3}V${oy + 10}H${ox - 4}`).attr('marker-end', 'url(#ah)');
        const og = g.append('g').attr('class', 'poutside').attr('transform', `translate(${ox},${oy})`);
        og.append('rect').attr('width', 170).attr('height', 20); og.append('text').attr('x', 8).attr('y', 14).text(o.system);
      });
    } else {
      g.append('rect').attr('width', p.w).attr('height', p.h).attr('rx', 8);
      g.append('text').attr('class', 'pt').attr('x', 12).attr('y', 22).text(m);
      g.append('text').attr('class', 'ptag').attr('x', p.w - 10).attr('y', 21).attr('text-anchor', 'end').text(roleOf(m));
      if (p.kind === 'shop') g.append('text').attr('class', 'pl').attr('x', 12).attr('y', 40).text((r.plate || '').slice(0, 30));
      else {
        wrap(r.plate || '', 40).slice(0, 2).forEach((l, i) => g.append('text').attr('class', 'pp').attr('x', 12).attr('y', 42 + i * 15).text(l));
        (r.capabilities || []).forEach((c, i) => g.append('text').attr('class', 'pcap').attr('x', 14).attr('y', 82 + i * 17).text('▸ ' + c.name)
          .on('click', ev => { ev.stopPropagation(); showMetro(`${m}/${c.name}`); }));
        // what goes in at its own doors, and what it hands on to other stations (named types, facts)
        const yio = p.h - 110, doorsIn = (f.fedWith || []).filter(x => x.from.includes('doors')).map(x => x.type),
          handOn = (f.handsOut || []).filter(x => x.to.some(t => t !== 'doors')).map(x => x.type);
        g.append('line').attr('class', 'pio-rule').attr('x1', 12).attr('x2', p.w - 12).attr('y1', yio).attr('y2', yio);
        const io = (lbl, arr, y, cls) => {
          const tg = g.append('g').attr('class', 'pio ' + cls).style('cursor', 'pointer').on('click', ev => { ev.stopPropagation(); plantFocus(m); panelIO(m); });
          tg.append('text').attr('class', 'pio-l').attr('x', 12).attr('y', y).text(lbl);
          wrap(arr.slice(0, 7).join(', ') + (arr.length > 7 ? ` +${arr.length - 7}` : '') || 'nothing named', 44).slice(0, 2).forEach((l, i) => tg.append('text').attr('class', 'pio-t').attr('x', 12).attr('y', y + 14 + i * 13).text(l));
        };
        io(`TAKES IN at its doors (${doorsIn.length})`, doorsIn, yio + 16, 'in');
        io(`HANDS ON to other stations (${handOn.length})`, handOn, yio + 62, 'out');
        g.append('text').attr('class', 'pl').attr('x', 12).attr('y', p.h - 6).text(`${(f.commands || []).length} commands · ${f.decisions} decisions`);
      }
      // own outside systems (not a gateway): a short line out of the top right
      CX.moduleOutside.filter(l => l.module === m).forEach((o, i) => {
        const og = g.append('g').attr('class', 'poutside').attr('transform', `translate(${p.w - 160},${-28 - i * 24})`);
        og.append('rect').attr('width', 160).attr('height', 20); og.append('text').attr('x', 8).attr('y', 14).text(o.system);
      });
    }
    if (wakes.has(m) && p.kind !== 'bus') clockBadge(g, p.w - 10, -10, 7);
    // console port: operator commands enter here (a separate way in from the web doors)
    const ops = CX.triggers.filter(t => t.module === m && t.kind === 'operator'), nOps = d3.sum(ops, t => t.entries.length);
    if (nOps) {
      const bx = p.kind === 'bus' ? 4 : -2, by = p.kind === 'bus' ? -24 : p.h - 26;
      const cg = g.append('g').attr('class', 'pconsole').attr('transform', `translate(${p.kind === 'bus' ? bx : bx - 96},${by})`)
        .on('click', ev => { ev.stopPropagation(); plantFocus(m); panelTriggers(m, 'operator', ops); });
      cg.append('rect').attr('width', 94).attr('height', 20).attr('rx', 10); cg.append('text').attr('x', 47).attr('y', 14).attr('text-anchor', 'middle').text(`⌘ ${nOps} commands`);
    }
    // reads: tags, not lines
    const rd = CX.moduleStore.filter(l => l.module === m && l.read.length && !l.write.length && !l.maps.length).map(l => l.store);
    if (rd.length && p.kind !== 'bus') {
      const rg = g.append('g').attr('class', 'preads').attr('transform', `translate(${p.kind === 'gateway' ? 0 : 12},${p.h + 8})`);
      const own = rd.filter(x => !(CX.sharedReads || []).some(r => r.module === m && r.store === x)), sh = (CX.sharedReads || []).filter(r => r.module === m);
      const tx = rg.append('text').attr('class', 'pl').attr('y', 10);
      if (own.length) tx.append('tspan').text('reads ' + own.join(', ') + (sh.length ? ' · ' : ''));
      if (sh.length) tx.append('tspan').attr('class', 'pshared').text('reads ' + sh.map(r => r.owner + "'s " + r.store).join(', ') + ' directly')
        .append('title').text('Reads tables another module owns, without asking it through a port (shared-database integration). Owner = the module that writes or maps most of that schema.');
      tx
        .on('click', ev => { ev.stopPropagation(); plantFocus(m); panelContextModule(m); });
    }
  }

  // ---------------------------------------------------------------- the ground: tanks
  for (const [s2, t] of Object.entries(tank)) {
    const n = new Set(CX.moduleStore.filter(l => l.store === s2).flatMap(l => l.write.concat(l.read, l.maps))).size;
    const tg = gN.append('g').attr('class', 'ptank').attr('data-s', s2).attr('transform', `translate(${t.x},${t.y})`)
      .on('click', ev => { ev.stopPropagation(); plantFocus(null, null, s2); panelContextStore(s2); });
    tg.append('path').attr('d', `M0,8 v${t.h - 16} a${t.w / 2},8 0 0 0 ${t.w},0 v-${t.h - 16}`); tg.append('ellipse').attr('cx', t.w / 2).attr('cy', 8).attr('rx', t.w / 2).attr('ry', 8);
    tg.append('text').attr('class', 'pt').attr('x', t.w / 2).attr('y', 34).attr('text-anchor', 'middle').text(s2);
    tg.append('text').attr('class', 'pl').attr('x', t.w / 2).attr('y', 50).attr('text-anchor', 'middle').text(`${n} tables`);
    const readers = CX.moduleStore.filter(l => l.store === s2 && l.read.length && !l.write.length && !l.maps.length).map(l => l.module);
    if (readers.length) { const rt = tg.append('text').attr('class', 'pl').attr('x', t.w / 2).attr('y', t.h + 16).attr('text-anchor', 'middle').text(`read by ${readers.length}`); rt.append('title').text('read by ' + readers.join(', ')); }
  }
  svg.on('click', () => { plantFocus(null); metro = null; root.select('#metro').selectAll('*').remove(); panelContext(); });
  const VW = svg.node().clientWidth, VH = svg.node().clientHeight, Wt = WALL + 400, Ht = FY1 + 20;
  const k = Math.max(0.42, Math.min(1, (VW - 20) / Wt, (VH - 20) / Ht));
  svg.call(zoom.transform, d3.zoomIdentity.translate(10, 10).scale(k));
  document.getElementById('hint').textContent = 'Arrowheads point from the caller. Badges type each wire: ? asks (data back, nothing changes), !↩ tells and hears back, ! tells. Moving tokens show the trip. Pipes drop to the stores a module writes; reads are tags. Click a capability or pick a use case to draw its traced route.';
  panelContext();
  renderPicker(null, metro && metro.id);
  if (metro) showMetro(metro.id);
}
function cadence(s) { if (!s) return 1e9; const m = s.match(/every (\d+) (s|min|h)/); if (m) return +m[1] * {s: 1, min: 60, h: 3600}[m[2]]; return /daily/.test(s) ? 86400 : 1e8; }
function reversePath(d) { const pts = []; let x = 0, y = 0; for (const t of d.match(/[MHV][^MHV]+/g)) { const v = t.slice(1).split(',').map(Number); if (t[0] === 'M') { x = v[0]; y = v[1]; } else if (t[0] === 'H') x = v[0]; else y = v[0]; pts.push([x, y]); } return 'M' + pts.reverse().map(p => p.join(',')).join('L'); }
function plantFocus(m, m2, s) {
  if (!m && !s) { root.classed('pdim', false); root.selectAll('.on').classed('on', false); return; }
  root.classed('pdim', true);
  root.selectAll('.pline,.pchev,.pwire,.ptok').classed('on', function () { const a = this.dataset.a, b = this.dataset.b; return m2 ? (a === m && b === m2) : (m && (a === m || b === m)); });
  root.selectAll('.ppart,.prack').classed('on', function () { const x = this.dataset.m; if (x === m || x === m2) return true; return m && !m2 && FF.conveyors.some(c => (c.owner === m && c.other === x) || (c.other === m && c.owner === x)); });
  if (s) root.selectAll('.pline').classed('on', function () { return this.dataset.b === 'st:' + s && (!m || this.dataset.a === m); });
  root.selectAll('.ptank').classed('on', function () { return (s && this.dataset.s === s) || (m && CX.moduleStore.some(l => l.module === m && l.store === this.dataset.s)); });
  if (s) root.selectAll('.ppart').classed('on', function () { return CX.moduleStore.some(l => l.module === this.dataset.m && l.store === s); });
  root.selectAll('.pdoor').classed('on', function () { return false; });
}
function panelCell(l) {
  const P = document.getElementById('panel');
  P.innerHTML = `<h2>${esc(l.module)} · ${esc(l.store)}</h2><div class="full">access grid cell</div>
  <h3>Writes (${l.write.length})</h3><ul>${l.write.map(t => `<li><code>${esc(t)}</code></li>`).join('') || '<li class="muted">none by SQL</li>'}</ul>
  <h3>Reads (${l.read.length})</h3><ul>${l.read.map(t => `<li><code>${esc(t)}</code></li>`).join('') || '<li class="muted">none by SQL</li>'}</ul>
  <h3>Mapped through EF (${l.maps.length})</h3><p class="muted">Read and/or written through EF; the direction is not extracted yet.</p><ul>${l.maps.map(t => `<li><code>${esc(t)}</code></li>`).join('')}</ul>`;
}
// ---------------------------------------------------------------- metro overlay: one traced use case on the plant floor
function showMetro(id) {
  const u = ucById.get(id); if (!u || !plantGeo) return;
  metro = {id};
  const {pos} = plantGeo, g = root.select('#metro'); g.selectAll('*').remove();
  const center = m => pos[m] ? [pos[m].x + pos[m].w / 2, pos[m].y + Math.min(pos[m].h / 2, 60)] : null;
  const seq = [u.module];
  for (const s of u.steps) { if (!seq.includes(s.to[0])) seq.push(s.to[0]); }
  for (const r of u.reaches) if (!seq.includes(r.module) && pos[r.module]) seq.push(r.module);
  const pts = seq.map(center).filter(Boolean);
  // route: start, each module reached in trace order, then drops to the stores it writes and reads
  const start = center(u.module);
  g.append('circle').attr('class', 'mstop start').attr('cx', start[0]).attr('cy', start[1]).attr('r', 9);
  const hops = [];
  for (const s of u.steps) if (s.to[0] !== s.from[0]) hops.push([s.from[0], s.to[0], s.ports]);
  for (const r of u.reaches) if (pos[r.module]) hops.push([r.from[0], r.module, r.ports]);
  const seen = new Set();
  for (const [a, b, ports] of hops) {
    const k = a + '>' + b; if (seen.has(k)) continue; seen.add(k);
    const p1 = center(a), p2 = center(b); if (!p1 || !p2) continue;
    const mx = (p1[0] + p2[0]) / 2, my = Math.min(p1[1], p2[1]) - 60;
    g.append('path').attr('class', 'mline').attr('d', `M${p1[0]},${p1[1]}Q${mx},${my} ${p2[0]},${p2[1]}`).append('title').text(`${a} → ${b}${ports.length ? ' via ' + ports.join(', ') : ''}`);
    g.append('circle').attr('class', 'mstop').attr('cx', p2[0]).attr('cy', p2[1]).attr('r', 6);
  }
  const tagged = new Set(), tank = plantGeo.tank;
  for (const t of u.tables) {
    const m = t.from[0], s2 = t.table.split('.')[0], tk = tank[s2], c = center(m); if (!tk || !c) continue;
    const k = m + '|' + s2 + '|' + t.how; if (tagged.has(k)) continue; tagged.add(k);
    const tx = tk.x + tk.w / 2 + (t.how === 'write' ? -8 : 8);
    g.append('path').attr('class', 'mline drop ' + t.how).attr('d', `M${c[0]},${c[1]}V${tk.y - 30}H${tx}V${tk.y}`);
    g.append('rect').attr('class', 'mcell ' + t.how).attr('x', tk.x - 4).attr('y', tk.y - 4).attr('width', tk.w + 8).attr('height', tk.h + 8).attr('rx', 10);
  }
  root.classed('pdim', true); root.selectAll('.on').classed('on', false);
  root.selectAll('.ppart').classed('on', function () { return seq.includes(this.dataset.m); });
  panelUseCase(u);
  const P = document.getElementById('panel'); const a = document.createElement('p'); a.innerHTML = `<a id="ucsheet">Open the full trace sheet for this use case →</a>`; P.insertBefore(a, P.children[3]);
  P.querySelector('#ucsheet').onclick = () => go('usecase', id);
  renderPicker(null, id);
}

function panelIO(m) {
  const f = FF.modules[m] || {}, P = document.getElementById('panel');
  const by = (arr, key) => { const g = new Map(); for (const x of arr) for (const k of x[key]) { if (!g.has(k)) g.set(k, []); g.get(k).push(x.type); } return [...g].sort((a, b) => b[1].length - a[1].length); };
  const sec = (title, arr, key, word) => `<h3>${title}</h3>` + by(arr, key).map(([k, ts]) => `<div class="iob"><b>${k === 'doors' ? (word === 'from' ? 'its doors (web routes, commands, jobs)' : 'answers at its doors') : word + ' ' + esc(k)}</b> <span class="muted">${ts.length}</span><div>${ts.map(t => `<span class="tag">${esc(t)}</span>`).join('')}</div></div>`).join('');
  P.innerHTML = `<h2>${esc(m)}: in and out</h2><div class="full">named types only; plain values (ids, strings, numbers) left out</div>
  <p class="muted">Fed: what its doors accept, what callers hand it on the ports it serves, and what comes back on the ports it calls. Hands out: the reverse. All read from method signatures.</p>
  ${sec('Fed with (' + (f.fedWith || []).length + ')', f.fedWith || [], 'from', 'from')}${sec('Hands out (' + (f.handsOut || []).length + ')', f.handsOut || [], 'to', 'to')}`;
}
