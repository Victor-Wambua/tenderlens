/* TenderLens prototype core: state, router, shell, helpers. Simulated — design prototype. */
(function () {
  const T = window.TL;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const clone = o => JSON.parse(JSON.stringify(o));
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const fmtDate = s => { if (!s) return '—'; const [y, m, d] = s.slice(0, 10).split('-'); return +d + ' ' + MON[+m - 1] + ' ' + y; };
  const money = n => n >= 1e9 ? (n / 1e9).toFixed(2) + 'bn' : n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : Number(n).toLocaleString('en-KE');
  const kesText = n => n == null ? 'Not published' : 'KES ' + money(n);
  const kes = n => n == null ? '<span class="notpub">Not published</span>' : '<span class="num">KES ' + money(n) + '</span>';
  const ent = id => T.ENTITIES.find(e => e.id === id);
  const sup = id => T.SUPPLIERS.find(s => s.id === id);
  const ten = id => T.TENDERS.find(t => t.id === id);
  const con = id => T.CONTRACTS.find(c => c.id === id);
  const curVal = c => c.value == null ? null : c.value + T.sum(c.variations.map(v => v.amount));
  const lsGet = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : v; } catch (e) { return d; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { } };

  const S = {
    user: null, view: 'normal', theme: lsGet('tl-theme', 'system'),
    saved: clone(T.SAVED), collections: clone(T.COLLECTIONS), tracked: new Set(), corrections: clone(T.CORRECTIONS), runs: clone(T.RUNS), users: clone(T.USERS), notifs: clone(T.NOTIFS), reports: clone(T.REPORTS), projects: clone(T.PROJECTS), exportsLog: [{ when: '2026-11-26 17:40', what: 'Saved search SS1 — 38 records', fmt: 'CSV', by: 'Amina Wafula' }], audit: clone(T.AUDIT)
  };
  const APP = { T, S, $, $$, esc, clone, fmtDate, money, kes, kesText, ent, sup, ten, con, curVal, MON };
  window.APP = APP;

  /* ---------- theme ---------- */
  function applyTheme() { const r = document.documentElement; if (S.theme === 'system') r.removeAttribute('data-theme'); else r.setAttribute('data-theme', S.theme); }
  APP.setTheme = t => { S.theme = t; lsSet('tl-theme', t); applyTheme(); const s = $('#p-theme'); if (s) s.value = t; };
  applyTheme();

  /* ---------- toast + dialog ---------- */
  APP.toast = msg => { const el = document.createElement('div'); el.className = 'toast'; el.textContent = msg; $('#toasts').appendChild(el); setTimeout(() => el.remove(), 4200); };
  APP.dialog = function ({ title, body, ok = 'Confirm', cancel = 'Cancel', validate, danger }) {
    return new Promise(res => {
      const dlg = $('#dlg');
      dlg.innerHTML = `<form method="dialog" novalidate><div class="dlg-h"><h2 id="dlg-t">${title}</h2></div><div class="dlg-b">${body}</div><div class="dlg-f">${cancel ? `<button class="btn" type="button" data-dlg="cancel">${cancel}</button>` : ''}<button class="btn ${danger ? 'danger' : 'primary'}" type="submit">${ok}</button></div></form>`;
      dlg.setAttribute('aria-labelledby', 'dlg-t');
      const f = $('form', dlg);
      let done = false; const close = v => { if (done) return; done = true; if (dlg.open) dlg.close(); res(v); };
      f.addEventListener('submit', e => { e.preventDefault(); const data = Object.fromEntries(new FormData(f)); if (validate && !validate(data, f)) return; close(data); });
      const c = $('[data-dlg=cancel]', dlg); if (c) c.addEventListener('click', () => close(null));
      dlg.addEventListener('close', () => close(null), { once: true });
      dlg.showModal();
      const first = f.querySelector('input:not([type=hidden]),select,textarea'); (first || f.querySelector('button[type=submit]')).focus();
    });
  };
  /* generic form validation. rules: {name:{required,email,min,msg}} ; returns bool */
  APP.validate = function (form, rules) {
    let first = null; const errs = [];
    Object.entries(rules).forEach(([name, r]) => {
      const el = form.elements[name]; if (!el) return;
      const f = el.closest('.field'); const v = (el.type === 'checkbox' ? (el.checked ? '1' : '') : (el.value || '')).trim();
      let msg = '';
      if (r.required && !v) msg = r.msg || 'This field is required.';
      else if (r.email && v && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)) msg = 'Enter an email address like name@example.org.';
      else if (r.min && v.length < r.min) msg = 'Use at least ' + r.min + ' characters.';
      else if (r.pattern && v && !r.pattern.test(v)) msg = r.msg || 'Check the format.';
      if (f) { f.classList.toggle('err', !!msg); const m = f.querySelector('.err-msg'); if (m) m.textContent = msg; el.setAttribute('aria-invalid', msg ? 'true' : 'false'); }
      if (msg) { errs.push([name, msg, el]); if (!first) first = el; }
    });
    const sum = form.querySelector('.err-sum');
    if (sum) { sum.hidden = !errs.length; sum.innerHTML = errs.length ? `<strong>${errs.length} ${errs.length === 1 ? 'problem' : 'problems'} to fix:</strong> ` + errs.map(e => `<a href="#" data-act="focus-field" data-f="${e[0]}">${esc(e[1])}</a>`).join(' · ') : ''; }
    if (first) first.focus();
    return !errs.length;
  };
  APP.field = (name, label, input, opt = {}) => `<div class="field"><label for="f-${name}">${label}${opt.req ? ' <span class="muted">(required)</span>' : ''}</label>${input.replace('<input', `<input id="f-${name}" name="${name}" aria-describedby="e-${name}${opt.hint ? ' h-' + name : ''}"`).replace('<select', `<select id="f-${name}" name="${name}" aria-describedby="e-${name}"`).replace('<textarea', `<textarea id="f-${name}" name="${name}" aria-describedby="e-${name}"`)}${opt.hint ? `<div class="hint" id="h-${name}">${opt.hint}</div>` : ''}<div class="err-msg" id="e-${name}" role="alert"></div></div>`;
  APP.download = (name, text, type) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: type || 'text/csv' })); a.download = name; document.body.appendChild(a); a.click(); a.remove(); };
  APP.csv = rows => rows.map(r => r.map(c => { const s = String(c == null ? '' : c); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; }).join(',')).join('\n');

  /* ---------- reusable fragments ---------- */
  APP.logo = (s = 30) => `<svg width="${s}" height="${s}" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><circle cx="13" cy="13" r="10" fill="var(--surface)" stroke="var(--primary)" stroke-width="3"/><path d="M8 10h10M8 13.5h10M8 17h6" stroke="var(--ink)" stroke-width="1.6" stroke-linecap="square"/><path d="M20.5 20.5 29 29" stroke="var(--primary)" stroke-width="4" stroke-linecap="square"/></svg>`;
  APP.chips = {
    official: t => `<span class="chip chip-official">${t || 'Official record'}</span>`,
    ind: t => `<span class="chip chip-ind">${t || 'Indicator'}</span>`,
    cit: t => `<span class="chip chip-cit">${t || 'Citizen observation — not an official finding'}</span>`,
    syn: t => `<span class="chip chip-syn">${t || 'Synthetic test data'}</span>`,
    plain: t => `<span class="chip chip-plain">${t}</span>`,
    ok: t => `<span class="chip chip-ok">${t}</span>`,
    bad: t => `<span class="chip chip-bad">${t}</span>`
  };
  APP.statusChip = t => { const d = T.diffDays(T.TODAY, t.closing); return t.status === 'Open' ? APP.chips.ok('Open') : t.status === 'Closing soon' ? APP.chips.bad(d <= 0 ? 'Closes today' : 'Closing in ' + d + ' day' + (d === 1 ? '' : 's')) : APP.chips.plain(t.status); };
  APP.coverage = (txt) => `<div class="cov" role="note"><strong>Coverage limitation.</strong> ${txt} <a href="#/sources">How coverage is measured</a></div>`;
  APP.coverageSyn = () => APP.coverage('Totals here are <strong>recorded</strong> contracts in a synthetic fixture only — not a national total. In the real product this banner states the number of entities reporting and the period.');
  APP.indNote = () => '<span class="ind-note">Indicator for further investigation — not an allegation</span>';
  APP.prov = (src, extra) => `<div class="prov"><span>Source</span><code>${esc(src.dataset)}</code><span>Ref</span><code>${esc(src.ref)}</code><span>Retrieved ${fmtDate(src.retrieved)}</span>${APP.chips.syn(src.cls)}${extra || ''}<a href="#/sources">About provenance</a></div>`;
  APP.confidence = c => { const n = { Low: 1, Medium: 2, High: 3 }[c]; return `<span class="conf" title="Confidence ${c}">Confidence: ${[1, 2, 3].map(i => `<i class="${i <= n ? 'on' : ''}"></i>`).join('')} ${c}</span>`; };
  APP.indCard = (ind, ctx) => {
    const def = T.INDICATOR_DEFS.find(d => d.id === ind.def);
    return `<article class="ind"><h3>${esc(def.name)} ${APP.chips.ind('Indicator')}</h3><p>${esc(ind.summary)}</p><div class="row small">${APP.confidence(ind.confidence)}<span class="muted">Computed ${fmtDate(ind.computed)}</span></div><p class="small"><strong>Why you see this:</strong> ${esc(def.rule)}</p><p class="small muted">${esc(def.caveat)}</p><div class="row small"><a href="#/indicator/${def.id}">Methodology</a>${ind.records.length ? '<span class="muted">Supporting records:</span>' + ind.records.map(r => r.indexOf('TL-C') === 0 ? `<a href="#/contract/${r}">${r}</a>` : r.indexOf('TL-T') === 0 ? `<a href="#/tender/${r}">${r}</a>` : `<code>${esc(r)}</code>`).join(' ') : ''}</div><div>${APP.indNote()}</div></article>`;
  };
  APP.skeleton = () => `<div role="status" aria-live="polite"><span class="sr-only">Loading…</span><div class="card"><div class="skel" style="width:40%"></div><div class="skel"></div><div class="skel" style="width:80%"></div><div class="skel"></div></div><div class="card" style="margin-top:12px"><div class="skel" style="width:30%"></div><div class="skel"></div><div class="skel" style="width:70%"></div></div></div>`;
  APP.emptyBox = (title, msg, cta) => `<div class="empty"><h2>${title}</h2><p class="muted">${msg}</p>${cta || ''}</div>`;
  APP.errorBox = () => `<div class="errbox" role="alert"><h2>We could not load this data</h2><p>The data service did not respond (simulated error, code TL-503). Nothing you entered was lost. Your last successful import is unchanged.</p><button class="btn" data-act="retry">Try again</button> <a class="btn" href="#/sources">Check data status</a></div>`;
  /* returns html for non-normal states, else null */
  APP.stateGate = (emptyTitle, emptyMsg, cta) => S.view === 'loading' ? APP.skeleton() : S.view === 'empty' ? APP.emptyBox(emptyTitle, emptyMsg, cta) : S.view === 'error' ? APP.errorBox() : null;

  /* ---------- routing ---------- */
  const routes = [];
  APP.route = (re, fn, opt) => routes.push({ re, fn, opt: opt || {} });
  APP.q = () => { const h = location.hash, i = h.indexOf('?'); return Object.fromEntries(new URLSearchParams(i >= 0 ? h.slice(i + 1) : '')); };
  APP.setQ = q => { const base = location.hash.split('?')[0]; const sp = new URLSearchParams(Object.entries(q).filter(([k, v]) => v !== '' && v != null)); history.replaceState(null, '', base + (sp.toString() ? '?' + sp : '')); };
  APP.go = h => { location.hash = h; };

  const PUB_NAV = [['#/tenders', 'Tenders'], ['#/contracts', 'Contracts'], ['#/suppliers', 'Suppliers'], ['#/entities', 'Entities'], ['#/analytics', 'Analytics'], ['#/map', 'Project map'], ['#/indicators', 'Indicators'], ['#/opportunities', 'Opportunities']];
  const WS_NAV = [['Work', [['#/w', 'Overview'], ['#/w/search', 'Advanced search'], ['#/w/compare', 'Compare'], ['#/w/saved', 'Saved searches'], ['#/w/collections', 'Evidence collections'], ['#/w/reports', 'Reports'], ['#/w/exports', 'Exports'], ['#/w/watchlist', 'Watchlist'], ['#/w/alerts', 'Alerts']]], ['Data', [['#/w/ingestion', 'Ingestion'], ['#/w/corrections', 'Corrections'], ['#/w/contributions', 'Field submissions']]], ['Admin', [['#/w/users', 'Users and roles'], ['#/w/audit', 'Audit log']]], ['Account', [['#/w/settings', 'Profile and security']]]];
  const ICON = { search: '<path d="M10 4a6 6 0 1 0 3.5 10.9l4.3 4.3 1.4-1.4-4.3-4.3A6 6 0 0 0 10 4z" fill="none" stroke="currentColor" stroke-width="2"/>', map: '<path d="M4 6l5-2 6 2 5-2v14l-5 2-6-2-5 2z M9 4v14 M15 6v14" fill="none" stroke="currentColor" stroke-width="2"/>', chart: '<path d="M4 20V10M10 20V4M16 20v-8M22 20H2" fill="none" stroke="currentColor" stroke-width="2.4"/>', bell: '<path d="M6 17V11a6 6 0 1 1 12 0v6l2 2H4z M10 21h4" fill="none" stroke="currentColor" stroke-width="2"/>', more: '<path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" stroke-width="2.2"/>', home: '<path d="M3 11l9-7 9 7v9H3z" fill="none" stroke="currentColor" stroke-width="2"/>', folder: '<path d="M3 6h7l2 2h9v11H3z" fill="none" stroke="currentColor" stroke-width="2"/>' };
  const ic = n => `<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true">${ICON[n]}</svg>`;
  const cur = (h, path) => (path === h.replace('#', '') || (h !== '#/' && h !== '#/w' && path.indexOf(h.replace('#', '') + '/') === 0) || (h === '#/w' && path === '/w')) ? ' aria-current="page"' : '';

  function shell(r, path, wsMode) {
    const pubLinks = PUB_NAV.map(([h, l]) => `<a href="${h}"${cur(h, path)}>${l}</a>`).join('');
    const tools = `<button class="btn sm hide-m" data-act="theme-toggle" aria-label="Toggle light or dark theme">Theme</button>` + (S.user ? `<a class="btn sm hide-m" href="#/w">Workspace</a><button class="btn sm" data-act="signout">Sign out</button>` : `<a class="btn sm" href="#/signin">Sign in</a><a class="btn sm primary hide-m" href="#/signup">Create account</a>`);
    const head = `<a class="skip" href="#view">Skip to content</a><div class="syn-banner" role="note">Synthetic demonstration data <span>— every entity, supplier, tender, contract and observation is fictional. Simulated — design prototype.</span></div>
    <header class="masthead"><div class="masthead-in"><button class="btn icon burger" data-act="more" aria-label="Open menu" aria-haspopup="dialog">${ic('more')}</button><a class="brand" href="#/">${APP.logo(32)}<span>TenderLens<small>Procurement intelligence</small></span></a><nav class="topnav" aria-label="Main">${pubLinks}</nav><div class="mast-tools">${tools}</div></div></header>`;
    let body;
    if (wsMode) {
      const adm = S.user && S.user.role === 'admin';
      const side = WS_NAV.filter(g => g[0] !== 'Admin' || adm || true).map(([g, items]) => `<h2>${g}</h2>` + items.map(([h, l]) => `<a href="${h}"${cur(h, path)}>${l}</a>`).join('')).join('');
      body = `<div class="ws"><nav class="side" aria-label="Workspace">${side}</nav><main id="view" class="ws-main" tabindex="-1">${r.html}</main></div>`;
    } else body = `<main id="view" tabindex="-1">${r.html}</main>`;
    const foot = `<footer class="footer"><div class="footer-in"><div><strong>TenderLens</strong><p>Independent public-procurement intelligence. Not affiliated with any government body. We never submit bids or represent businesses.</p></div><div><strong>Read this first</strong><p>Risk indicators are signals for further investigation, not allegations. <a href="#/indicators">Methodology</a> · <a href="#/about">Disclaimer and corrections</a></p></div><div><strong>Data</strong><p><a href="#/sources">Sources and coverage</a> · <a href="#/corrections">Report an error</a> · <a href="#/pricing">Plans (simulated)</a></p></div></div></footer>`;
    const nav = wsMode ? [['#/w', 'Overview', 'home'], ['#/w/search', 'Search', 'search'], ['#/w/collections', 'Evidence', 'folder'], ['#/w/alerts', 'Alerts', 'bell']] : [['#/tenders', 'Tenders', 'search'], ['#/map', 'Map', 'map'], ['#/analytics', 'Analytics', 'chart'], ['#/opportunities', 'Alerts', 'bell']];
    const bottom = `<nav class="bottomnav" aria-label="Primary">${nav.map(([h, l, i]) => `<a href="${h}"${cur(h, path)}>${ic(i)}<span>${l}</span></a>`).join('')}<button data-act="more" aria-haspopup="dialog">${ic('more')}<span>More</span></button></nav>`;
    return head + body + foot + bottom;
  }

  function render() {
    $$('.filters.open').forEach(x => x.classList.remove('open'));
    const raw = location.hash.replace(/^#/, '') || '/';
    const path = raw.split('?')[0];
    let match = null, params = null;
    for (const r of routes) { const m = path.match(r.re); if (m) { match = r; params = m.slice(1); break; } }
    const app = $('#app');
    if (!match) { app.innerHTML = shell({ html: `<div class="empty"><h1>Page not found</h1><p class="muted">This prototype has no screen at <code>${esc(path)}</code>.</p><a class="btn primary" href="#/">Go to home</a></div>` }, path, false); document.title = 'Not found — TenderLens'; return; }
    const ws = path.indexOf('/w') === 0;
    if (ws && !S.user) { location.replace('#/signin?next=' + encodeURIComponent(raw)); return; }
    let res;
    try { res = match.fn(...params); } catch (e) { console.error(e); res = { title: 'Error', html: APP.errorBox() }; }
    if (match.opt.admin && S.user && S.user.role !== 'admin') res = { title: 'Not permitted', html: `<div class="errbox" role="alert"><h1>You do not have access to this page</h1><p>Your role (<strong>${esc(S.user.role)}</strong>) cannot open ${esc(match.opt.admin)}. Ask a workspace admin to change your role. This attempt is recorded in the audit log (simulated).</p><a class="btn" href="#/w">Back to overview</a></div>` };
    app.innerHTML = shell(res, path, ws && !res.noShell);
    document.title = (res.title ? res.title + ' — ' : '') + 'TenderLens (synthetic demo)';
    if (res.after) res.after();
    const v = $('#view'); window.scrollTo(0, 0);
    const h1 = v && v.querySelector('h1'); if (h1 && APP.rendered) { h1.setAttribute('tabindex', '-1'); h1.focus({ preventScroll: true }); }
  }
  APP.render = render; APP.rendered = false;
  window.addEventListener('hashchange', render);

  /* ---------- global events ---------- */
  const acts = {};
  APP.act = (name, fn) => { acts[name] = fn; };
  document.addEventListener('click', e => {
    const el = e.target.closest('[data-act]'); if (!el) return;
    const fn = acts[el.dataset.act]; if (fn) { if (el.tagName === 'A' && el.getAttribute('href') === '#') e.preventDefault(); fn(el, e); }
  });
  document.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('g[data-act],[role=button][data-act]')) { e.preventDefault(); e.target.dispatchEvent(new MouseEvent('click', { bubbles: true })); } });
  APP.act('retry', () => { S.view = 'normal'; $('#p-state').value = 'normal'; render(); APP.toast('Data reloaded (simulated).'); });
  APP.act('theme-toggle', () => { const dark = document.documentElement.getAttribute('data-theme') === 'dark' || (S.theme === 'system' && matchMedia('(prefers-color-scheme: dark)').matches); APP.setTheme(dark ? 'light' : 'dark'); });
  APP.act('signout', () => { S.user = null; $('#p-role').value = 'out'; APP.toast('Signed out.'); location.hash = '#/'; render(); });
  APP.act('focus-field', (el) => { const f = document.getElementById('f-' + el.dataset.f); if (f) f.focus(); });
  APP.act('chart-toggle', el => { const id = el.dataset.target, on = el.getAttribute('aria-pressed') !== 'true'; el.setAttribute('aria-pressed', on); el.textContent = on ? 'View as chart' : 'View as table'; $('#' + id + '-chart').hidden = on; $('#' + id + '-table').hidden = !on; });
  APP.act('tab', el => { const wrap = el.closest('[data-tabs]'); $$('[role=tab]', wrap).forEach(b => b.setAttribute('aria-selected', b === el)); $$('.tabpanel', wrap).forEach(p => p.hidden = p.id !== el.dataset.p); });
  APP.act('more', () => {
    const ws = location.hash.indexOf('#/w') === 0;
    const links = (ws ? WS_NAV.flatMap(g => g[1]) : PUB_NAV.concat([['#/sources', 'Sources and coverage'], ['#/pricing', 'Plans'], ['#/corrections', 'Report an error'], ['#/about', 'Disclaimer']].concat(S.user ? [['#/w', 'Workspace']] : [['#/signup', 'Create account']])));
    const dlg = $('#dlg'); dlg.innerHTML = `<div class="dlg-h"><h2 id="dlg-t">Menu</h2></div><div class="dlg-b"><nav aria-label="All pages" class="stack">${links.map(([h, l]) => `<div><a href="${h}" data-act="close-dlg" style="display:block;padding:10px 0;font-weight:600">${l}</a></div>`).join('')}</nav></div><div class="dlg-f"><button class="btn" data-act="theme-toggle">Switch light / dark</button><button class="btn" data-act="close-dlg">Close</button></div>`; dlg.setAttribute('aria-labelledby', 'dlg-t'); dlg.showModal();
  });
  APP.act('close-dlg', () => { const d = $('#dlg'); if (d.open) d.close(); });

  /* prototype control panel */
  document.addEventListener('DOMContentLoaded', () => {
    $('#p-toggle').addEventListener('click', () => { const p = $('#p-panel'); p.hidden = !p.hidden; $('#p-toggle').setAttribute('aria-expanded', !p.hidden); });
    $('#p-theme').value = S.theme;
    $('#p-theme').addEventListener('change', e => APP.setTheme(e.target.value));
    $('#p-state').addEventListener('change', e => { S.view = e.target.value; render(); });
    $('#p-role').addEventListener('change', e => { const v = e.target.value; S.user = v === 'out' ? null : { name: v === 'admin' ? 'Faith Chebet (demo)' : 'Amina Wafula (demo)', email: v + '@example.test', role: v }; render(); });
    $('#p-reset').addEventListener('click', () => { try { localStorage.clear(); } catch (e) { } location.hash = '#/'; location.reload(); });
    render(); APP.rendered = true;
  });
})();
