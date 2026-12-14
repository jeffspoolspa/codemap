// ============================================================ the board: one drawing grammar for every layer (d026)
// A box is a named set of parts from the layer below, and everything on it is computed from those parts.
// What each visual property means is in skills/codemap/encoding.yaml; in short:
//   up / down     who drives whom. What drives a part is stacked on its top face (ways in, callers). What it drives
//                 hangs below it on its leg. A leg only goes down; a call the other way is marked with an up arrow.
//   left / right  nothing. Parts side by side are peers; the sheet says so in words.
//   tall box      a part that drives.  long bar: a part that is driven; every leg that uses it lands on it, and where
//                 a leg meets a bar one plate holds everything between the two.
//   numbers       call points: one per (class that contains the call, method it calls). They add up through every
//                 layer, so the plates on a sheet sum to the plate that sheet's box has one layer up.
function drawBoard(S) {
  root.selectAll('*').remove(); sel = null; layout = null;
  const LH = 14, W = (s, f = 11.5) => String(s || '').length * f * 0.56;
  const cols = S.columns, roofs = S.roofs || [], bands = S.bands.filter(b => b.bars.length), bars = bands.flatMap(b => b.bars), cells = S.cells || {};
  const chipsOf = e => { const a = []; if (e.lead) a.push({t: e.lead, c: 'n'}); if (e.dir === 'up') a.push({t: '↑', c: 'dir'});
    if (e.ask) a.push({t: `? ${e.ask}`, c: 'ask'}); if (e.chg) a.push({t: `! ${e.chg}`, c: 'chg'});
    if (e.tw) a.push({t: `writes ${e.tw} of its tables`, c: 'tw'}); if (e.tr) a.push({t: `reads ${e.tr} of its tables`, c: 'tr'});
    if (e.text) a.push({t: e.text, c: e.tone || 'n'});
    a.forEach(x => x.w = W(x.t, 11) + 12); return a; };
  const chipsW = a => d3.sum(a, x => x.w + 3) - 3;
  const plateSize = es => { const rows = es.map(chipsOf); return {rows, w: Math.max(...rows.map(chipsW)) + 10, h: rows.length * 19 + 5}; };
  const drawPlate = (g, cx, cy, es, keys) => {
    const P = plateSize(es), pg = g.append('g').attr('class', 'bplate').attr('data-k', keys).attr('transform', `translate(${cx - P.w / 2},${cy - P.h / 2})`);
    pg.append('rect').attr('width', P.w).attr('height', P.h).attr('rx', 6);
    P.rows.forEach((row, i) => { let x = 5 + (P.w - 10 - chipsW(row)) / 2; for (const c of row) {
      pg.append('rect').attr('class', 'bchip ' + c.c).attr('x', x).attr('y', 4 + i * 19).attr('width', c.w).attr('height', 16).attr('rx', 4);
      pg.append('text').attr('class', 'bchipt ' + c.c).attr('x', x + c.w / 2).attr('y', 16 + i * 19).attr('text-anchor', 'middle').text(c.t); x += c.w + 3; } });
    pg.append('title').text(es.map(e => e.tip).filter(Boolean).join('\n\n'));
    return P;
  };
  // ---------------------------------------------------------------- sizes
  const sizeBox = c => {
    c.tabs = c.tabs || []; c.lines = c.lines || [];
    c.bw = Math.max(S.minBox || 210, W(c.name, 17.5) + 30, W(c.kicker, 11.5) + 30, ...c.lines.map(l => W(l.text) + (l.mark ? 44 : 30)), W(c.foot, 10.5) + 30) + (c.drop ? 80 : 0);
    for (const t of c.tabs) { const n = Math.floor((c.bw - (c.drop ? 80 : 0) - 16) / 5.3), all = (t.all || t.lines).join(', ');
      t.w = c.bw - (c.drop ? 80 : 0); t.line = all.length > n ? all.slice(0, n - 4).replace(/[,· ]+[^,]*$/, '') + ' …' : all; t.h = 38; }
    c.tabsH = c.tabs.length * 40;
    c.bh = 50 + (c.lines.length ? 22 + c.lines.length * LH : 0) + (c.foot ? 22 : 8);
  };
  cols.forEach(sizeBox); roofs.forEach(sizeBox); (S.aside || []).forEach(sizeBox);
  const HW = Math.max(250, ...bars.map(b => W(b.name, 15.5) + 34));
  for (const b of bars) { b.text = b.text ? wrap(b.text, Math.floor(HW / 6.3) - 3).slice(0, 3) : []; b.chips = b.chips || []; b.ways = b.ways || [];
    b.hh = 24 + 20 + b.text.length * 13 + b.chips.length * 15 + (b.ways.length ? 24 : 0) + 8; }
  // ---------------------------------------------------------------- columns left to right (no meaning), roofs above
  const XC = HW + 50, LEG = 84;
  let x = XC; const pos = {};
  cols.forEach((c, i) => {
    const prev = cols[i - 1], cp = prev && (S.couplings || []).find(k => (k.a === prev.id && k.b === c.id) || (k.b === prev.id && k.a === c.id));
    if (prev) x += cp ? Math.max(70, plateSize(cp.entries).w + 26) : 40;
    pos[c.id] = {x, w: c.bw}; x += c.bw;
    const rf = roofs.find(r => r.over[r.over.length - 1] === c.id); if (rf) { rf.legX = x + LEG / 2; x += LEG; }
  });
  const colRight = x;
  const TH = Math.max(0, ...cols.map(c => c.tabsH)) + (roofs.length ? 12 : 6), CH = Math.max(40, ...cols.map(c => c.bh));
  const RTH = Math.max(0, ...roofs.map(c => c.tabsH)) + 4, RH = roofs.length ? Math.max(...roofs.map(r => r.bh)) : 0, BEAM = roofs.length ? 56 : 0;
  const yRoof = RTH, yBeam = yRoof + RH + 18, yTabs = roofs.length ? yRoof + RH + BEAM : 0, yCol = yTabs + TH, yColB = yCol + CH;
  for (const r of roofs) { const xs = r.over.map(id => pos[id]), lo = Math.min(...xs.map(p => p.x)), hi = r.legX;
    pos[r.id] = {x: Math.max(lo, (lo + hi) / 2 - r.bw / 2), w: r.bw}; }
  // bars: full width under every leg; legs of bars (bar to bar) in their own zone on the right
  const legBars = [...new Set((S.barLinks || []).map(l => l.from))], BLX = {};
  let blx = colRight + 30;
  legBars.forEach(id => { const wmax = Math.max(40, ...(S.barLinks || []).filter(l => l.from === id).map(l => plateSize(l.entries).w)); BLX[id] = blx + wmax / 2 + 8; blx += wmax + 16; });
  const XE = blx + 24;
  let y = yColB + 64; const by = {};
  for (const band of bands) {
    band.y = y; y += 22;
    for (const b of band.bars) {
      const es = [...cols, ...roofs].map(c => cells[c.id + '|' + b.id]).filter(Boolean).concat((S.barLinks || []).filter(l => l.to === b.id).map(l => l.entries));
      b.h = Math.max(46, b.hh, ...es.map(e => plateSize(e).h + 14), ...(b.right || []).map(() => 46));
      by[b.id] = {y, h: b.h}; y += b.h + 12;
    }
    y += 16;
  }
  const gZ = root.append('g'), gLeg = root.append('g'), gBar = root.append('g'), gP = root.append('g'), gBox = root.append('g');
  // ---------------------------------------------------------------- legs and plates
  const passBehind = (lx, yTop, yEnd, has, key) => { for (const b of bars) { const p = by[b.id]; if (p.y > yTop && p.y + p.h < yEnd && !has(b))
    gP.append('path').attr('class', 'bpass').attr('data-k', key).attr('d', `M${lx},${p.y + 1}V${p.y + p.h - 1}`); } };
  const legOf = (id, lx, yTop) => {
    const hit = bars.filter(b => cells[id + '|' + b.id]); if (!hit.length) return;
    const yEnd = Math.max(...hit.map(b => by[b.id].y + by[b.id].h / 2));
    gLeg.append('path').attr('class', 'bleg').attr('data-k', 'c:' + id).attr('d', `M${lx},${yTop}V${yEnd}`);
    passBehind(lx, yTop, yEnd, b => cells[id + '|' + b.id], 'c:' + id);
    for (const b of hit) drawPlate(gP, lx, by[b.id].y + by[b.id].h / 2, cells[id + '|' + b.id], `c:${id} b:${b.id}`);
  };
  cols.forEach(c => legOf(c.id, pos[c.id].x + pos[c.id].w / 2, yColB));
  for (const r of roofs) {            // a box one row up: a beam under it carries its drops into the boxes below and its own leg
    const p = pos[r.id], cx = p.x + p.w / 2, drops = r.over.filter(id => (S.drops || {})[r.id + '|' + id]).map(id => ({id, x: pos[id].x + pos[id].w - 40}));
    const xs = [cx, r.legX, ...drops.map(d => d.x)];
    gLeg.append('path').attr('class', 'bleg').attr('data-k', 'c:' + r.id).attr('d', `M${cx},${yRoof + RH}V${yBeam}M${Math.min(...xs)},${yBeam}H${Math.max(...xs)}`);
    for (const d of drops) { gLeg.append('path').attr('class', 'bleg').attr('data-k', `c:${r.id} c:${d.id}`).attr('d', `M${d.x},${yBeam}V${yCol}`);
      drawPlate(gP, d.x, (yBeam + yCol) / 2 + 4, S.drops[r.id + '|' + d.id], `c:${r.id} c:${d.id}`); }
    legOf(r.id, r.legX, yBeam);
  }
  for (const l of S.barLinks || []) {
    const a = by[l.from], b = by[l.to], lx = BLX[l.from], ya = a.y + a.h / 2, yb = b.y + b.h / 2;
    gLeg.append('path').attr('class', 'bleg').attr('data-k', 'b:' + l.from).attr('d', `M${lx},${ya}V${yb}`);
    passBehind(lx, Math.min(ya, yb), Math.max(ya, yb), b2 => b2.id === l.to || b2.id === l.from || (S.barLinks || []).some(q => q.from === l.from && q.to === b2.id), 'b:' + l.from);
    gP.append('circle').attr('class', 'bfoot').attr('data-k', 'b:' + l.from).attr('cx', lx).attr('cy', ya).attr('r', 5).append('title').text('this bar uses the bars its own line lands on');
    drawPlate(gP, lx, yb, l.entries, `b:${l.from} b:${l.to}`);
  }
  for (const k of S.couplings || []) {
    const a = pos[k.a], b = pos[k.b]; if (!a || !b) continue;
    const [l, r] = a.x < b.x ? [a, b] : [b, a], cy = yCol + CH / 2;
    gLeg.append('path').attr('class', 'bleg').attr('data-k', `c:${k.a} c:${k.b}`).attr('d', `M${l.x + l.w},${cy}H${r.x}`);
    drawPlate(gP, (l.x + l.w + r.x) / 2, cy, k.entries, `c:${k.a} c:${k.b}`);
  }
  // ---------------------------------------------------------------- bars
  for (const band of bands) {
    gZ.append('text').attr('class', 'bband').attr('x', 0).attr('y', band.y + 12).text(band.label);
    for (const b of band.bars) {
      const p = by[b.id], g = gBar.append('g').attr('class', 'bbar ' + (b.cls || '')).attr('data-k', 'b:' + b.id).attr('data-id', 'b:' + b.id).attr('transform', `translate(0,${p.y})`);
      g.append('rect').attr('class', 'bslab').attr('width', XE).attr('height', p.h).attr('rx', 9);
      g.append('rect').attr('class', 'bedge').attr('width', 5).attr('height', p.h).attr('rx', 2);
      g.append('text').attr('class', 'bkick').attr('x', 16).attr('y', 17).text(b.kicker || '');
      g.append('text').attr('class', 'bname').attr('x', 16).attr('y', 36).text(b.name);
      b.text.forEach((l, i) => g.append('text').attr('class', 'btxt').attr('x', 16).attr('y', 52 + i * 13).text(l));
      b.chips.forEach((c, i) => g.append('text').attr('class', 'btxt ' + (c.cls || 'in')).attr('x', 16).attr('y', 54 + b.text.length * 13 + i * 15).text(c.text).append('title').text(c.tip || ''));
      let wx = 16; const wy = 46 + b.text.length * 13 + b.chips.length * 15;
      for (const wv of b.ways) {              // what drives a bar from outside: the same strips as on a box, small, on its near end
        const ww = W(wv.text, 10.5) + (wv.kind === 'schedule' ? 28 : 14), tg = g.append('g').attr('class', 'btab ' + wv.kind).attr('transform', `translate(${wx},${wy})`);
        tg.append('path').attr('d', `M0,0H${ww}V18H0Z`); if (wv.kind === 'schedule') clockBadge(tg, 9, 9, 4);
        tg.append('text').attr('class', 'btl').attr('x', wv.kind === 'schedule' ? 18 : 7).attr('y', 13).text(wv.text); tg.append('title').text(wv.tip || ''); wx += ww + 5;
      }
      let rx = XE;
      for (const o of b.right || []) {       // outside systems this bar drives: mounted flush on its end
        const ow = Math.max(150, W(o.name, 12.5) + 26, W(o.text, 10.5) + 26), og = g.append('g').attr('class', 'bout').attr('transform', `translate(${rx},${(p.h - 40) / 2})`);
        og.append('rect').attr('width', ow).attr('height', 40).attr('rx', 3);
        og.append('text').attr('class', 'bname s').attr('x', 12).attr('y', 17).text(o.name);
        og.append('text').attr('class', 'btxt out').attr('x', 12).attr('y', 32).text(o.text || '');
        og.append('title').text(o.tip || ''); rx += ow;
      }
      g.append('title').text(b.tip || b.name);
      g.on('mouseenter', () => boardFocus('b:' + b.id)).on('mouseleave', () => boardFocus(null));
      if (b.click) g.style('cursor', 'pointer').on('click', ev => { ev.stopPropagation(); b.click(); });
    }
  }
  // ---------------------------------------------------------------- boxes with what drives them stacked on top
  const drawBox = (c, bx, byy, bw, bh) => {
    const g = gBox.append('g').attr('class', 'bcol ' + (c.cls || '')).attr('data-k', 'c:' + c.id).attr('data-id', 'c:' + c.id).attr('transform', `translate(${bx},${byy})`);
    g.append('rect').attr('class', 'bbody').attr('width', bw).attr('height', bh).attr('rx', 10);
    g.append('text').attr('class', 'bkick').attr('x', 14).attr('y', 18).text(c.kicker || '');
    g.append('text').attr('class', 'btitle').attr('x', 14).attr('y', 40).text(c.name);
    if (c.lines.length) { g.append('text').attr('class', 'bkick').attr('x', 14).attr('y', 60).text(c.linesLabel || '');
      c.lines.forEach((l, i) => { const yy = 76 + i * LH;
        if (l.mark) g.append('text').attr('class', 'bmark ' + (l.mark === '!' ? 'chg' : 'ask')).attr('x', 16).attr('y', yy).text(l.mark);
        g.append('text').attr('class', 'btxt f' + (l.cls ? ' ' + l.cls : '')).attr('x', l.mark ? 28 : 14).attr('y', yy).text(l.text); }); }
    if (c.foot) g.append('text').attr('class', 'bfootn').attr('x', 14).attr('y', bh - 10).text(c.foot);
    if (c.note) g.append('text').attr('class', 'btxt red').attr('x', 4).attr('y', bh + 16).text(c.note.text).append('title').text(c.note.tip || '');
    c.tabs.forEach((t, i) => {            // stacked on the top face; the lowest one plugs into the box
      const k = c.tabs.length - 1 - i, ty = -4 - (k + 1) * 40 + 2, w = Math.min(t.w, bw), h = t.h, last = k === 0;
      const tg = g.append('g').attr('class', 'btab ' + t.kind).attr('transform', `translate(0,${ty})`);
      tg.append('path').attr('d', last ? `M0,0H${w}V${h}H${w / 2 + 9}L${w / 2},${h + 6}L${w / 2 - 9},${h}H0Z` : `M0,0H${w}V${h}H0Z`);
      if (t.kind === 'schedule') clockBadge(tg, 12, 12, 5);
      tg.append('text').attr('class', 'bth').attr('x', t.kind === 'schedule' ? 22 : 8).attr('y', 15).text(t.head);
      tg.append('text').attr('class', 'btl').attr('x', 8).attr('y', 30).text(t.line);
      tg.append('title').text(`${t.head}\n${(t.all || t.lines).join('\n')}`);
    });
    g.append('title').text(c.tip || c.name);
    g.on('mouseenter', () => boardFocus('c:' + c.id)).on('mouseleave', () => boardFocus(null));
    if (c.click) g.style('cursor', 'pointer').on('click', ev => { ev.stopPropagation(); c.click(); });
  };
  cols.forEach(c => drawBox(c, pos[c.id].x, yCol, pos[c.id].w, CH));
  roofs.forEach(r => drawBox(r, pos[r.id].x, yRoof, pos[r.id].w, RH));
  let ax = XE + 60 + Math.max(0, ...bars.map(b => d3.sum(b.right || [], o => Math.max(150, W(o.name, 12.5) + 26, W(o.text, 10.5) + 26))));
  if ((S.aside || []).length) {
    const ath = Math.max(0, ...S.aside.map(c => c.tabsH)), ay = Math.max(yCol, ath + 26);
    gZ.append('text').attr('class', 'bband').attr('x', ax).attr('y', ay - ath - 12).text(S.asideLabel || '');
    for (const c of S.aside) { drawBox(c, ax, ay, c.bw, c.bh); ax += c.bw + 40; }
  }
  if (S.empty) gZ.append('text').attr('class', 'baxt').attr('x', XC).attr('y', 40).text(S.empty);
  // ---------------------------------------------------------------- the axes, in words
  gZ.append('text').attr('class', 'btop').attr('x', 0).attr('y', -52).text(S.title);
  gZ.append('text').attr('class', 'bband').attr('x', 0).attr('y', -34).text(S.subtitle || '');
  const axY = yCol + CH / 2;
  if (cols.length) {
    gZ.append('path').attr('class', 'baxis').attr('d', `M${HW - 60},${yCol + 6}V${yColB + 40}`).attr('marker-end', 'url(#ah)');
    wrap(S.down || 'what a box uses hangs below it', 30).forEach((l, i) => gZ.append('text').attr('class', 'baxt').attr('x', HW - 72).attr('y', axY - 8 + i * 13).attr('text-anchor', 'end').text(l));
    wrap(S.across || 'side by side: no order', 30).forEach((l, i) => gZ.append('text').attr('class', 'baxt').attr('x', HW - 72).attr('y', axY + 40 + i * 13).attr('text-anchor', 'end').text(l));
  }
  const bb = root.node().getBBox(); fitBox({x: bb.x - 20, y: bb.y - 20, w: Math.max(bb.width + 40, 900), h: bb.height + 90});
  document.getElementById('legend').innerHTML = boardLegend(S.legendExtra || '');
  document.getElementById('hint').textContent = S.hint || '';
}
function boardFocus(k) {
  root.classed('bdim', !!k);
  root.selectAll('.on').classed('on', false);
  if (!k) return;
  const near = new Set([k]);
  root.selectAll('.bplate,.bleg,.bfoot,.bpass').each(function () { const ks = (this.dataset.k || '').split(' '); if (ks.includes(k)) { ks.forEach(x => near.add(x)); this.classList.add('on'); } });
  root.selectAll('.bcol,.bbar').classed('on', function () { return near.has(this.dataset.id); });
}
function boardLegend(extra) {
  const chip = (c, t) => `<span><i class="lchip ${c}"></i>${t}</span>`;
  return `<span><i style="background:var(--panel);border:1.6px solid var(--fg);width:11px;height:14px;border-radius:3px"></i>box: drives</span>` +
    `<span><i style="background:var(--soft);border:1.4px solid var(--fg);width:22px;height:8px;border-radius:3px"></i>bar: is driven. A line down from a box uses the bars where it has a plate (dotted: passes behind)</span>` +
    `<span><i style="background:var(--bg);border:1.2px solid var(--fg);width:22px;height:8px;border-radius:0"></i>strip on a box: a way in</span>` +
    chip('ask', '? asks: data back, nothing changes') + chip('chg', '! changes something') + chip('tw', 'writes tables it does not own') + chip('tr', 'reads tables it does not own') +
    `<span><i style="background:transparent;border:1.4px dashed var(--adapter);width:16px;height:9px"></i>outside this codebase</span><span>↑ a call back up</span><span>● a bar's own line starts here</span>` +
    `<span>numbers count call points: (class that makes the call, method called)</span>` + extra;
}

// ------------------------------------------------------------ shared: ways in as strips
function wayTabs(groups, max = 5) {       // groups: {request: [labels], operator: [...], schedule: [...]}
  return [['request', 'web routes'], ['operator', '⌘ commands'], ['schedule', 'timed jobs']].map(([k, head]) => {
    const rows = groups[k] || []; if (!rows.length) return null;
    return {kind: k, head: `${head} · ${rows.total || rows.length}`, lines: rows.slice(0, max), all: rows};
  }).filter(Boolean);
}
function moduleWays(m) {
  const out = {};
  for (const kind of ['request', 'operator', 'schedule']) {
    const gs = CX.triggers.filter(g => g.module === m && g.kind === kind && !/^GET\s*$/.test(g.label)); if (!gs.length) continue;
    const rows = kind === 'schedule' ? gs.slice().sort((a, b) => cadence(a.schedule) - cadence(b.schedule)).map(g => `${g.label} · ${g.schedule || ''}`)
      : gs.slice().sort((a, b) => b.entries.length - a.entries.length).map(g => (kind === 'request' && !g.label.startsWith('/') ? '/' : '') + g.label + ' · ' + g.entries.length);
    rows.total = kind === 'schedule' ? gs.length : d3.sum(gs, g => g.entries.length); out[kind] = rows;
  }
  return out;
}
const INS = () => DATA.factory.inside || {}, LAY = () => DATA.factory.layers || {modules: {}, pairs: [], mutual: [], back: []};
const pairTip = p => `${p.from} uses ${p.to}: ${p.ask + p.change} call points on ${p.methods} methods (${p.ask} ask, ${p.change} change)` + (p.never ? `; ${p.never} more methods offered and never called` : '') + '\n' + p.ports.map(x => `  ${x.port}: ${x.methods.join(', ')}`).join('\n');
const foreignTouch = m => {       // tables of other modules this module reaches into directly, by owner
  const o = {};
  for (const l of CX.moduleStore) { const own = CX.owners[l.store]; if (l.module !== m || !own || own === m) continue;
    const x = o[own] = o[own] || {reads: new Set(), writes: new Set()}; l.read.forEach(t => x.reads.add(t)); l.write.concat(l.maps).forEach(t => x.writes.add(t)); }
  for (const x of Object.values(o)) for (const t of x.writes) x.reads.delete(t);
  return o;
};
const touchEntry = (a, owner, x, dir, who) => ({dir, tw: x.writes.size, tr: x.reads.size, lead: who || '',
  tip: `${a} reaches into ${owner}'s tables without asking ${owner}:\n` + [...x.writes].map(t => '  writes ' + t).concat([...x.reads].map(t => '  reads ' + t)).join('\n')});
// call points -> plate entries, one bar per module called
function pointCells(colId, pts, add, namesOn, who) {
  const mods = new Set();
  for (const [om, ps] of d3.groups(pts, p => p[0])) { mods.add(om);
    const ask = ps.filter(p => p[3] === 'ask').length, chg = ps.length - ask;
    const tip = `${who || 'uses'} ${om}: ${ps.length} call point${ps.length > 1 ? 's' : ''}\n` + d3.groups(ps, p => p[1]).map(([port, qs]) => `  ${port}: ` + d3.rollups(qs, v => v.length, q => (q[3] === 'ask' ? '?' : '!') + q[2]).map(([n, k]) => n + (k > 1 ? ` ×${k}` : '')).join(', ')).join('\n');
    if (namesOn && ps.length <= 4) ps.forEach(q => add(colId + '|m:' + om, {text: (q[3] === 'ask' ? '? ' : '! ') + q[2], tone: q[3] === 'ask' ? 'ask' : 'chg', tip: `${q[1]}.${q[2]}`}));
    else add(colId + '|m:' + om, {ask, chg, tip}); }
  return mods;
}
function touchCells(colId, cs, add, m, typeIds, v) {        // tables of other modules held by these classes; outside systems they reach
  const ft = {}, mods = new Set(), T = new Set(typeIds);
  for (const f of (v.foreign || [])) { if (!T.has(f.type)) continue; const x = ft[f.owner] = ft[f.owner] || {reads: new Set(), writes: new Set()}; x[f.how === 'write' ? 'writes' : 'reads'].add(f.table); }
  for (const [own, x] of Object.entries(ft)) { for (const t of x.writes) x.reads.delete(t); mods.add(own); add(colId + '|m:' + own, touchEntry(m, own, x, 'down')); }
  const outs = new Set(cs.flatMap(c => c.outside)); for (const x of outs) add(colId + '|x:' + x, {text: 'HTTP', tip: `calls ${x} over HTTP`});
  return {mods, outs};
}

// ============================================================ sheet 1: the system
function drawSystem() {
  const L = LAY(), I = INS(); if (!CX || !L.pairs.length) return drawPlant();
  const M = L.modules, pair = (a, b) => L.pairs.find(p => p.from === a && p.to === b);
  const isBack = (a, b) => L.back.some(x => x[0] === a && x[1] === b);
  const entry = (p, dir) => ({dir, ask: p.ask, chg: p.change, tip: pairTip(p) + (isBack(p.from, p.to) ? '\n(a call back up: the other direction is more than twice as heavy)' : '')});
  const names = Object.keys(M).filter(m => M[m].role !== 'alone' || (I[m] && (I[m].things.length || CX.moduleStore.some(l => l.module === m && (l.write.length || l.maps.length)))));
  const drivers = names.filter(m => M[m].role === 'driver').sort((a, b) => M[b].depth - M[a].depth || a.localeCompare(b));
  const services = names.filter(m => M[m].role === 'service').sort((a, b) => M[b].depth - M[a].depth || M[b].used_by - M[a].used_by);
  const alone = names.filter(m => M[m].role === 'alone');
  const roofIds = drivers.filter(d => drivers.some(o => o !== d && M[o].depth < M[d].depth && pair(d, o)));
  const keeps = m => { const v = I[m] || {things: [], classes: [], machines: []};
    const own = [...new Set(CX.moduleStore.filter(l => l.module === m && CX.owners[l.store] === m).flatMap(l => l.write.concat(l.maps)))].sort((a, b) => (CX.tableRefs[b] || 0) - (CX.tableRefs[a] || 0));
    const aggs = v.things.filter(t => t.basis === 'aggregate').map(t => ({n: t.name, k: v.classes.filter(c => c.things.includes(t.id)).length})).sort((a, b) => b.k - a.k).map(t => t.n);
    return {v, own, aggs}; };
  const reachedBy = m => names.filter(o => o !== m && foreignTouch(o)[m]);
  const box = m => { const {v, own, aggs} = keeps(m), list = aggs.length ? aggs : own.map(t => t.split('.')[1]), nm = v.machines.filter(x => x.named_by === 'model').length;
    return {id: m, name: m, kicker: 'MODULE', linesLabel: aggs.length ? 'KEEPS' : 'TABLES', lines: list.slice(0, 8).map(t => ({text: t})).concat(list.length > 8 ? [{text: `+${list.length - 8} more`, cls: 'mut'}] : []),
      foot: [nm ? `${nm} machines` : '', v.classes.length ? `${v.classes.length} work classes` : '', `${own.length} tables`].filter(Boolean).join(' · '),
      tabs: wayTabs(moduleWays(m)), tip: `${m}\nkeeps: ${aggs.join(', ') || '(no aggregate)'}\ntables it owns (${own.length}): ${own.join(', ')}`, click: () => go('inside', m)}; };
  const columns = drivers.filter(d => !roofIds.includes(d)).map(box), roofs = roofIds.map(d => ({...box(d), over: columns.map(c => c.id).filter(o => pair(d, o))}));
  roofs.forEach(r => r.over.forEach(o => { const c = columns.find(x => x.id === o); if (c) c.drop = true; }));
  const cells = {}, add = (k, e) => (cells[k] = cells[k] || []).push(e), drops = {}, couplings = [], barLinks = [];
  for (const d of drivers) for (const s of services) {
    const p = pair(d, s), q = pair(s, d), k = d + '|' + s;
    if (p) add(k, entry(p, 'down')); if (q) add(k, entry(q, 'up'));
    const t = foreignTouch(d)[s], u = foreignTouch(s)[d];
    if (t) add(k, touchEntry(d, s, t, 'down')); if (u) add(k, touchEntry(s, d, u, 'up'));
  }
  for (const r of roofs) for (const o of r.over) { const es = [entry(pair(r.id, o), 'down')]; const t = foreignTouch(r.id)[o]; if (t) es.push(touchEntry(r.id, o, t, 'down')); drops[r.id + '|' + o] = es; }
  for (let i = 0; i < columns.length; i++) for (let j = i + 1; j < columns.length; j++) {
    const a = columns[i].id, b = columns[j].id, p = pair(a, b), q = pair(b, a), es = [];
    if (p) es.push({...entry(p), lead: `${a} → ${b}`}); if (q) es.push({...entry(q), lead: `${b} → ${a}`});
    for (const [x, y2] of [[a, b], [b, a]]) { const t = foreignTouch(x)[y2]; if (t) es.push(touchEntry(x, y2, t, null, `${x} → ${y2}`)); }
    if (es.length) couplings.push({a, b, entries: es});
  }
  for (const a of services) for (const b of services) { if (a === b) continue;
    const up = services.indexOf(b) < services.indexOf(a), p = pair(a, b), t = foreignTouch(a)[b], es = []; if (p) es.push(entry(p, up ? 'up' : 'down')); if (t) es.push(touchEntry(a, b, t, up ? 'up' : 'down'));
    if (es.length) barLinks.push({from: a, to: b, entries: es}); }
  const wayChips = m => { const ways = moduleWays(m); return ['request', 'operator', 'schedule'].filter(k => ways[k]).map(k => ({kind: k, text: `${k === 'request' ? 'web routes' : k === 'operator' ? '⌘ commands' : 'timed jobs'} · ${ways[k].total}`, tip: ways[k].join('\n')})); };
  const bar = m => { const {v, own, aggs} = keeps(m), chips = [];
    for (const [o, t] of Object.entries(foreignTouch(m))) if (alone.includes(o) || !names.includes(o)) chips.push({cls: 'red', text: `reaches into ${o}'s tables`, tip: touchEntry(m, o, t).tip});
    const list = aggs.length ? aggs : own.map(t => t.split('.')[1]);
    return {id: m, name: m, kicker: 'MODULE', cls: 'mod', text: list.length ? (aggs.length ? 'keeps: ' : 'tables: ') + list.slice(0, 7).join(', ') + (list.length > 7 ? `, +${list.length - 7}` : '') : '', chips, ways: wayChips(m),
      right: CX.moduleOutside.filter(o => o.module === m).map(o => ({name: o.system, text: Object.entries(o.verbs || {}).map(([k, n]) => `${k} ${n}`).join(' · '), tip: `${m} calls out over HTTP from its class ${o.system}`})),
      tip: `${m}\ntables it owns (${own.length}): ${own.join(', ')}`, click: () => go('inside', m)}; };
  const bands = [...new Set(services.map(s => M[s].depth))].map(d => ({label: d === 0 ? 'USED FROM ABOVE · USE NO OTHER MODULE' : 'USED FROM ABOVE · USE THE ONES BELOW', bars: services.filter(s => M[s].depth === d).map(bar)}));
  const outCols = CX.moduleOutside.filter(o => drivers.includes(o.module));
  if (outCols.length) bands.push({label: 'OUTSIDE THIS CODEBASE', bars: [...new Set(outCols.map(o => o.system))].map(x => ({id: 'x:' + x, name: x, kicker: 'OUTSIDE SYSTEM · NAMED BY THE CLASS THAT CALLS IT', cls: 'out'}))});
  for (const o of outCols) add(o.module + '|x:' + o.system, {text: Object.entries(o.verbs || {}).map(([k, n]) => `${k} ${n}`).join(' · ') || 'HTTP', tip: `${o.module} calls ${o.system} over HTTP`});
  const aside = alone.map(m => { const b = box(m), rb = reachedBy(m); if (rb.length) b.note = {text: `${rb.join(', ')} reach${rb.length > 1 ? '' : 'es'} into its tables`, tip: rb.map(o => touchEntry(o, m, foreignTouch(o)[m]).tip).join('\n')}; return b; });
  drawBoard({title: DATA.meta.repo ? DATA.meta.repo.split('/').pop() : 'system', subtitle: 'THE SYSTEM · ONE BOX PER MODULE', columns, roofs, cells, drops, couplings, barLinks, bands,
    aside, asideLabel: 'NO MODULE CALLS THESE AND THEY CALL NONE',
    down: 'a module only uses modules below it (↑ marks the exceptions)', across: 'side by side: no order · joined boxes use each other about equally',
    hint: 'Every word is a name from the code. Hover anything for the full list. Click a module to open it.'});
}

// ============================================================ sheet 2: inside one module, its machines
function insideModel(m) {
  const v = INS()[m], cls = new Map(v.classes.map(c => [c.id, c])), thing = new Map(v.things.map(t => [t.id, t])), helper = new Map((v.helpers || []).map(h => [h.id, h]));
  return {v, cls, thing, helper};
}
function unionIns(cs) { const o = {request: [], operator: [], schedule: []}; for (const c of cs) for (const k in o) for (const l of c.ins[k] || []) if (!o[k].includes(l)) o[k].push(l); return o; }
const thingBar = (t, extra) => ({id: 't:' + t.id, name: t.basis === 'aggregate' ? t.name : t.name.split('.')[1], kicker: t.basis === 'aggregate' ? 'AGGREGATE' : 'TABLE (NO AGGREGATE REACHED)', cls: 'keep' + (t.basis === 'aggregate' ? '' : ' tbl'),
  text: t.basis === 'aggregate' && t.tables.length ? 'tables: ' + t.tables.slice(0, 6).map(x => x.split('.')[1]).join(', ') + (t.tables.length > 6 ? `, +${t.tables.length - 6}` : '') : '', tip: `${t.name}\n${t.tables.join('\n')}`, ...(extra || {})});
function drawInside(m) {
  const I = INS()[m]; if (!I) return drawStationSheet(m);
  const {v, cls, thing, helper} = insideModel(m), cells = {}, add = (k, e) => (cells[k] = cells[k] || []).push(e);
  const usedMods = new Set(), usedOut = new Set(), usedThings = new Map(), barLinks = [];
  const shared = (v.helpers || []).filter(h => h.scope === 'shared');
  let columns = v.machines.map(mc => {
    const cs = mc.classes.map(id => cls.get(id)), ins = unionIns(cs), tabs = wayTabs(ins, 4), own = (mc.helpers || []).map(id => helper.get(id));
    const from = d3.groups(v.callsIn.filter(c => c.classes.some(id => mc.classes.includes(id))), c => c.from);
    for (const [f, ps] of from) tabs.push({kind: 'module', head: `called from ${f} · ${ps.length} port${ps.length > 1 ? 's' : ''}`, lines: ps.map(p => p.port), all: ps.map(p => `${p.port}: ${p.methods.join(', ')}`)});
    const id = 'mc:' + mc.name;
    pointCells(id, cs.flatMap(c => c.points).concat(own.flatMap(h => h.points)), add).forEach(x => usedMods.add(x));
    const r = touchCells(id, cs, add, m, mc.classes.concat(mc.helpers || []), v); r.mods.forEach(x => usedMods.add(x)); r.outs.forEach(x => usedOut.add(x));
    const tc = new Map(); for (const c of cs) for (const t of c.things) tc.set(t, (tc.get(t) || []).concat([c]));
    for (const [t, list] of tc) { usedThings.set(t, (usedThings.get(t) || 0) + 1); add(id + '|t:' + t, {text: `${list.length} work class${list.length > 1 ? 'es' : ''}`, tip: `handle ${thing.get(t).name}:\n  ` + list.map(c => (c.changes ? '!' : '?') + c.name).join('\n  ')}); }
    for (const h of shared) { const us = cs.filter(c => (c.reaches || []).includes(h.id)); if (us.length) add(id + '|h:' + h.id, {text: `${us.length} work class${us.length > 1 ? 'es' : ''}`, tip: `go through ${h.name}:\n  ` + us.map(c => c.name).join('\n  ')}); }
    const sorted = cs.slice().sort((a, b) => (b.changes - a.changes) || a.name.localeCompare(b.name));
    return {id, name: mc.name, kicker: mc.named_by === 'model' ? 'MACHINE · A NAMED SET OF WORK CLASSES' : 'WORK CLASSES IN NO MACHINE', linesLabel: 'WORK CLASSES',
      lines: sorted.slice(0, 9).map(c => ({text: c.name, mark: c.changes ? '!' : '?'})).concat(cs.length > 9 ? [{text: `+${cs.length - 9} more`, cls: 'mut'}] : []),
      foot: `${cs.length} work classes` + (own.length ? ` · ${own.length} helper${own.length > 1 ? 's' : ''} of its own` : ''), tabs,
      n: cs.length, tip: `${mc.name}${mc.named_by === 'model' ? ' (the name is the model\'s; the members are classes in the code)' : ''}\n` + sorted.map(c => (c.changes ? '!' : '?') + c.name).join('\n') + (own.length ? '\nhelpers only it uses: ' + own.map(h => h.name).join(', ') : ''),
      click: () => go('machine', m + '/' + mc.name)};
  }).sort((a, b) => b.n - a.n);
  const placed = new Set(v.machines.flatMap(mc => mc.classes.concat(mc.helpers || [])).concat(shared.map(h => h.id))), restF = (v.foreign || []).filter(f => !placed.has(f.type));
  if (v.classes.length && (v.elsewhere.length || Object.keys(v.looseIns).length || restF.length)) {       // closes the sum: what no work class reaches
    const id = 'mc:(elsewhere)';
    touchCells(id, [], add, m, restF.map(f => f.type), v).mods.forEach(x => usedMods.add(x));
    pointCells(id, v.elsewhere.map(e => [e.module, e.port, e.method, e.kind]), add, false, 'code no work class reaches uses').forEach(x => usedMods.add(x));
    const callers = [...new Set(v.elsewhere.map(e => e.caller).concat(restF.map(f => f.name)))].sort();
    columns.push({id, name: '(the rest)', kicker: 'NOT REACHED FROM ANY WORK CLASS', cls: 'ghost', linesLabel: callers.length ? 'CLASSES' : '', lines: callers.slice(0, 9).map(t => ({text: t})).concat(callers.length > 9 ? [{text: `+${callers.length - 9} more`, cls: 'mut'}] : []),
      tabs: wayTabs(v.looseIns, 4), tip: 'Calls to other modules, and ways in, that no work class accounts for:\n' + callers.join('\n')});
  }
  if (!v.classes.length) {       // a module with no work classes is driven only from outside itself: one box per caller
    columns = d3.groups(v.callsIn, c => c.from).map(([f, ps]) => { const id = 'from:' + f;
      for (const t of new Set(ps.flatMap(p => p.things))) { usedThings.set(t, 1); add(id + '|t:' + t, {text: `${ps.filter(p => p.things.includes(t)).length} ports`, tip: ps.filter(p => p.things.includes(t)).map(p => `${p.port}: ${p.methods.join(', ')}`).join('\n')}); }
      for (const x of new Set(ps.flatMap(p => p.outside))) { usedOut.add(x); add(id + '|x:' + x, {text: `${ps.filter(p => p.outside.includes(x)).length} ports`, tip: ps.filter(p => p.outside.includes(x)).map(p => `${p.port}: ${p.methods.join(', ')}`).join('\n')}); }
      const ask = d3.sum(ps, p => p.methods.filter(q => q[0] === '?').length), chg = d3.sum(ps, p => p.methods.length) - ask;
      return {id, name: f, kicker: 'MODULE THAT CALLS IN', linesLabel: 'THROUGH ITS PORTS', lines: ps.slice(0, 10).map(p => ({text: p.port})).concat(ps.length > 10 ? [{text: `+${ps.length - 10} more`, cls: 'mut'}] : []),
        foot: `${ask} asking methods · ${chg} changing`, tip: ps.map(p => `${p.port}: ${p.methods.join(', ')}`).join('\n'), click: () => go('inside', f)}; });
    const ways = moduleWays(m); if (Object.keys(ways).length) columns.push({id: 'own', name: 'its own ways in', kicker: 'WAYS IN', cls: 'ghost', tabs: wayTabs(ways, 4), lines: []});
  }
  for (const h of shared) { const tmp = {}, ad = (k, e) => (tmp[k.split('|')[1]] = tmp[k.split('|')[1]] || []).push(e);
    pointCells('x', h.points, ad); touchCells('x', [], ad, m, [h.id], v);
    for (const [bid, es] of Object.entries(tmp)) { usedMods.add(bid.slice(2)); barLinks.push({from: 'h:' + h.id, to: bid, entries: es}); } }
  const own = [...new Set(CX.moduleStore.filter(l => l.module === m && CX.owners[l.store] === m).flatMap(l => l.write.concat(l.maps)))];
  const things = v.things.filter(t => usedThings.has(t.id) || v.callsIn.some(c => c.things.includes(t.id))).sort((a, b) => (b.basis === 'aggregate') - (a.basis === 'aggregate') || (usedThings.get(b.id) || 0) - (usedThings.get(a.id) || 0));
  const tbars = things.map(t => { const direct = v.classes.length ? d3.groups(v.callsIn.filter(c => c.things.includes(t.id)), c => c.from) : [];
    return thingBar(t, {chips: direct.map(([f, ps]) => ({cls: 'mod', text: `reached straight from ${f}'s calls: ${ps.length} port${ps.length > 1 ? 's' : ''}`, tip: ps.map(p => `${p.port}: ${p.methods.join(', ')}`).join('\n')}))}); });
  const covered = new Set(things.flatMap(t => t.tables)), rest = own.filter(t => !covered.has(t));
  if (rest.length && !v.classes.length) tbars.push({id: 't:rest', name: `${rest.length} more table${rest.length > 1 ? 's' : ''}`, kicker: 'TABLES NO CALL FROM OUTSIDE LANDS ON', cls: 'keep tbl', text: rest.slice(0, 9).map(t => t.split('.')[1]).join(', ') + (rest.length > 9 ? `, +${rest.length - 9}` : ''), tip: rest.join('\n')});
  const L = LAY().modules, mods2 = [...usedMods].sort((a, b) => ((L[b] || {}).depth || 0) - ((L[a] || {}).depth || 0) || a.localeCompare(b));
  const bands = [{label: 'WHAT THIS MODULE KEEPS', bars: tbars},
    {label: 'HELPER CLASSES SHARED BY SEVERAL MACHINES · EACH DRAWN ONCE, WITH ITS OWN LINE TO WHAT IT USES', bars: shared.map(h => ({id: 'h:' + h.id, name: h.name, kicker: `HELPER CLASS · ${h.kind || 'class'}`.toUpperCase(), cls: 'help', tip: `${h.name}\nused by: ${h.machines.join(', ')}`}))},
    {label: 'OTHER MODULES IT USES', bars: mods2.map(o => ({id: 'm:' + o, name: o, kicker: 'MODULE', cls: 'mod', click: () => go('inside', o)}))},
    {label: 'OUTSIDE THIS CODEBASE', bars: [...usedOut].sort().map(x => ({id: 'x:' + x, name: x, kicker: 'OUTSIDE SYSTEM · NAMED BY THE CLASS THAT CALLS IT', cls: 'out'}))}];
  drawBoard({title: m, subtitle: v.classes.length ? 'INSIDE THE MODULE · ONE BOX PER MACHINE' : 'INSIDE THE MODULE · IT HAS NO WORK CLASSES OF ITS OWN: ONE BOX PER MODULE THAT CALLS IN', columns, cells, bands, barLinks,
    empty: columns.length ? '' : 'Nothing calls into this module through a port, and it has no work classes.',
    down: 'a box uses what its line lands on', across: 'side by side: no order (most work classes first)',
    hint: 'A machine is a named set of work classes. The plates on a module bar add up to that module\'s plate on the system sheet. Click a machine to open it.'});
}

// ============================================================ sheet 3: inside one machine, its work classes
function drawMachine(key) {
  const [m, name] = [key.slice(0, key.indexOf('/')), key.slice(key.indexOf('/') + 1)], I = INS()[m]; if (!I) return go('story');
  const {v, cls, thing, helper} = insideModel(m), mc = v.machines.find(x => x.name === name); if (!mc) return go('inside', m);
  const cells = {}, add = (k, e) => (cells[k] = cells[k] || []).push(e), usedMods = new Set(), usedOut = new Set(), usedThings = new Set(), barLinks = [], hs = new Map();
  const hasSteps = id => ((DATA.factory.steps || {classes: {}}).classes[id]);
  const columns = mc.classes.map(id => cls.get(id)).sort((a, b) => (b.changes - a.changes) || a.name.localeCompare(b.name)).map(c => {
    const tabs = wayTabs(c.ins, 4), from = d3.groups(v.callsIn.filter(x => x.classes.includes(c.id)), x => x.from);
    for (const [f, ps] of from) tabs.push({kind: 'module', head: `called from ${f}`, lines: ps.map(p => p.port), all: ps.map(p => `${p.port}: ${p.methods.join(', ')}`)});
    pointCells(c.id, c.points, add, true).forEach(x => usedMods.add(x));
    const r = touchCells(c.id, [c], add, m, [c.id], v); r.mods.forEach(x => usedMods.add(x)); r.outs.forEach(x => usedOut.add(x));
    for (const t of c.things) { usedThings.add(t); add(c.id + '|t:' + t, {text: 'handles', tip: `${c.name} handles ${thing.get(t).name}`}); }
    for (const hid of c.reaches || []) { hs.set(hid, helper.get(hid)); add(c.id + '|h:' + hid, {text: 'goes through', tip: `${c.name} goes through ${helper.get(hid).name}`}); }
    return {id: c.id, name: c.name, kicker: `WORK CLASS · ${c.changes ? 'CHANGES SOMETHING' : 'ONLY ASKS'}`, cls: c.changes ? 'chg' : 'ask', tabs, lines: [], foot: c.kind,
      tip: `${c.name} (${c.kind})\nwrites: ${c.writes.join(', ') || 'nothing'}\nreads: ${c.reads.join(', ') || 'nothing'}`, click: hasSteps(c.id) ? () => go('steps', c.id) : () => { const i = byId.get(c.id); if (i != null) select(i); }};
  });
  for (const h of hs.values()) { const tmp = {}, ad = (k, e) => (tmp[k.split('|')[1]] = tmp[k.split('|')[1]] || []).push(e);
    pointCells('x', h.points, ad, true); touchCells('x', [], ad, m, [h.id], v);
    for (const [bid, es] of Object.entries(tmp)) { usedMods.add(bid.slice(2)); barLinks.push({from: 'h:' + h.id, to: bid, entries: es}); } }
  const things = v.things.filter(t => usedThings.has(t.id));
  const bands = [{label: 'WHAT THE MODULE KEEPS', bars: things.map(t => thingBar(t))},
    {label: 'HELPER CLASSES THESE GO THROUGH · EACH DRAWN ONCE, WITH ITS OWN LINE TO WHAT IT USES', bars: [...hs.values()].map(h => ({id: 'h:' + h.id, name: h.name, kicker: (h.scope === 'shared' ? `HELPER CLASS · SHARED WITH ${h.machines.filter(x => x !== name).join(', ')}` : 'HELPER CLASS · ONLY THIS MACHINE USES IT').toUpperCase(), cls: 'help'}))},
    {label: 'OTHER MODULES IT USES', bars: [...usedMods].sort().map(o => ({id: 'm:' + o, name: o, kicker: 'MODULE', cls: 'mod', click: () => go('inside', o)}))},
    {label: 'OUTSIDE THIS CODEBASE', bars: [...usedOut].sort().map(x => ({id: 'x:' + x, name: x, kicker: 'OUTSIDE SYSTEM · NAMED BY THE CLASS THAT CALLS IT', cls: 'out'}))}];
  drawBoard({title: `${m} · ${name}`, subtitle: 'INSIDE THE MACHINE · ONE BOX PER WORK CLASS' + (mc.named_by === 'model' ? ' · THE MACHINE NAME IS THE MODEL\'S' : ''), columns, cells, bands, barLinks,
    down: 'a work class uses what its line lands on', across: 'side by side: no order (classes that change something first)',
    hint: 'Each box is one class in the code. A plate on a module bar names the calls that class itself makes; calls made inside a helper sit on the helper\'s own line. Click a class to see what it does, step by step.'});
}
// ============================================================ sheet 4: one work class, step by step (d028)
// The one sheet where order is a fact: top to bottom is the order the calls are written in the source (not a recording
// of a run). A column is something the class acts on, the same things that are bars on the boards. An indented line in
// the left margin is the condition the steps under it sit inside, copied from the code.
function drawSteps(classId) {
  root.selectAll('*').remove(); sel = null; layout = null;
  const ST = (DATA.factory.steps || {classes: {}}), C = ST.classes[classId]; if (!C) return go('story');
  const W = (s, f = 11.5) => String(s || '').length * f * 0.56, RH = 22, GW = 470;
  const laneKind = id => id[0] === 't' ? 'KEPT · AGGREGATE' : id[0] === 's' ? 'STORE · LOAD AND SAVE' : id[0] === 'm' ? 'MODULE' : 'OUTSIDE SYSTEM';
  const laneName = id => ST.laneNames[id] || id.slice(2);
  const order = id => ({t: 0, s: 1, m: 2, x: 3})[id[0]];
  const lanes = [...new Set(C.methods.flatMap(m => m.steps.map(s => s.lane)))].sort((a, b) => order(a) - order(b) || laneName(a).localeCompare(laneName(b)));
  const lw = {}, lx = {}; let x = GW + 30;
  for (const l of lanes) { lw[l] = Math.max(130, W(laneName(l), 14) + 30, W(laneKind(l), 10.5) + 24, ...C.methods.flatMap(m => m.steps.filter(s => s.lane === l).map(s => W(s.label) + 40))); lx[l] = x; x += lw[l] + 16; }
  const gL = root.append('g'), gR = root.append('g'), gH = root.append('g');
  root.append('text').attr('class', 'btop').attr('x', 0).attr('y', -64).text(C.class);
  root.append('text').attr('class', 'bband').attr('x', 0).attr('y', -46).text(`${C.module} · ONE WORK CLASS, STEP BY STEP · TOP TO BOTTOM IS THE ORDER THE CODE IS WRITTEN IN`);
  for (const l of lanes) {
    const g = gH.append('g').attr('class', 'bbar ' + (l[0] === 'm' ? 'mod' : l[0] === 'x' ? 'out' : 'keep')).attr('transform', `translate(${lx[l]},-26)`);
    g.append('rect').attr('class', 'bslab').attr('width', lw[l]).attr('height', 46).attr('rx', 8);
    g.append('rect').attr('class', 'bedge').attr('width', lw[l]).attr('height', 5).attr('rx', 2);
    g.append('text').attr('class', 'bkick').attr('x', 10).attr('y', 20).text(laneKind(l)); g.append('text').attr('class', 'bname s').attr('x', 10).attr('y', 37).style('font-size', '14px').text(laneName(l));
  }
  let y = 44; const same = (a, b) => a && b && a.under === b.under && a.cond === b.cond;
  for (const m of C.methods) {
    gR.append('text').attr('class', 'bname').attr('x', 0).attr('y', y + 4).text(`${m.name}( )`);
    gR.append('text').attr('class', 'btxt').attr('x', W(m.name + '( )', 15.5) + 12).attr('y', y + 4).text(`${m.file}:${m.line}`);
    gR.append('line').attr('class', 'sline').attr('x1', 0).attr('x2', x).attr('y1', y + 12).attr('y2', y + 12); y += 34;
    let prev = [], n = 0;
    for (const s of m.steps) {
      let k = 0; while (k < prev.length && k < s.conds.length && same(prev[k], s.conds[k])) k++;
      for (let d = k; d < s.conds.length; d++) {            // a condition opens: its own line, indented by depth
        const c = s.conds[d], txt = `${c.under}${c.cond ? ' ' + c.cond : ''}`;
        gR.append('text').attr('class', 'scond').attr('x', 26 + d * 16).attr('y', y + 4).text(txt.length > 66 - d * 3 ? txt.slice(0, 63 - d * 3) + '…' : txt).append('title').text(txt);
        y += RH - 4;
      }
      for (let d = 0; d < s.conds.length; d++) gR.append('line').attr('class', 'sbr').attr('x1', 18 + d * 16).attr('x2', 18 + d * 16).attr('y1', y - 12).attr('y2', y + 8);
      n++;
      const cx = lx[s.lane], w = W(s.label) + 34, tone = s.mark === '!' ? 'chg' : s.mark === '?' ? 'ask' : 'n';
      gR.append('text').attr('class', 'snum').attr('x', 26 + s.conds.length * 16).attr('y', y + 4).text(n);
      gR.append('line').attr('class', 'sguide').attr('x1', 50 + s.conds.length * 16).attr('x2', cx + 6).attr('y1', y).attr('y2', y);
      const g = gR.append('g').attr('transform', `translate(${cx + 8},${y - 10})`);
      g.append('rect').attr('class', 'bchip ' + tone).attr('width', w).attr('height', 19).attr('rx', 5);
      g.append('text').attr('class', 'bchipt ' + (tone === 'n' ? 'n' : '')).attr('x', 10).attr('y', 14).attr('text-anchor', 'start').text(`${s.mark} ${s.label}`);
      g.append('title').text(`${s.mark === '!' ? 'changes' : s.mark === '?' ? 'asks' : 'calls (whether this changes it is not extracted)'}: ${laneName(s.lane)}.${s.label}` + (s.via ? `\nthrough ${s.via}` : '') + `\n${s.file}:${s.line}` + (s.conds.length ? '\nunder: ' + s.conds.map(c => `${c.under} ${c.cond || ''}`).join(' > ') : ''));
      y += RH; prev = s.conds;
    }
    y += 26;
  }
  for (const l of lanes) gL.append('line').attr('class', 'slife').attr('x1', lx[l] + lw[l] / 2).attr('x2', lx[l] + lw[l] / 2).attr('y1', 20).attr('y2', y - 20);
  const bb = root.node().getBBox(), VW = svg.node().clientWidth, k = Math.max(0.5, Math.min(1.05, (VW - 40) / (bb.width + 40)));
  svg.call(zoom.transform, d3.zoomIdentity.translate(20 - bb.x * k, 20 - bb.y * k).scale(k));
  document.getElementById('legend').innerHTML = `<span><i class="lchip ask"></i>? asks: data back, nothing changes</span><span><i class="lchip chg"></i>! changes something</span><span><i style="background:var(--soft);border:1px solid var(--line)"></i>· calls a method of something kept (whether it changes it is not extracted)</span><span>↓ the order the calls are written in (a step under a condition may not happen)</span><span style="font-family:ui-monospace,monospace;color:var(--muted)">if … / else … / each …: copied from the code</span>`;
  document.getElementById('hint').textContent = 'Order is the order in the source, with helpers walked into in place. Hover a step for its file and line.';
}
