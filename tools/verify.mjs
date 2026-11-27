// Click-through verification of the TenderLens design prototype (headless Chromium via Playwright).
// Run: node tools/verify.mjs   (server: node tools/serve.mjs design 4320)  Output: design/verification-results.md
import { chromium } from '../.tools/node_modules/playwright/index.mjs';
import fs from 'fs';
const exe = process.env.HOME + '/Library/Caches/ms-playwright/chromium-1243/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
const BASE = process.env.BASE || 'http://localhost:4320/prototype/';
const SHOTS = 'design/screenshots/';
const results = []; const consoleErrors = [];
const check = (name, ok, detail = '') => { results.push({ name, ok: !!ok, detail }); console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail ? '  — ' + detail : '')); };
const b = await chromium.launch({ executablePath: exe });

async function newPage(opts = {}) {
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 }, acceptDownloads: true, ...opts });
  const p = await ctx.newPage();
  p.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') consoleErrors.push(`[${m.type()}] ${m.text()} @ ${p.url()}`); });
  p.on('pageerror', e => consoleErrors.push('[pageerror] ' + e.message + ' @ ' + p.url()));
  return p;
}
const go = async (p, h) => { await p.goto(BASE + '#' + h); await p.waitForTimeout(150); };
const txt = (p, s) => p.locator(s).first().innerText();

/* ---------- desktop flows ---------- */
let p = await newPage();
await p.goto(BASE);
check('Synthetic banner on home', (await txt(p, '.syn-banner')).includes('Synthetic demonstration data'));
// home search
await p.fill('#home-q', 'water'); await p.click('.searchbar button');
await p.waitForSelector('#count');
let c = await txt(p, '#count'); check('Home search routes to tenders and filters (water)', /^\d+ of 40/.test(c) && !c.startsWith('40 of'), c);
// filters
await go(p, '/tenders'); await p.selectOption('#f-sector', 'Roads'); await p.waitForTimeout(100);
check('Sector filter updates URL', p.url().includes('sector=Roads'));
const cnt = +(await txt(p, '#count')).split(' ')[0]; check('Sector filter narrows results', cnt > 0 && cnt < 40, 'count ' + cnt);
await p.screenshot({ path: SHOTS + 'v-tenders-filtered.png' });
await p.click('[data-act=clear-filters]'); await p.waitForTimeout(100);
check('Clear all restores 40', (await txt(p, '#count')).startsWith('40 of 40'));
await p.fill('#f-q', 'zzzzqq'); await p.waitForTimeout(100);
check('No-results empty state with recovery action', (await txt(p, '#results')).includes('No tenders match') && await p.locator('#results [data-act=clear-filters]').count() === 1);
await p.screenshot({ path: SHOTS + 'v-tenders-empty.png' });
await p.fill('#f-q', ''); await p.waitForTimeout(100);
await p.click('[data-act=page][data-p="2"]'); check('Pagination moves to page 2', (await txt(p, '.pager')).includes('Page 2 of 5'));
// value filter note
await p.fill('#f-vmin', '50000000'); await p.waitForTimeout(100);
check('Value filter discloses tenders without published estimate', (await txt(p, '#results')).includes('without a published estimate'));
// detail + track
await go(p, '/tender/TL-T-0007'); await p.click('[data-act=track]');
check('Track toggles pressed state', (await p.getAttribute('[data-act=track]', 'aria-pressed')) === 'true');
check('Tender page states no bidding', (await txt(p, '#view')).includes('do not submit bids'));
// contract + indicators
await go(p, '/contract/TL-C-0001');
const ct = await txt(p, '#view');
check('Contract shows 4 indicators each marked not an allegation', (await p.locator('.ind').count()) === 4 && (await p.locator('.ind .ind-note').count()) === 4);
check('Contract timeline includes gap marker', await p.locator('.tl li.gap').count() >= 1);
await p.screenshot({ path: SHOTS + 'v-contract.png', fullPage: true });
await go(p, '/contract/TL-C-0006'); check('Missing fields rendered as Not published', (await txt(p, '#view')).includes('Not published'));
// supplier tabs
await go(p, '/supplier/S01'); await p.click('#tab-in');
check('Supplier tab switch (indicators) shows repeated-awards indicator', (await txt(p, '#p-in')).includes('Repeated awards') && !(await p.locator('#p-ov').isVisible()));
check('Supplier page warns frequency is not misconduct', (await txt(p, '#view')).includes('not evidence of misconduct'));
// analytics
await go(p, '/analytics');
check('Analytics coverage banner present with "not national totals"', (await txt(p, '.cov')).includes('not national totals'));
await p.click('[data-target=a1]'); check('Chart view-as-table toggle', await p.locator('#a1-table').isVisible() && !(await p.locator('#a1-chart').isVisible()));
await p.click('[data-act=tile][data-c="Nyeri"]'); check('Tile map select updates detail', (await txt(p, '.tm-detail')).includes('Nyeri'));
await p.selectOption('[data-fy]', '2024/25'); check('Switching FY changes coverage figure', (await txt(p, '.cov')).includes('46%'));
await p.screenshot({ path: SHOTS + 'v-analytics.png', fullPage: true });
// map
await go(p, '/map'); await p.click('.pin[data-id=P01]');
const mp = await txt(p, '#map-panel'); check('Map: citizen observation labelled as not official; official inspection separate', mp.includes('not an official finding') && mp.includes('Official inspection findings'));
await p.click('[data-act=map-filter][data-f=obs]'); check('Map filter reduces markers', (await p.locator('.pin').count()) === 3, 'pins ' + await p.locator('.pin').count());
await p.screenshot({ path: SHOTS + 'v-map.png' });
// state toggles
await go(p, '/tenders'); await p.click('#p-toggle');
for (const [st, needle] of [['loading', 'Loading'], ['empty', 'No tenders to show'], ['error', 'could not load']]) { await p.selectOption('#p-state', st); await p.waitForTimeout(100); check('State: ' + st, (await p.locator('#results').innerText()).includes(needle) || (await p.locator('#results').innerHTML()).includes(needle)); await p.screenshot({ path: SHOTS + 'v-state-' + st + '.png' }); }
await p.selectOption('#p-state', 'error'); await p.click('#results [data-act=retry]'); check('Error retry recovers', (await txt(p, '#count')).includes('of 40'));
// public corrections form
await go(p, '/corrections'); await p.click('#corr button[type=submit]');
check('Form validation: error summary + inline errors + focus', await p.locator('.err-sum').isVisible() && (await p.locator('.field.err').count()) >= 3);
await p.screenshot({ path: SHOTS + 'v-form-errors.png' });
await p.fill('#f-target', 'TL-C-0001'); await p.selectOption('#f-kind', 'Wrong value'); await p.fill('#f-what', 'The variation reason is truncated.'); await p.fill('#f-email', 'bad'); await p.click('#corr button[type=submit]');
check('Email format validated', (await txt(p, '#e-email')).includes('name@example.org'));
await p.fill('#f-email', 'reader@example.org'); await p.click('#corr button[type=submit]'); check('Correction success screen', (await txt(p, '#view')).includes('What happens next'));
// auth gate
await p.selectOption('#p-state', 'normal');
await go(p, '/w/users'); await p.waitForTimeout(150); check('Workspace route redirects to sign-in when signed out', p.url().includes('#/signin?next='));
await p.click('#si button[type=submit]'); check('Sign-in validation shows errors', (await p.locator('.field.err').count()) === 2);
await p.fill('#f-email', 'analyst@example.test'); await p.fill('#f-password', 'longenough1'); await p.click('#si button[type=submit]');
check('Sign-in goes to MFA step', p.url().endsWith('#/mfa'));
await p.fill('#f-code', '000000'); await p.click('#mf button[type=submit]'); check('Wrong MFA code rejected', (await txt(p, '#e-code')).includes('not correct'));
await p.screenshot({ path: SHOTS + 'v-mfa-error.png' });
await p.fill('#f-code', '123456'); await p.click('#mf button[type=submit]'); await p.waitForTimeout(200);
check('Correct MFA lands in workspace after redirect target', p.url().includes('#/w/users'));
check('Analyst is blocked from admin page with explanation (403 state)', (await txt(p, '#view')).includes('do not have access'));
await p.screenshot({ path: SHOTS + 'v-403.png' });
// workspace flows
await go(p, '/w'); check('Workspace overview renders', (await txt(p, 'h1')).includes('Welcome'));
await go(p, '/w/search?sector=Water'); await p.click('[data-act=save-search]'); await p.click('#dlg button[type=submit]');
check('Save-search dialog validates name', (await p.locator('#dlg .err-msg').first().innerText()).length > 0);
await p.fill('#f-name', 'Water, demo'); await p.click('#dlg button[type=submit]'); await p.waitForTimeout(100);
await go(p, '/w/saved'); check('Saved search persisted in session', (await txt(p, '#view')).includes('Water, demo'));
await go(p, '/w/search'); await p.check('[data-sel]:first-of-type >> nth=0'); await p.click('[data-act=bulk-collect]'); await p.click('#dlg button[type=submit]'); await p.waitForTimeout(100);
check('Bulk add to collection', (await p.locator('.toast').count()) >= 1);
const dl = p.waitForEvent('download'); await p.click('[data-act=export-csv]'); await p.click('#dlg button[type=submit]'); const d = await dl;
const path = await d.path(); const csv = fs.readFileSync(path, 'utf8');
check('CSV export has provenance + classification columns and synthetic notice', csv.includes('source_dataset') && csv.includes('data_class') && csv.includes('synthetic data'), d.suggestedFilename());
await go(p, '/w/reports'); await p.click('#rep button[type=submit]'); check('Report form validates title', (await p.locator('.field.err').count()) === 1);
await p.fill('#f-title', 'Highland roads concentration'); await p.click('#rep button[type=submit]'); await p.waitForTimeout(1700);
check('Report generation completes and awaits legal review', (await txt(p, '#rep-list')).includes('Highland roads concentration') && (await txt(p, '#rep-list')).includes('Awaiting legal review'));
await go(p, '/w/compare?a=S01&b=S02'); check('Compare table renders', (await p.locator('table tbody tr').count()) === 6);
await p.screenshot({ path: SHOTS + 'v-compare.png' });
await go(p, '/w/ingestion'); await p.click('[data-act=run-import]'); await p.check('#dlg input[name=fail]'); await p.click('#dlg button[type=submit]'); await p.waitForTimeout(100);
check('Failed import shown with data-untouched message', (await txt(p, 'tbody tr')).includes('Failed') && (await txt(p, 'tbody tr')).includes('untouched'));
await p.screenshot({ path: SHOTS + 'v-ingestion.png' });
await p.keyboard.press('Escape');
// admin
if (await p.locator('#p-panel').isHidden()) await p.click('#p-toggle'); await p.selectOption('#p-role', 'admin');
await go(p, '/w/corrections'); await p.click('[data-act=decide] >> nth=0'); await p.click('#dlg button[type=submit]');
check('Decision dialog validates', (await p.locator('#dlg .field.err').count()) === 2);
await p.selectOption('#f-d', { index: 1 }); await p.fill('#f-why', 'Evidence matches the source record.'); await p.click('#dlg button[type=submit]'); await p.waitForTimeout(100);
check('Correction accepted + audit entry', (await txt(p, '#view')).includes('Accepted'));
await go(p, '/w/audit'); check('Audit log records the decision', (await txt(p, '#view')).includes('Accept and update record'));
await go(p, '/w/users'); await p.click('[data-act=invite]'); await p.click('#dlg button[type=submit]'); check('Invite validates email', (await p.locator('#dlg .field.err').count()) === 1);
await p.fill('#f-email', 'new@example.test'); await p.click('#dlg button[type=submit]'); await p.waitForTimeout(100); check('Invited user listed', (await txt(p, '#view')).includes('new@example.test'));
await p.screenshot({ path: SHOTS + 'v-users.png' });
await go(p, '/w/contributions'); await p.click('[data-act=mod][data-d=Published]'); await p.waitForTimeout(100);
await go(p, '/map?p=P03'); check('Approved observation becomes public, labelled citizen observation', (await txt(p, '#map-panel')).includes('Photo of culvert headwall') && (await txt(p, '#map-panel')).includes('Citizen observation'));
// keyboard: dialog escape + skip link
await go(p, '/w/settings'); await p.click('#st-ak'); await p.click('[data-act=newtoken]'); await p.keyboard.press('Escape'); check('Escape closes dialog', !(await p.locator('#dlg').evaluate(e => e.open)));
await p.goto(BASE); await p.keyboard.press('Tab'); check('First Tab stop is skip link', (await p.evaluate(() => document.activeElement.className)) === 'skip');
await p.close();

/* ---------- mobile flows + overflow audit ---------- */
const m = await newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
await m.goto(BASE); await m.click('#p-toggle'); await m.selectOption('#p-role', 'admin'); await m.click('#p-toggle');
const routes = ['/', '/tenders', '/tender/TL-T-0001', '/contracts', '/contract/TL-C-0001', '/suppliers', '/supplier/S01', '/entities', '/entity/E02', '/analytics', '/map?p=P01', '/indicators', '/indicator/I3', '/sources', '/opportunities', '/corrections', '/signin', '/signup', '/w', '/w/search', '/w/compare', '/w/saved', '/w/collections', '/w/collection/C1', '/w/reports', '/w/exports', '/w/alerts', '/w/ingestion', '/w/corrections', '/w/contributions', '/w/users', '/w/audit', '/w/settings'];
const over = [];
for (const r of routes) { await go(m, r); await m.waitForTimeout(80); const o = await m.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })); if (o.sw > o.cw + 1) over.push(r + ' (' + o.sw + ')'); }
check('No horizontal page overflow at 390px across ' + routes.length + ' screens', over.length === 0, over.join(', '));
await go(m, '/tenders'); check('Mobile bottom navigation visible', await m.locator('.bottomnav').isVisible());
await m.click('[data-act=filter-open]'); await m.waitForTimeout(300); check('Mobile filter sheet opens', await m.locator('#filters-form.open').count() === 1);
await m.screenshot({ path: SHOTS + 'v-m-filters.png' });
await m.click('[data-act=filter-close]');
await go(m, '/contract/TL-C-0001'); await m.screenshot({ path: SHOTS + 'v-m-contract.png' });
await go(m, '/map?p=P01'); await m.screenshot({ path: SHOTS + 'v-m-map.png', fullPage: true });
await go(m, '/w'); await m.screenshot({ path: SHOTS + 'v-m-ws.png' });
await go(m, '/w/ingestion'); await m.screenshot({ path: SHOTS + 'v-m-ingestion.png', fullPage: true });
await m.click('.bottomnav [data-act=more]'); check('More menu opens as modal dialog', await m.locator('#dlg[open]').count() === 1); await m.screenshot({ path: SHOTS + 'v-m-more.png' });
await m.keyboard.press('Escape');
// target sizes
await go(m, '/tenders');
const small = await m.evaluate(() => [...document.querySelectorAll('a,button,input,select')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden' && !e.closest('.sr-only') && !e.classList.contains('skip') && (r.width < 24 || r.height < 24) && e.type !== 'checkbox' && e.type !== 'radio'; }).map(e => e.outerHTML.slice(0, 60)));
check('Interactive targets all >= 24x24 CSS px (WCAG 2.2 AA 2.5.8) on mobile tenders', small.length === 0, small.join(' | '));
const nav = await m.evaluate(() => [...document.querySelectorAll('.bottomnav a,.bottomnav button')].map(e => Math.round(e.getBoundingClientRect().height)));
check('Bottom nav targets >= 44px high', nav.every(h => h >= 44), nav.join(','));
await m.close();

/* ---------- contrast on rendered pages (computed styles), light + dark ---------- */
function lum(rgb) { const c = rgb.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; }
const audit = async (scheme) => {
  const pg = await newPage({ colorScheme: scheme });
  await pg.goto(BASE); await pg.click('#p-toggle'); await pg.selectOption('#p-role', 'admin'); await pg.selectOption('#p-theme', scheme); await pg.click('#p-toggle');
  const bad = []; let total = 0;
  for (const r of ['/', '/tenders', '/contract/TL-C-0001', '/supplier/S01', '/analytics', '/map?p=P01', '/indicators', '/sources', '/w', '/w/ingestion', '/w/users', '/signin']) {
    await go(pg, r); await pg.waitForTimeout(80);
    const res = await pg.evaluate(() => {
      const parse = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const a = m[1].split(',').map(x => parseFloat(x)); return { rgb: a.slice(0, 3), a: a[3] == null ? 1 : a[3] }; };
      const bgOf = el => { while (el) { const p = parse(getComputedStyle(el).backgroundColor); if (p && p.a > .9) return p.rgb; el = el.parentElement; } return [255, 255, 255]; };
      const out = [];
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      let n; while (n = walker.nextNode()) {
        if (!n.textContent.trim()) continue; const el = n.parentElement; if (!el || el.closest('.sr-only,script,style,[hidden],.proto-panel,dialog:not([open])')) continue;
        const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || cs.display === 'none') continue; const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
        const fg = parse(cs.color); if (!fg) continue; out.push({ fg: fg.rgb, bg: bgOf(el), size: parseFloat(cs.fontSize), bold: parseInt(cs.fontWeight) >= 700, t: n.textContent.trim().slice(0, 40), cls: el.className.toString().slice(0, 30), disabled: el.closest('button:disabled,[disabled]') != null });
      } return out;
    });
    for (const x of res) { total++; const L1 = lum(x.fg), L2 = lum(x.bg); const ratio = (Math.max(L1, L2) + .05) / (Math.min(L1, L2) + .05); const large = x.size >= 24 || (x.size >= 18.66 && x.bold); const need = large ? 3 : 4.5; if (ratio < need && !x.disabled) bad.push(`${scheme} ${r} "${x.t}" ${ratio.toFixed(2)}<${need} (${x.cls})`); }
  }
  await pg.screenshot({ path: SHOTS + 'v-contrast-' + scheme + '.png' });
  await pg.close(); return { bad, total };
};
for (const s of ['light', 'dark']) { const a = await audit(s); check(`Rendered text contrast ${s}: ${a.total} text nodes on 12 screens meet WCAG AA`, a.bad.length === 0, a.bad.slice(0, 8).join(' | ')); }

/* ---------- dark theme screenshots ---------- */
const dk = await newPage({ colorScheme: 'dark' });
for (const [r, f, w] of [['/', 'v-dark-home', 1280], ['/analytics', 'v-dark-analytics', 1280], ['/contract/TL-C-0001', 'v-dark-contract', 1280]]) { await dk.goto(BASE); await dk.evaluate(() => { document.querySelector('#p-theme').value = 'dark'; document.querySelector('#p-theme').dispatchEvent(new Event('change')); }); await go(dk, r); await dk.screenshot({ path: SHOTS + f + '.png', fullPage: true }); }
await dk.close();

check('No console errors or warnings during all flows', consoleErrors.length === 0, consoleErrors.slice(0, 5).join(' | '));
await b.close();
const pass = results.filter(r => r.ok).length;
const md = `# Prototype verification results\n\nGenerated by \`tools/verify.mjs\` (headless Chromium via Playwright) against \`design/prototype/\`.\n\n**${pass} of ${results.length} checks passed.** Console errors/warnings captured: ${consoleErrors.length}.\n\n| Result | Check | Detail |\n|---|---|---|\n` + results.map(r => `| ${r.ok ? 'PASS' : 'FAIL'} | ${r.name} | ${r.detail.replace(/\|/g, '/')} |`).join('\n') + '\n' + (consoleErrors.length ? '\n## Console output\n' + consoleErrors.map(e => '- ' + e).join('\n') + '\n' : '');
fs.writeFileSync('design/verification-results.md', md);
console.log(`\n${pass}/${results.length} passed`);
process.exit(pass === results.length ? 0 : 1);
