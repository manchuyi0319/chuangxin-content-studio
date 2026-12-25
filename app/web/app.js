/* 创芯内容台 · 前端逻辑（pywebview 桥 / 开发态 HTTP 桥通用） */
'use strict';

const I = {
  copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10"/></svg>',
  play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5z"/></svg>',
  download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
  external: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
  shield: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v6c0 4.2-2.9 7.5-7 9-4.1-1.5-7-4.8-7-9V6z"/><path d="M9 12l2 2 4-4"/></svg>',
  refresh: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11a8 8 0 1 0-2.3 6.3"/><path d="M20 5v6h-6"/></svg>',
  folder: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 7.5A2 2 0 0 1 5.5 5.5h4l2 2.5h7a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/></svg>',
  doc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h6M10 16h6"/></svg>',
  spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/></svg>',
  up: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M6 11l6-6 6 6"/></svg>',
  gear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.4-2.3 1a7 7 0 0 0-2-1.2L14.2 3H9.8l-.4 2.7a7 7 0 0 0-2 1.2l-2.3-1-2 3.4 2 1.5a7 7 0 0 0 0 2.4l-2 1.5 2 3.4 2.3-1a7 7 0 0 0 2 1.2l.4 2.7h4.4l.4-2.7a7 7 0 0 0 2-1.2l2.3 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2z"/></svg>',
  db: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/></svg>',
  close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
  clock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
  link: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>'
};

const NAV_TITLES = { today: '今日发布', calendar: '内容日历', topics: '选题池', materials: '素材库', metrics: '数据复盘', datasource: '账号与数据源', settings: '设置' };
const TYPE_NAMES = { clip: '真实素材切片', theme: '主题成片', card: '小红书图文卡' };
const TYPE_SHORT = { clip: '切片', theme: '主题成片', card: '图文卡' };
const TYPE_CHIP = { clip: 'chip-orange', theme: 'chip-blue', card: 'chip-purple' };

const S = {
  boot: null, page: 'today',
  today: null, calendar: null, topics: null, materials: null, metrics: null, settings: null, datasource: null,
  filter: 'all', activeTab: {}, qcOpen: {}, checks: {}, copied: {},
  pipeline: { running: false, steps: [], percent: 0, message: '' },
  wasRunning: false, pipeHideTimer: null, booted: false,
  maitianJobRunning: false, dsLastOut: null, plan: null
};

/* ---------------- 基础设施 ---------------- */
const $ = (sel, root) => (root || document).querySelector(sel);
const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function waitReady() {
  return new Promise((resolve) => {
    if (window.pywebview && window.pywebview.api) return resolve();
    let done = false;
    const fin = () => { if (!done) { done = true; resolve(); } };
    window.addEventListener('pywebviewready', fin, { once: true });
    setTimeout(fin, 900);
  });
}

async function call(method, ...args) {
  if (window.pywebview && window.pywebview.api && typeof window.pywebview.api[method] === 'function') {
    const r = await window.pywebview.api[method](...args);
    return r;
  }
  const resp = await fetch('/api/call', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ method, args }) });
  const data = await resp.json();
  if (data.error) throw new Error(data.error);
  return data.result;
}

function toast(msg, kind = 'ok', ms = 3200) {
  const wrap = $('#toasts');
  const el = document.createElement('div');
  el.className = `toast ${kind}`;
  el.innerHTML = `<span class="t-dot"></span><div>${esc(msg)}</div>`;
  wrap.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transform = 'translateY(6px)'; el.style.transition = 'all .2s'; setTimeout(() => el.remove(), 240); }, ms);
}

function fmtDur(sec) {
  const s = Number(sec || 0);
  if (!s) return '—';
  if (s >= 60) { const m = Math.floor(s / 60); const r = Math.round(s % 60); return `${m}分${r}秒`; }
  return `${Math.round(s)}秒`;
}
function fmtKB(kb) {
  const k = Number(kb || 0);
  if (k >= 1024 * 1024) return `${(k / 1024 / 1024).toFixed(1)} GB`;
  if (k >= 1024) return `${(k / 1024).toFixed(1)} MB`;
  if (k <= 0) return '—';
  return `${Math.round(k)} KB`;
}
function baseName(p) { return String(p || '').split(/[\\/]/).pop() || ''; }
function timePart(ts) { return ts ? String(ts).slice(11, 16) : ''; }

function statusChip(st) {
  const map = {
    ready: ['待发布', 'chip-blue'], published: ['已发布', 'chip-green'], skipped: ['已跳过', 'chip-gray'],
    qc_failed: ['质检未过', 'chip-red'], failed: ['渲染失败', 'chip-red'], draft: ['草稿', 'chip-gray'],
    rendering: ['渲染中', 'chip-orange']
  };
  const [t, cls] = map[st] || [st || '未知', 'chip-gray'];
  return `<span class="chip ${cls}">${t}</span>`;
}

/* ---------------- 本地存储（勾选状态） ---------------- */
function loadChecks() {
  try { S.checks = JSON.parse(localStorage.getItem('cx_checks_v1') || '{}') || {}; } catch (e) { S.checks = {}; }
}
function saveChecks() {
  try { localStorage.setItem('cx_checks_v1', JSON.stringify(S.checks)); } catch (e) { /* ignore */ }
}
function checksOf(cid) {
  if (!S.checks[cid]) S.checks[cid] = { video: false, copy: false, ai: false };
  return S.checks[cid];
}

/* ---------------- 启动 ---------------- */
async function init() {
  await waitReady();
  loadChecks();
  try {
    S.boot = await call('bootstrap');
    const app = S.boot.app;
    document.getElementById('brand-name').textContent = app.name || '创芯内容台';
    $('#side-ver').textContent = 'v' + (app.version || '0.2.0');
    const modes = S.boot.engine_modes || {};
    const fallback = ['autoclip', 'mpt'].filter((k) => modes[k] && !modes[k].ready).length;
    const dsb = S.boot.data_source || {};
    const st = $('#side-status');
    const dsBadge = $('#nav-ds-badge');
    if (dsb.maitian_ready) {
      st.querySelector('.dot').className = 'dot' + (fallback === 0 ? '' : ' warn');
      setSideStatus(`麦田已接入 · 开源引擎 ${2 - fallback}/2 就绪`);
      if (dsBadge) dsBadge.hidden = true;
    } else {
      st.querySelector('.dot').className = 'dot warn';
      setSideStatus('数据源未接通 · 点此接入麦田');
      if (dsBadge) dsBadge.hidden = false;
    }
    S.maitianJobRunning = !!(S.boot.maitian_job && S.boot.maitian_job.running);
    bindGlobal();
    const hp = (location.hash || '').replace(/^#\/?/, '');
    if (hp && NAV_TITLES[hp]) S.page = hp;
    await nav(S.page, true);
    if (S.boot.pipeline && S.boot.pipeline.running) { S.wasRunning = true; updatePipeBar(S.boot.pipeline); }
    startPolling();
  } catch (e) {
    $('#view').innerHTML = `<div class="empty"><div class="empty-icon">${I.shield}</div><h3>启动失败</h3><p>${esc(e && e.message || e)}</p><button class="btn btn-primary" onclick="location.reload()">重新加载</button></div>`;
  }
}

function setSideStatus(text) { const el = $('#side-status-text'); if (el) el.textContent = text; }

function bindGlobal() {
  $$('.nav-item').forEach((b) => b.addEventListener('click', () => nav(b.dataset.page)));
  $('#btn-refresh').addEventListener('click', () => nav(S.page, true));
  $('#btn-run').addEventListener('click', runPipeline);
  const sideBtn = $('#btn-side');
  if (sideBtn) sideBtn.addEventListener('click', () => { document.querySelector('.sidebar').classList.toggle('collapsed'); });
  const ss = $('#side-status');
  if (ss) ss.addEventListener('click', () => nav('datasource'));
  const plb = $('#pipe-log-btn');
  if (plb) plb.addEventListener('click', openPipeLogs);
  const dm = $('#drawer-mask');
  if (dm) dm.addEventListener('click', (e) => { if (e.target.id === 'drawer-mask' || e.target.closest('[data-drawer-close]')) closeDrawer(); });
  const drw = $('#drawer');
  if (drw) {
    drw.addEventListener('click', onDrawerClick);
    drw.addEventListener('change', onDrawerChange);
  }
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeDrawer(); });
  $('#btn-update').addEventListener('click', async () => {
    const res = await call('check_update', false);
    if (res.status === 'available') toast(`发现新版本 v${res.version}：${res.notes || '可在「设置 → 自动更新」查看'}`, 'ok', 4200);
    else toast(res.message || '已是最新版本', res.ok ? 'ok' : 'err');
  });
  $('#view').addEventListener('click', onViewClick);
  $('#view').addEventListener('change', onViewChange);
}

function aiEnabledNames() {
  const cfg = ((S.boot && S.boot.config_public) || {});
  const vis = cfg.visual || {};
  const on = [];
  if ((cfg.llm || {}).enabled) on.push('大模型文案');
  if ((vis.image || {}).enabled) on.push('AI 配图');
  if ((vis.video || {}).enabled) on.push('AI 视频');
  if ((cfg.tts || {}).enabled) on.push('旁白配音');
  return on;
}

async function runPipeline() {
  if (S.pipeline.running) { toast('流水线正在运行中', 'warn'); return; }
  // AI 成本护栏：开启「生成前确认」且有已启用的 AI 能力时，先让用户决定本次是否调用 AI
  let allowAi = true;
  const guard = ((S.boot && S.boot.api_status && S.boot.api_status.guard) || {});
  const onNames = aiEnabledNames();
  if (guard.confirm_before_run && onNames.length) {
    allowAi = window.confirm(
      `本次出片将调用已启用的 AI 能力：${onNames.join('、')}（按服务商计费，可能产生费用）。\n\n` +
      '点「确定」= 正常调用 AI；\n点「取消」= 本次只用本地素材与模板（不调用任何 AI，不产生费用）。'
    );
  }
  const res = await call('run_pipeline', true, allowAi);
  if (!res.ok) { toast(res.error || '启动失败', 'err'); return; }
  toast(allowAi ? '流水线已启动：选题 → 脚本 → 渲染 → 质检' : '流水线已启动（本次不调用 AI，仅本地素材与模板）', 'ok', 4200);
  S.wasRunning = true;
  const bar = $('#pipeline-bar');
  bar.hidden = false; bar.classList.remove('done');
  $('#pipe-step').textContent = '启动中';
  $('#pipe-msg').textContent = '正在准备…';
  $('#pipe-fill').style.width = '0%';
  $('#pipe-percent').textContent = '0%';
}

function startPolling() {
  setInterval(async () => {
    let st;
    try { st = await call('pipeline_status'); } catch (e) { return; }
    S.pipeline = st.pipeline || S.pipeline;
    updatePipeBar(S.pipeline);
    const job = st.maitian_job || {};
    const wasJob = !!S.maitianJobRunning;
    S.maitianJobRunning = !!job.running;
    if (job.running) {
      const el = $('#ds-job-msg');
      if (el) el.textContent = job.message || '采集中…';
      return;
    }
    if (wasJob) {
      const res = job.result || {};
      toast(res.ok ? '麦田只读采集完成，数据已同步到看板' : ('麦田采集结束：' + (job.error || '部分平台失败，详见数据源页')), res.ok ? 'ok' : 'warn', 4600);
      if (S.page === 'datasource') { S.datasource = await call('data_sources_page'); renderDatasource(); }
      else if (S.page === 'metrics') { S.metrics = await call('metrics_page'); renderKeepScroll(renderMetrics); }
    }
  }, 1500);
}

function updatePipeBar(p) {
  const bar = $('#pipeline-bar');
  if (!p || !p.steps || !p.steps.length) { bar.hidden = true; return; }
  if (p.running) {
    S.wasRunning = true;
    clearTimeout(S.pipeHideTimer);
    bar.hidden = false; bar.classList.remove('done');
    const cur = p.steps.find((s) => s.status === 'running') || p.steps.find((s) => s.status === 'pending');
    $('#pipe-step').textContent = cur ? cur.name : '处理中';
    $('#pipe-msg').textContent = p.message || '';
    $('#pipe-fill').style.width = (p.percent || 0) + '%';
    $('#pipe-percent').textContent = (p.percent || 0) + '%';
  } else if (S.wasRunning) {
    S.wasRunning = false;
    bar.hidden = false; bar.classList.add('done');
    $('#pipe-step').textContent = p.error ? '出错' : '完成';
    $('#pipe-msg').textContent = p.message || '';
    $('#pipe-fill').style.width = '100%';
    $('#pipe-percent').textContent = '100%';
    const res = p.result || {};
    if (p.error) toast('流水线出错：' + p.error, 'err', 5000);
    else toast(`流水线完成：就绪 ${res.ready || 0} 条` + (res.failed ? `，失败 ${res.failed} 条（见异常）` : ''), res.failed ? 'warn' : 'ok', 4200);
    if (['today', 'topics', 'calendar', 'metrics'].includes(S.page)) nav(S.page, true);
    clearTimeout(S.pipeHideTimer);
    S.pipeHideTimer = setTimeout(() => { bar.hidden = true; }, 5000);
  }
}

/* ---------------- 路由 ---------------- */
async function nav(page, silent) {
  S.page = page;
  $$('.nav-item').forEach((b) => b.classList.toggle('active', b.dataset.page === page));
  $('#page-title').textContent = NAV_TITLES[page] || '创芯内容台';
  try { if (location.hash !== '#/' + page) history.replaceState(null, '', '#/' + page); } catch (e) { /* ignore */ }
  const view = $('#view');
  if (!silent) view.innerHTML = '<div class="loading"><span class="spinner"></span>加载中…</div>';
  try {
    if (page === 'today') { S.today = await call('today'); renderToday(); }
    else if (page === 'calendar') { S.calendar = await call('calendar', 14); renderCalendar(); }
    else if (page === 'topics') { S.topics = await call('topics_page'); renderTopics(); }
    else if (page === 'materials') { S.materials = await call('materials_page'); renderMaterials(); }
    else if (page === 'metrics') { S.metrics = await call('metrics_page'); renderMetrics(); }
    else if (page === 'datasource') { S.datasource = await call('data_sources_page'); renderDatasource(); }
    else if (page === 'settings') { S.settings = await call('settings_page'); renderSettings(); }
  } catch (e) {
    view.innerHTML = `<div class="empty"><div class="empty-icon">${I.shield}</div><h3>加载失败</h3><p>${esc(e && e.message || e)}</p></div>`;
  }
}

function setSub(text) { $('#topbar-sub').textContent = text || ''; }
function renderKeepScroll(fn) {
  const view = $('#view'); const top = view.scrollTop;
  fn(); view.scrollTop = top;
}

/* ================= 今日发布 ================= */
function renderToday() {
  const t = S.today;
  const day = t.day; const [y, m, d] = day.split('-');
  const wd = S.boot ? S.boot.app.weekday : '';
  const cs = t.contents || [];
  const ready = cs.filter((c) => c.status === 'ready').length;
  const pub = cs.filter((c) => c.status === 'published').length;
  const qcPass = cs.filter((c) => c.qc_passed).length;
  setSub(`${y}年${+m}月${+d}日 ${wd} · 生产全自动，你只做复制发布`);

  const badge = $('#nav-today-badge');
  if (ready > 0) { badge.hidden = false; badge.textContent = ready; } else { badge.hidden = true; }

  let html = `
    <div class="today-head">
      <div>
        <div class="date-main">${+m}月${+d}日<span>${wd}</span></div>
        <div class="date-sub">${cs.length ? `今日共 ${cs.length} 条内容 · 均已通过 7 项质检` : '今天还没有内容，点右上角「立即跑一次」生成 3 条'}</div>
      </div>
      <div class="today-stats">
        <div class="stat-mini"><div class="num blue">${ready}</div><div class="lbl">待发布</div></div>
        <div class="stat-mini"><div class="num green">${pub}</div><div class="lbl">已发布</div></div>
        <div class="stat-mini"><div class="num">${cs.length ? `${qcPass}/${cs.length}` : '—'}</div><div class="lbl">质检通过</div></div>
      </div>
    </div>`;

  const summ = t.summary || {};
  const dueN = Number(summ.backfill_count || 0);
  if (dueN > 0) {
    const dueList = (summ.backfill_due || []).map((x) => `《${esc(String(x.title || '').slice(0, 14))}》`).join('、');
    html += `<div class="notice-bar">${I.clock}<div><b>${dueN} 条已发布内容超过 24 小时还没有数据回流</b><span>${dueList}${dueN > 5 ? ' 等' : ''}，点右侧采集或导入。</span></div><span class="grow"></span><button class="btn btn-sm" data-goto-metrics>去数据复盘</button><button class="btn btn-sm btn-primary" data-goto-datasource>去采集数据</button></div>`;
  }
  if (cs.length) {
    const sch = (S.boot && S.boot.config_public && S.boot.config_public.schedule) || {};
    const aiU = t.ai_usage || (S.boot && S.boot.ai_usage) || null;
    let aiChip = '';
    if (aiU) {
      const lim = aiU.limits || {};
      const totalLim = ['llm', 'image', 'video', 'tts'].reduce((n, k) => n + Number(lim[k] || 0), 0);
      const count = Number(aiU.count || 0);
      const txt = aiU.enabled === false ? 'AI 护栏已关闭' : `今日 AI 调用 ${count}/${totalLim}`;
      aiChip = `<span class="chip ${aiU.enabled === false ? 'chip-orange' : (totalLim > 0 && count >= totalLim ? 'chip-red' : 'chip-gray')}" title="每日上限与台账可在 设置 → AI 成本护栏 查看">${I.shield}<span>${txt}</span></span>`;
    }
    html += `<div class="today-tools">
      <button class="btn btn-sm" data-export-day>${I.download}<span>导出今日全部</span></button>
      <button class="btn btn-sm" data-publish-plan>${I.clock}<span>发布排期</span></button>
      <button class="btn btn-sm" data-pipe-logs>${I.doc}<span>流水线日志</span></button>
      <span class="grow"></span>
      ${aiChip}
      <span class="mini-muted">每天 ${esc(sch.daily_time || '06:30')} 自动生成 · 成片均带配乐与 SRT 字幕（可选旁白）</span>
    </div>`;
  }

  if (!cs.length) {
    html += `
      <div class="card empty" style="padding:70px 24px">
        <div class="empty-icon">${I.spark}</div>
        <h3>今天还没有成品</h3>
        <p>流水线会自动完成：数据回流 → 选题定稿 → 脚本与三平台文案 → 渲染成片 → 7 项质检 → 上架发布台。你也可以现在手动跑一次。</p>
        <button class="btn btn-primary" data-rerun>${I.play}<span>立即跑一次流水线</span></button>
      </div>`;
  } else {
    html += `<div class="pub-list">${cs.map(pubCard).join('')}</div>`;
  }
  $('#view').innerHTML = html;
}

function pubCard(c) {
  const platKeys = c.platforms && c.platforms.length ? c.platforms : ['douyin', 'shipinhao', 'xiaohongshu'];
  let plat = S.activeTab[c.id];
  if (!plat || !platKeys.includes(plat)) plat = platKeys[0];
  const cp = (c.copy || {})[plat] || {};
  const meta = (c.platform_meta || {})[plat] || { name: plat, title_max: 30 };
  const qc = c.qc || { passed: c.qc_passed, score: c.qc_passed ? '7/7' : '—', checks: [] };
  const isPub = c.status === 'published';
  const isSkip = c.status === 'skipped';
  const isFail = c.status === 'qc_failed' || c.status === 'failed';
  const isDone = isPub;
  const chk = checksOf(c.id);
  const allChk = chk.video && chk.copy && chk.ai;
  const qcOpen = !!S.qcOpen[c.id];

  const scoreStr = qc.score || (c.qc_passed ? '7/7' : '—');
  const qcBadge = `<button class="qc-btn ${c.qc_passed ? '' : 'bad'}" data-qc="${c.id}" title="查看质检明细">${I.shield}<span>质检 ${esc(scoreStr)}</span></button>`;

  // 预览
  let preview = '';
  if (c.type === 'card' && c.cover_url) {
    preview = `<img class="cover card-ratio" src="${esc(c.cover_url)}" alt="封面">`;
  } else if (c.video_url) {
    preview = `<video src="${esc(c.video_url)}" poster="${esc(c.cover_url || '')}" controls preload="metadata"></video>`;
  } else if (c.cover_url) {
    preview = `<img class="cover" src="${esc(c.cover_url)}" alt="封面">`;
  } else {
    preview = `<div class="preview-empty">暂无预览</div>`;
  }
  if (isPub) preview += `<div class="published-ribbon">已发布 ✓ ${esc(timePart(c.published_at))}</div>`;

  // 平台 tab
  const tabs = platKeys.map((k) => {
    const m = (c.platform_meta || {})[k] || { name: k };
    return `<button class="plat-tab ${k === plat ? 'active' : ''}" data-tab="${k}" data-cid="${c.id}">${esc(m.name)}</button>`;
  }).join('');

  // 复制区
  const copyBtn = (field, label) => {
    const key = c.id + ':' + plat + ':' + field;
    const copied = S.copied[key];
    return `<button class="copy-btn ${copied ? 'copied' : ''}" data-copy="${field}" data-cid="${c.id}">${copied ? I.check : I.copy}<span>${copied ? '已复制' : '复制' + label}</span></button>`;
  };
  const titleText = cp.title || '';
  const bodyText = cp.body || '';
  const copyArea = `
    <div class="copy-area">
      <div class="copy-field">
        <div class="cf-head"><span class="cf-label">${esc(meta.name)} · 标题<span class="len">${titleText.length}/${meta.title_max || 30}</span></span>${copyBtn('title', '标题')}</div>
        <div class="cf-text title-text ${titleText ? '' : 'empty-text'}">${esc(titleText || '（暂无）')}</div>
      </div>
      <div class="copy-field">
        <div class="cf-head"><span class="cf-label">正文</span>${copyBtn('body', '正文')}</div>
        <div class="cf-text ${bodyText ? '' : 'empty-text'}">${esc(bodyText || '（暂无）')}</div>
      </div>
      <div class="copy-row">
        <div class="copy-field">
          <div class="cf-head"><span class="cf-label">话题</span>${copyBtn('hashtags', '话题')}</div>
          <div class="cf-text" style="max-height:44px">${esc(cp.hashtags || '')}</div>
        </div>
        <div class="copy-field">
          <div class="cf-head"><span class="cf-label">首评</span>${copyBtn('first_comment', '首评')}</div>
          <div class="cf-text" style="max-height:44px">${esc(cp.first_comment || '')}</div>
        </div>
      </div>
    </div>`;

  // 操作按钮
  let actions = '';
  if (isSkip) {
    actions = `<div class="pub-actions"><span class="chip chip-gray">已跳过 · 不进入今日发布</span><span class="spacer"></span><button class="btn btn-sm" data-restore="${c.id}">恢复</button></div>`;
  } else {
    const dlBtn = c.cards && c.cards.length
      ? `<button class="btn btn-soft btn-sm" data-dl="cards" data-cid="${c.id}">${I.download}<span>下载图文卡（${c.cards.length} 张）</span></button>`
      : (c.video_url ? `<button class="btn btn-soft btn-sm" data-dl="video" data-cid="${c.id}">${I.download}<span>下载成片</span></button>` : '');
    const copyAllBtn = isFail ? '' : `<button class="btn btn-soft btn-sm" data-copy-all="${c.id}">${I.copy}<span>整套复制（${esc(meta.name)}）</span></button>`;
    actions = `<div class="pub-actions">
        ${dlBtn}
        ${copyAllBtn}
        <button class="btn btn-sm" data-dl="cover" data-cid="${c.id}">${I.download}<span>导出封面</span></button>
        <button class="btn btn-sm" data-open-plat="${plat}" data-cid="${c.id}">${I.external}<span>打开${esc(meta.name)}发布页</span></button>
        <button class="btn btn-sm" data-open-pack="${c.id}">${I.doc}<span>打开发布包</span></button>
        <button class="btn btn-ghost btn-sm" data-detail="${c.id}">${I.info}<span>详情</span></button>
        <span class="spacer"></span>
        ${isFail ? '' : `<button class="btn btn-danger btn-sm" data-skip="${c.id}">跳过这条</button>`}
      </div>`;
  }

  // 质检明细
  let qcPop = '';
  if (qcOpen && qc.checks && qc.checks.length) {
    qcPop = `<div class="qc-pop">${qc.checks.map((x) => `<div class="q ${x.ok ? 'ok' : 'no'}"><b>${x.ok ? '✓' : '✕'} ${esc(x.name)}</b><span class="m">${esc(x.detail)}</span></div>`).join('')}</div>`;
  }

  // 失败提示
  let failBox = '';
  if (isFail) {
    const bad = (qc.checks || []).filter((x) => !x.ok).map((x) => `<li><b>${esc(x.name)}</b>：${esc(x.detail)}</li>`).join('');
    failBox = `<div class="fail-box"><b>${c.status === 'qc_failed' ? '质检未通过，已拦截（不可发布）' : '渲染失败'}</b>${bad ? `<ul>${bad}</ul>` : `<div>${esc(c.error || '未知错误')}</div>`}</div>`;
    if (c.error && bad) failBox += `<div class="form-hint">${esc(c.error)}</div>`;
  }

  // 勾选区 / 已发布
  let bottom = '';
  if (isPub) {
    bottom = `<div class="check-row">
        <span class="pub-done">${I.check}<span>已发布 · ${esc(String(c.published_at || '').slice(0, 16))}</span></span>
        <span class="spacer"></span>
        <button class="link-btn muted" data-open-plat="${plat}" data-cid="${c.id}">再次打开${esc(meta.name)}发布页</button>
      </div>`;
  } else if (!isSkip) {
    const chkItem = (field, label) => `<label class="chk"><input type="checkbox" data-chk="${field}" data-cid="${c.id}" ${chk[field] ? 'checked' : ''} ${isFail ? 'disabled' : ''}><span class="box">${I.check}</span><span>${label}</span></label>`;
    bottom = `<div class="check-row">
        ${chkItem('video', c.type === 'card' ? '已保存图文卡' : '已下载素材')}
        ${chkItem('copy', '已复制文案并粘贴到平台')}
        ${chkItem('ai', '已在平台勾选 AI 声明')}
        <span class="spacer"></span>
        ${allChk ? '' : '<span class="form-hint publish-hint">勾完 3 项后可标记已发布</span>'}
        ${isFail
          ? `<button class="btn btn-sm btn-soft" data-retry="${c.id}">${I.refresh}<span>重试这条</span></button><button class="btn btn-ghost btn-sm" data-rerun>重跑流水线</button>`
          : `<button class="btn btn-sm btn-green pub-done-btn" data-publish="${c.id}" ${allChk ? '' : 'disabled'}>${I.check}<span>已发布 ✓</span></button>`}
      </div>`;
  }

  const aiStrip = `<div class="ai-strip"><span class="chip chip-orange">AI 标识已加</span><span>${esc(c.ai_notice || '')}</span>${c.source_note ? `<span class="mini-muted">· ${esc(c.source_note)}</span>` : ''}</div>`;
  const pubMeta = isPub
    ? `<span class="chip chip-green">已发布</span>`
    : (isSkip ? `<span class="chip chip-gray">已跳过</span>` : `<span class="chip ${TYPE_CHIP[c.type] || 'chip-blue'}">${esc(TYPE_SHORT[c.type] || '内容')}</span>`);

  return `<article class="pub-card ${isPub ? 'published' : ''} ${isSkip ? 'skipped' : ''} ${isFail ? 'failed' : ''}" data-card="${c.id}">
    <div class="pub-preview ${c.type === 'card' ? 'is-card' : ''}">${preview}</div>
    <div class="pub-main">
      <div class="pub-head">
        ${pubMeta}
        <span class="chip chip-navy">${esc(c.biz || '')}</span>
        <span class="chip chip-gray">${esc(TYPE_NAMES[c.type] || '内容')}</span>
        ${c.plan_time ? `<span class="chip chip-blue">${I.clock}<span>计划 ${esc(c.plan_time)} 发布</span></span>` : ''}
        ${qcBadge}
      </div>
      <h3 class="pub-title">${esc(c.title || '')}</h3>
      ${qcPop}
      ${failBox}
      ${isSkip ? '' : `<div class="plat-tabs">${tabs}</div>${copyArea}`}
      ${aiStrip}
      ${actions}
      ${bottom}
    </div>
  </article>`;
}

function updatePublishBtn(cid) {
  const c = (S.today.contents || []).find((x) => x.id === cid);
  if (!c) return;
  const chk = checksOf(cid);
  const all = chk.video && chk.copy && chk.ai;
  const card = document.querySelector(`.pub-card[data-card="${cid}"]`);
  if (!card) return;
  const btn = card.querySelector('.pub-done-btn');
  if (btn) btn.disabled = !all;
  card.querySelectorAll('.publish-hint').forEach((el) => { el.hidden = all; });
}

async function copyField(cid, plat, field, btn) {
  const c = (S.today.contents || []).find((x) => x.id === cid);
  if (!c) return;
  const cp = (c.copy || {})[plat] || {};
  const labelMap = { title: '标题', body: '正文', hashtags: '话题', first_comment: '首评' };
  const text = String(cp[field] || '');
  if (!text) { toast('该字段为空', 'warn'); return; }
  let ok = false;
  try { const r = await call('copy_text', text); ok = !!(r && r.ok); } catch (e) { ok = false; }
  if (!ok) {
    try { await navigator.clipboard.writeText(text); ok = true; } catch (e) { ok = false; }
  }
  if (!ok) { toast('复制失败，请用鼠标选中文字后 Ctrl+C', 'err'); return; }
  S.copied[cid + ':' + plat + ':' + field] = true;
  toast(`已复制${labelMap[field] || ''}（${platName(plat)}）`, 'ok');
  if (btn) { btn.classList.add('copied'); btn.innerHTML = `${I.check}<span>已复制</span>`; }
}

function platName(p) {
  const map = { douyin: '抖音', shipinhao: '视频号', xiaohongshu: '小红书' };
  return map[p] || p;
}

/* ================= 内容日历 ================= */
function renderCalendar() {
  const d = S.calendar;
  setSub(`最近 14 天内容排期与状态（共 ${d.days.reduce((n, x) => n + x.items.length, 0)} 条）`);
  const html = `<div class="cal-list">${d.days.map((day) => {
    const dt = day.day.split('-');
    const items = day.items.length
      ? day.items.map((it) => `<div class="cal-item">
          ${it.cover_url ? `<img class="cal-thumb" src="${esc(it.cover_url)}" alt="">` : '<div class="cal-thumb"></div>'}
          <div class="cal-info">
            <div class="cal-title">${esc(it.title)}</div>
            <div class="cal-meta"><span class="chip ${TYPE_CHIP[it.type] || 'chip-gray'}" style="height:19px">${esc(TYPE_SHORT[it.type] || '内容')}</span><span>${esc(it.biz || '')}</span><span>质检 ${it.qc_passed ? '✓' : '—'}</span>${it.published_at ? `<span>发布 ${esc(String(it.published_at).slice(11, 16))}</span>` : ''}</div>
          </div>
          ${statusChip(it.status)}
        </div>`).join('')
      : '<div class="cal-empty">这一天没有产出</div>';
    return `<div class="cal-day ${day.day === d.today ? 'today' : ''}">
      <div class="cal-date"><div class="d">${+dt[1]}/${+dt[2]}</div><div class="w">${esc(day.weekday)}</div>${day.day === d.today ? '<div class="now">今天</div>' : ''}</div>
      <div class="cal-items">${items}</div>
    </div>`;
  }).join('')}</div>`;
  $('#view').innerHTML = html;
}

/* ================= 选题池 ================= */
function renderTopics() {
  const p = S.topics;
  const sel = p.items.filter((t) => t.status === 'selected' && !t.used).length;
  const used = p.items.filter((t) => t.used).length;
  const cand = p.items.filter((t) => t.status === 'candidate').length;
  setSub(`${p.day} · 每日自动从选题库与内部问题里打分，选出 3 条不同业务线`);
  const w = p.weights || {};
  const wParts = Object.keys(w).map((k) => `${k} ${w[k] >= 0 ? '+' : ''}${Number(w[k]).toFixed(2)}`);
  const weightBar = wParts.length
    ? `<div class="notice-bar ok">${I.spark}<div><b>选题评分已接入数据闭环</b><span>按近 30 天各业务线均播加权：${esc(wParts.join('　·　'))}（均播高加分，持续偏低自动降权）</span></div></div>`
    : '';
  const rows = p.items.map((t) => {
    const st = t.used ? 'used' : (t.status === 'selected' ? 'sel' : (t.status === 'dropped' ? 'drop' : 'cand'));
    const tag = t.used ? '<span class="status-tag used">已产出内容</span>'
      : (t.status === 'selected' ? '<span class="status-tag sel">已采用</span>'
        : (t.status === 'dropped' ? '<span class="status-tag drop">已丢弃</span>' : '<span class="status-tag cand">候选</span>'));
    const pct = Math.max(8, Math.min(100, Math.round(((Number(t.score) - 6) / 3) * 100)));
    let act = '';
    if (!t.used && t.status !== 'dropped') {
      if (t.status === 'candidate') act += `<button class="btn btn-soft btn-sm" data-adopt="${t.id}">采用</button>`;
      if (t.status !== 'used') act += `<button class="btn btn-ghost btn-sm" data-drop="${t.id}">丢弃</button>`;
    }
    if (t.used && t.content_id) act += `<button class="btn btn-ghost btn-sm" data-goto-today>看内容</button>`;
    return `<div class="topic-row ${t.status === 'selected' && !t.used ? 'selected' : ''} ${t.used ? 'used' : ''} ${t.status === 'dropped' ? 'dropped' : ''}">
      <div class="topic-score"><div class="s">${Number(t.score).toFixed(1)}</div><div class="l">评分</div><div class="score-bar"><i style="width:${pct}%"></i></div></div>
      <div class="topic-main">
        <div class="topic-title">${esc(t.title)}</div>
        <div class="topic-meta">
          <span class="chip chip-navy" style="height:20px">${esc(t.biz || '—')}</span>
          ${t.angle ? `<span>角度：${esc(t.angle)}</span>` : ''}
          ${w[t.biz] ? `<span class="chip ${w[t.biz] > 0 ? 'chip-green' : 'chip-orange'}" style="height:20px">数据加权 ${w[t.biz] > 0 ? '+' : ''}${Number(w[t.biz]).toFixed(2)}</span>` : ''}
          <span>来源：${esc(t.source || '选题库')}</span>
          ${t.preview ? `<span class="chip ${TYPE_CHIP[t.preview.type] || 'chip-gray'}" style="height:20px">${esc(t.preview.type_name)}</span>` : ''}
          ${t.preview && t.preview.note ? `<span class="topic-preview">${esc(t.preview.note)}</span>` : ''}
          ${t.content_id ? `<span>→ 内容 c${String(t.content_id).padStart(4, '0')}</span>` : ''}
        </div>
      </div>
      ${tag}
      <div class="topic-actions">${act}</div>
    </div>`;
  }).join('');
  $('#view').innerHTML = `
    <div class="mini-stats">
      <div class="mini-stat"><div class="ms-ico blue">${I.spark}</div><div><div class="ms-num">${sel}</div><div class="ms-lbl">今日已采用（待产出）</div></div></div>
      <div class="mini-stat"><div class="ms-ico green">${I.check}</div><div><div class="ms-num">${used}</div><div class="ms-lbl">今日已产出内容</div></div></div>
      <div class="mini-stat"><div class="ms-ico orange">${I.doc}</div><div><div class="ms-num">${cand}</div><div class="ms-lbl">候选池剩余</div></div></div>
    </div>
    ${weightBar}
    <div class="toolbar">
      <button class="btn btn-sm" data-regen-topics ${p.has_content ? 'disabled' : ''}>${I.refresh}<span>重掷候选选题</span></button>
      <span class="hint">${p.has_content ? '今日已有内容产出，不能重掷（可在「设置 → 应用」里忽略）。明天会自动换一批。' : '重掷只换未采用的候选；已采用的保留。'}</span>
    </div>
    <div class="topic-list">${rows || '<div class="empty"><p>今日暂无选题，先跑一次流水线或点「重掷候选选题」。</p></div>'}</div>`;
}

/* ================= 素材库 ================= */
function renderMaterials() {
  const page = S.materials;
  const f = S.filter;
  const items = page.items.filter((m) => {
    if (f === 'video' || f === 'image') return m.kind === f;
    if (f === 'authorized') return !!m.authorized;
    if (f === 'desensitized') return !!m.desensitized;
    return true;
  });
  setSub('素材只读引用本机原文件，不复制大视频；未授权或未脱敏的素材会被质检拦截');
  const c = page.counts;
  const chips = [
    ['all', '全部', c.all], ['video', '视频', c.video], ['image', '图片', c.image],
    ['authorized', '已授权', c.authorized], ['desensitized', '已脱敏', c.desensitized]
  ].map(([k, n, cnt]) => `<button class="filter-chip ${f === k ? 'active' : ''}" data-filter="${k}">${n}<span class="n">${cnt}</span></button>`).join('');

  const rows = items.map((m) => {
    const thumb = m.kind === 'image' && m.thumb_url
      ? `<button class="mat-thumb" data-open-mat="${m.id}" title="打开原图"><img src="${esc(m.thumb_url)}" alt=""></button>`
      : `<button class="mat-thumb ${m.kind === 'video' ? 'video' : ''}" data-open-mat="${m.id}" title="打开文件">${m.kind === 'video' ? I.play : I.doc}</button>`;
    const spec = m.kind === 'video' ? `${fmtDur(m.duration)} · ${m.width}×${m.height}` : (m.width ? `${m.width}×${m.height}` : '—');
    return `<tr>
      <td><div class="mat-cell">${thumb}<div style="min-width:0"><div class="mat-name">${esc(m.title)}</div><div class="mat-file">${esc(baseName(m.path))}</div></div></div></td>
      <td><span class="chip ${m.kind === 'video' ? 'chip-blue' : 'chip-orange'}">${m.kind === 'video' ? '视频' : (m.kind === 'image' ? '图片' : m.kind)}</span></td>
      <td><span class="chip chip-navy">${esc(m.biz || '—')}</span></td>
      <td class="mini-muted">${esc(spec)}</td>
      <td class="mini-muted">${fmtKB(m.size_kb)}</td>
      <td><span class="chip ${m.source === '客户' ? 'chip-purple' : 'chip-gray'}">${esc(m.source)}</span></td>
      <td><button class="toggle ${m.authorized ? 'on' : ''}" data-mat-field="authorized" data-mid="${m.id}"><span class="tk">${I.check}</span>已授权</button></td>
      <td><button class="toggle ${m.desensitized ? 'on' : ''}" data-mat-field="desensitized" data-mid="${m.id}"><span class="tk">${I.check}</span>已脱敏</button></td>
    </tr>`;
  }).join('');

  $('#view').innerHTML = `
    <div class="filter-row">
      ${chips}
      <span class="grow"></span>
      <button class="btn btn-sm" data-scan-materials>${I.refresh}<span>扫描素材文件夹</span></button>
      <button class="btn btn-sm btn-soft" data-add-folder>${I.folder}<span>添加文件夹</span></button>
    </div>
    <div class="table-card">
      <table class="data-table">
        <thead><tr><th>素材</th><th>类型</th><th>业务线</th><th>规格</th><th>大小</th><th>来源</th><th>授权</th><th>脱敏</th></tr></thead>
        <tbody>${rows || '<tr><td colspan="8"><div class="empty" style="padding:32px"><p>没有符合条件的素材</p></div></td></tr>'}</tbody>
      </table>
    </div>
    <div class="form-hint" style="margin-top:10px">已配置 ${(page.dirs || []).length} 个素材目录：${(page.dirs || []).map((d) => esc(d.path)).join('　·　')}</div>`;
}

/* ================= 数据复盘 ================= */
function renderMetrics() {
  const m = S.metrics;
  const s = m.summary;
  const src = m.sources || {};
  const mt = m.maitian || {};
  const mtRows = (src.maitian_account || 0) + (src.maitian_episode || 0);
  setSub('麦田只读采集为主 · CSV 兜底；采集结果自动进入本页看板');
  const dueN = Number(s.backfill_count || 0);
  let dueHtml = '';
  if (dueN > 0) {
    const dueList = (s.backfill_due || []).map((x) => `《${esc(String(x.title || '').slice(0, 14))}》`).join('、');
    dueHtml = `<div class="notice-bar">${I.clock}<div><b>${dueN} 条已发布内容超过 24 小时还没有数据回流</b><span>${dueList}${dueN > 5 ? ' 等' : ''}。</span></div><span class="grow"></span><button class="btn btn-sm btn-primary" data-goto-datasource>去采集数据</button></div>`;
  }
  const kpis = [
    ['今日待发', s.today_ready, 'blue', '条'], ['今日已发', s.today_published, 'green', '条'],
    ['近 7 天已发', s.week_published, 'blue', '条'], ['总播放', s.plays, 'orange', ''],
    ['线索数', s.leads, 'green', '']
  ].map(([l, n, cls, unit]) => `<div class="kpi"><div class="kpi-label">${l}</div><div class="kpi-num ${cls}">${Number(n || 0).toLocaleString()}${unit ? `<span style="font-size:13px;font-weight:500;color:var(--muted);margin-left:3px">${unit}</span>` : ''}</div><div class="kpi-sub">${s.has_data ? '数据来自本地 ops.sqlite' : (l === '总播放' || l === '线索数' ? '暂无数据，发布后采集/导入' : '实时统计')}</div></div>`).join('');

  const rows = (m.rows || []).map((r) => `<tr>
    <td><div class="mat-name" style="max-width:420px">${esc(r.title || '—')}</div><div class="mat-file">c${String(r.id).padStart(4, '0')} · ${esc(TYPE_SHORT[r.type] || '内容')} · ${esc(r.biz || '')}</div></td>
    <td class="mini-muted">${esc(r.day)}</td>
    <td>${statusChip(r.status)}</td>
    <td class="num-cell ${r.plays ? '' : 'zero'}">${Number(r.plays || 0).toLocaleString()}</td>
    <td class="num-cell ${r.likes ? '' : 'zero'}">${Number(r.likes || 0).toLocaleString()}</td>
    <td class="num-cell ${r.comments ? '' : 'zero'}">${Number(r.comments || 0).toLocaleString()}</td>
    <td class="num-cell ${r.leads ? '' : 'zero'}">${Number(r.leads || 0).toLocaleString()}</td>
  </tr>`).join('');

  const ins = m.insights || {};
  const bizRows = ins.rows || [];
  let bizHtml = '';
  if (bizRows.length) {
    const trs = bizRows.map((r) => `<tr>
      <td><span class="chip chip-navy">${esc(r.biz || '—')}</span></td>
      <td class="num-cell">${Number(r.n || 0).toLocaleString()}</td>
      <td class="num-cell">${Number(r.plays || 0).toLocaleString()}</td>
      <td class="num-cell"><b>${Number(r.avg_plays || 0).toLocaleString()}</b></td>
      <td class="num-cell">${Number(r.avg_likes || 0).toLocaleString()}</td>
      <td class="num-cell">${Number(r.leads || 0).toLocaleString()}</td>
    </tr>`).join('');
    const advice = (ins.advice || []).map((a) => `<div>· ${esc(a)}</div>`).join('');
    bizHtml = `<div class="biz-panel">
      <div class="biz-head"><b>业务线表现（近 30 天）</b><span class="mini-muted">均播高的业务线会在选题评分里自动加权，持续偏低会自动降权</span></div>
      <div class="table-card"><table class="data-table">
        <thead><tr><th>业务线</th><th>内容数</th><th>总播放</th><th>均播</th><th>均赞</th><th>线索</th></tr></thead>
        <tbody>${trs}</tbody>
      </table></div>
      ${advice ? `<div class="notice-bar ok">${I.spark}<div><b>数据建议</b><span>${advice}</span></div></div>` : ''}
    </div>`;
  }

  const report = m.has_report
    ? `<div class="report-box"><div class="report-head"><span>周报预览</span><span class="mini-muted">已存到 workspace/exports/周报_日期.md</span></div><pre class="report-body">${esc(m.report)}</pre></div>`
    : `<div class="report-box"><div class="report-head"><span>周报</span></div><div class="report-placeholder">还没有周报。每周一 09:00 自动生成，也可以现在点「生成周报」。</div></div>`;

  $('#view').innerHTML = `
    ${dueHtml}
    <div class="kpi-grid">${kpis}</div>
    ${bizHtml}
    <div class="src-bar">
      <span class="chip ${mtRows ? 'chip-green' : 'chip-gray'}">麦田采集 ${mtRows} 行</span>
      <span class="chip ${src.csv ? 'chip-blue' : 'chip-gray'}">CSV 导入 ${src.csv || 0} 行</span>
      <span class="mini-muted">${mt.last_collect ? '麦田最近采集：' + esc(String(mt.last_collect).slice(0, 16)) : (mt.ready ? '麦田已就绪，尚未采集' : '麦田未初始化')}${src.last_maitian ? ' · 入库：' + esc(String(src.last_maitian).slice(0, 16)) : ''}</span>
      <span class="grow"></span>
      <button class="link-btn" data-goto-datasource>账号与数据源 →</button>
    </div>
    <div class="action-row">
      <button class="btn btn-sm btn-primary" data-import-csv>${I.up}<span>导入数据 CSV</span></button>
      <button class="btn btn-sm" data-template>${I.doc}<span>下载 CSV 模板</span></button>
      <button class="btn btn-sm" data-maitian>${I.refresh}<span>从麦田同步（不联网）</span></button>
      <button class="btn btn-sm" data-goto-datasource>${I.db}<span>采集与账号</span></button>
      <button class="btn btn-sm" data-weekly>${I.spark}<span>生成周报</span></button>
      <button class="btn btn-sm" data-open-exports>${I.folder}<span>打开导出目录</span></button>
      <span class="hint">CSV 列：content_id, day, platform, title, plays, likes, comments, saves, leads</span>
    </div>
    <div class="table-card">
      <table class="data-table">
        <thead><tr><th>内容</th><th>日期</th><th>状态</th><th>播放</th><th>点赞</th><th>评论</th><th>线索</th></tr></thead>
        <tbody>${rows || '<tr><td colspan="7"><div class="empty" style="padding:34px"><div class="empty-icon">' + I.spark + '</div><h3>还没有内容记录</h3><p>先到「今日发布」跑一次流水线。</p></div></td></tr>'}</tbody>
      </table>
    </div>
    ${report}`;
}

/* ================= 账号与数据源 ================= */
function fmtTime(ts) { return ts ? String(ts).replace('T', ' ').slice(0, 16) : '—'; }

function renderDatasource() {
  const p = S.datasource;
  if (!p) return;
  const m = p.maitian || {};
  const job = p.job || {};
  const src = p.sources || {};
  const imp = p.import || {};
  const api = p.api || {};
  const sched = p.schedule || {};
  const mtRows = (src.maitian_account || 0) + (src.maitian_episode || 0);
  setSub('麦田只读采集为主 · CSV 兜底 · 不发布、不模拟登录发布、不填表、不存平台密码');
  const dsBadge = $('#nav-ds-badge');
  if (dsBadge) dsBadge.hidden = !!m.ready;

  const checks = [
    ['麦田源码', !!m.cloned, m.cloned ? '已随程序内置 engine/maitian（读取代码只读采集）' : '缺少 engine/maitian 源码'],
    ['Node.js', !!m.node, m.node ? (m.node_bundled ? `已随程序内置运行环境 ${esc(m.node_version || '')}（免安装）` : esc(m.node_version || m.node)) : '未检测到 Node（需要 ≥ 22.5）'],
    ['Chrome', !!m.chrome, m.chrome ? `已安装（${esc(m.chrome_kind || 'Chrome')}，自动借用做只读采集，无需装扩展）` : '未检测到 Chrome / Edge，请安装其一'],
    ['配置文件', !!m.initialized, m.initialized ? 'config.json 已就绪（首次启动已自动生成，只读采集模式）' : '尚未初始化，点上方按钮生成'],
    ['发布助手', !!(m.plugin && m.plugin.present), (m.plugin && m.plugin.present) ? `已随程序内置 v${esc(m.plugin.version || '')}（本地插件 · 免装扩展）` : '缺少 engine/maitian/plugin'],
    ['采集数据库', !!m.db_exists, m.db_exists ? esc(m.db_path || '') : '尚无数据，采集一次后生成']
  ];
  const stepHtml = checks.map(([name, ok, detail]) => `<div class="ds-check ${ok ? 'ok' : 'no'}"><span class="ds-dot"></span><div><b>${name}</b><span>${detail}</span></div></div>`).join('');

  let jobHtml = '';
  if (job.running) {
    jobHtml = `<div class="notice-bar job"><span class="spinner sm"></span><div><b>麦田只读采集进行中</b><span id="ds-job-msg">${esc(job.message || '正在打开专用浏览器采集…')}</span></div></div>`;
  } else if (job.finished_at && job.result) {
    const r = job.result || {};
    const stepRows = (r.steps || []).map((x) => `<div class="job-step ${x.ok ? 'ok' : 'no'}"><b>${x.ok ? '✓' : '✕'} ${esc(x.name)}</b><span>${esc(String(x.output || '').slice(-300))}</span></div>`).join('');
    jobHtml = `<div class="notice-bar ${r.ok ? 'ok' : 'warn'}">${I.info}<div><b>${r.ok ? '最近一次采集完成' : '最近一次采集未完全成功'}</b><span>${esc(job.finished_at || '')}${r.error ? ' · ' + esc(String(r.error).slice(0, 200)) : ''}</span>${stepRows ? `<details class="job-detail"><summary>查看步骤输出</summary>${stepRows}</details>` : ''}</div></div>`;
  }

  const platRows = (m.platforms || []).map((pf) => {
    const loginChip = pf.login === 'ok' ? '<span class="chip chip-green">已登录</span>' : (pf.login === 'out' ? '<span class="chip chip-red">登录过期</span>' : '<span class="chip chip-gray">未体检 / 未登录</span>');
    const state = pf.account
      ? (pf.synced_at ? `<span class="chip chip-green">已采集 ${pf.count} 条</span> <span class="mini-muted">${esc(fmtTime(pf.synced_at))}</span>` : '<span class="chip chip-orange">未采集</span>')
      : '<span class="chip chip-gray">不在麦田账号采集范围</span> <span class="mini-muted">用 CSV 兜底</span>';
    const err = pf.error ? `<div class="plat-err">${esc(pf.error)}</div>` : '';
    return `<div class="plat-row">
      <div class="plat-name"><b>${esc(pf.name)}</b><span class="mini-muted">${pf.account ? '账号作品只读采集' : '登录态体检'}</span></div>
      <div class="plat-login">${loginChip}${pf.login_day ? ` <span class="mini-muted">${esc(pf.login_day)}</span>` : ''}</div>
      <div class="plat-state">${state}${err}</div>
      <div class="plat-act">${pf.login_supported ? `<button class="btn btn-xs" data-mt-login="${pf.key}">${I.link}<span>打开登录页</span></button>` : ''}</div>
    </div>`;
  }).join('');

  const apiLights = [
    ['大模型文案', api.llm && api.llm.enabled, api.llm && api.llm.model],
    ['AI 配图', api.image && api.image.enabled, api.image && api.image.model],
    ['AI 视频', api.video && api.video.enabled, api.video && api.video.model],
    ['旁白配音', api.tts && api.tts.enabled, api.tts && (api.tts.model || '')]
  ].map(([name, on, model]) => `<div class="api-light ${on ? 'on' : ''}"><span class="ds-dot"></span><div><b>${name}</b><span>${on ? '已启用 · ' + esc(model || '') : '未启用（本地兜底）'}</span></div><button class="link-btn" data-goto-settings>去设置</button></div>`).join('');

  const polKey = (api && api.policy) || 'auto';
  const polLabel = polKey === 'local' ? '只用本地素材' : (polKey === 'ai' ? '优先 AI 生成' : '自动（本地素材优先 + AI 增强）');
  const backfillHtml = p.backfill_count > 0
    ? `<div class="notice-bar">${I.clock}<div><b>${p.backfill_count} 条已发布内容超过 24 小时暂无回流数据</b><span>${(p.backfill || []).map((x) => `《${esc(String(x.title || '').slice(0, 14))}》`).join('、')}</span></div></div>` : '';

  $('#view').innerHTML = `
    ${backfillHtml}
    ${jobHtml}
    <div class="ds-top">
      <div class="ds-hero card">
        <div class="ds-hero-head">
          <div class="ds-hero-title"><span class="chip ${m.ready ? 'chip-green' : 'chip-orange'}">${m.ready ? '麦田已接入' : '麦田未就绪'}</span><b>只读采集：抖音 / 小红书 / B站 的账号作品与已发作品</b></div>
          <div class="ds-hero-actions">
            <button class="btn btn-sm ${m.initialized ? '' : 'btn-primary'}" data-mt-init>${I.gear}<span>${m.initialized ? '重写麦田配置' : '初始化麦田配置'}</span></button>
            <button class="btn btn-sm" data-mt-login>${I.link}<span>打开登录页</span></button>
            <button class="btn btn-sm" data-mt-doctor>${I.shield}<span>体检登录态</span></button>
            <button class="btn btn-sm btn-primary" data-mt-collect ${job.running ? 'disabled' : ''}>${I.refresh}<span>${job.running ? '采集进行中…' : '立即采集（只读）'}</span></button>
            <button class="btn btn-sm" data-mt-import>${I.download}<span>同步到看板</span></button>
          </div>
        </div>
        <div class="ds-checks">${stepHtml}</div>
        <div class="form-hint">麦田目录：<code>${esc(m.dir || '')}</code>　·　调度：${sched.metrics_auto ? `每天 ${esc(sched.metrics_time || '07:00')} 自动采集并入库` : '已关闭定时采集'}　·　最近采集：${esc(fmtTime(m.last_collect))}</div>
      </div>
      <div class="ds-kpis">
        <div class="ds-kpi card"><div class="kpi-label">已采集账号作品</div><div class="kpi-num blue">${Number(m.counts ? m.counts.account_videos : 0).toLocaleString()}</div><div class="kpi-sub">麦田 hub.db</div></div>
        <div class="ds-kpi card"><div class="kpi-label">已入看板（麦田来源）</div><div class="kpi-num green">${Number(mtRows).toLocaleString()}</div><div class="kpi-sub">匹配内容 ${Number(imp.matched || 0)} 条</div></div>
        <div class="ds-kpi card"><div class="kpi-label">CSV 导入</div><div class="kpi-num orange">${Number(src.csv || 0).toLocaleString()}</div><div class="kpi-sub">兜底通道</div></div>
      </div>
    </div>

    <div class="ds-grid">
      <section class="set-card">
        <div class="set-head">${I.db}<span>平台账号状态</span><span class="set-tag">只读 · 不发布</span></div>
        <div class="set-body">
          <div class="plat-list">${platRows}</div>
          <div class="form-hint">零安装说明：麦田源码、Node 运行时、发布助手均已随程序内置，首次启动会自动生成 config.json，并自动借用本机已装的 Chrome 或 Edge——无需装扩展、无需配环境。首次流程：①「打开登录页」，在自动打开的浏览器里扫码登录 抖音 / 小红书 / B站 → 关掉该浏览器 → ②「体检登录态」→ ③「立即采集（只读）」。之后每天到点自动采集；CSV 导入始终可用。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.spark}<span>AI 能力与数据通道</span><span class="set-tag">可选，不配也有兜底</span></div>
        <div class="set-body">
          <div class="api-lights">${apiLights}</div>
          <div class="action-row" style="margin:4px 0 0">
            <button class="btn btn-sm" data-import-csv>${I.up}<span>导入 CSV</span></button>
            <button class="btn btn-sm" data-template>${I.doc}<span>下载模板</span></button>
            <button class="btn btn-sm" data-mt-dir="dir">${I.folder}<span>麦田目录</span></button>
            <button class="btn btn-sm" data-mt-dir="profile">${I.folder}<span>专用浏览器目录</span></button>
          </div>
          <div class="form-hint">当前素材策略：<b>${polLabel}</b>（可在 设置 → 素材来源策略 修改）。出片时：本地素材够用优先切片；主题成片先试 AI 视频开场 / AI 配图，失败自动回退本地模板。</div>
          <div class="form-hint">红线：麦田只读取你已登录账号后台的作品播放 / 互动数据，不点击发布、不代填表、不保存平台密码；采集结果先落在麦田本机库，再同步进本应用看板。</div>
          ${S.dsLastOut ? `<div class="out-box"><div class="out-head"><b>${esc(S.dsLastOut.title || '最近操作输出')}</b><button class="link-btn" data-clear-ds-out>清除</button></div><pre>${esc(S.dsLastOut.text || '')}</pre></div>` : ''}
        </div>
      </section>
    </div>`;
}

/* ================= 抽屉（详情 / 日志） ================= */
function openDrawer(title, html) {
  const mask = $('#drawer-mask');
  const dr = $('#drawer');
  if (!mask || !dr) return;
  dr.innerHTML = `<div class="drawer-head"><h3>${esc(title)}</h3><button class="btn btn-ghost btn-icon" data-drawer-close title="关闭">${I.close}</button></div><div class="drawer-body">${html}</div>`;
  mask.hidden = false;
  requestAnimationFrame(() => mask.classList.add('open'));
}
function closeDrawer() {
  const mask = $('#drawer-mask');
  if (!mask || mask.hidden) return;
  mask.classList.remove('open');
  setTimeout(() => { if (!mask.classList.contains('open')) mask.hidden = true; }, 180);
}
async function openContentDetail(cid) {
  const r = await call('content_detail', Number(cid));
  if (!r.ok) { toast(r.error || '加载详情失败', 'err'); return; }
  const c = r.content;
  const qc = c.qc || { checks: [] };
  const checks = (qc.checks || []).map((x) => `<div class="q ${x.ok ? 'ok' : 'no'}"><b>${x.ok ? '✓' : '✕'} ${esc(x.name)}</b><span class="m">${esc(x.detail)}</span></div>`).join('');
  const timeline = (r.timeline || []).map((t) => `<div class="tl-row"><span class="tl-range">${esc(t.range)}</span><span class="tl-label">${esc(t.label)}</span><span class="tl-text">${esc(t.text)}</span></div>`).join('');
  const mats = (r.materials || []).map((m) => `<div class="tl-row"><span class="tl-range">#${m.id}</span><span class="tl-text">${esc(m.title)}</span><span class="mini-muted">${esc(m.kind)} · 授权 ${m.authorized ? '✓' : '✗'} · 脱敏 ${m.desensitized ? '✓' : '✗'}</span></div>`).join('');
  const files = (r.files || []).map((f) => `<span class="chip chip-gray">${esc(f.label)} · ${esc(f.name)} · ${f.kb}KB</span>`).join(' ');
  let preview = '';
  if (c.type === 'card' && c.cover_url) preview = `<img class="detail-cover" src="${esc(c.cover_url)}" alt="">`;
  else if (c.video_url) preview = `<video class="detail-video" src="${esc(c.video_url)}" poster="${esc(c.cover_url || '')}" controls preload="metadata"></video>`;
  const copy = c.copy || {};
  const copies = Object.keys(copy).map((pf) => `<div class="detail-copy"><div class="dc-head">${esc(platName(pf))}</div><div class="dc-title">${esc((copy[pf] || {}).title || '')}</div><div class="dc-body">${esc((copy[pf] || {}).body || '')}</div></div>`).join('');
  const html = `
    <div class="detail-top">${preview}<div class="detail-meta">
      <div class="detail-chips">${statusChip(c.status)}<span class="chip ${TYPE_CHIP[c.type] || 'chip-blue'}">${esc(c.type_name || '')}</span><span class="chip chip-navy">${esc(c.biz || '')}</span><span class="chip ${c.qc_passed ? 'chip-green' : 'chip-red'}">质检 ${esc(qc.score || (c.qc_passed ? '7/7' : '—'))}</span>${c.duration ? `<span class="chip chip-gray">${fmtDur(c.duration)}</span>` : ''}${c.size_kb ? `<span class="chip chip-gray">${fmtKB(c.size_kb)}</span>` : ''}</div>
      <h3 class="detail-title">${esc(c.title || '')}</h3>
      <div class="mini-muted">${esc(c.day)} · c${String(c.id).padStart(4, '0')}${c.published_at ? ' · 发布 ' + esc(String(c.published_at).slice(0, 16)) : ''}</div>
      ${c.source_note ? `<div class="detail-note">${esc(c.source_note)}</div>` : ''}
    </div></div>
    <div class="detail-sec"><h4>镜头时间线</h4>${timeline || '<div class="mini-muted">暂无脚本时间线</div>'}</div>
    <div class="detail-sec"><h4>质检明细（硬闸门）</h4><div class="qc-pop in-drawer">${checks || '<div class="mini-muted">暂无质检记录</div>'}</div></div>
    ${mats ? `<div class="detail-sec"><h4>引用素材</h4>${mats}</div>` : ''}
    <div class="detail-sec"><h4>产出文件</h4><div class="file-chips">${files || '<span class="mini-muted">无</span>'}</div></div>
    <div class="detail-sec"><h4>三平台文案快照</h4>${copies}</div>`;
  openDrawer('内容详情 · c' + String(cid).padStart(4, '0'), html);
}
async function openPipeLogs() {
  const r = await call('pipeline_logs');
  const cur = r.current || {};
  const steps = (cur.steps || []).map((s) => `<div class="job-step ${s.status === 'done' ? 'ok' : (s.status === 'failed' ? 'no' : '')}"><b>${esc(s.name)}</b><span>${esc(s.status)} ${esc(s.detail || '')}</span></div>`).join('');
  const curLog = (cur.log || []).slice(-40).map((l) => `<div class="log-line">${esc(l)}</div>`).join('');
  const runs = (r.runs || []).map((x) => {
    const sm = x.summary && typeof x.summary === 'object' ? `新建 ${x.summary.created || 0} / 就绪 ${x.summary.ready || 0} / 失败 ${x.summary.failed || 0}` : String(x.summary || '').slice(0, 90);
    const cls = x.status === 'ok' ? 'chip-green' : (x.status === 'partial' ? 'chip-orange' : (x.status === 'running' ? 'chip-blue' : 'chip-red'));
    return `<div class="run-row"><span class="chip ${cls}">${esc(x.status)}</span><b>${esc(String(x.started_at || '').slice(5, 16))}</b><span>${x.seconds != null ? x.seconds + 's' : '—'}</span><span class="mini-muted">${esc(sm)}</span></div>`;
  }).join('');
  const html = `
    <div class="detail-sec"><h4>当前 / 最近一次流水线</h4>
      <div class="mini-muted">${cur.running ? '运行中…' : (cur.finished_at ? '结束 ' + esc(cur.finished_at) : '尚未运行')}${cur.message ? ' · ' + esc(cur.message) : ''}</div>
      <div class="job-steps">${steps}</div>
      ${curLog ? `<pre class="log-pre">${curLog}</pre>` : ''}
    </div>
    <div class="detail-sec"><h4>历史运行（最近 20 次）</h4><div class="run-list">${runs || '<div class="mini-muted">暂无记录</div>'}</div></div>`;
  openDrawer('流水线日志', html);
}

/* ================= 发布排期清单（抽屉） ================= */
async function openPublishPlan() {
  const r = await call('publish_plan', S.today ? S.today.day : '', true);
  if (!r.ok) { toast(r.error || '生成排期失败', 'err'); return; }
  S.plan = r;
  renderPlanDrawer();
}
function renderPlanDrawer() {
  const r = S.plan || { day: '', items: [] };
  const rows = (r.items || []).map((it) => `<div class="plan-row">
      <input class="input small plan-time" type="time" data-plan-time="${it.id}" value="${esc(it.plan_time || '')}" title="修改发布时间，自动保存并更新清单">
      <div class="plan-main">
        <div class="plan-title">${esc(it.title || '')}</div>
        <div class="mini-muted">c${String(it.id).padStart(4, '0')} · ${esc(it.type_name || '')} · ${esc(it.biz || '')} · ${(it.platforms || []).map(platName).join(' / ') || '—'}</div>
      </div>
      ${statusChip(it.status)}
    </div>`).join('');
  const html = `
    <div class="detail-sec">
      <h4>${esc(r.day || '今日')} 发布排期</h4>
      <div class="mini-muted">按时间依次发布；可直接改时间（自动保存并重写清单）。发布前先在今日发布页点「整套复制」，粘贴标题/正文/话题，并勾选 3 项后标记已发布。</div>
      <div class="plan-list">${rows || '<div class="mini-muted">今天还没有待发布内容，先跑一次流水线。</div>'}</div>
      <div class="action-row" style="margin-top:12px">
        <button class="btn btn-sm btn-primary" data-plan-open-exports>${I.folder}<span>打开导出目录</span></button>
        <button class="btn btn-sm" data-plan-refresh>${I.refresh}<span>刷新</span></button>
        <button class="btn btn-ghost btn-sm" data-drawer-close>关闭</button>
      </div>
      ${r.path ? `<div class="form-hint">清单已保存：<code>${esc(r.path)}</code></div>` : ''}
    </div>`;
  openDrawer('发布排期清单', html);
}
async function onDrawerClick(ev) {
  const t = ev.target.closest('button, [data-drawer-close], [data-plan-open-exports], [data-plan-refresh]');
  if (!t) return;
  if (t.hasAttribute('data-plan-open-exports')) { await call('open_exports'); toast('已打开导出目录（排期清单在 exports\\发布排期_日期.md）', 'ok', 3600); return; }
  if (t.hasAttribute('data-plan-refresh')) { await openPublishPlan(); return; }
}
async function onDrawerChange(ev) {
  const el = ev.target;
  if (!el.matches('[data-plan-time]')) return;
  const cid = Number(el.dataset.planTime);
  const res = await call('set_plan_time', cid, el.value || '');
  if (!res.ok) { toast(res.error || '保存时间失败', 'err'); return; }
  S.plan = res.page || S.plan;
  toast(`已更新计划发布时间：${el.value || '未设置'}`, 'ok');
  renderPlanDrawer();
  if (S.today) { S.today = await call('today'); if (S.page === 'today') renderKeepScroll(renderToday); }
}

/* ================= 设置 · 视觉生成预设 ================= */
const IMAGE_PROVIDERS = [
  ['openai', 'OpenAI 兼容（OpenAI / 聚合网关 / 硅基流动等）'],
  ['ark', '火山方舟 · 即梦 Seedream'],
  ['custom', '自定义（完全自定义路径与解析）']
];
const VIDEO_PROVIDERS = [
  ['ark', '火山方舟 · 即梦 Seedance'],
  ['kling', '可灵 Kling（AK/SK 或 API Key）'],
  ['minimax', '海螺 MiniMax Hailuo'],
  ['openai', 'OpenAI 视频（Sora / 兼容网关）'],
  ['custom', '自定义异步任务（JSON 模板，任意厂商）']
];
const VIS_PRESETS = {
  im: {
    openai: { base_url: 'https://api.openai.com/v1', model: 'gpt-image-1', path: '/images/generations' },
    ark: { base_url: 'https://ark.cn-beijing.volces.com/api/v3', model: 'doubao-seedream-3-0-t2i-250415', path: '/images/generations' },
    custom: { base_url: '', model: '', path: '' }
  },
  vd: {
    ark: { base_url: 'https://ark.cn-beijing.volces.com/api/v3', model: 'doubao-seedance-1-0-pro-250528' },
    kling: { base_url: 'https://api-beijing.klingai.com', model: 'kling-v1' },
    minimax: { base_url: 'https://api.minimax.chat', model: 'MiniMax-Hailuo-02' },
    openai: { base_url: 'https://api.openai.com/v1', model: 'sora-2' },
    custom: { base_url: '', model: '' }
  }
};
function provOptions(list, cur) {
  return list.map(([k, n]) => `<option value="${k}" ${k === cur ? 'selected' : ''}>${esc(n)}</option>`).join('');
}
function syncVisFields() {
  const vsel = document.getElementById('vd-provider');
  const prov = vsel ? vsel.value : '';
  $$('.vd-only').forEach((el) => { el.hidden = !(el.classList.contains('vd-' + prov)); });
  const tpl = document.getElementById('vd-tpl-wrap');
  if (tpl) tpl.hidden = prov !== 'custom';
}
function applyVisPreset(kind) {
  const sel = document.getElementById(kind + '-provider');
  if (!sel) return;
  const p = (VIS_PRESETS[kind] || {})[sel.value] || {};
  const set = (id, val) => { const el = document.getElementById(id); if (el && !el.value.trim()) el.value = val || ''; };
  const force = kind === 'vd' ? ['vd-endpoint', 'vd-poll'] : [];
  force.forEach((id) => { const el = document.getElementById(id); if (el) el.value = ''; });
  if (kind === 'im') {
    // 服务商切换直接套用推荐地址与模型（可再手改）
    const b = document.getElementById('im-base'), m = document.getElementById('im-model'), pt = document.getElementById('im-path');
    if (b) b.value = p.base_url || '';
    if (m) m.value = p.model || '';
    if (pt) pt.value = p.path || '';
  } else {
    const b = document.getElementById('vd-base'), m = document.getElementById('vd-model');
    if (b) b.value = p.base_url || '';
    if (m) m.value = p.model || '';
    if (sel.value !== 'kling') { const ak = document.getElementById('vd-ak'), sk = document.getElementById('vd-sk'); if (ak) ak.value = ''; if (sk) sk.value = ''; }
  }
  syncVisFields();
}

/* ================= 设置 ================= */
function renderSettings() {
  const st = S.settings;
  const cfg = st.config;
  const sys = st.system;
  const up = st.update || {};
  const im = (cfg.visual && cfg.visual.image) || {};
  const vd = (cfg.visual && cfg.visual.video) || {};
  const tts = cfg.tts || {};
  const visPolicy = (cfg.visual && cfg.visual.material_policy) || 'auto';
  const agcfg = cfg.ai_guard || {};
  const au = st.ai_usage || { used: {}, limits: {}, count: 0, recent: [] };
  const guardRows = [['llm', '大模型文案'], ['image', 'AI 配图'], ['video', 'AI 视频'], ['tts', '旁白配音']].map(([k, name]) => {
    const u = Number((au.used || {})[k] || 0);
    const lim = Number((au.limits || {})[k] != null ? au.limits[k] : (agcfg['daily_' + k] != null ? agcfg['daily_' + k] : 0));
    const pct = lim > 0 ? Math.min(100, Math.round((u / lim) * 100)) : (u > 0 ? 100 : 0);
    const cls = pct >= 100 ? 'full' : (pct >= 70 ? 'warn' : '');
    return `<div class="guard-row">
      <div class="guard-name">${name}</div>
      <div class="guard-bar"><i class="${cls}" style="width:${pct}%"></i></div>
      <div class="guard-num"><span>${u} /</span><input class="input small guard-in" type="number" min="0" max="1000" id="ag-${k}" value="${lim}" title="每日上限（次），0 表示禁止"></div>
    </div>`;
  }).join('');
  const guardRecent = (au.recent || []).slice(0, 8).map((r) => `<div class="guard-log"><span class="chip ${r.status === 'ok' ? 'chip-green' : 'chip-red'}">${r.status === 'ok' ? '成功' : '失败'}</span><b>${esc(r.kind_name || r.kind)}</b><span class="mini-muted">${esc(r.provider || '')}${r.model ? ' · ' + esc(r.model) : ''}${r.note ? ' · ' + esc(r.note) : ''}</span><span class="mini-muted" style="margin-left:auto">${esc(timePart(r.created_at))}</span></div>`).join('');
  setSub(`所有配置只存在本机 workspace/config.json · 不联网校验、不注册账号`);
  const engRows = (st.engines || []).map((e) => {
    const cls = e.ready ? 'ready' : (e.mode === '兜底' ? 'fallback' : '');
    const chipCls = e.mode === '开源' ? 'chip-green' : (e.mode === '兜底' ? 'chip-orange' : 'chip-gray');
    return `<div class="engine-row">
      <span class="engine-dot ${cls}"></span>
      <div class="engine-main">
        <div class="engine-name">${esc(e.name)} <span class="chip ${chipCls}" style="height:19px">${esc(e.mode)}</span>${e.repo ? `<span class="mini-muted" style="font-weight:400">${esc(e.repo)}</span>` : ''}</div>
        <div class="engine-note">${esc(e.note)}</div>
        <div class="engine-path">${esc(e.path)}</div>
      </div>
      <button class="btn btn-xs" data-engine-dir="${esc(e.key)}">打开目录</button>
    </div>`;
  }).join('');

  const upDot = up.status === 'available' || up.status === 'staged' ? 'fallback' : (up.status === 'error' ? 'fallback' : 'ready');
  const upLine = up.status === 'available'
    ? `发现新版本 v${esc(up.available)}${up.message ? ' · ' + esc(up.message) : ''}`
    : (up.message || '已是最新版本');

  const chips = [
    ...(st.redlines.public_prices || []).map((p) => `<span class="chip chip-blue">对外价 ${esc(p)}</span>`),
    `<span class="chip chip-orange">禁用词 ${st.redlines.forbidden_count} 条</span>`,
    `<span class="chip chip-navy">AI 标识必带</span>`,
    `<span class="chip chip-navy">素材须已授权 + 已脱敏</span>`,
    `<span class="chip chip-gray">不自动发布 / 不模拟登录</span>`
  ].join('');

  $('#view').innerHTML = `
    <div class="save-bar">
      <button class="btn btn-ghost" data-reset-settings>还原</button>
      <button class="btn btn-primary" data-save-settings>保存设置</button>
    </div>
    <div class="settings-grid">
      <section class="set-card">
        <div class="set-head">${I.gear}<span>应用与路径</span><span class="set-tag">v${esc(sys.current_version)}</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">应用名称</span><span style="font-weight:600">${esc(cfg.app_name || '创芯内容台')}</span></div>
          <div><div class="form-label" style="margin-bottom:4px">数据目录（拷走即迁移）</div><div class="path-line">${esc(sys.workspace)}</div></div>
          <div><div class="form-label" style="margin-bottom:4px">程序目录</div><div class="path-line">${esc(sys.app_root)}</div></div>
          <div class="action-row" style="margin:0">
            <button class="btn btn-sm" data-open-folder="workspace">${I.folder}<span>数据目录</span></button>
            <button class="btn btn-sm" data-open-folder="logs">日志</button>
            <button class="btn btn-sm" data-open-folder="exports">导出</button>
            <button class="btn btn-sm" data-open-folder="app_root">程序目录</button>
          </div>
          <div class="form-hint">运行环境：${esc(sys.os)} · Python ${esc(sys.python)}${sys.frozen ? ' · 打包版' : ' · 开发态'}</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.spark}<span>大模型（可选）</span><span class="set-tag">不填也能跑</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">启用 LLM 改写</span><label class="switch"><input type="checkbox" id="set-llm-enabled" ${cfg.llm.enabled ? 'checked' : ''}><span class="track"></span><span class="sw-label">选题与三平台文案由模型润色</span></label></div>
          <div class="form-row"><span class="form-label">API Base</span><input class="input mono" id="set-llm-base" value="${esc(cfg.llm.base_url || '')}" placeholder="https://api.deepseek.com/v1"></div>
          <div class="form-row"><span class="form-label">模型</span><input class="input" id="set-llm-model" value="${esc(cfg.llm.model || '')}" placeholder="deepseek-chat"></div>
          <div class="form-row"><span class="form-label">API Key</span><input class="input mono" id="set-llm-key" type="password" value="${esc(cfg.llm.api_key || '')}" placeholder="sk-…（只存本机）" autocomplete="off"></div>
          <div class="form-hint">不配置时走本地模板：文案、脚本、质检、渲染全部可用；配置后只增加「改写与推荐选题」，仍受同样的质检闸门约束。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.spark}<span>素材来源策略</span><span class="set-tag">本地素材 vs AI 生成</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">出片策略</span><select class="input" id="vis-policy">
            <option value="auto" ${visPolicy === 'auto' ? 'selected' : ''}>自动（推荐）：有本地素材优先切片，主题成片叠加 AI 视频 / 配图</option>
            <option value="local" ${visPolicy === 'local' ? 'selected' : ''}>只用本地素材：不调用 AI 生成（零成本、可离线出片）</option>
            <option value="ai" ${visPolicy === 'ai' ? 'selected' : ''}>优先 AI 生成：第 1 条也用 AI 视频开场 + 模板（需先启用下面任一）</option>
          </select></div>
          <div class="form-hint">选题池与今日发布页会实时显示每条「预计形态」。一键出片：今日发布 → 重跑流水线（或到点自动跑）。AI 生成失败自动回退本地素材与模板，不断供。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.spark}<span>AI 配图 · 图像生成（可选）</span><span class="set-tag">不填走本地模板</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">启用 AI 配图</span><label class="switch"><input type="checkbox" id="im-enabled" ${im.enabled ? 'checked' : ''}><span class="track"></span><span class="sw-label">每期封面先由图像模型生成底图，再叠加品牌版式与 AI 标识</span></label></div>
          <div class="form-row"><span class="form-label">服务商</span><select class="input" id="im-provider" data-vis-prov="im">${provOptions(IMAGE_PROVIDERS, im.provider || 'openai')}</select></div>
          <div class="form-row"><span class="form-label">API Base</span><input class="input mono" id="im-base" value="${esc(im.base_url || '')}" placeholder="https://api.openai.com/v1"></div>
          <div class="form-row"><span class="form-label">模型</span><input class="input" id="im-model" value="${esc(im.model || '')}" placeholder="gpt-image-1 / doubao-seedream…"></div>
          <div class="form-row"><span class="form-label">API Key</span><input class="input mono" id="im-key" type="password" value="${esc(im.api_key || '')}" placeholder="sk-…（只存本机）" autocomplete="off"></div>
          <div class="form-row"><span class="form-label">出图尺寸</span><input class="input small" id="im-size" value="${esc(im.size || '1024x1536')}" placeholder="1024x1536"></div>
          <details class="adv"><summary>高级：自定义路径 / 额外字段 / 返回解析</summary>
            <div class="form-row"><span class="form-label">接口路径</span><input class="input mono" id="im-path" value="${esc(im.path || '/images/generations')}" placeholder="/images/generations"></div>
            <div class="form-row"><span class="form-label">额外请求字段</span><input class="input mono" id="im-extra" value="${esc(im.extra_json || '')}" placeholder='{"quality":"high"}'></div>
            <div class="form-row"><span class="form-label">返回字段路径</span><input class="input mono" id="im-resp" value="${esc(im.response_path || '')}" placeholder="留空自动识别 b64_json / url"></div>
          </details>
          <div class="form-hint">不配置或调用失败时自动回退本地模板（4 套配色 × 4 种排版轮换）。切换服务商会套用推荐地址与模型；画面不出现文字，标题、logo、AI 标识仍由本地叠加。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.spark}<span>AI 视频 · 动态生成（可选）</span><span class="set-tag">主题成片 AI 开场</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">启用 AI 视频</span><label class="switch"><input type="checkbox" id="vd-enabled" ${vd.enabled ? 'checked' : ''}><span class="track"></span><span class="sw-label">主题成片先调用视频接口生成开场片段，再拼要点页；失败自动回退模板</span></label></div>
          <div class="form-row"><span class="form-label">服务商 / 协议</span><select class="input" id="vd-provider" data-vis-prov="vd">${provOptions(VIDEO_PROVIDERS, vd.provider || 'custom')}</select></div>
          <div class="form-row"><span class="form-label">API Base</span><input class="input mono" id="vd-base" value="${esc(vd.base_url || '')}" placeholder="https://ark.cn-beijing.volces.com/api/v3"></div>
          <div class="form-row"><span class="form-label">模型</span><input class="input" id="vd-model" value="${esc(vd.model || '')}" placeholder="doubao-seedance / kling-v1 / sora-2…"></div>
          <div class="form-row"><span class="form-label">API Key</span><input class="input mono" id="vd-key" type="password" value="${esc(vd.api_key || '')}" placeholder="sk-…（只存本机；可灵也可只填下方 AK/SK）" autocomplete="off"></div>
          <div class="form-row vd-only vd-kling"><span class="form-label">Access Key（可灵 AK）</span><input class="input mono" id="vd-ak" value="${esc(vd.access_key || '')}" placeholder="可灵开放平台 Access Key" autocomplete="off"></div>
          <div class="form-row vd-only vd-kling"><span class="form-label">Secret Key（可灵 SK）</span><input class="input mono" id="vd-sk" type="password" value="${esc(vd.secret_key || '')}" placeholder="可灵开放平台 Secret Key" autocomplete="off"></div>
          <div class="form-row vd-only vd-minimax"><span class="form-label">GroupId（海螺）</span><input class="input mono" id="vd-group" value="${esc(vd.group_id || '')}" placeholder="MiniMax 控制台的 GroupId"></div>
          <div class="form-row"><span class="form-label">时长 / 比例</span><span class="inline-pair"><input class="input small" type="number" min="3" max="10" id="vd-duration" value="${Number(vd.duration || 5)}"><span class="mini-muted">秒</span><input class="input small" id="vd-ratio" value="${esc(vd.ratio || '9:16')}" placeholder="9:16"></span></div>
          <details class="adv" ${vd.provider === 'custom' ? 'open' : ''}><summary>高级：自定义异步任务模板 / 解析路径（任意厂商都能接）</summary>
            <div class="form-row"><span class="form-label">提交地址</span><input class="input mono" id="vd-endpoint" value="${esc(vd.endpoint || '')}" placeholder="POST 完整 URL（自定义协议必填）"></div>
            <div class="form-row"><span class="form-label">查询地址模板</span><input class="input mono" id="vd-poll" value="${esc(vd.poll_endpoint || '')}" placeholder="GET 完整 URL，用 {task_id} 占位"></div>
            <div class="form-row" id="vd-tpl-wrap"><span class="form-label">请求 JSON 模板</span><input class="input mono" id="vd-tpl" value="${esc(vd.request_template || '')}" placeholder='{"model":"{model}","prompt":"{prompt}","duration":{duration}}'></div>
            <div class="form-row"><span class="form-label">任务 id 路径</span><input class="input mono" id="vd-tidpath" value="${esc(vd.task_id_path || 'id')}" placeholder="id / data.task_id"></div>
            <div class="form-row"><span class="form-label">状态字段路径</span><input class="input mono" id="vd-statuspath" value="${esc(vd.status_path || 'status')}" placeholder="status / data.task_status"></div>
            <div class="form-row"><span class="form-label">成功状态值</span><input class="input mono" id="vd-success" value="${esc(vd.success_values || 'succeeded,success,completed,done')}"></div>
            <div class="form-row"><span class="form-label">视频地址路径</span><input class="input mono" id="vd-urlpath" value="${esc(vd.video_url_path || 'video_url')}" placeholder="video_url / content.video_url / :content"></div>
            <div class="form-row"><span class="form-label">额外请求头</span><input class="input mono" id="vd-headers" value="${esc(vd.headers_json || '')}" placeholder='{"X-Api-Version":"1"}'></div>
            <div class="form-row"><span class="form-label">额外请求字段</span><input class="input mono" id="vd-extra" value="${esc(vd.extra_json || '')}" placeholder='{"resolution":"720p"}'></div>
            <div class="form-row"><span class="form-label">总超时</span><input class="input small" type="number" min="60" max="3600" id="vd-timeout" value="${Number(vd.timeout || 600)}"><span class="mini-muted">秒</span></div>
          </details>
          <div class="form-hint">预设已适配：火山方舟 Seedance/即梦、可灵、海螺、OpenAI Sora 兼容网关，以及模板化的任意异步任务。未配置/失败自动回退模板（成片仍有配乐与旁白）。AI 视频生成按秒计费，建议先用 5 秒试一条。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.spark}<span>旁白配音 TTS（可选）</span><span class="set-tag">不填仅配乐</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">启用旁白</span><label class="switch"><input type="checkbox" id="tts-enabled" ${tts.enabled ? 'checked' : ''}><span class="track"></span><span class="sw-label">把镜头脚本转成旁白并与配乐混合；时长不够会自动拉长页面停留</span></label></div>
          <div class="form-row"><span class="form-label">API Base</span><input class="input mono" id="tts-base" value="${esc(tts.base_url || 'https://api.openai.com/v1')}" placeholder="https://api.openai.com/v1（兼容 /audio/speech）"></div>
          <div class="form-row"><span class="form-label">模型 / 音色</span><span class="inline-pair"><input class="input" id="tts-model" value="${esc(tts.model || 'tts-1')}" placeholder="tts-1"><input class="input small" id="tts-voice" value="${esc(tts.voice || 'alloy')}" placeholder="alloy"></span></div>
          <div class="form-row"><span class="form-label">API Key</span><input class="input mono" id="tts-key" type="password" value="${esc(tts.api_key || '')}" placeholder="sk-…（只存本机）" autocomplete="off"></div>
          <div class="form-row"><span class="form-label">语速</span><input class="input small" type="number" step="0.1" min="0.5" max="2" id="tts-speed" value="${Number(tts.speed || 1)}"></div>
          <div class="form-hint">质检已硬校验音轨：所有成片必须有声音。主题成片 = 本地合成配乐（+启用后的旁白）；素材切片原片无音轨时自动补配乐。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.shield}<span>AI 成本护栏</span><span class="set-tag">今日已调用 ${Number(au.count || 0)} 次</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">启用护栏</span><label class="switch"><input type="checkbox" id="ag-enabled" ${agcfg.enabled !== false ? 'checked' : ''}><span class="track"></span><span class="sw-label">达到每日上限后自动跳过 AI，回退本地素材与模板（流水线不断供）</span></label></div>
          <div class="form-row"><span class="form-label">生成前确认</span><label class="switch"><input type="checkbox" id="ag-confirm" ${agcfg.confirm_before_run ? 'checked' : ''}><span class="track"></span><span class="sw-label">手动重跑流水线前先弹窗确认是否调用 AI（点取消则本次零费用出片）</span></label></div>
          <div class="guard-list">${guardRows}</div>
          <div class="form-hint">上限按「调用次数」计（视频按条、配图按张、旁白按句、大模型按次），填 0 表示禁止该类调用。今日失败 ${Number(au.failed_today || 0)} 次（失败不计入上限）；达到上限或未配 Key 时自动回退本地模板，不影响出片与质检。</div>
          ${guardRecent ? `<details class="adv"><summary>最近 AI 调用台账</summary>${guardRecent}</details>` : ''}
          <div class="action-row" style="margin:0">
            <button class="btn btn-sm" data-reset-ai-usage>${I.refresh}<span>清空今日调用计数</span></button>
          </div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.shield}<span>开源引擎接入</span><span class="set-tag">三件套 + FFmpeg</span></div>
        <div class="set-body">
          ${engRows}
          <div class="form-hint">麦田（只读采集）源码与 Node 运行时已随程序内置，下载解压即可用，无需配置；其余开源引擎放在 <code>engine/</code> 会自动探测，就绪后切换为开源引擎，未就绪时走内置兜底（同样出片、同样质检）。说明见 <code>docs/ENGINES.md</code>。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.refresh}<span>每日调度与桌面</span><span class="set-tag">内置调度，不依赖任务计划</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">每日自动运行</span><input class="input small" type="time" id="set-daily-time" value="${esc(cfg.schedule.daily_time || '06:30')}"><span class="form-hint">应用没开时，下次启动补跑</span></div>
          <div class="form-row"><span class="form-label">巡检间隔</span><input class="input small" type="number" min="5" max="240" id="set-poll" value="${Number(cfg.schedule.poll_minutes || 30)}"><span class="form-hint">分钟 / 次</span></div>
          <div class="form-row"><span class="form-label">开机自启</span><label class="switch"><input type="checkbox" id="set-autostart" ${sys.autostart ? 'checked' : ''}><span class="track"></span><span class="sw-label">写入当前用户启动项（无需管理员）</span></label></div>
          <div class="form-row"><span class="form-label">关闭窗口时</span><label class="switch"><input type="checkbox" id="set-tray" ${cfg.desktop.close_to_tray ? 'checked' : ''}><span class="track"></span><span class="sw-label">最小化到系统托盘，继续后台运行</span></label></div>
          <div class="form-row"><span class="form-label">桌面快捷方式</span><button class="btn btn-sm" data-create-shortcut>${I.download}<span>创建 / 修复桌面快捷方式</span></button><span class="form-hint">首次启动会自动创建；删了或换了安装目录可点这里重建</span></div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.up}<span>自动更新与分发</span><span class="set-tag">v${esc(sys.current_version)}</span></div>
        <div class="set-body">
          <div class="update-status"><span class="engine-dot ${upDot}"></span><div>${upLine}</div></div>
          ${(up.status === 'available' || up.status === 'staged') && up.notes ? `<div class="form-hint" style="white-space:pre-wrap;margin:-2px 0 8px">${esc(String(up.notes).slice(0, 500))}</div>` : ''}
          <div class="form-row"><span class="form-label">在线更新源</span><span class="chip chip-blue">GitHub Releases · ${esc(up.github_repo || 'manchuyi0319/chuangxin-content-studio')}</span><span class="form-hint">公开仓库免登录，自动发现新版本、下载校验后覆盖旧版并重启</span></div>
          <div class="form-row col"><span class="form-label">共享目录（可选，多机全自动）</span><input class="input mono" id="set-update-dir" value="${esc(cfg.update.source_dir || '')}" placeholder="例如 D:\\共享\\创芯内容台更新  或  \\\\NAS\\更新"></div>
          <div class="form-row"><span class="form-label">检查间隔</span><input class="input small" type="number" min="1" max="120" id="set-update-poll" value="${Number(cfg.update.poll_minutes || 5)}"><span class="form-hint">分钟 / 次</span></div>
          <div class="form-row"><span class="form-label">空闲自动应用</span><label class="switch"><input type="checkbox" id="set-update-auto" ${cfg.update.auto ? 'checked' : ''}><span class="track"></span><span class="sw-label">发现更新包并通过校验后自动覆盖旧版并重启</span></label></div>
          <div class="action-row" style="margin:0">
            <button class="btn btn-sm" data-check-update>${I.refresh}<span>立即检查更新</span></button>
            <button class="btn btn-sm" data-pick-update>${I.folder}<span>选择更新包…</span></button>
            <button class="btn btn-sm" data-open-inbox>收件箱</button>
            ${up.status === 'available' ? `<button class="btn btn-sm btn-primary" data-apply-update>下载并应用 v${esc(up.available)}</button>` : ''}
          </div>
          <div class="form-hint">默认自动检查 GitHub 最新正式版（约 100MB，后台下载、SHA-256 逐文件校验、空闲时自动覆盖并重启）；也可把 zip 放进收件箱 <code>workspace\\updates\\inbox</code> 或共享目录。只覆盖程序与引擎源码（app、core、engine、runtime、版本文件），<b>绝不动 workspace（你的数据与密钥）以及麦田的 config.json / 采集数据</b>；校验失败会拒绝，覆盖失败自动回滚。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.shield}<span>口径与红线</span><span class="set-tag">写死在闸门里，不可关闭</span></div>
        <div class="set-body">
          <div class="redline-chips">${chips}</div>
          <div class="form-hint">质检 7 项硬拦截：AI 标识 · 价格口径 · 禁用词/承诺 · 事实查库 · 素材授权与脱敏 · 近 30 天同质化 · 平台规格（含音轨校验）。未通过不会出现在「今日发布」，也没有跳过开关。</div>
        </div>
      </section>
    </div>`;
  syncVisFields();
}

/* ================= 事件 ---------------- */
async function onViewChange(ev) {
  const el = ev.target;
  if (el.matches('[data-vis-prov]')) {
    applyVisPreset(el.dataset.visProv);
    return;
  }
  if (el.matches('[data-chk]')) {
    const cid = Number(el.dataset.cid);
    const chk = checksOf(cid);
    chk[el.dataset.chk] = !!el.checked;
    saveChecks();
    updatePublishBtn(cid);
  }
}

async function onViewClick(ev) {
  const t = ev.target.closest('button, [data-adopt], [data-drop], [data-goto-today], [data-publish], [data-skip], [data-restore], [data-rerun]');
  if (!t) return;

  // 通用跳转 / 抽屉 / 批量
  if (t.hasAttribute('data-goto-datasource')) { nav('datasource'); return; }
  if (t.hasAttribute('data-goto-metrics')) { nav('metrics'); return; }
  if (t.hasAttribute('data-goto-settings')) { nav('settings'); return; }
  if (t.hasAttribute('data-clear-ds-out')) { S.dsLastOut = null; renderDatasource(); return; }
  if (t.dataset.detail) { openContentDetail(t.dataset.detail); return; }
  if (t.hasAttribute('data-pipe-logs')) { openPipeLogs(); return; }
  if (t.hasAttribute('data-export-day')) {
    const res = await call('export_day', S.today ? S.today.day : '');
    if (!res.ok) { toast(res.error || '导出失败', 'err'); return; }
    toast(`已导出 ${res.count} 条到 workspace\\exports\\${res.name}（已打开文件夹）`, 'ok', 4200);
    return;
  }
  if (t.hasAttribute('data-publish-plan')) { openPublishPlan(); return; }
  if (t.dataset.copyAll) {
    const cid = Number(t.dataset.copyAll);
    const plat = S.activeTab[cid] || 'douyin';
    const res = await call('copy_all', cid, plat);
    if (!res.ok) { toast(res.error || '复制失败', 'err'); return; }
    const chk = checksOf(cid); chk.copy = true; saveChecks(); updatePublishBtn(cid);
    t.classList.add('copied');
    toast(`已整套复制（${platName(plat)}）：标题 + 正文 + 话题 + 首评，共 ${res.chars || 0} 字，到发布页直接粘贴`, 'ok', 4200);
    return;
  }
  if (t.dataset.retry) {
    const cid = Number(t.dataset.retry);
    toast('正在重试这一条：重新渲染 + 质检…', 'ok');
    const res = await call('retry_content', cid);
    if (!res.ok) toast(res.error || '重试失败', 'err', 4600);
    else toast(`重试成功：质检 ${res.score}`, 'ok');
    S.today = await call('today'); renderKeepScroll(renderToday);
    return;
  }

  // 麦田数据源动作
  if (t.hasAttribute('data-mt-init')) {
    const force = t.textContent.includes('重写');
    if (force && !window.confirm('会覆盖现有麦田 config.json（旧文件备份为 .bak），继续？')) return;
    const res = await call('maitian_init', force);
    if (res.page) S.datasource = res.page;
    if (res.ok) { toast(res.message || '麦田配置已就绪', 'ok', 4200); if (S.page === 'datasource') renderDatasource(); }
    else toast(res.error || '初始化失败', 'err', 4600);
    return;
  }
  if (t.hasAttribute('data-mt-login')) {
    const res = await call('maitian_login', t.dataset.mtLogin || '');
    if (res.page) S.datasource = res.page;
    if (res.ok) {
      toast(res.message || '已打开专用浏览器登录页', 'ok', 4800);
      if (S.page === 'datasource') renderDatasource();
    } else toast(res.error || '打开登录页失败', 'warn', 5200);
    return;
  }
  if (t.hasAttribute('data-mt-doctor')) {
    toast('正在体检登录态（可能需要十几秒）…', 'ok');
    const res = await call('maitian_doctor', '');
    if (res.page) S.datasource = res.page;
    S.dsLastOut = { title: '体检输出', text: (res.output || res.error || '') || '（无输出）' };
    if (S.page === 'datasource') renderDatasource();
    toast(res.ok ? '体检完成，登录态已刷新' : '体检提示：' + String(res.error || '').replace(/\s+/g, ' ').slice(0, 90), res.ok ? 'ok' : 'warn', 4800);
    return;
  }
  if (t.hasAttribute('data-mt-collect')) {
    const res = await call('maitian_collect');
    if (!res.ok) { toast(res.error || '无法启动采集', 'warn'); return; }
    S.maitianJobRunning = true;
    toast('已开始只读采集：会打开专用浏览器读取各平台后台数据', 'ok', 4200);
    S.datasource = await call('data_sources_page');
    if (S.page === 'datasource') renderDatasource();
    return;
  }
  if (t.hasAttribute('data-mt-import')) {
    const res = await call('maitian_import');
    if (res.page) { S.datasource = res.page; S.metrics = res.metrics; }
    if (res.ok) { toast(res.note || '已同步麦田数据到看板', 'ok', 4400); if (S.page === 'datasource') renderDatasource(); }
    else toast(res.error || '尚未采集到麦田数据', 'warn', 4400);
    return;
  }
  if (t.dataset.mtDir) { const r = await call('maitian_open_dir', t.dataset.mtDir); if (!r.ok) toast(r.error || '目录不存在', 'err'); return; }

  // 发布台
  if (t.dataset.tab) { S.activeTab[Number(t.dataset.cid)] = t.dataset.tab; renderKeepScroll(renderToday); return; }
  if (t.dataset.qc) { const id = Number(t.dataset.qc); S.qcOpen[id] = !S.qcOpen[id]; renderKeepScroll(renderToday); return; }
  if (t.dataset.copy) {
    const cid = Number(t.dataset.cid); const plat = S.activeTab[cid] || 'douyin';
    await copyField(cid, plat, t.dataset.copy, t);
    const chk = checksOf(cid); chk.copy = true; saveChecks(); updatePublishBtn(cid);
    return;
  }
  if (t.dataset.dl) {
    const cid = Number(t.dataset.cid); const what = t.dataset.dl;
    const res = await call('export_download', cid, what);
    if (!res.ok) { toast(res.error || '导出失败', 'err'); return; }
    if (what === 'video') { const chk = checksOf(cid); chk.video = true; saveChecks(); updatePublishBtn(cid); }
    toast(`已导出到 workspace\\downloads\\${baseName(res.dir)}`, 'ok', 3600);
    return;
  }
  if (t.dataset.openPlat) {
    const cid = Number(t.dataset.cid); const plat = S.activeTab[cid] || 'douyin';
    await call('open_publish', plat);
    toast(`已用默认浏览器打开${platName(plat)}发布页`, 'ok');
    return;
  }
  if (t.dataset.openPack) { const r = await call('open_content_file', Number(t.dataset.openPack), 'pack'); if (!r.ok) toast(r.error || '打开失败', 'err'); return; }
  if (t.dataset.publish) {
    const cid = Number(t.dataset.publish);
    const res = await call('mark_published', cid);
    if (!res.ok) { toast(res.error || '操作失败', 'err'); return; }
    toast('已标记发布 ✓ 次日会自动回流数据', 'ok');
    S.today = await call('today'); renderKeepScroll(renderToday);
    return;
  }
  if (t.dataset.skip) {
    const res = await call('skip_content', Number(t.dataset.skip));
    if (!res.ok) { toast(res.error || '操作失败', 'err'); return; }
    toast('已跳过这条', 'ok');
    S.today = await call('today'); renderKeepScroll(renderToday);
    return;
  }
  if (t.dataset.restore) {
    const res = await call('restore_content', Number(t.dataset.restore));
    if (!res.ok) { toast(res.error || '操作失败', 'err'); return; }
    S.today = await call('today'); renderKeepScroll(renderToday);
    return;
  }
  if (t.hasAttribute('data-rerun')) { runPipeline(); return; }

  // 选题池
  if (t.dataset.regenTopics !== undefined && t.hasAttribute('data-regen-topics')) {
    const res = await call('regenerate_topics');
    if (!res.ok) { toast(res.error, 'err'); return; }
    S.topics = await call('topics_page'); renderTopics(); toast('已重新生成候选选题', 'ok');
    return;
  }
  if (t.dataset.adopt) { const res = await call('adopt_topic', Number(t.dataset.adopt)); if (!res.ok) { toast(res.error || '失败', 'err'); return; } S.topics = await call('topics_page'); renderTopics(); return; }
  if (t.dataset.drop) { const res = await call('drop_topic', Number(t.dataset.drop)); if (!res.ok) { toast(res.error || '失败', 'err'); return; } S.topics = await call('topics_page'); renderTopics(); return; }
  if (t.hasAttribute('data-goto-today')) { nav('today'); return; }

  // 素材库
  if (t.dataset.filter) { S.filter = t.dataset.filter; renderKeepScroll(renderMaterials); return; }
  if (t.dataset.matField) {
    const mid = Number(t.dataset.mid); const field = t.dataset.matField;
    const cur = (S.materials.items.find((x) => x.id === mid) || {})[field];
    const res = await call('update_material', mid, field, cur ? 0 : 1);
    if (!res.ok) { toast(res.error || '失败', 'err'); return; }
    S.materials = res.page; renderKeepScroll(renderMaterials);
    return;
  }
  if (t.hasAttribute('data-scan-materials')) {
    const res = await call('scan_materials');
    S.materials = res.page; renderKeepScroll(renderMaterials);
    toast(`扫描完成：新增 ${res.added || 0} 个素材（已存在跳过 ${res.skipped || 0}）`, 'ok');
    return;
  }
  if (t.hasAttribute('data-add-folder')) {
    const res = await call('add_material_folder');
    if (res.canceled) return;
    if (!res.ok) { toast(res.error || '添加失败', 'err'); return; }
    S.materials = res.page; renderKeepScroll(renderMaterials);
    toast(`已加入并扫描：新增 ${res.added || 0} 个素材`, 'ok');
    return;
  }
  if (t.dataset.openMat) { const r = await call('open_material', Number(t.dataset.openMat)); if (!r.ok) toast(r.error || '打开失败', 'err'); return; }

  // 数据复盘
  if (t.hasAttribute('data-import-csv')) {
    const res = await call('import_metrics');
    if (res.canceled) return;
    if (!res.ok) { toast(res.error || '导入失败', 'err'); return; }
    S.metrics = res.page;
    if (S.page === 'datasource') { S.datasource = await call('data_sources_page'); renderDatasource(); }
    else renderKeepScroll(renderMetrics);
    toast(`已导入 ${res.imported} 行数据（${res.file || ''}），跳过空行 ${res.skipped || 0}`, 'ok');
    return;
  }
  if (t.hasAttribute('data-template')) { const r = await call('download_template'); toast(`模板已生成：${r.path}（已打开所在文件夹）`, 'ok', 4200); return; }
  if (t.hasAttribute('data-maitian')) {
    const res = await call('collect_maitian');
    if (res.page) S.metrics = res.page;
    if (res.ok) { toast(res.note || '已从麦田同步数据到看板', 'ok', 4400); if (S.page === 'metrics') renderKeepScroll(renderMetrics); }
    else toast(res.error || '还没有麦田采集数据：先到「账号与数据源」采集一次', 'warn', 4600);
    return;
  }
  if (t.hasAttribute('data-weekly')) {
    const res = await call('generate_weekly');
    if (res.page) S.metrics = res.page;
    if (res.ok) { renderKeepScroll(renderMetrics); toast('周报已生成并保存到 workspace/exports/', 'ok'); }
    return;
  }
  if (t.hasAttribute('data-open-exports')) { await call('open_exports'); return; }

  // 设置
  if (t.hasAttribute('data-save-settings')) { await saveSettings(); return; }
  if (t.hasAttribute('data-reset-settings')) { S.settings = await call('settings_page'); renderKeepScroll(renderSettings); toast('已还原为当前生效配置', 'ok'); return; }
  if (t.hasAttribute('data-reset-ai-usage')) {
    if (!window.confirm('清空今日 AI 调用计数（只清计数，不影响已生成内容和设置），继续？')) return;
    const res = await call('reset_ai_usage');
    if (!res.ok) { toast(res.error || '操作失败', 'err'); return; }
    S.settings = res.page;
    if (S.boot) S.boot.ai_usage = S.settings.ai_usage;
    renderKeepScroll(renderSettings);
    toast('已清空今日调用计数', 'ok');
    return;
  }
  if (t.dataset.openFolder) { const r = await call('open_engine_folder', t.dataset.openFolder === 'workspace' ? 'workspace' : t.dataset.openFolder === 'logs' ? 'logs' : t.dataset.openFolder === 'exports' ? 'exports' : 'app_root'); if (!r.ok) toast(r.error || '打开失败', 'err'); return; }
  if (t.dataset.engineDir) { const r = await call('open_engine_folder', t.dataset.engineDir); if (!r.ok) toast(r.error || '目录不存在', 'err'); return; }
  if (t.hasAttribute('data-create-shortcut')) {
    const res = await call('create_shortcut');
    if (res.ok) {
      toast(`已创建桌面快捷方式${res.desktop ? '：' + res.desktop : ''}`, 'ok', 4200);
    } else {
      toast(res.error || '创建失败（开发态请先打包 dist）', 'err', 4200);
    }
    return;
  }
  if (t.hasAttribute('data-check-update')) {
    toast('正在检查更新…', 'ok', 1600);
    const res = await call('check_update', false);
    if (res.status === 'available') toast(`发现新版本 v${res.version}${res.notes ? '：' + String(res.notes).slice(0, 80) : ''}`, 'ok', 4200);
    else toast(res.message || '已是最新版本', res.ok ? 'ok' : 'err', 3600);
    S.settings = await call('settings_page'); renderKeepScroll(renderSettings);
    return;
  }
  if (t.hasAttribute('data-pick-update')) {
    const res = await call('pick_update_zip');
    if (res.canceled) return;
    if (!res.ok) { toast(res.error || '更新包无效', 'err', 4200); return; }
    toast(res.message || (res.applied ? '已交给更新器，程序将重启完成更新' : '更新包已校验并暂存'), 'ok', 4200);
    S.settings = await call('settings_page'); renderKeepScroll(renderSettings);
    return;
  }
  if (t.hasAttribute('data-open-inbox')) { const r = await call('open_inbox'); if (r && r.path) toast('收件箱：' + r.path, 'ok', 3600); return; }
  if (t.hasAttribute('data-apply-update')) {
    toast('正在下载并校验更新包，请稍候…', 'ok', 3000);
    const res = await call('check_update', true);
    if (res.applied) toast(res.message || '已交给更新器，程序即将重启', 'ok', 4000);
    else toast(res.message || res.error || '未应用', res.ok ? 'warn' : 'err', 4200);
    S.settings = await call('settings_page'); renderKeepScroll(renderSettings);
    return;
  }
}

async function saveSettings() {
  const val = (id) => { const el = document.getElementById(id); return el ? el.value.trim() : ''; };
  const chk = (id) => { const el = document.getElementById(id); return !!(el && el.checked); };
  const patch = {
    llm: {
      enabled: chk('set-llm-enabled'),
      base_url: val('set-llm-base'),
      model: val('set-llm-model'),
      api_key: val('set-llm-key')
    },
    visual: {
      material_policy: val('vis-policy') || 'auto',
      image: {
        enabled: chk('im-enabled'), provider: val('im-provider') || 'openai', base_url: val('im-base'), model: val('im-model'),
        api_key: val('im-key'), size: val('im-size') || '1024x1536', path: val('im-path') || '/images/generations',
        extra_json: val('im-extra'), response_path: val('im-resp')
      },
      video: {
        enabled: chk('vd-enabled'), provider: val('vd-provider') || 'custom', base_url: val('vd-base'), model: val('vd-model'),
        api_key: val('vd-key'), access_key: val('vd-ak'), secret_key: val('vd-sk'), group_id: val('vd-group'),
        duration: Number(val('vd-duration')) || 5, ratio: val('vd-ratio') || '9:16',
        endpoint: val('vd-endpoint'), poll_endpoint: val('vd-poll'), request_template: val('vd-tpl'),
        task_id_path: val('vd-tidpath') || 'id', status_path: val('vd-statuspath') || 'status',
        success_values: val('vd-success') || 'succeeded,success,completed,done', video_url_path: val('vd-urlpath') || 'video_url',
        headers_json: val('vd-headers'), extra_json: val('vd-extra'), timeout: Number(val('vd-timeout')) || 600
      }
    },
    tts: {
      enabled: chk('tts-enabled'), base_url: val('tts-base'), model: val('tts-model') || 'tts-1', voice: val('tts-voice') || 'alloy',
      api_key: val('tts-key'), speed: Number(val('tts-speed')) || 1
    },
    schedule: { daily_time: val('set-daily-time') || '06:30', poll_minutes: Number(val('set-poll')) || 30 },
    desktop: { autostart: chk('set-autostart'), close_to_tray: chk('set-tray') },
    update: {
      source_dir: val('set-update-dir'),
      poll_minutes: Number(val('set-update-poll')) || 5,
      auto: chk('set-update-auto')
    },
    ai_guard: {
      enabled: chk('ag-enabled'),
      confirm_before_run: chk('ag-confirm'),
      daily_llm: Math.max(0, Number(val('ag-llm')) || 0),
      daily_image: Math.max(0, Number(val('ag-image')) || 0),
      daily_video: Math.max(0, Number(val('ag-video')) || 0),
      daily_tts: Math.max(0, Number(val('ag-tts')) || 0)
    }
  };
  const res = await call('save_settings', patch);
  if (!res.ok) { toast(res.error || '保存失败', 'err'); return; }
  S.settings = res.page;
  if (S.boot) {
    S.boot.config_public = res.page.config;
    S.boot.ai_usage = res.page.ai_usage;
    if (S.boot.api_status && res.page.ai_usage) {
      S.boot.api_status.guard = { enabled: !!res.page.ai_usage.enabled, confirm_before_run: !!res.page.ai_usage.confirm_before_run, used: res.page.ai_usage.used };
    }
  }
  renderKeepScroll(renderSettings);
  toast('设置已保存', 'ok');
}

/* 启动 */
document.addEventListener('DOMContentLoaded', init);
