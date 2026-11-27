import { chromium } from '../.tools/node_modules/playwright/index.mjs'; import fs from 'fs';
const exe = process.env.HOME + '/Library/Caches/ms-playwright/chromium-1243/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
const b = await chromium.launch({ executablePath: exe }); const p = await b.newPage({ viewport: { width: 1700, height: 900 } });
for (const f of fs.readdirSync('design/wireframes').filter(x => /^\d\d-.*\.html$/.test(x))) { await p.goto('http://localhost:4320/wireframes/' + f); await p.screenshot({ path: 'design/wireframes/' + f.replace('.html', '.png'), fullPage: true }); }
await b.close();
