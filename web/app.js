/* Stock Analyst Agent — frontend JS (vanilla, no framework) */

// ── DOM refs ──────────────────────────────────────────────────────────────────
const universeSelect = document.getElementById('universe-select');
const tickerInput    = document.getElementById('ticker-input');
const scanBtn        = document.getElementById('scan-btn');
const reportOutput   = document.getElementById('report-output');
const reportList     = document.getElementById('report-list');
const statusBar      = document.getElementById('status-bar');

// Progress panel refs
const progressIdle   = document.getElementById('progress-idle');
const nodeRows       = {};  // name → element
const tickerChips    = {};  // ticker → element

// ── Utilities ─────────────────────────────────────────────────────────────────
function fmt(dateStr) {
  try {
    return new Date(dateStr + 'T00:00:00').toLocaleDateString('en-IN', {
      day: 'numeric', month: 'short', year: 'numeric'
    });
  } catch { return dateStr; }
}

function setStatus(msg, cls = '') {
  statusBar.textContent = msg;
  statusBar.className = 'status-bar ' + cls;
}

function renderMarkdown(md) {
  // Use marked.js if available, otherwise show raw markdown in <pre>
  if (window.marked) {
    reportOutput.innerHTML = '<div class="md-report">' + window.marked.parse(md) + '</div>';
  } else {
    reportOutput.innerHTML = '<pre style="white-space:pre-wrap;font-size:13px;font-family:var(--mono)">' +
      md.replace(/</g, '&lt;') + '</pre>';
  }
}

// ── Reports sidebar ───────────────────────────────────────────────────────────
async function loadReportList() {
  try {
    const res = await fetch('/api/reports');
    const reports = await res.json();
    reportList.innerHTML = '';
    if (!reports.length) {
      reportList.innerHTML = '<li><span class="sidebar-empty">No saved reports yet.</span></li>';
      return;
    }
    for (const r of reports) {
      const li = document.createElement('li');
      const btn = document.createElement('button');
      btn.textContent = fmt(r.date);
      btn.dataset.date = r.date;
      btn.addEventListener('click', () => loadSavedReport(r.date, btn));
      li.appendChild(btn);
      reportList.appendChild(li);
    }
  } catch (e) {
    reportList.innerHTML = '<li><span class="sidebar-empty">Could not load reports.</span></li>';
  }
}

async function loadSavedReport(date, btn) {
  document.querySelectorAll('.report-list button').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  try {
    const res = await fetch(`/api/reports/${date}`);
    const data = await res.json();
    renderMarkdown(data.markdown);
    setStatus(`Report: ${fmt(date)}`, 'done');
  } catch {
    setStatus('Failed to load report', 'error');
  }
}

// ── Progress panel ────────────────────────────────────────────────────────────
const NODE_LABELS = {
  screener:    '① Screener',
  analyst:     '② Analyst',
  news:        '③ News & Risk',
  probability: '④ Confidence',
  reporter:    '⑤ Reporter',
};

function initProgress() {
  progressIdle.style.display = 'none';
  const container = document.getElementById('node-progress');
  container.innerHTML = '';
  Object.assign(nodeRows, {});
  Object.assign(tickerChips, {});

  for (const [key, label] of Object.entries(NODE_LABELS)) {
    const row = document.createElement('div');
    row.className = 'node-row';
    row.innerHTML = `<span class="dot"></span><span class="label">${label}</span><span class="count"></span>`;
    container.appendChild(row);
    nodeRows[key] = row;
  }
}

function markNodeActive(name) {
  const row = nodeRows[name];
  if (row) { row.classList.add('active'); row.classList.remove('done'); }
}

function markNodeDone(name, count = null) {
  const row = nodeRows[name];
  if (!row) return;
  row.classList.remove('active');
  row.classList.add('done');
  if (count !== null) row.querySelector('.count').textContent = `${count}`;
}

function getOrCreateChip(ticker) {
  let chip = tickerChips[ticker];
  if (!chip) {
    const section = document.getElementById('ticker-section');
    section.style.display = '';
    const chips = section.querySelector('.ticker-chips');
    chip = document.createElement('span');
    chip.className = 'chip';
    chip.textContent = ticker.replace('.NS', '').replace('.BO', '');
    chip.title = ticker;
    chips.appendChild(chip);
    tickerChips[ticker] = chip;
  }
  return chip;
}

// ── SSE scan runner ───────────────────────────────────────────────────────────
let currentEventSource = null;

async function startScan() {
  // Close any previous stream
  if (currentEventSource) { currentEventSource.close(); }

  const universe = universeSelect.value;
  const ticker = tickerInput.value.trim() || null;

  scanBtn.disabled = true;
  setStatus('Starting scan…', 'running');
  reportOutput.innerHTML = '<div class="empty-state"><div class="spinner"></div><p>Running scan…</p></div>';

  initProgress();

  // POST /api/scan
  let runId;
  try {
    const res = await fetch('/api/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ universe, ticker }),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || 'Scan failed to start');
    }
    const data = await res.json();
    runId = data.run_id;
    setStatus(`Scanning ${data.universe_size} ticker${data.universe_size !== 1 ? 's' : ''}…`, 'running');
  } catch (e) {
    setStatus('Error: ' + e.message, 'error');
    scanBtn.disabled = false;
    return;
  }

  // Open SSE stream
  const es = new EventSource(`/api/scan/${runId}/events`);
  currentEventSource = es;

  es.addEventListener('node_start', e => {
    const d = JSON.parse(e.data);
    markNodeActive(d.node);
    setStatus(`Running: ${NODE_LABELS[d.node] || d.node}`, 'running');
  });

  es.addEventListener('screener_result', e => {
    const d = JSON.parse(e.data);
    markNodeDone('screener', `${d.shortlisted.length}/${d.total_scanned}`);
    for (const t of d.shortlisted) getOrCreateChip(t);
    setStatus(`Found ${d.shortlisted.length} setup${d.shortlisted.length !== 1 ? 's' : ''} — analysing…`, 'running');
  });

  es.addEventListener('ticker_progress', e => {
    const d = JSON.parse(e.data);
    const chip = getOrCreateChip(d.ticker);
    chip.className = 'chip ' + (d.phase === 'analyst' ? 'analyst' : d.phase === 'news' ? 'news' : 'prob');
  });

  es.addEventListener('ticker_done', e => {
    const d = JSON.parse(e.data);
    const chip = getOrCreateChip(d.ticker);
    chip.className = 'chip done';
    chip.title = `${d.ticker} — confidence: ${d.confidence}%`;
  });

  es.addEventListener('ticker_vetoed', e => {
    const d = JSON.parse(e.data);
    const chip = getOrCreateChip(d.ticker);
    chip.className = 'chip vetoed';
    chip.title = `${d.ticker} — vetoed: ${d.risk_flag}`;
  });

  es.addEventListener('done', async e => {
    const d = JSON.parse(e.data);
    markNodeDone('reporter');
    renderMarkdown(d.report_markdown);
    setStatus('Scan complete', 'done');
    es.close();
    scanBtn.disabled = false;
    await loadReportList();
  });

  es.addEventListener('error', e => {
    try {
      const d = JSON.parse(e.data);
      setStatus('Error: ' + d.message, 'error');
    } catch {
      setStatus('Connection error', 'error');
    }
    es.close();
    scanBtn.disabled = false;
  });

  // Native SSE error (connection dropped)
  es.onerror = () => {
    if (es.readyState === EventSource.CLOSED) {
      // Already handled
      scanBtn.disabled = false;
    }
  };
}

// ── Init ──────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  // Set today's date badge
  const badge = document.getElementById('date-badge');
  if (badge) badge.textContent = new Date().toLocaleDateString('en-IN', {
    weekday: 'short', day: 'numeric', month: 'short', year: 'numeric'
  });

  // Show/hide ticker input based on universe selection
  universeSelect.addEventListener('change', () => {
    tickerInput.placeholder = universeSelect.value === 'single' ? 'e.g. RELIANCE.NS' : 'Optional: single ticker override';
  });

  scanBtn.addEventListener('click', startScan);

  // Initial state of progress panel
  progressIdle.style.display = '';

  // Load saved reports
  loadReportList();
});
