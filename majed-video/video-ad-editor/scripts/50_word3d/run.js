const http=require('http'),fs=require('fs'),path=require('path');const {chromium}=require('playwright');
/* كلمات مجسّمة ثري دي بخلفية شفافة (PNG لكل فريم) تتركب فوق الفيديو — ذهبي gold أو فضي كروم silver أو أحمر red.
   node scripts/50_word3d/run.js <video-ad-editor> <مجلد فيه words3d.json + words.json> <مجلد الفريمات> <من> <إلى> <fps> [أوقات,للمعاينة]
   words3d.json من scripts/45_text3d.py (بخط Anton مثلاً) · words.json:
   {"startY":176,"glints":[[3.82,0.75]],"words":[{"text":"DELIVERY","mat":"gold","t0":2.157,"y":690,"width":760,"dir":-1}]}
   فيزياء (كلمات تطيح وتتكوّم بـRapier): {"dur":8.1,"gravity":2600,"floor":1480,"walls":[60,1020],"words":[{"text":"PAINT","mat":"gold","h":190,"at":6.45,"x":540,"y0":-200,"vy":1900,"angle":-0.35,"spin":2.2}]}
   ← يكتب hits.json (وقت وقوة كل ضربة) للأصوات. الكلمة تنزل ~0.6 ث: at = الضربة − 0.6 وبعدين صحّح من hits.json.
   اختياري لكل كلمة: x مركزها الأفقي (افتراضي 540)، sy مكان تطلع منه بدل startY، t1 وقت تختفي فيه (ترجع للعمق 0.15 ث).
   y بكسل مركز الكلمة النهائي (1080×1920)، startY مكان تطلع منه (ورا الشعار)، dir اتجاه اللفة، glints لمعة تمر بالوقت. */
const [ROOT,PROJ,OUT,t0s,t1s,fpsS,only]=process.argv.slice(2);const FPS=+fpsS;
const T={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json'};
const srv=http.createServer((q,r)=>{let u=decodeURIComponent(q.url.split('?')[0]);let f=u.startsWith('/proj/')?path.join(PROJ,u.slice(6)):path.join(ROOT,u);
 fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);return r.end();}r.writeHead(200,{'Content-Type':T[path.extname(f)]||'application/octet-stream'});r.end(d);});});
srv.listen(0,'127.0.0.1',async()=>{
 const P=JSON.parse(fs.readFileSync(path.join(PROJ,'words.json'),'utf8'));
 const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
 const pg=await b.newPage({viewport:{width:1080,height:1920}});
 pg.on('pageerror',e=>console.log('ERR',e.message));pg.on('console',m=>{if(m.type()==='error')console.log('CONSOLE',m.text())});
 await pg.goto(`http://127.0.0.1:${srv.address().port}/scripts/50_word3d/${P.gravity?'physics':'page'}.html?p=${encodeURIComponent(JSON.stringify(P))}`);
 await pg.waitForFunction('window.READY===true',null,{timeout:60000});
 const hi=await pg.evaluate('window.INFO&&window.INFO.hits?JSON.stringify(window.INFO.hits):null'); if(hi) fs.writeFileSync(path.join(PROJ,'hits.json'),hi);
 console.log('info',await pg.evaluate('JSON.stringify(window.INFO)'));
 const ts=only?only.split(',').map(Number):[];if(!only){for(let n=Math.round(+t0s*FPS);n<Math.round(+t1s*FPS);n++)ts.push(n/FPS);}
 for(const t of ts){const d=await pg.evaluate(t=>window.frame(t),t);fs.writeFileSync(path.join(OUT,`f${String(Math.round(t*FPS)).padStart(4,'0')}.png`),Buffer.from(d.split(',')[1],'base64'));}
 await b.close();srv.close();console.log('done',ts.length);
});
