/* TenderLens chart helpers. HTML/CSS bars (real text at every width) + one SVG tile cartogram. Simulated — design prototype. */
window.CH = (function () {
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const style = document.createElement('style');
  style.textContent = `
  .hb{display:grid;grid-template-columns:minmax(120px,230px) 1fr 74px;gap:4px 10px;align-items:center;margin:6px 0;font-size:var(--fs-sm)}
  .hb .bar{height:18px;background:var(--heat0);border:1px solid var(--rule);position:relative}
  .hb .bar i{position:absolute;left:0;top:0;bottom:0;display:block}
  .hb .v{font-family:var(--font-mono);text-align:right;font-variant-numeric:tabular-nums}
  @media (max-width:700px){.hb{grid-template-columns:1fr 74px}.hb .bar{grid-column:1/-1;order:3}}
  .cols{display:flex;align-items:flex-end;gap:6px;height:190px;padding-top:22px;border-bottom:2px solid var(--rule-strong)}
  .cols .c{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%;min-width:0}
  .cols .c i{display:block;width:100%;background:var(--c1);min-height:2px}
  .cols .c b{font-size:11px;font-family:var(--font-mono);font-weight:600;margin-bottom:2px}
  .cols-l{display:flex;gap:6px;margin-top:4px}.cols-l span{flex:1;text-align:center;font-size:11px;color:var(--ink2)}
  .stk{display:flex;height:34px;border:1px solid var(--rule-strong)}
  .stk i{display:flex;align-items:center;justify-content:center;font-style:normal;font-size:11px;font-weight:700;color:#fff;min-width:0;overflow:hidden}
  .stk i.dk{color:#111}
  .tilemap{display:flex;gap:var(--sp-5);flex-wrap:wrap;align-items:flex-start}
  .tilemap svg{flex:1 1 320px;max-width:520px}
  .tm-detail{flex:1 1 220px;min-width:220px}
  `;
  document.head.appendChild(style);
  const COLS = ['var(--c1)', 'var(--c2)', 'var(--c3)', 'var(--c4)', 'var(--c5)', 'var(--c6)'];

  function hbar(items, fmt, color) {
    const mx = Math.max(...items.map(i => i[1]));
    return items.map((it, k) => `<div class="hb"><div>${esc(it[0])}</div><div class="v">${fmt ? fmt(it[1]) : it[1]}</div><div class="bar" aria-hidden="true"><i style="width:${(it[1] / mx * 100).toFixed(1)}%;background:${color || COLS[0]}"></i></div></div>`).join('');
  }
  function columns(items, fmt, hi) {
    const mx = Math.max(...items.map(i => i[1]));
    return `<div class="cols" role="img" aria-label="Monthly recorded value, see table view for exact values">${items.map((it, k) => `<div class="c"><b>${fmt(it[1])}</b><i style="height:${(it[1] / mx * 82).toFixed(1)}%;${hi === k ? 'background:var(--c2)' : ''}"></i></div>`).join('')}</div><div class="cols-l">${items.map(it => `<span>${esc(it[0])}</span>`).join('')}</div>`;
  }
  function stacked(items) {
    const tot = items.reduce((a, b) => a + b[1], 0);
    return `<div class="stk" role="img" aria-label="Share by method">${items.map((it, k) => `<i class="${k === 1 ? 'dk' : ''}" style="width:${it[1] / tot * 100}%;background:${COLS[k]}"></i>`).join('')}</div>
    <div class="legend">${items.map((it, k) => `<span><i style="background:${COLS[k]}"></i>${esc(it[0])} ${it[1]}%</span>`).join('')}</div>`;
  }
  function table(head, rows) {
    return `<div class="tbl-wrap"><table><thead><tr>${head.map((h, i) => `<th class="${i ? 'n' : ''}">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((c, i) => `<td class="${i ? 'n' : ''}">${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  }
  function card(id, title, sub, chartHtml, tableHtml, foot) {
    return `<section class="card chart-card" aria-labelledby="${id}-h"><div class="tools"><div><h3 id="${id}-h">${esc(title)}</h3><p class="small muted">${sub}</p></div><button class="btn sm" data-act="chart-toggle" data-target="${id}" aria-pressed="false">View as table</button></div>
    <div id="${id}-chart">${chartHtml}</div><div id="${id}-table" hidden>${tableHtml}</div><div class="prov"><span>${foot}</span></div></section>`;
  }
  function heatLevel(p) { return p < .2 ? 0 : p < .4 ? 1 : p < .6 ? 2 : p < .8 ? 3 : 4; }
  function heatColor(p) { return 'var(--heat' + heatLevel(p) + ')'; }
  const AB = {Mandera:'MDR',Turkana:'TUR',Marsabit:'MBT',Wajir:'WJR','West Pokot':'WPK',Samburu:'SBR',Isiolo:'ISL',Meru:'MRU',Garissa:'GRS','Trans Nzoia':'TNZ','Elgeyo-Marakwet':'EMK',Baringo:'BRG',Laikipia:'LKP',Nyeri:'NYR','Tharaka-Nithi':'TNI',Kitui:'KTU','Tana River':'TRV',Lamu:'LMU',Bungoma:'BGM','Uasin Gishu':'UGU',Nandi:'NDI',Nakuru:'NKR',Nyandarua:'NDR',Kirinyaga:'KRG',Embu:'EMB',Kilifi:'KLF',Busia:'BSA',Kakamega:'KKG',Kericho:'KCH',Narok:'NRK',Kiambu:'KBU',"Murang'a":'MRG',Machakos:'MCK',Makueni:'MKN','Taita Taveta':'TVT',Mombasa:'MSA',Siaya:'SYA',Vihiga:'VHG',Bomet:'BMT',Kajiado:'KJD',Nairobi:'NBI',Kwale:'KWL',Kisumu:'KSM',Nyamira:'NMR',Kisii:'KSI','Homa Bay':'HMB',Migori:'MGR'};
  function tilemap(counties, stats, metric, sel) {
    const S = 40, W = 10 * S, H = 9 * S;
    const vals = Object.keys(counties).map(c => metric === 'value' ? stats[c].value : stats[c].coverage);
    const mx = Math.max(...vals), mn = Math.min(...vals);
    const tiles = Object.entries(counties).map(([name, [cx, cy]]) => {
      const st = stats[name], v = metric === 'value' ? st.value : st.coverage;
      const p = (v - mn) / (mx - mn || 1), low = st.coverage < 60;
      const lv = heatLevel(p);
      const ab = AB[name] || name.slice(0, 3).toUpperCase();
      return `<g class="tile" role="button" tabindex="0" data-act="tile" data-c="${esc(name)}" aria-label="${esc(name)}: ${st.contracts} contracts, coverage ${st.coverage} percent${low ? ', low coverage' : ''}" transform="translate(${cx * S},${cy * S})"><rect class="t" x="1.5" y="1.5" width="${S - 3}" height="${S - 3}" rx="2" fill="${heatColor(p)}" stroke="${sel === name ? 'var(--ink)' : 'var(--rule-strong)'}" stroke-width="${sel === name ? 3 : 1}"/>${low ? `<rect x="1.5" y="1.5" width="${S - 3}" height="${S - 3}" rx="2" fill="url(#hatch)"/>` : ''}<text x="${S / 2}" y="${S / 2 + 4}" text-anchor="middle" font-weight="700" font-size="12" style="fill:var(--heat-ink${lv})">${ab}</text></g>`;
    }).join('');
    return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="group" aria-label="Tile cartogram of 47 counties. Each tile is one county; positions are schematic."><defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="var(--ink2)" stroke-width="1.1" opacity=".55"/></pattern></defs>${tiles}</svg>`;
  }
  return { hbar, columns, stacked, table, card, tilemap, heatColor, COLS };
})();
