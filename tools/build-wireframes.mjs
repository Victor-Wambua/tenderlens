// Generates low-fidelity grayscale wireframes (HTML) into design/wireframes/. PNGs are rendered by tools/render-wireframes.mjs
import fs from 'fs';
const out = 'design/wireframes/';
const css = `*{box-sizing:border-box}body{margin:0;font:14px/1.4 Arial,Helvetica,sans-serif;background:#eee;color:#222}
header.pg{padding:20px 28px;background:#fff;border-bottom:2px solid #222}header.pg h1{margin:0;font-size:22px}header.pg p{margin:4px 0 0;color:#555}
.wrap{display:flex;gap:28px;padding:28px;align-items:flex-start;flex-wrap:wrap}
.frame{background:#fff;border:2px solid #333;position:relative}
.frame.d{width:900px}.frame.m{width:300px}
.frame>.cap{position:absolute;top:-22px;left:0;font-size:12px;color:#555;font-weight:700}
.bar{background:#ddd;border-bottom:2px solid #333;padding:8px 12px;display:flex;gap:10px;align-items:center;font-size:12px}
.syn{background:#ccc;text-align:center;font-size:11px;padding:3px;border-bottom:1px solid #333}
.b{border:1.5px solid #555;padding:8px;margin:8px;background:#fafafa}
.b.hd{background:#e4e4e4;font-weight:700}
.row{display:flex;gap:8px}.row>*{flex:1}
.ln{height:8px;background:#bbb;margin:6px 0}.ln.s{width:60%}.ln.xs{width:35%}
.btn{display:inline-block;border:1.5px solid #333;padding:5px 12px;font-size:12px;background:#fff;margin:2px}.btn.p{background:#333;color:#fff}
.in{border:1.5px solid #555;height:28px;margin:4px 0;padding:5px;font-size:11px;color:#777;background:#fff}
.cov{background:repeating-linear-gradient(45deg,#ddd 0 6px,#f0f0f0 6px 12px);border:1.5px solid #333;padding:6px;font-size:11px;margin:8px}
.chart{height:90px;border:1.5px solid #555;margin:8px;background:linear-gradient(#fff,#fff);display:flex;align-items:flex-end;gap:5px;padding:6px}.chart i{flex:1;background:#999;display:block}
.map{height:150px;border:1.5px solid #555;margin:8px;background:#e8e8e8;position:relative}.map i{position:absolute;width:12px;height:12px;background:#444;transform:rotate(45deg)}
table{border-collapse:collapse;width:calc(100% - 16px);margin:8px;font-size:11px}td,th{border:1px solid #888;padding:4px;text-align:left}th{background:#ddd}
.n{position:absolute;width:20px;height:20px;border-radius:50%;background:#000;color:#fff;font-size:11px;font-weight:700;display:flex;align-items:center;justify-content:center;z-index:3}
.notes{max-width:420px;background:#fff;border:2px solid #333;padding:14px 18px;font-size:13px}.notes h2{margin:0 0 8px;font-size:15px}.notes ol{margin:0;padding-left:20px}.notes li{margin-bottom:6px}
.tabs{display:flex;border-bottom:1.5px solid #555;margin:8px 8px 0}.tabs span{padding:5px 10px;font-size:11px;border:1.5px solid #555;border-bottom:0;margin-right:3px;background:#eee}
.side{width:150px;border-right:2px solid #333;padding:8px;font-size:11px;background:#f0f0f0;min-height:360px}.side div{padding:5px 0;border-bottom:1px solid #bbb}
.bn{display:flex;border-top:2px solid #333;background:#ddd;font-size:10px;text-align:center}.bn span{flex:1;padding:8px 2px;border-right:1px solid #999}
.dlg{border:2.5px solid #000;background:#fff;margin:30px 20px;padding:12px;box-shadow:6px 6px 0 #999}
`;
const N = (n, x, y) => `<span class="n" style="left:${x - 24}px;top:${y}px">${n}</span>`;
const L = (k = 3) => Array.from({ length: k }, (_, i) => `<div class="ln ${i % 2 ? 's' : ''}"></div>`).join('');
const bar = (t) => `<div class="syn">SYNTHETIC DEMONSTRATION DATA</div><div class="bar"><b>[logo] TenderLens</b><span>Tenders</span><span>Contracts</span><span>Suppliers</span><span>Entities</span><span>Analytics</span><span>Map</span><span style="margin-left:auto">[Sign in]</span></div>`;
const mbar = `<div class="syn">SYNTHETIC DEMONSTRATION DATA</div><div class="bar"><b>[=]</b><b>TenderLens</b><span style="margin-left:auto">[Sign in]</span></div>`;
const bn = `<div class="bn"><span>Tenders</span><span>Map</span><span>Analytics</span><span>Alerts</span><span>More</span></div>`;
const cov = t => `<div class="cov"><b>COVERAGE LIMITATION</b> ${t || 'Totals are of recorded contracts only, not national totals. N% of entities reported.'}</div>`;
const chart = `<div class="chart"><i style="height:30%"></i><i style="height:45%"></i><i style="height:60%"></i><i style="height:50%"></i><i style="height:80%"></i><i style="height:55%"></i></div>`;
const tbl = (h, r) => `<table><tr>${h.map(x => `<th>${x}</th>`).join('')}</tr>${Array.from({ length: r }, () => `<tr>${h.map(() => '<td>&nbsp;</td>').join('')}</tr>`).join('')}</table>`;
const pages = [
  ['01-auth-onboarding', 'Auth and onboarding', 'Sign in, TOTP step, sign up, role request, first-run checklist.',
    `${bar()}<div style="padding:20px 220px"><div class="b"><b>Sign in</b><div class="in">Email</div><div class="in">Password [show]</div><span class="btn p">Continue</span><div class="ln xs"></div></div></div>${N(1, 220, 100)}${N(2, 640, 215)}`,
    `${mbar}<div class="b"><b>Two-step verification</b><div class="in">6-digit code</div><span class="btn p">Verify</span></div><div class="b"><b>First run</b>${L(3)}<span class="btn">Set up TOTP</span></div>${bn}`,
    ['Plain sign-in form; error summary above fields on failure (role=alert).', 'Primary button full-width on mobile. TOTP step is required for analyst, editor and admin roles.', 'Sign-up asks “I am a” to tailor navigation (citizen, supplier, journalist, researcher, institution) and carries the indicator disclaimer checkbox.']],
  ['02-dashboard', 'Dashboards: public home and analyst overview', 'Search-first public home; workspace overview with alerts, saved searches, data health.',
    `${bar()}<div class="b" style="padding:30px"><b style="font-size:20px">Headline + one sentence</b>${L(2)}<div class="in">Search tenders, entities, suppliers</div><span class="btn p">Search</span></div>${cov()}<div class="row"><div class="b">Stat</div><div class="b">Stat</div><div class="b">Stat</div><div class="b">Stat</div></div><div class="b hd">Closing soon</div><div class="b">${L(2)}</div><div class="b">${L(2)}</div>${N(1, 20, 80)}${N(2, 20, 240)}${N(3, 20, 300)}`,
    `${mbar}<div class="b"><b>Headline</b><div class="in">Search</div><span class="btn p">Search</span></div>${cov()}<div class="row"><div class="b">Stat</div><div class="b">Stat</div></div><div class="b">${L(3)}</div>${bn}`,
    ['Search is the first thing on the page.', 'Coverage banner sits directly under the hero, never hidden.', 'Closing-soon list: each card shows entity, county, value (or Not published) and countdown.', 'Workspace overview replaces the hero with “Needs your attention” and data health.']],
  ['03-navigation', 'Navigation', 'Public top nav + mobile bottom tabs; workspace sidebar + mobile bottom nav; More sheet.',
    `${bar()}<div style="display:flex"><div class="side"><b>WORK</b><div>Overview</div><div>Advanced search</div><div>Compare</div><div>Saved searches</div><div>Collections</div><div>Reports</div><div>Exports</div><div>Alerts</div><b>DATA</b><div>Ingestion</div><div>Corrections</div><div>Field submissions</div><b>ADMIN</b><div>Users</div><div>Audit log</div></div><div style="flex:1"><div class="b">content</div></div></div>${N(1, 8, 100)}`,
    `${mbar}<div class="dlg"><b>Menu (modal sheet)</b><div class="ln"></div><div class="ln"></div><div class="ln"></div><div class="ln"></div><span class="btn">Close</span></div>${bn}`,
    ['Workspace sidebar grouped by task; admin items hidden or blocked by role.', 'Mobile: four primary tabs + More; More opens a modal list, Esc or Close returns focus.']],
  ['04-core-workflows', 'Core workflows: tender, contract, supplier', 'Detail pages with provenance, timeline, indicator cards, tabs.',
    `${bar()}<div class="b hd">Contract title · status chips</div><div class="row"><div style="flex:3"><div class="b">Facts (key/value)<div class="ln"></div><div class="ln s"></div><div class="ln"></div><div class="ln xs"></div>Provenance footer: dataset · ref · retrieved · class</div><div class="b">TIMELINE<br>o Published<br>o Closed<br>o Awarded<br>[] Variation<br>[] Extension<br>-- No completion record</div></div><div style="flex:2"><div class="b">INDICATOR card: name · chip · why · confidence · limits · methodology · not an allegation</div><div class="b">INDICATOR card</div></div></div>${N(1, 20, 90)}${N(2, 520, 90)}${N(3, 540, 270)}`,
    `${mbar}<div class="b hd">Contract title</div><div class="b">Facts</div><div class="b">Timeline</div><div class="b">Indicator card</div>${bn}`,
    ['Facts first, then history; every record has a provenance footer.', 'Timeline marks amendments as squares and missing information as dashed nodes.', 'Indicators always carry the “not an allegation” label, confidence, limits and methodology link. On mobile everything stacks in that order.']],
  ['05-data-entry', 'Data entry forms', 'Correction report, field observation, invite user, API token; validation pattern.',
    `${bar()}<div style="padding:10px 200px"><div class="b" style="background:#e8e8e8"><b>2 problems to fix:</b> link · link</div><div class="b">Label (required)<div class="in" style="border:3px solid #000">value</div><b>! Error message under the field</b></div><div class="b">Label<div class="in">value</div><small>hint text</small></div><span class="btn p">Submit</span></div>${N(1, 200, 100)}${N(2, 200, 160)}`,
    `${mbar}<div class="b" style="background:#e8e8e8">2 problems</div><div class="b">Field<div class="in">…</div>! error</div><span class="btn p">Submit</span>${bn}`,
    ['Error summary at top with links to each field; focus moves to first invalid field.', 'Inline message beneath the field, 3px border plus text so colour is not the only cue.']],
  ['06-search-filter-results', 'Search, filters and results', 'Faceted tender search; mobile uses a filter bottom sheet.',
    `${bar()}${cov()}<div class="row"><div style="flex:0 0 220px"><div class="b"><b>Filters</b><div class="in">Search</div><div class="in">Sector v</div><div class="in">County v</div><div class="in">Entity v</div><div class="in">Value min–max</div><span class="btn">Clear all</span></div></div><div><div class="b hd">N of 40 tenders · [Save search] [Export]</div><div class="b">[x filter chips]</div><div class="b">${L(3)}</div><div class="b">${L(3)}</div><div class="b">${L(3)}</div><div class="b">‹ Page 1 of 5 ›</div></div></div>${N(1, 20, 120)}${N(2, 260, 120)}${N(3, 260, 190)}`,
    `${mbar}${cov()}<span class="btn">Filters</span><div class="b">N tenders</div><div class="b">${L(3)}</div><div class="b">${L(3)}</div><div class="dlg" style="margin:6px;box-shadow:none">FILTER SHEET: fields · [Done]</div>${bn}`,
    ['Sticky filter panel on desktop; live update, URL reflects state for sharing.', 'Active-filter chips removable; value filter discloses tenders with no published estimate.', 'Results are cards (not wide tables) so they work at 360px; advanced workspace adds checkboxes and bulk actions.']],
  ['07-reports-analytics-exports', 'Reports, analytics and exports', 'Coverage-first analytics, chart/table toggle, tile map, export dialog, report builder.',
    `${bar()}${cov('N% of expected entities reported. Totals are recorded, not national.')}<div class="row"><div class="b">Stat</div><div class="b">Stat</div><div class="b">Stat</div></div><div class="row"><div>${chart}<span class="btn">View as table</span></div><div>${chart}<span class="btn">View as table</span></div></div><div class="row"><div class="b" style="height:130px">TILE MAP (47 counties) hatched = low coverage</div><div class="b">County detail panel</div></div><div class="dlg">Export: format · provenance (locked on) · coverage (locked on) · licence note · [Download]</div>${N(1, 20, 90)}${N(2, 120, 255)}${N(3, 20, 330)}`,
    `${mbar}${cov()}<div class="b">Stat</div>${chart}<span class="btn">View as table</span><div class="b" style="height:100px">TILE MAP</div>${bn}`,
    ['Coverage banner first; every KPI says “recorded”.', 'Each chart has a table alternative.', 'Tile map uses hatching, not colour alone, for low coverage.']],
  ['08-notifications', 'Notifications and alerts', 'Alert list, unread state, delivery preferences, toasts.',
    `${bar()}<div class="b hd">Alerts · [Mark all read]</div><div class="b">NEW · title · time</div><div class="b">title · time</div><div class="b">title · time</div><div class="b"><b>Delivery preferences</b> [x] in-app [x] email [ ] SMS</div>${N(1, 20, 105)}`,
    `${mbar}<div class="b">NEW · title</div><div class="b">title</div><div class="b">Prefs</div><div style="background:#222;color:#fff;margin:8px;padding:8px;font-size:11px">Toast: saved (aria-live)</div>${bn}`,
    ['Unread items carry a text “New” chip, not just a colour.']],
  ['09-profile-settings', 'Profile and settings', 'Profile form, TOTP set-up, sessions, API tokens, data requests.',
    `${bar()}<div class="tabs"><span>Profile</span><span>Security</span><span>API tokens</span><span>Plan</span></div><div class="b"><div class="in">Name</div><div class="in">Email</div><span class="btn p">Save</span></div><div class="b"><b>Two-step</b> [QR] [recovery codes]</div>${N(1, 20, 110)}`,
    `${mbar}<div class="tabs"><span>Profile</span><span>Security</span></div><div class="b">Form</div>${bn}`,
    ['Tabs with ARIA tab pattern; sensitive actions confirm in dialogs.']],
  ['10-admin-user-management', 'Admin and user management', 'Users and roles, invitations, audit log, ingestion monitor, correction queue, moderation.',
    `${bar()}<div class="row"><div class="b hd">Users and roles · [Invite user]</div></div>${tbl(['Name', 'Email', 'Role', 'Two-step', 'Last active', ''], 4)}<div class="b hd">Ingestion runs</div>${tbl(['Run', 'Source', 'Status', 'Rows', 'Rejected', 'Notes'], 3)}${N(1, 20, 90)}${N(2, 20, 250)}`,
    `${mbar}<div class="b">Row as card:<br>Name · Role · Two-step<br>[Change role]</div><div class="b">Run card: status · notes</div>${bn}`,
    ['Role changes and decisions require confirmation and create audit entries.', 'Tables become labelled cards below 700px (no sideways scrolling).']],
  ['11-states', 'Empty, loading, error and success states', 'Every list screen supports all four; recovery actions always offered.',
    `${bar()}<div class="row"><div class="b"><b>EMPTY</b><br>Title + reason + primary action</div><div class="b"><b>LOADING</b><div class="ln"></div><div class="ln s"></div><div class="ln"></div></div></div><div class="row"><div class="b" style="border:3px solid #000"><b>ERROR</b><br>What failed, data safe, [Try again] [Check data status]</div><div class="b"><b>SUCCESS</b><br>Toast + what happens next</div></div>${N(1, 20, 90)}${N(2, 440, 90)}${N(3, 20, 190)}`,
    `${mbar}<div class="b">EMPTY</div><div class="b">LOADING</div><div class="b" style="border:3px solid #000">ERROR</div>${bn}`,
    ['Empty: explain why and offer the next step.', 'Loading: skeleton with status announced to screen readers.', 'Error: states that existing data is unchanged; never blames the user.']],
  ['12-mobile-layouts', 'Mobile layouts', 'Key screens at 360px: search, tender, map with list, workspace.',
    `${bar()}<div class="b" style="text-align:center">Mobile frames are on the right of each page; this page shows the map pattern on desktop for comparison</div><div class="row"><div class="map"><i style="left:40px;top:50px"></i><i style="left:120px;top:90px"></i></div><div class="b">Selected project panel: Official status / Official inspection / Citizen observation (distinct chips)</div></div><div class="b hd">Projects as list (accessible alternative)</div>${tbl(['Project', 'County', 'Status', 'Evidence'], 3)}`,
    `${mbar}<div class="b">[All] [Inspection] [Observation]</div><div class="map"><i style="left:40px;top:50px"></i><i style="left:120px;top:90px"></i></div><div class="b">Selected project panel (stacked)</div><div class="b">List as cards</div>${bn}`,
    ['Map and list always coexist: the list is the accessible alternative.', 'Citizen observations use a purple dashed treatment, official inspections solid teal, so the two never blur.']]
];
const idx = [];
for (const [slug, title, sub, d, m, notes] of pages) {
  idx.push([slug, title, sub]);
  fs.writeFileSync(out + slug + '.html', `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Wireframe — ${title}</title><style>${css}</style></head><body><header class="pg"><h1>${title}</h1><p>${sub} Low-fidelity grayscale wireframe — TenderLens (synthetic data throughout).</p></header><div class="wrap"><div class="frame d"><span class="cap">Desktop 1280 (scaled)</span>${d}</div><div class="frame m"><span class="cap">Mobile 360</span>${m}</div><aside class="notes"><h2>Annotations</h2><ol>${notes.map(n => `<li>${n}</li>`).join('')}</ol></aside></div></body></html>`);
}
fs.writeFileSync(out + 'index.html', `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>TenderLens wireframes</title><style>${css}ul{list-style:none;padding:0;margin:28px;max-width:760px}li{background:#fff;border:2px solid #333;margin-bottom:10px;padding:10px 14px}a{color:#000;font-weight:700}</style></head><body><header class="pg"><h1>TenderLens — wireframes (low fidelity)</h1><p>${idx.length} annotated boards, desktop + mobile. PNGs alongside each HTML file.</p></header><ul>${idx.map(([s, t, u]) => `<li><a href="${s}.html">${t}</a><br>${u}<br><a href="${s}.png">PNG</a></li>`).join('')}</ul></body></html>`);
console.log(idx.length, 'wireframes');
