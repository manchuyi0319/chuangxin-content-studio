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
  gear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.4-2.3 1a7 7 0 0 0-2-1.2L14.2 3H9.8l-.4 2.7a7 7 0 0 0-2 1.2l-2.3-1-2 3.4 2 1.5a7 7 0 0 0 0 2.4l-2 1.5 2 3.4 2.3-1a7 7 0 0 0 2 1.2l.4 2.7h4.4l.4-2.7a7 7 0 0 0 2-1.2l2.3 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2z"/></svg>'
};

const NAV_TITLES = { today: '今日发布', calendar: '内容日历', topics: '选题池', materials: '素材库', metrics: '数据复盘', settings: '设置' };
const TYPE_NAMES = { clip: '真实素材切片', theme: '主题成片', card: '小红书图文卡' };
const TYPE_SHORT = { clip: '切片', theme: '主题成片', card: '图文卡' };
const TYPE_CHIP = { clip: 'chip-orange', theme: 'chip-blue', card: 'chip-purple' };

const S = {
  boot: null, page: 'today',
  today: null, calendar: null, topics: null, materials: null, metrics: null, settings: null,
  filter: 'all', activeTab: {}, qcOpen: {}, checks: {}, copied: {},
  pipeline: { running: false, steps: [], percent: 0, message: '' },
  wasRunning: false, pipeHideTimer: null, booted: false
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
    const fallback = ['autoclip', 'mpt', 'maitian'].filter((k) => modes[k] && !modes[k].ready).length;
    const st = $('#side-status');
    if (fallback === 0) { st.querySelector('.dot').className = 'dot'; setSideStatus('开源引擎全部就绪'); }
    else { st.querySelector('.dot').className = 'dot warn'; setSideStatus(`引擎 ${3 - fallback}/3 就绪 · 兜底运行`); }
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
  $('#btn-update').addEventListener('click', async () => {
    const res = await call('check_update', false);
    if (res.status === 'available') toast(`发现新版本 v${res.version}：${res.notes || '可在「设置 → 自动更新」查看'}`, 'ok', 4200);
    else toast(res.message || '已是最新版本', res.ok ? 'ok' : 'err');
  });
  $('#view').addEventListener('click', onViewClick);
  $('#view').addEventListener('change', onViewChange);
}

async function runPipeline() {
  if (S.pipeline.running) { toast('流水线正在运行中', 'warn'); return; }
  const res = await call('run_pipeline', true);
  if (!res.ok) { toast(res.error || '启动失败', 'err'); return; }
  toast('流水线已启动：选题 → 脚本 → 渲染 → 质检', 'ok');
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
    actions = `<div class="pub-actions">
        ${dlBtn}
        <button class="btn btn-sm" data-dl="cover" data-cid="${c.id}">${I.download}<span>导出封面</span></button>
        <button class="btn btn-sm" data-open-plat="${plat}" data-cid="${c.id}">${I.external}<span>打开${esc(meta.name)}发布页</span></button>
        <button class="btn btn-sm" data-open-pack="${c.id}">${I.doc}<span>打开发布包</span></button>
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
          ? `<button class="btn btn-sm btn-soft" data-rerun>${I.refresh}<span>重跑流水线</span></button>`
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
          <span>来源：${esc(t.source || '选题库')}</span>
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
  setSub('发布后次日 06:30 自动回流；也可手动导入 CSV 或调用麦田只读采集');
  const kpis = [
    ['今日待发', s.today_ready, 'blue', '条'], ['今日已发', s.today_published, 'green', '条'],
    ['近 7 天已发', s.week_published, 'blue', '条'], ['总播放', s.plays, 'orange', ''],
    ['线索数', s.leads, 'green', '']
  ].map(([l, n, cls, unit]) => `<div class="kpi"><div class="kpi-label">${l}</div><div class="kpi-num ${cls}">${Number(n || 0).toLocaleString()}${unit ? `<span style="font-size:13px;font-weight:500;color:var(--muted);margin-left:3px">${unit}</span>` : ''}</div><div class="kpi-sub">${s.has_data ? '数据来自本地 ops.sqlite' : (l === '总播放' || l === '线索数' ? '暂无数据，发布后导入' : '实时统计')}</div></div>`).join('');

  const rows = (m.rows || []).map((r) => `<tr>
    <td><div class="mat-name" style="max-width:420px">${esc(r.title || '—')}</div><div class="mat-file">c${String(r.id).padStart(4, '0')} · ${esc(TYPE_SHORT[r.type] || '内容')} · ${esc(r.biz || '')}</div></td>
    <td class="mini-muted">${esc(r.day)}</td>
    <td>${statusChip(r.status)}</td>
    <td class="num-cell ${r.plays ? '' : 'zero'}">${Number(r.plays || 0).toLocaleString()}</td>
    <td class="num-cell ${r.likes ? '' : 'zero'}">${Number(r.likes || 0).toLocaleString()}</td>
    <td class="num-cell ${r.comments ? '' : 'zero'}">${Number(r.comments || 0).toLocaleString()}</td>
    <td class="num-cell ${r.leads ? '' : 'zero'}">${Number(r.leads || 0).toLocaleString()}</td>
  </tr>`).join('');

  const report = m.has_report
    ? `<div class="report-box"><div class="report-head"><span>周报预览</span><span class="mini-muted">已存到 workspace/exports/周报_日期.md</span></div><pre class="report-body">${esc(m.report)}</pre></div>`
    : `<div class="report-box"><div class="report-head"><span>周报</span></div><div class="report-placeholder">还没有周报。每周一 09:00 自动生成，也可以现在点「生成周报」。</div></div>`;

  $('#view').innerHTML = `
    <div class="kpi-grid">${kpis}</div>
    <div class="action-row">
      <button class="btn btn-sm btn-primary" data-import-csv>${I.up}<span>导入数据 CSV</span></button>
      <button class="btn btn-sm" data-template>${I.doc}<span>下载 CSV 模板</span></button>
      <button class="btn btn-sm" data-maitian>${I.refresh}<span>从麦田采集（只读）</span></button>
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

/* ================= 设置 ================= */
function renderSettings() {
  const st = S.settings;
  const cfg = st.config;
  const sys = st.system;
  const up = st.update || {};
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
        <div class="set-head">${I.spark}<span>AI 视觉生成（可选）</span><span class="set-tag">不填用本地模板</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">启用 AI 配图</span><label class="switch"><input type="checkbox" id="set-vis-enabled" ${cfg.visual && cfg.visual.enabled ? 'checked' : ''}><span class="track"></span><span class="sw-label">每期封面由图像模型生成底图，再叠加品牌版式与 AI 标识</span></label></div>
          <div class="form-row"><span class="form-label">API Base</span><input class="input mono" id="set-vis-base" value="${esc((cfg.visual && cfg.visual.base_url) || '')}" placeholder="https://api.openai.com/v1（兼容 /images/generations）"></div>
          <div class="form-row"><span class="form-label">模型</span><input class="input" id="set-vis-model" value="${esc((cfg.visual && cfg.visual.model) || '')}" placeholder="gpt-image-1 / doubao-seedream / wanx…"></div>
          <div class="form-row"><span class="form-label">API Key</span><input class="input mono" id="set-vis-key" type="password" value="${esc((cfg.visual && cfg.visual.api_key) || '')}" placeholder="sk-…（只存本机）" autocomplete="off"></div>
          <div class="form-row"><span class="form-label">出图尺寸</span><input class="input small" id="set-vis-size" value="${esc((cfg.visual && cfg.visual.size) || '1024x1536')}" placeholder="1024x1536"></div>
          <div class="form-hint">不配置或调用失败时自动回退到本地模板（4 套配色 × 4 种排版轮换）。开启后每期多一次生图调用，按所选服务商计费；画面不出现文字，标题、logo、AI 标识仍由本地叠加。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.shield}<span>开源引擎接入</span><span class="set-tag">三件套 + FFmpeg</span></div>
        <div class="set-body">
          ${engRows}
          <div class="form-hint">引擎已克隆到 <code>engine/</code> 并自动探测。依赖装好后自动切换为开源引擎；未就绪时走内置兜底（同样出片、同样质检）。安装步骤见 <code>docs/ENGINES.md</code>。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.refresh}<span>每日调度与桌面</span><span class="set-tag">内置调度，不依赖任务计划</span></div>
        <div class="set-body">
          <div class="form-row"><span class="form-label">每日自动运行</span><input class="input small" type="time" id="set-daily-time" value="${esc(cfg.schedule.daily_time || '06:30')}"><span class="form-hint">应用没开时，下次启动补跑</span></div>
          <div class="form-row"><span class="form-label">巡检间隔</span><input class="input small" type="number" min="5" max="240" id="set-poll" value="${Number(cfg.schedule.poll_minutes || 30)}"><span class="form-hint">分钟 / 次</span></div>
          <div class="form-row"><span class="form-label">开机自启</span><label class="switch"><input type="checkbox" id="set-autostart" ${sys.autostart ? 'checked' : ''}><span class="track"></span><span class="sw-label">写入当前用户启动项（无需管理员）</span></label></div>
          <div class="form-row"><span class="form-label">关闭窗口时</span><label class="switch"><input type="checkbox" id="set-tray" ${cfg.desktop.close_to_tray ? 'checked' : ''}><span class="track"></span><span class="sw-label">最小化到系统托盘，继续后台运行</span></label></div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.up}<span>自动更新与分发</span><span class="set-tag">v${esc(sys.current_version)}</span></div>
        <div class="set-body">
          <div class="update-status"><span class="engine-dot ${upDot}"></span><div>${upLine}</div></div>
          <div class="form-row col"><span class="form-label">共享目录（可选，多机全自动）</span><input class="input mono" id="set-update-dir" value="${esc(cfg.update.source_dir || '')}" placeholder="例如 D:\\共享\\创芯内容台更新  或  \\\\NAS\\更新"></div>
          <div class="form-row"><span class="form-label">检查间隔</span><input class="input small" type="number" min="1" max="120" id="set-update-poll" value="${Number(cfg.update.poll_minutes || 5)}"><span class="form-hint">分钟 / 次</span></div>
          <div class="form-row"><span class="form-label">空闲自动应用</span><label class="switch"><input type="checkbox" id="set-update-auto" ${cfg.update.auto ? 'checked' : ''}><span class="track"></span><span class="sw-label">发现更新包并通过校验后自动覆盖旧版并重启</span></label></div>
          <div class="action-row" style="margin:0">
            <button class="btn btn-sm" data-check-update>${I.refresh}<span>立即检查更新</span></button>
            <button class="btn btn-sm" data-pick-update>${I.folder}<span>选择更新包…</span></button>
            <button class="btn btn-sm" data-open-inbox>收件箱</button>
            ${up.status === 'available' ? `<button class="btn btn-sm btn-primary" data-apply-update>应用 v${esc(up.available)}</button>` : ''}
          </div>
          <div class="form-hint">把更新 zip 放进收件箱 <code>workspace\\updates\\inbox</code>，或从「选择更新包」导入；只覆盖 app、core、程序与版本文件，<b>绝不动 workspace 与 engine</b>；校验失败会拒绝，覆盖失败自动回滚。</div>
        </div>
      </section>

      <section class="set-card">
        <div class="set-head">${I.shield}<span>口径与红线</span><span class="set-tag">写死在闸门里，不可关闭</span></div>
        <div class="set-body">
          <div class="redline-chips">${chips}</div>
          <div class="form-hint">质检 7 项硬拦截：AI 标识 · 价格口径 · 禁用词/承诺 · 事实查库 · 素材授权与脱敏 · 近 30 天同质化 · 平台规格。未通过不会出现在「今日发布」，也没有跳过开关。</div>
        </div>
      </section>
    </div>`;
}

/* ================= 事件 ---------------- */
async function onViewChange(ev) {
  const el = ev.target;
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
    S.metrics = res.page; renderKeepScroll(renderMetrics);
    toast(`已导入 ${res.imported} 行数据（${res.file || ''}），跳过空行 ${res.skipped || 0}`, 'ok');
    return;
  }
  if (t.hasAttribute('data-template')) { const r = await call('download_template'); toast(`模板已生成：${r.path}（已打开所在文件夹）`, 'ok', 4200); return; }
  if (t.hasAttribute('data-maitian')) {
    const res = await call('collect_maitian');
    if (res.page) S.metrics = res.page;
    if (res.ok) { toast(res.note || '麦田采集完成', 'ok', 4200); if (S.page === 'metrics') renderKeepScroll(renderMetrics); }
    else toast(res.error || '麦田未就绪（需先在 engine/maitian 初始化 config.json）', 'warn', 4600);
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
  if (t.dataset.openFolder) { const r = await call('open_engine_folder', t.dataset.openFolder === 'workspace' ? 'workspace' : t.dataset.openFolder === 'logs' ? 'logs' : t.dataset.openFolder === 'exports' ? 'exports' : 'app_root'); if (!r.ok) toast(r.error || '打开失败', 'err'); return; }
  if (t.dataset.engineDir) { const r = await call('open_engine_folder', t.dataset.engineDir); if (!r.ok) toast(r.error || '目录不存在', 'err'); return; }
  if (t.hasAttribute('data-check-update')) {
    const res = await call('check_update', false);
    toast(res.status === 'available' ? `发现新版本 v${res.version}` : (res.message || '已是最新版本'), 'ok');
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
      enabled: chk('set-vis-enabled'),
      base_url: val('set-vis-base'),
      model: val('set-vis-model'),
      api_key: val('set-vis-key'),
      size: val('set-vis-size') || '1024x1536'
    },
    schedule: { daily_time: val('set-daily-time') || '06:30', poll_minutes: Number(val('set-poll')) || 30 },
    desktop: { autostart: chk('set-autostart'), close_to_tray: chk('set-tray') },
    update: {
      source_dir: val('set-update-dir'),
      poll_minutes: Number(val('set-update-poll')) || 5,
      auto: chk('set-update-auto')
    }
  };
  const res = await call('save_settings', patch);
  if (!res.ok) { toast(res.error || '保存失败', 'err'); return; }
  S.settings = res.page;
  renderKeepScroll(renderSettings);
  toast('设置已保存', 'ok');
}

/* 启动 */
document.addEventListener('DOMContentLoaded', init);
