'use strict';
(function () {
  const state = { paused: false, search: '', limit: '20', sortKey: 'memory', sortDir: 'desc', snap: null };
  const g = (id) => document.getElementById(id);
  const el = {
    hostName: g('host-name'), hostKernel: g('host-kernel'), lastUpdated: g('last-updated'),
    errorBanner: g('error-banner'), errorDetail: g('error-detail'),
    ramUsedValue: g('ram-used-value'), ramUsedPercent: g('ram-used-percent'), ramCapacityLine: g('ram-capacity-line'),
    swapReading: g('swap-reading'), swapProgressbar: g('swap-progressbar'), swapFill: g('swap-fill'), swapSub: g('swap-sub'),
    segProcesses: g('seg-processes'), segCache: g('seg-cache'), segKernel: g('seg-kernel'), segFree: g('seg-free'),
    valProcesses: g('val-processes'), valCache: g('val-cache'), valKernel: g('val-kernel'), valFree: g('val-free'),
    historySummary: g('history-summary'), historySvg: g('history-svg'), btnPause: g('btn-pause'),
    procCount: g('proc-count'), procSearch: g('proc-search'), procLimit: g('proc-limit'), procTbody: g('proc-tbody')
  };

  function fmtBytes(b) {
    const v = Math.max(0, Number(b) || 0);
    if (v === 0) return '0 B';
    const u = ['B', 'KiB', 'MiB', 'GiB', 'TiB'];
    let i = 0, s = v;
    while (s >= 1024 && i < u.length - 1) { s /= 1024; i += 1; }
    const d = i >= 3 ? 2 : i >= 2 ? 1 : 0;
    return s.toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d }) + ' ' + u[i];
  }

  function fmtPct(v, d) {
    return Math.max(0, Number(v) || 0).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d }) + '%';
  }

  const svgNS = 'http://www.w3.org/2000/svg';
  function svgNode(tag, attrs, label) {
    const node = document.createElementNS(svgNS, tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    if (label !== undefined) node.textContent = label;
    return node;
  }

  function renderTop(snap) {
    const sys = snap.system || {}, ram = snap.memory || {}, bd = ram.breakdown || {}, sw = snap.swap || {};
    el.hostName.textContent = sys.hostname || 'linux-local';
    el.hostKernel.textContent = sys.kernel ? 'Kernel ' + sys.kernel : 'Linux';
    el.lastUpdated.textContent = new Date((snap.timestamp || Date.now() / 1000) * 1000).toLocaleTimeString('pt-BR');
    const pct = Number(ram.used_percent) || 0;
    el.ramUsedValue.textContent = fmtBytes(ram.used_bytes);
    el.ramUsedPercent.textContent = fmtPct(pct, 1);
    el.ramUsedPercent.classList.toggle('is-warn', pct >= 75 && pct < 90);
    el.ramUsedPercent.classList.toggle('is-crit', pct >= 90);
    el.ramCapacityLine.textContent = fmtBytes(ram.available_bytes) + ' disponíveis de ' + fmtBytes(ram.total_bytes) + ' totais';
    const pP = Number(bd.processes_percent) || 0, pC = Number(bd.cache_percent) || 0;
    const pK = Number(bd.kernel_percent) || 0, pF = Number(bd.free_percent) || 0;
    el.segProcesses.style.width = pP + '%';
    el.segCache.style.width = pC + '%';
    el.segKernel.style.width = pK + '%';
    el.segFree.style.width = pF + '%';
    el.valProcesses.textContent = fmtBytes(bd.processes_bytes) + ' (' + fmtPct(pP, 1) + ')';
    el.valCache.textContent = fmtBytes(bd.cache_bytes) + ' (' + fmtPct(pC, 1) + ')';
    el.valKernel.textContent = fmtBytes(bd.kernel_bytes) + ' (' + fmtPct(pK, 1) + ')';
    el.valFree.textContent = fmtBytes(bd.free_bytes) + ' (' + fmtPct(pF, 1) + ')';
    if (!sw.active || !sw.total_bytes) {
      el.swapReading.textContent = 'Desativada';
      el.swapFill.style.width = '0%';
      el.swapProgressbar.setAttribute('aria-valuenow', '0');
      el.swapSub.textContent = 'Nenhuma área de troca configurada';
    } else {
      const sp = Number(sw.used_percent) || 0;
      el.swapReading.textContent = fmtBytes(sw.used_bytes);
      el.swapFill.style.width = Math.min(100, sp) + '%';
      el.swapProgressbar.setAttribute('aria-valuenow', String(Math.round(sp)));
      el.swapSub.textContent = fmtBytes(sw.free_bytes) + ' livres de ' + fmtBytes(sw.total_bytes) + ' totais';
    }
  }

  function renderChart(hist) {
    const pts = Array.isArray(hist) ? hist : [];
    const left = 44, right = 944, top = 14, bottom = 192;
    const y = (n) => bottom - (bottom - top) * Math.min(100, Math.max(0, Number(n) || 0)) / 100;
    const out = [];
    const axisText = (x, yy, anchor, label) => svgNode('text', {x, y: yy, 'text-anchor': anchor, fill: 'currentColor', 'font-size': 11}, label);
    [0, 25, 50, 75, 100].forEach((value) => {
      const yy = y(value);
      out.push(svgNode('line', {x1: left, y1: yy, x2: right, y2: yy, stroke: 'currentColor', opacity: 0.16}));
      out.push(axisText(left - 8, yy + 4, 'end', value + '%'));
    });
    if (!pts.length) {
      el.historySummary.textContent = 'Sem amostras';
      el.historySvg.replaceChildren(...out);
      return;
    }
    const f = pts[0], l = pts[pts.length - 1];
    const x = (idx) => pts.length > 1 ? left + (right - left) * idx / (pts.length - 1) : (left + right) / 2;
    const colors = {ram_percent: '#0F5C6E', swap_percent: '#8B5A2B'};
    el.historySummary.textContent = f.time_label + (pts.length > 1 ? ' até ' + l.time_label : '');
    const rPoints = pts.map((pt, idx) => x(idx) + ',' + y(pt.ram_percent)).join(' ');
    if (pts.length > 1) {
      out.push(svgNode('polygon', {points: left + ',' + bottom + ' ' + rPoints + ' ' + right + ',' + bottom, fill: colors.ram_percent, 'fill-opacity': 0.09}));
    }
    for (const key of ['swap_percent', 'ram_percent']) {
      if (pts.length === 1) {
        out.push(svgNode('circle', {cx: x(0), cy: y(f[key]), r: 4, fill: colors[key]}));
      } else {
        const points = pts.map((pt, idx) => x(idx) + ',' + y(pt[key])).join(' ');
        const attrs = {points, fill: 'none', stroke: colors[key], 'stroke-width': key === 'ram_percent' ? 2.4 : 2};
        if (key === 'swap_percent') attrs['stroke-dasharray'] = '6 4';
        out.push(svgNode('polyline', attrs));
      }
    }
    out.push(axisText(x(0), 211, pts.length > 1 ? 'start' : 'middle', f.time_label));
    if (pts.length > 1) out.push(axisText(right, 211, 'end', l.time_label));
    el.historySvg.replaceChildren(...out);
  }

  function renderProcs(snap) {
    const list = Array.isArray(snap.processes) ? snap.processes : [];
    const q = state.search.trim().toLowerCase();
    const filtered = q ? list.filter((p) => String(p.name || '').toLowerCase().includes(q) || String(p.pid) === q) : list;
    const dir = state.sortDir === 'asc' ? 1 : -1;
    const k = state.sortKey;
    const sorted = filtered.slice().sort((a, b) => {
      if (k === 'name') return String(a.name || '').localeCompare(String(b.name || ''), 'pt-BR') * dir;
      if (k === 'pid') return ((a.pid || 0) - (b.pid || 0)) * dir;
      if (k === 'swap') return ((a.swap_bytes || 0) - (b.swap_bytes || 0)) * dir;
      if (k === 'percent') return ((a.mem_percent || 0) - (b.mem_percent || 0)) * dir;
      return ((a.memory_bytes || 0) - (b.memory_bytes || 0)) * dir;
    });
    const vis = state.limit === 'all' ? sorted : sorted.slice(0, Math.max(1, Number(state.limit) || 20));
    el.procCount.textContent = q ? filtered.length + (filtered.length === 1 ? ' resultado' : ' resultados') : '';
    const rows = vis.map((p) => {
      const row = document.createElement('tr');
      const values = [
        [p.name || '—', 'proc-name'], [Number(p.pid), 'num proc-pid'], [p.state_label || 'Ativo', 'proc-state'],
        [fmtBytes(p.memory_bytes), 'num proc-mem'], [fmtBytes(p.swap_bytes), 'num'], [fmtPct(p.mem_percent, 2), 'num']
      ];
      for (const [value, className] of values) {
        const cell = row.insertCell();
        cell.className = className;
        cell.textContent = value;
      }
      return row;
    });
    if (!rows.length) {
      const row = document.createElement('tr');
      const cell = row.insertCell();
      cell.colSpan = 6;
      cell.className = 'empty-cell';
      cell.textContent = 'Nenhum processo encontrado.';
      rows.push(row);
    }
    el.procTbody.replaceChildren(...rows);
  }

  async function poll() {
    if (state.paused) return;
    try {
      const r = await fetch('/api/snapshot?limit=all', { cache: 'no-store' });
      if (!r.ok) throw new Error('Código ' + r.status);
      const d = await r.json();
      el.errorBanner.hidden = true;
      state.snap = d;
      renderTop(d);
      renderChart(d.history);
      renderProcs(d);
    } catch (e) {
      el.errorDetail.textContent = e && e.message ? e.message : 'Falha na leitura';
      el.errorBanner.hidden = false;
    }
  }

  el.btnPause.addEventListener('click', () => {
    state.paused = !state.paused;
    el.btnPause.setAttribute('aria-pressed', String(state.paused));
    el.btnPause.textContent = state.paused ? 'Retomar atualização' : 'Pausar atualização';
    if (!state.paused) poll();
  });
  el.procSearch.addEventListener('input', () => { state.search = el.procSearch.value; if (state.snap) renderProcs(state.snap); });
  el.procLimit.addEventListener('change', () => { state.limit = el.procLimit.value; if (state.snap) renderProcs(state.snap); });
  document.querySelectorAll('.sort-btn').forEach((b) => {
    b.addEventListener('click', () => {
      const k = b.getAttribute('data-sort') || 'memory';
      state.sortDir = state.sortKey === k ? (state.sortDir === 'desc' ? 'asc' : 'desc') : (k === 'name' || k === 'pid' ? 'asc' : 'desc');
      state.sortKey = k;
      document.querySelectorAll('.sort-btn').forEach((x) => x.classList.toggle('active', x === b));
      if (state.snap) renderProcs(state.snap);
    });
  });
  poll();
  window.setInterval(poll, 2000);
})();
