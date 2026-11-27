// Minimal static server for the prototype (dev only). Usage: node tools/serve.mjs [dir] [port]
import http from 'http'; import fs from 'fs'; import path from 'path';
const dir = path.resolve(process.argv[2] || 'design'); const port = +(process.argv[3] || 4320);
const types = {'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript','.json':'application/json','.svg':'image/svg+xml','.png':'image/png','.md':'text/plain; charset=utf-8'};
http.createServer((req,res)=>{ let u = decodeURIComponent(req.url.split('?')[0]); if(u.endsWith('/')) u+='index.html'; const f = path.join(dir,u); if(!f.startsWith(dir)||!fs.existsSync(f)||fs.statSync(f).isDirectory()){res.writeHead(404);return res.end('not found');} res.writeHead(200,{'Content-Type':types[path.extname(f)]||'application/octet-stream','Cache-Control':'no-store'}); fs.createReadStream(f).pipe(res); }).listen(port,()=>console.log('serving',dir,'on',port));
