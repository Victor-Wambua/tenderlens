/* TenderLens prototype fixtures. ALL DATA BELOW IS SYNTHETIC. Entities, suppliers, tenders, contracts,
   projects, people and observations are fictional and carry no relation to any real organisation.
   Class of every record: "synthetic test data". Simulated — design prototype. */
window.TL = (function () {
  const TODAY = '2026-11-27';
  const DATASET = 'SYNTH-OCDS-FIXTURE-2026-11';
  const d = s => new Date(s + 'T00:00:00Z').getTime();
  const addDays = (s, n) => new Date(d(s) + n * 864e5).toISOString().slice(0, 10);
  const diffDays = (a, b) => Math.round((d(b) - d(a)) / 864e5);
  function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const R = rng(20261127);
  const pick = a => a[Math.floor(R() * a.length)];

  const ENTITIES = [
    { id: 'E01', name: 'Ziwa Basin Water Works Co.', type: 'State corporation', county: 'Kisumu', sector: 'Water', pubRate: 92, expected: 74 },
    { id: 'E02', name: 'Highland Rural Roads Directorate', type: 'County agency', county: 'Nyeri', sector: 'Roads', pubRate: 81, expected: 58 },
    { id: 'E03', name: 'Pwani Ports & Jetties Agency', type: 'State corporation', county: 'Mombasa', sector: 'Transport', pubRate: 88, expected: 41 },
    { id: 'E04', name: 'Savanna Health Services Board', type: 'County agency', county: 'Narok', sector: 'Health', pubRate: 64, expected: 66 },
    { id: 'E05', name: 'Rift Schools Infrastructure Unit', type: 'Ministry department', county: 'Nakuru', sector: 'Education', pubRate: 79, expected: 52 },
    { id: 'E06', name: 'Mlima Municipal Services Board', type: 'County agency', county: 'Nairobi', sector: 'Urban services', pubRate: 95, expected: 120 },
    { id: 'E07', name: 'Kaskazini Irrigation Authority', type: 'State corporation', county: 'Turkana', sector: 'Agriculture', pubRate: 58, expected: 33 },
    { id: 'E08', name: 'Bandari Ward Development Committee', type: 'Local committee', county: 'Kilifi', sector: 'Local development', pubRate: 47, expected: 29 },
    { id: 'E09', name: 'Tana Energy Distribution Unit', type: 'State corporation', county: 'Garissa', sector: 'Energy', pubRate: 76, expected: 38 },
    { id: 'E10', name: 'Nyika Assembly Service Board', type: 'County assembly', county: 'Machakos', sector: 'Governance / ICT', pubRate: 90, expected: 22 }
  ];
  const SUPPLIERS = [
    { id: 'S01', name: 'Kilele Civil Works Ltd', reg: 'PVT-SYN-00121', county: 'Nyeri', since: 2011, agpo: false },
    { id: 'S02', name: 'Maji Bora Engineering Ltd', reg: 'PVT-SYN-00244', county: 'Kisumu', since: 2008, agpo: false },
    { id: 'S03', name: 'Sahara Medical Supplies Ltd', reg: 'PVT-SYN-00377', county: 'Nairobi', since: 2015, agpo: false },
    { id: 'S04', name: 'Jenga Pamoja Contractors', reg: 'PVT-SYN-00412', county: 'Nakuru', since: 2017, agpo: true },
    { id: 'S05', name: 'Nuru Digital Systems Ltd', reg: 'PVT-SYN-00533', county: 'Machakos', since: 2019, agpo: true },
    { id: 'S06', name: 'Mwangaza Solar Partners', reg: 'PVT-SYN-00608', county: 'Garissa', since: 2014, agpo: false },
    { id: 'S07', name: 'Tulivu Consultants LLP', reg: 'LLP-SYN-00071', county: 'Nairobi', since: 2012, agpo: false },
    { id: 'S08', name: 'Baraka School Furnishers', reg: 'PVT-SYN-00790', county: 'Nakuru', since: 2020, agpo: true },
    { id: 'S09', name: 'Kasi Logistics Ltd', reg: 'PVT-SYN-00855', county: 'Mombasa', since: 2016, agpo: false },
    { id: 'S10', name: 'Zuri Print & Stationery', reg: 'PVT-SYN-00902', county: 'Kisumu', since: 2021, agpo: true }
  ];
  const COUNTIES = {
    Mandera: [9, 0], Turkana: [2, 1], Marsabit: [5, 1], Wajir: [8, 1], 'West Pokot': [2, 2], Samburu: [4, 2], Isiolo: [5, 2], Meru: [6, 2], Garissa: [8, 2],
    'Trans Nzoia': [1, 3], 'Elgeyo-Marakwet': [2, 3], Baringo: [3, 3], Laikipia: [4, 3], Nyeri: [5, 3], 'Tharaka-Nithi': [6, 3], Kitui: [7, 3], 'Tana River': [8, 3], Lamu: [9, 3],
    Bungoma: [0, 4], 'Uasin Gishu': [1, 4], Nandi: [2, 4], Nakuru: [3, 4], Nyandarua: [4, 4], Kirinyaga: [5, 4], Embu: [6, 4], Kilifi: [9, 4],
    Busia: [0, 5], Kakamega: [1, 5], Kericho: [2, 5], Narok: [3, 5], Kiambu: [4, 5], "Murang'a": [5, 5], Machakos: [6, 5], Makueni: [7, 5], 'Taita Taveta': [8, 5], Mombasa: [9, 5],
    Siaya: [0, 6], Vihiga: [1, 6], Bomet: [2, 6], Kajiado: [3, 6], Nairobi: [4, 6], Kwale: [9, 6],
    Kisumu: [0, 7], Nyamira: [1, 7], Kisii: [2, 7], 'Homa Bay': [0, 8], Migori: [1, 8]
  };
  const COUNTY_LIST = Object.keys(COUNTIES).sort();
  const SECTORS = ['Water', 'Roads', 'Transport', 'Health', 'Education', 'Urban services', 'Agriculture', 'Local development', 'Energy', 'Governance / ICT'];
  const METHODS = ['Open tender', 'Request for quotation', 'Restricted tender', 'Direct procurement'];

  const places = ['Mawingu', 'Kijito', 'Chemchem', 'Upepo Ridge', 'Mavuno', 'Taa Junction', 'Bondeni Flats', 'Nyota', 'Mto Wazi', 'Kivuli'];
  const TPL = {
    Water: [['Rehabilitation of {p} water pipeline', 'Works'], ['Supply of domestic water meters, lot {n}', 'Goods'], ['Drilling and equipping of {p} borehole', 'Works']],
    Roads: [['Periodic maintenance of {p} access road, lot {n}', 'Works'], ['Supply of road signage and guard rails', 'Goods'], ['Consultancy for design review of {p} bridge', 'Consultancy']],
    Transport: [['Dredging of {p} berth approach', 'Works'], ['Supply of mooring bollards and fenders', 'Goods'], ['Security services for {p} jetty', 'Services']],
    Health: [['Supply of laboratory reagents, quarter {n}', 'Goods'], ['Renovation of {p} dispensary', 'Works'], ['Cleaning services for sub-county hospital', 'Services']],
    Education: [['Construction of {n} classrooms at {p} school cluster', 'Works'], ['Supply of desks and lockers, lot {n}', 'Goods'], ['Supervision consultancy for {p} laboratory block', 'Consultancy']],
    'Urban services': [['Solid-waste collection services, zone {n}', 'Services'], ['Supply of street-lighting luminaires', 'Goods'], ['Drainage improvement at {p} market', 'Works']],
    Agriculture: [['Construction of {p} irrigation canal, section {n}', 'Works'], ['Supply of drip-irrigation kits', 'Goods'], ['Feasibility study for {p} water pan', 'Consultancy']],
    'Local development': [['Construction of {p} ward footbridge', 'Works'], ['Supply of ward office furniture', 'Goods'], ['Community hall roofing at {p}', 'Works']],
    Energy: [['Supply of distribution transformers, batch {n}', 'Goods'], ['Rural electrification of {p} cluster', 'Works'], ['Pole-line inspection services', 'Services']],
    'Governance / ICT': [['Supply of laptops and networking equipment, lot {n}', 'Goods'], ['Printing of assembly documents, lot {n}', 'Goods'], ['Software support services for assembly records', 'Services']]
  };
  const src = (n, extra) => Object.assign({ dataset: DATASET, ref: 'ocds-syn-' + String(n).padStart(4, '0'), retrieved: '2026-11-20', cls: 'Synthetic test data', url: null }, extra || {});

  const TENDERS = [];
  const CONTRACTS = [];
  const flag = [
    { t: 'Construction of Lakeside Water Treatment Extension, Phase II', e: 'E01', cat: 'Works', method: 'Open tender', pub: '2025-09-02', close: '2025-10-07', est: 175000000, s: 'S02', v: 184600000, award: '2025-11-18', bid: 2,
      vars: [['2026-02-10', 21300000, 'Additional filter beds'], ['2026-06-03', 19200000, 'Revised pipe specification']], ext: [['2026-04-15', 90, 'Weather delays'], ['2026-09-01', 60, 'Late material delivery']], endPlan: '2026-05-30', comp: null },
    { t: 'Periodic maintenance of Highland feeder roads, lot 3', e: 'E02', cat: 'Works', method: 'Open tender', pub: '2025-08-12', close: '2025-09-16', est: 96400000, s: 'S01', v: 94800000, award: '2025-10-20', bid: 6, vars: [], ext: [], endPlan: '2026-09-30', comp: ['2026-10-30', 'Completion certificate ref. CC-SYN-118'] },
    { t: 'Periodic maintenance of Highland feeder roads, lot 4', e: 'E02', cat: 'Works', method: 'Open tender', pub: '2025-11-03', close: '2025-12-08', est: 92000000, s: 'S01', v: 91200000, award: '2026-01-14', bid: 3, vars: [['2026-05-20', 6100000, 'Additional culverts']], ext: [], endPlan: '2026-10-31', comp: null },
    { t: 'Grading and gravelling of 42 km access roads', e: 'E02', cat: 'Works', method: 'Open tender', pub: '2026-02-09', close: '2026-03-16', est: 80000000, s: 'S01', v: 78500000, award: '2026-04-22', bid: 5, vars: [], ext: [], endPlan: '2026-12-31', comp: null },
    { t: 'Culvert replacement programme, Highland east', e: 'E02', cat: 'Works', method: 'Request for quotation', pub: '2026-03-02', close: '2026-03-23', est: 18000000, s: 'S04', v: 17600000, award: '2026-04-30', bid: 4, vars: [], ext: [], endPlan: '2026-09-30', comp: ['2026-10-12', 'Completion certificate ref. CC-SYN-141'] },
    { t: 'Supply of essential medical consumables, quarter 2', e: 'E04', cat: 'Goods', method: 'Restricted tender', pub: '2026-07-06', close: '2026-07-27', est: null, s: 'S03', v: null, award: '2026-08-21', bid: null, vars: [], ext: [], endPlan: '2026-12-31', comp: null }
  ];
  let n = 0;
  flag.forEach(f => {
    n++;
    const tid = 'TL-T-' + String(n).padStart(4, '0');
    TENDERS.push({ id: tid, title: f.t, entity: f.e, county: ENTITIES.find(e => e.id === f.e).county, sector: ENTITIES.find(e => e.id === f.e).sector, category: f.cat, method: f.method, published: f.pub, closing: f.close, est: f.est, source: src(n), contractId: 'TL-C-' + String(n).padStart(4, '0') });
    CONTRACTS.push({ id: 'TL-C-' + String(n).padStart(4, '0'), tenderId: tid, supplier: f.s, entity: f.e, value: f.v, awarded: f.award, endPlan: f.endPlan, bidders: f.bid,
      variations: f.vars.map((v, vi) => ({ date: v[0], amount: v[1], reason: v[2], ref: 'ocds-syn-' + String(n).padStart(4, '0') + '/amend-' + (vi + 1) })),
      extensions: f.ext.map(x => ({ date: x[0], days: x[1], reason: x[2] })), completion: f.comp ? { date: f.comp[0], doc: f.comp[1] } : null, source: src(n, { ref: 'ocds-syn-' + String(n).padStart(4, '0') + '/award' }) });
  });
  // two open showcase tenders
  [['Supply and installation of solar-powered irrigation pumps', 'E07', 'Goods', 'Open tender', '2026-11-05', '2026-11-30', 42000000], ['Construction of 12 classrooms at Mavuno school cluster', 'E05', 'Works', 'Open tender', '2026-11-12', '2026-12-18', null]].forEach(x => {
    n++; const en = ENTITIES.find(e => e.id === x[1]);
    TENDERS.push({ id: 'TL-T-' + String(n).padStart(4, '0'), title: x[0], entity: x[1], county: en.county, sector: en.sector, category: x[2], method: x[3], published: x[4], closing: x[5], est: x[6], source: src(n), contractId: null });
  });
  // generated tenders
  for (let i = 0; i < 32; i++) {
    n++;
    const en = ENTITIES[(i + 3) % 10];
    const tpl = pick(TPL[en.sector]);
    const title = tpl[0].replace('{p}', pick(places)).replace('{n}', 1 + Math.floor(R() * 6));
    const published = addDays('2026-05-04', Math.floor(R() * 190));
    const closing = addDays(published, 21 + Math.floor(R() * 24));
    const method = R() < 0.72 ? 'Open tender' : pick(METHODS.slice(1));
    const base = tpl[1] === 'Works' ? 30e6 + R() * 140e6 : tpl[1] === 'Goods' ? 4e6 + R() * 40e6 : 3e6 + R() * 25e6;
    const est = R() < 0.25 ? null : Math.round(base / 1e5) * 1e5;
    const cancelled = R() < 0.06;
    const tid = 'TL-T-' + String(n).padStart(4, '0');
    const t = { id: tid, title, entity: en.id, county: en.county, sector: en.sector, category: tpl[1], method, published, closing, est, source: src(n), contractId: null, cancelled };
    if (!cancelled && diffDays(closing, TODAY) > 14 && R() < 0.6) {
      const s = SUPPLIERS[Math.floor(R() * 10)];
      const cid = 'TL-C-' + String(n).padStart(4, '0');
      const val = R() < 0.1 ? null : Math.round((est || base) * (0.88 + R() * 0.16) / 1e4) * 1e4;
      const awarded = addDays(closing, 25 + Math.floor(R() * 30));
      CONTRACTS.push({ id: cid, tenderId: tid, supplier: s.id, entity: en.id, value: val, awarded, endPlan: addDays(awarded, 150 + Math.floor(R() * 150)), bidders: R() < 0.15 ? null : 2 + Math.floor(R() * 7), variations: [], extensions: [], completion: null, source: src(n, { ref: 'ocds-syn-' + String(n).padStart(4, '0') + '/award' }) });
      t.contractId = cid;
    }
    TENDERS.push(t);
  }
  TENDERS.forEach(t => {
    if (t.cancelled) t.status = 'Cancelled';
    else if (t.contractId) t.status = 'Awarded';
    else { const r = diffDays(TODAY, t.closing); t.status = r < 0 ? 'Closed' : r <= 7 ? 'Closing soon' : 'Open'; }
  });

  /* ---------- Indicators: definitions + reproducible calculation from the fixture ---------- */
  const INDICATOR_DEFS = [
    { id: 'I1', name: 'Missing publication information', short: 'Key fields absent', rule: 'An award record lacks one or more of: contract value, number of bidders, award date.', inputs: 'contract.value, contract.bidders, contract.awarded', threshold: '1 or more fields missing', confidence: 'High when the record exists but the field is empty; never computed when the whole record is absent (that is a coverage matter, not an indicator).', caveat: 'Entities may be legally permitted to withhold some fields (for example restricted procurement). A missing field is not evidence of wrongdoing.' },
    { id: 'I2', name: 'Repeated awards to one supplier', short: 'Concentration of awards', rule: 'One supplier received at least 3 awards from the same entity within 12 months AND at least 40% of that entity’s published award value in the period.', inputs: 'contracts by entity, supplier, award date, value', threshold: '≥ 3 awards and ≥ 40% share', confidence: 'High if ≥ 5 comparable awards from that entity are published; Medium if 3–4; Low if the entity’s publication rate is under 75%.', caveat: 'Frameworks, specialised works or small supplier markets can legitimately yield repeat awards.' },
    { id: 'I3', name: 'Large contract variation', short: 'Cumulative value change', rule: 'Recorded variations increase the contract value by more than 15% of the original award value.', inputs: 'contract.value, contract.variations[]', threshold: '> 15% cumulative increase', confidence: 'High when each variation is linked to a published amendment record; Medium otherwise.', caveat: 'Variations may reflect approved scope changes. Reasons are shown where the record gives them.' },
    { id: 'I4', name: 'Unusual pricing', short: 'Value far from comparables', rule: 'Award value is more than 2× or less than 0.4× the median of at least 8 comparable awards (same category and sector).', inputs: 'contract.value, tender.category, tender.sector', threshold: 'Outside 0.4×–2× median, n ≥ 8', confidence: 'Medium at best; Low when comparables differ in scale. Not computed when fewer than 8 comparables exist.', caveat: 'Comparables are coarse. Scope, location and quantity differ. Design prototype shows this indicator only in the methodology page (not enough comparable fixtures).' },
    { id: 'I5', name: 'Limited competition', short: 'Few bidders', rule: 'Where the number of bidders is published: 2 or fewer bidders on an open tender.', inputs: 'contract.bidders, tender.method', threshold: '≤ 2 bidders', confidence: 'Medium when bidders is published; not computed when it is absent.', caveat: 'Thin markets (remote counties, specialised goods) can have few bidders for legitimate reasons.' },
    { id: 'I6', name: 'Repeated time extensions', short: 'Multiple extensions', rule: 'Two or more recorded time extensions on one contract.', inputs: 'contract.extensions[]', threshold: '≥ 2 extensions', confidence: 'High when extensions are published amendment records.', caveat: 'Extensions may be requested for weather, access or client-caused delay.' },
    { id: 'I7', name: 'Incomplete entity reporting', short: 'Low publication rate', rule: 'Share of an entity’s expected notices that are published on the portal is under 75%.', inputs: 'entity.pubRate (published ÷ expected, from the reporting period)', threshold: '< 75%', confidence: 'Medium. The denominator (expected notices) depends on annual procurement plans, which are themselves not always published.', caveat: 'This is about reporting completeness, not about any supplier or official.' },
    { id: 'I8', name: 'Missing completion documentation', short: 'No completion record', rule: 'Planned end date (plus recorded extensions) has passed and no completion record is published.', inputs: 'contract.endPlan, contract.extensions[], contract.completion', threshold: 'End date passed by more than 30 days with no completion record', confidence: 'Medium. Completion may be documented off-portal.', caveat: 'Absence from the portal is not proof that the work is incomplete.' }
  ];
  const fd = s => { const [y, m, d2] = s.split('-'); return +d2 + ' ' + ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][+m - 1] + ' ' + y; };
  const sum = a => a.reduce((x, y) => x + y, 0);
  function contractEnd(c) { return addDays(c.endPlan, sum(c.extensions.map(x => x.days))); }
  function computeIndicators() {
    const out = [];
    const add = (def, subjType, subjId, conf, summary, records, extra) => out.push(Object.assign({ id: def + '-' + subjType + '-' + subjId, def, subjType, subjId, confidence: conf, summary, records, computed: TODAY }, extra || {}));
    CONTRACTS.forEach(c => {
      const miss = []; if (c.value == null) miss.push('contract value'); if (c.bidders == null) miss.push('number of bidders');
      if (miss.length) add('I1', 'contract', c.id, 'High', 'Fields not published: ' + miss.join(', ') + '.', [c.id, c.tenderId]);
      const orig = c.value, vsum = sum(c.variations.map(v => v.amount));
      if (orig && vsum / orig > 0.15) add('I3', 'contract', c.id, 'High', 'Recorded variations add ' + (vsum / orig * 100).toFixed(1) + '% to the original value (' + c.variations.length + ' amendments).', [c.id].concat(c.variations.map(v => v.ref)), { calc: { orig, vsum, pct: vsum / orig } });
      const t = TENDERS.find(x => x.id === c.tenderId);
      if (c.bidders != null && c.bidders <= 2 && t.method === 'Open tender') add('I5', 'contract', c.id, 'Medium', 'Open tender with ' + c.bidders + ' published bidders.', [c.id, c.tenderId]);
      if (c.extensions.length >= 2) add('I6', 'contract', c.id, 'High', c.extensions.length + ' time extensions totalling ' + sum(c.extensions.map(x => x.days)) + ' days.', [c.id]);
      if (!c.completion && diffDays(contractEnd(c), TODAY) > 30) add('I8', 'contract', c.id, 'Medium', 'End date ' + fd(contractEnd(c)) + ' passed ' + diffDays(contractEnd(c), TODAY) + ' days ago; no completion record published.', [c.id]);
    });
    ENTITIES.forEach(e => {
      const cs = CONTRACTS.filter(c => c.entity === e.id && c.value);
      const tot = sum(cs.map(c => c.value));
      SUPPLIERS.forEach(s => {
        const mine = cs.filter(c => c.supplier === s.id);
        const share = tot ? sum(mine.map(c => c.value)) / tot : 0;
        if (mine.length >= 3 && share >= 0.4) add('I2', 'supplier', s.id, e.pubRate < 75 ? 'Low' : mine.length >= 5 ? 'High' : 'Medium', mine.length + ' awards from ' + e.name + ', ' + (share * 100).toFixed(0) + '% of its published award value in the fixture window.', mine.map(c => c.id), { entity: e.id, share });
      });
      if (e.pubRate < 75) add('I7', 'entity', e.id, 'Medium', 'Published ' + e.pubRate + '% of expected notices in the reporting period (' + e.expected + ' expected).', [], {});
    });
    return out;
  }
  const INDICATORS = computeIndicators();

  /* ---------- Projects / map ---------- */
  const PROJECTS = [
    { id: 'P01', title: 'Lakeside Water Treatment Extension, Phase II', entity: 'E01', contract: 'TL-C-0001', lon: 34.76, lat: -0.1, county: 'Kisumu', official: 'In progress per entity report (Oct 2026)', inspections: [{ date: '2026-08-14', by: 'Synthetic Works Inspectorate', finding: 'Filter bed structures observed at roughly 70% of design height.' }], obs: [{ id: 'O-1', date: '2026-10-29', by: 'Field contributor C-014', note: 'Site fenced; two excavators on site on a weekday morning; no signboard visible with contract details.', photos: 2, status: 'Published' }] },
    { id: 'P02', title: 'Highland feeder road lot 3', entity: 'E02', contract: 'TL-C-0002', lon: 36.95, lat: -0.42, county: 'Nyeri', official: 'Complete — certificate CC-SYN-118', inspections: [{ date: '2026-11-04', by: 'Synthetic Roads Inspectorate', finding: 'Surfacing complete; drainage minor snags noted.' }], obs: [] },
    { id: 'P03', title: 'Grading of 42 km access roads', entity: 'E02', contract: 'TL-C-0004', lon: 37.05, lat: -0.2, county: 'Nyeri', official: 'In progress per entity report (Sep 2026)', inspections: [], obs: [{ id: 'O-2', date: '2026-11-15', by: 'Field contributor C-022', note: 'Gravelled section near market is passable; one stretch not yet graded.', photos: 3, status: 'Published' }, { id: 'O-3', date: '2026-11-21', by: 'Field contributor C-031', note: 'Photo of culvert headwall with visible cracks.', photos: 1, status: 'Pending review' }] },
    { id: 'P04', title: 'Savanna dispensary renovation', entity: 'E04', contract: null, lon: 35.87, lat: -1.08, county: 'Narok', official: 'Planned — no contract record found', inspections: [], obs: [] },
    { id: 'P05', title: 'Classroom block, Mavuno cluster', entity: 'E05', contract: null, lon: 36.07, lat: -0.3, county: 'Nakuru', official: 'Tender open — not started', inspections: [], obs: [] },
    { id: 'P06', title: 'Berth approach dredging', entity: 'E03', contract: null, lon: 39.66, lat: -4.05, county: 'Mombasa', official: 'In progress per entity report (Nov 2026)', inspections: [{ date: '2026-09-30', by: 'Synthetic Marine Inspectorate', finding: 'Dredging depth survey within tolerance.' }], obs: [] },
    { id: 'P07', title: 'Kaskazini irrigation canal, section 2', entity: 'E07', contract: null, lon: 35.6, lat: 3.1, county: 'Turkana', official: 'Delayed — entity extension noted', inspections: [], obs: [{ id: 'O-4', date: '2026-10-02', by: 'Field contributor C-009', note: 'Canal lining stops about 300 m short of the pump house.', photos: 2, status: 'Published' }] },
    { id: 'P08', title: 'Ward footbridge, Bandari', entity: 'E08', contract: null, lon: 39.85, lat: -3.63, county: 'Kilifi', official: 'Complete per entity report', inspections: [], obs: [] },
    { id: 'P09', title: 'Rural electrification cluster', entity: 'E09', contract: null, lon: 39.64, lat: -0.45, county: 'Garissa', official: 'In progress per entity report (Aug 2026)', inspections: [], obs: [] },
    { id: 'P10', title: 'Street-lighting retrofit, zone 2', entity: 'E06', contract: null, lon: 36.82, lat: -1.29, county: 'Nairobi', official: 'Complete per entity report', inspections: [{ date: '2026-10-08', by: 'Synthetic Urban Inspectorate', finding: '86 of 90 luminaires operating at inspection.' }], obs: [] }
  ];

  /* ---------- Synthetic aggregate for analytics (NOT the fixture list) ---------- */
  const RA = rng(77);
  const COUNTY_STATS = {};
  COUNTY_LIST.forEach(c => { const cov = Math.round(35 + RA() * 62); const contracts = Math.round(8 + RA() * 90); COUNTY_STATS[c] = { contracts, value: Math.round(contracts * (6 + RA() * 38) * 1e6 / 1e6) * 1e6 * 1, coverage: cov }; });
  const AGG = {
    label: 'Synthetic aggregate of 2,418 recorded contracts, FY2025/26', contracts: 2418, value: 61.9e9,
    coverage: { entitiesReporting: 412, entitiesExpected: 703, pct: 59, note: 'Entities that published at least one award notice in the period (synthetic figures).' },
    monthly: [['Jul', 3.1], ['Aug', 4.4], ['Sep', 5.2], ['Oct', 5.9], ['Nov', 4.8], ['Dec', 3.7], ['Jan', 4.9], ['Feb', 5.6], ['Mar', 6.8], ['Apr', 5.3], ['May', 5.7], ['Jun', 6.5]],
    methods: [['Open tender', 71], ['Request for quotation', 14], ['Restricted tender', 9], ['Direct procurement', 6]],
    sectors: [['Roads', 17.4], ['Water', 11.8], ['Health', 9.6], ['Education', 7.9], ['Energy', 6.8], ['Urban services', 4.1], ['Agriculture', 2.9], ['Other', 1.4]],
    topEntities: [['Mlima Municipal Services Board', 5.9], ['Highland Rural Roads Directorate', 4.7], ['Ziwa Basin Water Works Co.', 4.1], ['Rift Schools Infrastructure Unit', 3.2], ['Pwani Ports & Jetties Agency', 2.8], ['Tana Energy Distribution Unit', 2.2]],
    variation: [['0–5%', 61], ['5–15%', 24], ['15–30%', 11], ['>30%', 4]],
    completeness: [['Award value', 83], ['Bidder count', 52], ['Award date', 94], ['Variation records', 38], ['Completion record', 29]]
  };

  /* ---------- Workspace, admin, misc ---------- */
  const SAVED = [
    { id: 'SS1', name: 'Roads — Nyeri, open or closing soon', query: { sector: 'Roads', county: 'Nyeri' }, alerts: 'Daily email', last: '2026-11-26', newCount: 2 },
    { id: 'SS2', name: 'Water works above KES 50M', query: { sector: 'Water', vmin: '50000000' }, alerts: 'Weekly digest', last: '2026-11-24', newCount: 0 },
    { id: 'SS3', name: 'Restricted tenders in health', query: { sector: 'Health', method: 'Restricted tender' }, alerts: 'None', last: '2026-11-20', newCount: 1 }
  ];
  const COLLECTIONS = [
    { id: 'C1', name: 'Lakeside water extension — evidence file', items: [{ type: 'contract', ref: 'TL-C-0001', note: 'Value 184.6M vs estimate 175.0M; two variations.' }, { type: 'indicator', ref: 'I3-contract-TL-C-0001', note: 'Cumulative variation exceeds threshold.' }, { type: 'observation', ref: 'O-1', note: 'Citizen observation, not an official finding.' }], updated: '2026-11-25', shared: 'Private' },
    { id: 'C2', name: 'Highland roads — award concentration', items: [{ type: 'supplier', ref: 'S01', note: 'Three awards from one entity.' }], updated: '2026-11-18', shared: 'Shared with 2 colleagues' }
  ];
  const CORRECTIONS = [
    { id: 'CR-018', date: '2026-11-24', target: 'Supplier S02 — address', by: 'Supplier representative (unverified)', status: 'Under review', text: 'Registered office address changed in March 2026; evidence document attached.' },
    { id: 'CR-017', date: '2026-11-21', target: 'Contract TL-C-0003 — variation reason', by: 'Public submitter', status: 'Awaiting evidence', text: 'Reason text appears truncated against the original notice.' },
    { id: 'CR-016', date: '2026-11-12', target: 'Entity E08 — name', by: 'Entity officer (email verified)', status: 'Accepted', text: 'Committee renamed; official gazette reference supplied.' }
  ];
  const RUNS = [
    { id: 'RUN-0042', source: 'OCDS JSONL file import (synthetic fixture)', when: '2026-11-20 06:00', status: 'Succeeded', rows: 4812, ok: 4790, rejected: 22, note: '22 rows failed validation: missing buyer name (14), invalid date (8).' },
    { id: 'RUN-0041', source: 'OCDS JSONL file import (synthetic fixture)', when: '2026-11-13 06:00', status: 'Succeeded with warnings', rows: 4710, ok: 4701, rejected: 9, note: '9 rows quarantined; see rejection report.' },
    { id: 'RUN-0040', source: 'PPIP live adapter (disabled)', when: '—', status: 'Not enabled', rows: 0, ok: 0, rejected: 0, note: 'Disabled until PPRA confirms reuse terms in writing.' },
    { id: 'RUN-0039', source: 'OCDS JSONL file import (synthetic fixture)', when: '2026-11-06 06:00', status: 'Failed', rows: 0, ok: 0, rejected: 0, note: 'Schema validation error: file truncated (unexpected end of gzip stream). Previous data left untouched.' }
  ];
  const USERS = [
    { id: 'U1', name: 'Amina Wafula (demo)', email: 'amina@example.test', role: 'Analyst', mfa: true, last: '2026-11-27' },
    { id: 'U2', name: 'Brian Otieno (demo)', email: 'brian@example.test', role: 'Analyst', mfa: true, last: '2026-11-26' },
    { id: 'U3', name: 'Faith Chebet (demo)', email: 'faith@example.test', role: 'Admin', mfa: true, last: '2026-11-27' },
    { id: 'U4', name: 'Field contributor C-014 (demo)', email: 'c014@example.test', role: 'Field contributor', mfa: false, last: '2026-10-29' },
    { id: 'U5', name: 'Editor — legal review (demo)', email: 'editor@example.test', role: 'Editor', mfa: true, last: '2026-11-22' }
  ];
  const AUDIT = [
    ['2026-11-27 08:12', 'Faith Chebet', 'Accepted correction CR-016', 'Entity E08'],
    ['2026-11-26 17:40', 'Amina Wafula', 'Exported 38 records (CSV) with manifest', 'Saved search SS1'],
    ['2026-11-26 15:02', 'Editor — legal review', 'Approved report RPT-0007 for release', 'Report'],
    ['2026-11-25 09:30', 'Faith Chebet', 'Changed role of U2 from Viewer to Analyst', 'User'],
    ['2026-11-24 10:11', 'System', 'Import RUN-0042 finished: 22 rows rejected', 'Ingestion']
  ];
  const NOTIFS = [
    { id: 'N1', when: '2026-11-27 07:00', title: 'Saved search “Roads — Nyeri” has 2 new tenders', link: '#/tenders?sector=Roads&county=Nyeri', unread: true },
    { id: 'N2', when: '2026-11-26 18:00', title: 'Tender TL-T-0007 closes in 3 days', link: '#/tender/TL-T-0007', unread: true },
    { id: 'N3', when: '2026-11-25 06:30', title: 'Contract TL-C-0001 has a new recorded amendment', link: '#/contract/TL-C-0001', unread: false },
    { id: 'N4', when: '2026-11-20 06:05', title: 'Import RUN-0042 completed with 22 rejected rows', link: '#/w/ingestion', unread: false }
  ];
  const REPORTS = [
    { id: 'RPT-0007', title: 'Award concentration, Highland roads (draft for editor review)', by: 'Amina Wafula', when: '2026-11-26', status: 'Approved by editor', pages: 6 },
    { id: 'RPT-0006', title: 'Variations over 15% in water works, FY2025/26', by: 'Brian Otieno', when: '2026-11-19', status: 'Awaiting legal review', pages: 9 }
  ];

  return { TODAY, DATASET, ENTITIES, SUPPLIERS, TENDERS, CONTRACTS, INDICATOR_DEFS, INDICATORS, PROJECTS, COUNTIES, COUNTY_LIST, COUNTY_STATS, AGG, SECTORS, METHODS, SAVED, COLLECTIONS, CORRECTIONS, RUNS, USERS, AUDIT, NOTIFS, REPORTS, diffDays, addDays, contractEnd, sum };
})();
