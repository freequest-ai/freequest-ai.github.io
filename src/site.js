(() => {
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const RGB = { bone: '236,233,226', bronze: '184,138,91', agent: '255,107,44', person: '124,196,255', ink: '11,15,14' };
const rgba = (name, a) => 'rgba(' + RGB[name] + ',' + a + ')';

/* ---------- terrain: a seeded height field and its contour lines ---------- */
function noise2(seed) {
  let s = seed >>> 0;
  const rnd = () => { s = (s + 0x6D2B79F5) >>> 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const g = new Float32Array(4096);
  for (let i = 0; i < 4096; i++) g[i] = rnd();
  const sm = t => t * t * (3 - 2 * t);
  return (x, y) => {
    const xi = Math.floor(x), yi = Math.floor(y), u = sm(x - xi), v = sm(y - yi);
    const r0 = (yi & 63) << 6, r1 = ((yi + 1) & 63) << 6, c0 = xi & 63, c1 = (xi + 1) & 63;
    const a = g[r0 | c0], b = g[r0 | c1], c = g[r1 | c0], d = g[r1 | c1];
    const top = a + (b - a) * u;
    return top + (c + (d - c) * u - top) * v;
  };
}
/* Marching squares. fn takes pixel coordinates. Every `index`-th line is drawn heavier, as on a printed map. */
function contours(ctx, w, h, fn, o) {
  const cell = o.cell || 6, nx = Math.ceil(w / cell) + 1, ny = Math.ceil(h / cell) + 1, v = new Float32Array(nx * ny);
  let mn = Infinity, mx = -Infinity;
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const z = fn(i * cell, j * cell); v[j * nx + i] = z; if (z < mn) mn = z; if (z > mx) mx = z; }
  for (let k = 1; k < o.levels; k++) {
    const lv = mn + (mx - mn) * k / o.levels, heavy = k % o.index === 0;
    ctx.beginPath();
    for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
      const a = v[j * nx + i], b = v[j * nx + i + 1], c = v[(j + 1) * nx + i + 1], d = v[(j + 1) * nx + i];
      const m = (a > lv ? 8 : 0) | (b > lv ? 4 : 0) | (c > lv ? 2 : 0) | (d > lv ? 1 : 0);
      if (m === 0 || m === 15) continue;
      const x = i * cell, y = j * cell;
      const tx = x + cell * (lv - a) / (b - a), ry = y + cell * (lv - b) / (c - b), bx = x + cell * (lv - d) / (c - d), ly = y + cell * (lv - a) / (d - a);
      switch (m) {
        case 1: case 14: ctx.moveTo(x, ly); ctx.lineTo(bx, y + cell); break;
        case 2: case 13: ctx.moveTo(bx, y + cell); ctx.lineTo(x + cell, ry); break;
        case 3: case 12: ctx.moveTo(x, ly); ctx.lineTo(x + cell, ry); break;
        case 4: case 11: ctx.moveTo(tx, y); ctx.lineTo(x + cell, ry); break;
        case 6: case 9: ctx.moveTo(tx, y); ctx.lineTo(bx, y + cell); break;
        case 7: case 8: ctx.moveTo(x, ly); ctx.lineTo(tx, y); break;
        case 5: ctx.moveTo(x, ly); ctx.lineTo(tx, y); ctx.moveTo(bx, y + cell); ctx.lineTo(x + cell, ry); break;
        case 10: ctx.moveTo(x, ly); ctx.lineTo(bx, y + cell); ctx.moveTo(tx, y); ctx.lineTo(x + cell, ry); break;
      }
    }
    ctx.strokeStyle = heavy ? o.colorIndex : o.color;
    ctx.lineWidth = heavy ? o.lwIndex : o.lw;
    ctx.stroke();
  }
}
function fitCanvas(cv) {
  const r = cv.getBoundingClientRect(), w = Math.round(r.width), h = Math.round(r.height);
  if (!w || !h) return null;
  const d = Math.min(window.devicePixelRatio || 1, 2);
  cv.width = w * d; cv.height = h * d;
  const ctx = cv.getContext('2d');
  ctx.setTransform(d, 0, 0, d, 0, 0);
  return { ctx, w, h, d };
}
/* Quiet contour backdrops for the paper sheet and the contact sheet: drawn once, redrawn when the sheet changes size. */
function backdrop(id, seed, color, colorIndex) {
  const cv = document.getElementById(id);
  if (!cv || !cv.getContext) return;
  const n = noise2(seed);
  let last = '';
  const draw = () => {
    const r = cv.getBoundingClientRect(), size = Math.round(r.width) + 'x' + Math.round(r.height);
    if (size === last) return;
    const f = fitCanvas(cv);
    if (!f) return;
    last = size;
    contours(f.ctx, f.w, f.h, (x, y) => n(x / 430 + 3, y / 430 + 5) + 0.42 * n(x / 180 + 11, y / 180 + 2), { levels: 12, index: 4, color, colorIndex, lw: 1, lwIndex: 1.5, cell: 8 });
  };
  draw();
  if ('ResizeObserver' in window) { let t; new ResizeObserver(() => { clearTimeout(t); t = setTimeout(draw, 160); }).observe(cv); }
}

/* ---------- the living map ---------- */
const RUNS = {
  sales: { reads: ['crm', 'erp', 'docs'], who: 'teams', writes: ['crm'], sy: ['sys', 'agent', 'person', 'sys'], steps: [
    'The brain reads the CRM, the ERP and last year\u2019s agreement.',
    'An agent drafts the renewal quote and flags one exception.',
    'The account manager reviews it. The sales director approves the exception.',
    'The quote is saved to the CRM.'] },
  ops: { reads: ['erp', 'docs'], who: 'teams', writes: ['erp'], sy: ['sys', 'agent', 'person', 'sys'], steps: [
    'The brain reads the order in the ERP and the supplier\u2019s messages.',
    'An agent finds the cause and prepares two delivery options.',
    'The operations lead picks one.',
    'The new date is written to the ERP.'] },
  fin: { reads: ['fin', 'docs'], who: 'teams', writes: ['lead'], sy: ['sys', 'agent', 'person', 'person'], steps: [
    'The brain reads the ledger, the contracts and the last twelve closings.',
    'An agent explains the variance, entry by entry.',
    'The controller edits and signs the commentary.',
    'The signed report goes to leadership.'] },
  people: { reads: ['hr', 'docs'], who: 'teams', writes: ['hr'], sy: ['sys', 'agent', 'person', 'sys'], steps: [
    'The brain reads the HR record and the training rules for the role.',
    'An agent prepares the first two weeks.',
    'The manager confirms. HR approves the access requests.',
    'The plan is saved to the HR system.'] },
  support: { reads: ['desk', 'docs'], who: 'teams', writes: ['desk'], sy: ['sys', 'agent', 'person', 'sys'], steps: [
    'The brain reads the ticket, the product guide and the known issues.',
    'An agent drafts the reply with the fix.',
    'The support agent checks it and sends it.',
    'The ticket is updated in the support desk.'] },
  lead: { reads: ['hr', 'erp', 'crm', 'docs', 'fin', 'desk'], who: 'lead', writes: [], sy: ['sys', 'agent', 'person', 'brain'], steps: [
    'The brain gathers the week\u2019s approvals, exceptions and measured gains.',
    'An agent writes a one-page brief with its sources.',
    'The chief operating officer decides on the open points.',
    'Each decision is recorded in the brain as a rule.'] }
};
const ORDER = ['sales', 'ops', 'fin', 'people', 'support', 'lead'];
const SYS = ['hr', 'erp', 'crm', 'docs', 'fin', 'desk'];

function initMap() {
  const stage = $('#map-stage'), cv = $('#map-canvas');
  if (!stage || !cv || !cv.getContext) return null;
  const ctx = cv.getContext('2d'), base = document.createElement('canvas'), bx = base.getContext('2d');
  const el = {}; $$('#map-places .pl').forEach(p => { el[p.dataset.id] = p; });
  const chips = $$('#map-chips .chip'), stepsEl = $('#map-steps'), pauseBtn = $('#map-pause'), more = $('#map-more');

  /* x, y in percent of the stage; then where the label sits around the point */
  const WIDE = { brain: [53.5, 50, 'n'], hr: [41.6, 9, 'e'], erp: [19.3, 21.2, 'n'], crm: [8.4, 42.5, 'n'], docs: [10.6, 64.7, 's'], fin: [23.9, 82.5, 's'], desk: [43.2, 91, 'e'], agents: [79, 52, 's'], teams: [88.5, 20, 'n'], lead: [88.5, 81, 's'] };
  const TALL = { brain: [50, 46, 'n'], crm: [13, 37, 'n'], erp: [21, 21.5, 'n'], hr: [39, 11.5, 'n'], docs: [61, 11.5, 'n'], fin: [79, 21.5, 'n'], desk: [85, 37, 'n'], agents: [50, 72, 's'], teams: [17, 85, 's'], lead: [83, 85, 's'] };
  const HILLS_W = [[0.535, 0.5, 1, 0.21], [0.72, 0.43, 0.4, 0.16], [0.2, 0.3, 0.26, 0.12], [0.22, 0.75, 0.3, 0.13], [0.86, 0.8, 0.2, 0.1], [0.8, 0.1, 0.2, 0.09]];
  const HILLS_T = [[0.5, 0.46, 1, 0.19], [0.2, 0.2, 0.26, 0.11], [0.82, 0.24, 0.24, 0.11], [0.18, 0.8, 0.22, 0.1], [0.82, 0.82, 0.2, 0.1]];
  const BEND = { hr: 0.1, erp: -0.08, crm: 0.06, docs: -0.06, fin: 0.08, desk: -0.1 };

  let W = 0, H = 0, dpr = 1, pos = {}, edges = {}, run = 'sales', t0 = 0, auto = true, paused = false, visible = true, raf = 0, lastStep = -1;
  const still = () => paused || reduce.matches;
  const n = noise2(20261217);

  function edge(a, b, k) {
    const A = pos[a], B = pos[b], dx = B[0] - A[0], dy = B[1] - A[1];
    edges[a + '>' + b] = [A[0], A[1], (A[0] + B[0]) / 2 - dy * k, (A[1] + B[1]) / 2 + dx * k, B[0], B[1]];
  }
  /* point at t along an edge; rev walks it backwards */
  function at(key, t, rev) {
    const e = edges[key]; if (rev) t = 1 - t;
    const u = 1 - t;
    return [u * u * e[0] + 2 * u * t * e[2] + t * t * e[4], u * u * e[1] + 2 * u * t * e[3] + t * t * e[5]];
  }
  function trace(c, key) { const e = edges[key]; c.moveTo(e[0], e[1]); c.quadraticCurveTo(e[2], e[3], e[4], e[5]); }

  function layout() {
    const r = stage.getBoundingClientRect();
    const w = Math.round(r.width), h = Math.round(r.height);
    if (!w || !h || (w === W && h === H)) return;
    W = w; H = h; dpr = Math.min(window.devicePixelRatio || 1, 2);
    cv.width = base.width = W * dpr; cv.height = base.height = H * dpr;
    const tall = W / H < 1.05, P = tall ? TALL : WIDE;
    pos = {}; edges = {};
    for (const id in P) {
      pos[id] = [P[id][0] / 100 * W, P[id][1] / 100 * H];
      if (el[id]) { el[id].style.setProperty('--x', P[id][0]); el[id].style.setProperty('--y', P[id][1]); el[id].dataset.la = P[id][2]; }
    }
    SYS.forEach(s => edge(s, 'brain', BEND[s]));
    edge('brain', 'agents', tall ? 0 : 0.1);
    edge('agents', 'teams', tall ? 0.14 : -0.16);
    edge('agents', 'lead', tall ? -0.14 : 0.16);
    edge('teams', 'brain', tall ? 0.2 : -0.2);
    edge('lead', 'brain', tall ? -0.2 : 0.2);

    /* the still layer: terrain, survey crosses, every connector as a dashed trail */
    bx.setTransform(dpr, 0, 0, dpr, 0, 0);
    bx.clearRect(0, 0, W, H);
    const hills = tall ? HILLS_T : HILLS_W, asp = W / H;
    const fn = (x, y) => {
      const u = x / H, q = y / H; let v = 0;
      for (const g of hills) { const dx = u - g[0] * asp, dy = q - g[1]; v += g[2] * Math.exp(-(dx * dx + dy * dy) / (2 * g[3] * g[3])); }
      return v + 0.1 * n(u * 3.3 + 5, q * 3.3 + 9) + 0.045 * n(u * 7.3 + 2, q * 7.3 + 3);
    };
    contours(bx, W, H, fn, { levels: 17, index: 4, color: rgba('bronze', 0.2), colorIndex: rgba('bronze', 0.46), lw: 1, lwIndex: 1.35, cell: 5 });
    bx.strokeStyle = rgba('bone', 0.2); bx.lineWidth = 1; bx.beginPath();
    const step = W / (tall ? 4 : 6);
    for (let x = step; x < W - 4; x += step) for (let y = step; y < H - 4; y += step) { bx.moveTo(x - 4, y + 0.5); bx.lineTo(x + 4, y + 0.5); bx.moveTo(x + 0.5, y - 4); bx.lineTo(x + 0.5, y + 4); }
    bx.stroke();
    bx.setLineDash([2, 5]); bx.strokeStyle = rgba('bone', 0.26); bx.lineWidth = 1.2; bx.beginPath();
    for (const k in edges) trace(bx, k);
    bx.stroke(); bx.setLineDash([]);
  }

  const ease = t => t < 0 ? 0 : t > 1 ? 1 : t * t * (3 - 2 * t);
  const T = [1500, 1000, 2100, 1300, 1600], TOTAL = 7500;

  function pulse(key, t, kind, rev) {
    if (t <= 0 || t >= 1) return;
    for (let i = 5; i >= 0; i--) {
      const tt = t - i * 0.028; if (tt <= 0) continue;
      const p = at(key, tt, rev), a = i === 0 ? 1 : 0.34 * (1 - i / 6);
      if (kind === 'agent') { ctx.fillStyle = rgba('agent', a); const s = i === 0 ? 7 : 5; ctx.fillRect(p[0] - s / 2, p[1] - s / 2, s, s); }
      else { ctx.fillStyle = rgba(kind === 'person' ? 'person' : 'bone', a); ctx.beginPath(); ctx.arc(p[0], p[1], kind === 'person' ? (i === 0 ? 4 : 3) : (i === 0 ? 2.6 : 2), 0, 6.2832); ctx.fill(); }
    }
  }
  function lit(key, name, a) { ctx.beginPath(); trace(ctx, key); ctx.strokeStyle = rgba(name, a); ctx.lineWidth = 1.5; ctx.stroke(); }

  function nodes(R, glow) {
    const b = pos.brain;
    if (glow > 0) { const g = ctx.createRadialGradient(b[0], b[1], 0, b[0], b[1], H * 0.2); g.addColorStop(0, rgba('agent', 0.3 * glow)); g.addColorStop(1, rgba('agent', 0)); ctx.fillStyle = g; ctx.fillRect(b[0] - H * 0.2, b[1] - H * 0.2, H * 0.4, H * 0.4); }
    for (const s of SYS) {
      const p = pos[s], on = R.reads.indexOf(s) > -1 || R.writes.indexOf(s) > -1;
      ctx.fillStyle = '#0C100F'; ctx.beginPath(); ctx.arc(p[0], p[1], 6, 0, 6.2832); ctx.fill();
      ctx.strokeStyle = rgba('bone', on ? 1 : 0.5); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(p[0], p[1], 5.2, 0, 6.2832); ctx.stroke();
      ctx.fillStyle = rgba('bone', on ? 1 : 0.5); ctx.beginPath(); ctx.arc(p[0], p[1], 1.8, 0, 6.2832); ctx.fill();
    }
    ctx.beginPath(); ctx.moveTo(b[0], b[1] - 11); ctx.lineTo(b[0] + 10.5, b[1] + 7.5); ctx.lineTo(b[0] - 10.5, b[1] + 7.5); ctx.closePath();
    ctx.fillStyle = rgba('bone', 1); ctx.fill(); ctx.strokeStyle = '#0C100F'; ctx.lineWidth = 3; ctx.lineJoin = 'round'; ctx.stroke(); ctx.fill();
    const a = pos.agents; ctx.fillStyle = rgba('agent', 1);
    ctx.fillRect(a[0] - 9, a[1] - 1, 7, 7); ctx.fillRect(a[0] + 2, a[1] - 1, 7, 7); ctx.fillRect(a[0] - 3.5, a[1] - 10, 7, 7);
    const t = pos.teams; ctx.fillStyle = rgba('person', 1);
    for (const o of [[-5.5, 3.5], [5.5, 3.5], [0, -5.5]]) { ctx.beginPath(); ctx.arc(t[0] + o[0], t[1] + o[1], 4, 0, 6.2832); ctx.fill(); }
    const l = pos.lead; ctx.beginPath(); ctx.arc(l[0], l[1], 4.2, 0, 6.2832); ctx.fill();
    ctx.strokeStyle = rgba('person', 0.7); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(l[0], l[1], 9, 0, 6.2832); ctx.stroke();
  }

  function setStep(i, rest) {
    const key = rest ? 'rest' : i;
    if (key === lastStep) return; lastStep = key;
    $$('li', stepsEl).forEach((li, j) => li.classList.toggle('is-on', rest || j === i));
  }

  function draw(now) {
    const R = RUNS[run], whoToBrain = R.who + '>brain', toWho = 'agents>' + R.who;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(base, 0, 0);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    /* every connector this run uses stays faintly lit, so the whole route reads at rest */
    R.reads.forEach(s => lit(s + '>brain', 'bone', 0.3));
    lit('brain>agents', 'agent', 0.34); lit(toWho, 'agent', 0.34); lit(whoToBrain, 'person', 0.34);
    if (R.writes[0] === 'lead') lit('lead>brain', 'bone', 0.3);
    if (still()) { nodes(R, 0.45); setStep(0, true); return; }

    let t = (now - t0) % TOTAL, ph = 0;
    if (auto && now - t0 >= TOTAL) { pick(ORDER[(ORDER.indexOf(run) + 1) % ORDER.length], true, now); return draw(now); }
    while (ph < 4 && t >= T[ph]) { t -= T[ph]; ph++; }
    const p = t / T[ph];
    let glow = 0.25;
    if (ph === 0) R.reads.forEach((s, i) => { lit(s + '>brain', 'bone', 0.7); pulse(s + '>brain', ease(p * 1.3 - i * 0.07), 'read'); });
    else if (ph === 1) { glow = 0.4 + 0.6 * Math.sin(p * 3.1416); lit('brain>agents', 'agent', 0.85); pulse('brain>agents', ease(p), 'agent'); }
    else if (ph === 2) {
      if (p < 0.5) { lit(toWho, 'agent', 0.85); pulse(toWho, ease(p / 0.46), 'agent'); }
      else { lit(whoToBrain, 'person', 0.9); pulse(whoToBrain, ease((p - 0.52) / 0.46), 'person'); }
    } else if (ph === 3) {
      if (!R.writes.length) glow = 0.4 + 0.6 * Math.sin(p * 3.1416);
      R.writes.forEach(s => { const key = s === 'lead' ? 'lead>brain' : s + '>brain'; lit(key, 'bone', 0.7); pulse(key, ease(p * 1.15), 'read', true); });
    }
    nodes(R, glow);
    setStep(Math.min(ph, 3), false);
  }

  function loop(now) { raf = 0; draw(now); if (!still() && visible) raf = requestAnimationFrame(loop); }
  function kick() { if (!W) return; if (still() || !visible) { cancelAnimationFrame(raf); raf = 0; draw(performance.now()); } else if (!raf) raf = requestAnimationFrame(loop); }

  const stepsHtml = R => R.steps.map((s, i) => '<li><i class="sy sy--' + R.sy[i] + '" aria-hidden="true"></i><span>' + s + '</span></li>').join('');
  /* keep room for the longest example, so the page below never moves when the example changes */
  function reserve() {
    let tallest = 0;
    stepsEl.style.minHeight = '0';
    ORDER.forEach(id => { stepsEl.innerHTML = stepsHtml(RUNS[id]); tallest = Math.max(tallest, stepsEl.offsetHeight); });
    stepsEl.innerHTML = stepsHtml(RUNS[run]); stepsEl.style.minHeight = tallest + 'px'; lastStep = -1;
  }
  function pick(id, byTimer, now) {
    run = id; t0 = now || performance.now(); lastStep = -1;
    if (!byTimer) auto = false;
    const R = RUNS[id];
    chips.forEach(c => c.setAttribute('aria-pressed', String(c.dataset.run === id)));
    stepsEl.innerHTML = stepsHtml(R);
    for (const k in el) el[k].classList.toggle('is-on', k === 'brain' || k === 'agents' || k === R.who || R.reads.indexOf(k) > -1 || R.writes.indexOf(k) > -1);
    if (more) more.dataset.run = id;
  }

  chips.forEach(c => c.addEventListener('click', () => { pick(c.dataset.run, false); kick(); }));
  if (pauseBtn) {
    pauseBtn.hidden = reduce.matches;
    pauseBtn.addEventListener('click', () => { paused = !paused; pauseBtn.setAttribute('aria-pressed', String(paused)); pauseBtn.textContent = paused ? 'Play' : 'Pause'; if (!paused) t0 = performance.now(); lastStep = -1; kick(); });
  }
  const onMotion = () => { if (pauseBtn) pauseBtn.hidden = reduce.matches; lastStep = -1; kick(); };
  if (reduce.addEventListener) reduce.addEventListener('change', onMotion); else if (reduce.addListener) reduce.addListener(onMotion);
  if ('IntersectionObserver' in window) new IntersectionObserver(es => { visible = es[0].isIntersecting; kick(); }, { threshold: 0.02 }).observe(stage);
  document.addEventListener('visibilitychange', () => { if (document.hidden) { cancelAnimationFrame(raf); raf = 0; } else kick(); });
  let reservedFor = 0;
  const relayout = () => { layout(); if (W !== reservedFor) { reservedFor = W; reserve(); } kick(); };
  if ('ResizeObserver' in window) new ResizeObserver(relayout).observe(stage); else window.addEventListener('resize', relayout);

  layout(); pick('sales', true); reservedFor = W; reserve(); kick();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { reserve(); kick(); });
  return { pick };
}

/* ---------- tabs (layers, runs) ---------- */
function tabs(root, onChange) {
  const list = $('[role="tablist"]', root); if (!list) return null;
  const all = $$('[role="tab"]', list);
  const select = (tab, focus) => {
    all.forEach(x => { const on = x === tab; x.setAttribute('aria-selected', String(on)); x.tabIndex = on ? 0 : -1; const p = document.getElementById(x.getAttribute('aria-controls')); if (p) p.hidden = !on; });
    if (focus) tab.focus();
    if (tab.scrollIntoView && list.scrollWidth > list.clientWidth) tab.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (onChange) onChange(tab);
  };
  list.addEventListener('click', e => { const b = e.target.closest('[role="tab"]'); if (b) select(b); });
  list.addEventListener('keydown', e => {
    const i = all.indexOf(document.activeElement); if (i < 0) return;
    const vert = list.getAttribute('aria-orientation') === 'vertical';
    let next = null;
    if (e.key === (vert ? 'ArrowDown' : 'ArrowRight')) next = all[(i + 1) % all.length];
    else if (e.key === (vert ? 'ArrowUp' : 'ArrowLeft')) next = all[(i - 1 + all.length) % all.length];
    else if (e.key === 'Home') next = all[0];
    else if (e.key === 'End') next = all[all.length - 1];
    if (next) { e.preventDefault(); select(next, true); }
  });
  return { select: id => { const t = document.getElementById(id); if (t) select(t); } };
}

/* ---------- start ---------- */
initMap();
backdrop('paper-canvas', 7, rgba('ink', 0.075), rgba('ink', 0.15));
backdrop('contact-canvas', 31, rgba('bronze', 0.13), rgba('bronze', 0.3));

tabs($('#layers'));
const runsEl = $('#runs');
let playTimer;
const runTabs = tabs(runsEl, () => {
  if (reduce.matches) return;
  runsEl.classList.remove('is-play'); void runsEl.offsetWidth; runsEl.classList.add('is-play');
  clearTimeout(playTimer); playTimer = setTimeout(() => runsEl.classList.remove('is-play'), 1300);
});
const more = $('#map-more');
if (more && runTabs) more.addEventListener('click', () => { runTabs.select('rt-' + (more.dataset.run || 'sales')); });

/* the approval example: a person decides, then the state says what happened */
const ap = $('#approve');
if (ap) {
  const state = $('#approve-state'), btn = a => $('[data-act="' + a + '"]', ap);
  const say = { approve: 'Approved by the operations lead. The agent writes the new date to the ERP and logs the change.', back: 'Sent back with a comment. The agent corrects its proposal. Nothing has been written.', reset: 'Waiting for a person. Nothing has been written.' };
  ap.addEventListener('click', e => {
    const b = e.target.closest('[data-act]'); if (!b) return;
    const a = b.dataset.act, done = a !== 'reset';
    if (a === 'approve') ap.dataset.state = 'ok'; else if (a === 'back') ap.dataset.state = 'back'; else delete ap.dataset.state;
    state.textContent = say[a];
    btn('approve').hidden = done; btn('back').hidden = done; btn('reset').hidden = !done;
    (done ? btn('reset') : btn('approve')).focus();
  });
}

/* menu on narrow screens */
const menu = $('#menu'), nav = $('#nav');
if (menu && nav) {
  const close = () => { menu.setAttribute('aria-expanded', 'false'); nav.classList.remove('is-open'); };
  menu.addEventListener('click', () => { const open = menu.getAttribute('aria-expanded') !== 'true'; menu.setAttribute('aria-expanded', String(open)); nav.classList.toggle('is-open', open); });
  nav.addEventListener('click', e => { if (e.target.closest('a')) close(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') { close(); menu.focus(); } });
}

/* contact: the page cannot send anything, so it prepares a message for the visitor's own mail app */
const form = $('#request');
if (form) {
  const ready = $('#ready'), text = $('#ready-text'), open = $('#ready-open'), copy = $('#ready-copy'), edit = $('#ready-edit'), state = $('#ready-state'), title = $('#ready-title');
  const to = (open.getAttribute('href') || '').replace(/^mailto:/, '').split('?')[0];
  const val = n => (form.elements[n].value || '').trim();
  const check = () => {
    let first = null;
    ['case', 'company', 'name', 'email'].forEach(n => {
      const f = form.elements[n], e = document.getElementById(f.id + '-e');
      const bad = !val(n) || (n === 'email' && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val(n)));
      f.setAttribute('aria-invalid', String(bad)); if (e) e.hidden = !bad;
      if (bad && !first) first = f;
    });
    return first;
  };
  form.addEventListener('submit', e => {
    e.preventDefault();
    const bad = check(); if (bad) { bad.focus(); return; }
    const subject = 'A process to look at: ' + val('company');
    const body = ['Hello,', '', 'Here is a process we would like to look at with you.', '', 'The process: ' + val('case'), 'Company: ' + val('company'), 'Company size: ' + (val('size') || 'not given'), 'Name: ' + val('name'), 'Email: ' + val('email'), ''].join('\n');
    text.textContent = 'To: ' + to + '\nSubject: ' + subject + '\n\n' + body;
    open.href = 'mailto:' + to + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(body);
    state.textContent = '';
    form.classList.add('is-ready'); ready.hidden = false; title.focus();
  });
  form.addEventListener('input', e => { const f = e.target; if (f.getAttribute && f.getAttribute('aria-invalid') === 'true' && (f.value || '').trim()) { f.setAttribute('aria-invalid', 'false'); const er = document.getElementById(f.id + '-e'); if (er) er.hidden = true; } });
  copy.addEventListener('click', () => {
    const done = () => { state.textContent = 'Copied. Paste it into a new message to ' + to + '.'; };
    const fail = () => { const r = document.createRange(); r.selectNodeContents(text); const s = getSelection(); s.removeAllRanges(); s.addRange(r); state.textContent = 'The message is selected. Copy it with your keyboard, then paste it into a new message.'; };
    try { navigator.clipboard.writeText(text.textContent).then(done, fail); } catch (err) { fail(); }
  });
  edit.addEventListener('click', () => { form.classList.remove('is-ready'); ready.hidden = true; form.elements['case'].focus(); });
}
})();
