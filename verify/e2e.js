// 1条件ぶんのE2E: node verify/e2e.js <条件> [スクリーンショットの保存先]
const fs=require('fs'),path=require('path'),os=require('os'),{createServer}=require('http');
const root=path.dirname(__dirname),[,,name,shots]=process.argv;
// playwright は依存に入れず、手元(npm か npx のキャッシュ)にあるものを使う
function find(){try{return require('playwright')}catch{}
 const d=path.join(os.homedir(),'.npm/_npx');for(const x of fs.existsSync(d)?fs.readdirSync(d):[]){try{return require(path.join(d,x,'node_modules/playwright'))}catch{}}
 throw new Error('playwright がない: npx playwright install chromium')}
const {chromium}=find();
const long=name=='longtext';   // 60字の仮の文で、レイアウトの上限を見る
 let bad=0; const ok=(c,m)=>{console.log(c?'ok':'NG',m);if(!c)bad++};
const mock={};for(let i=1;i<=47;i++){const k='JP-'+String(i).padStart(2,'0');mock[k]=[1,2,3,4,5].map(n=>(k+'の'+n+'本目').padEnd(60,'豆知識の長い文'))}
const srv=createServer((q,r)=>{let f=q.url.split('?')[0];if(f=='/')f='/index.html';
 if(f=='/data/trivia.json'&&name=='loadfail'){r.statusCode=500;return r.end()}
 if(f=='/data/trivia.json'&&long){return r.end(JSON.stringify(mock))}
 try{const b=fs.readFileSync(root+f);r.setHeader('content-type',f.endsWith('html')?'text/html':'application/octet-stream');r.end(b)}catch{r.statusCode=404;r.end()}
}).listen(0,'127.0.0.1',async()=>{
 const b=await chromium.launch();
 try{
  const c=await b.newContext({viewport:{width:360,height:640},permissions:['clipboard-read','clipboard-write']}),p=await c.newPage();p.setDefaultTimeout(8000);p.on('pageerror',e=>ok(false,e.message));
  const fx=['full','attack','timeup','timeup0'].includes(name);
  await p.addInitScript(([d,a,copy])=>{localStorage.setItem('chizu.dopa',d);localStorage.setItem('chizu.attack',a);Object.defineProperty(navigator,'share',{configurable:true,value:copy?undefined:async d=>{window.shared=d}})},[fx,fx&&name!='full',name=='copy']);
  await p.goto(`http://localhost:${srv.address().port}/`);
  const play=async(n,hint)=>{await p.evaluate(([n,h])=>{const q=G.pieces.filter(x=>!x.placed);if(h)q[3].hints=1;for(const x of q.slice(0,n))place(x,true,0);return 0},[n,hint])};
  const vis=()=>p.isVisible('#trivia'),nm=()=>p.textContent('#trivia-name'),tx=()=>p.textContent('#trivia-text');
  const done=()=>p.waitForSelector('#done',{state:'visible'});
  await p.click(name=='world'?'text=世界全体':'text=関東');await p.waitForTimeout(name=='world'?1500:300);
  if(name=='copy'){await play(99);await done();await p.click('#done-share');await p.waitForTimeout(200);
   const t=await p.evaluate(()=>navigator.clipboard.readText());ok(t.includes('関東')&&t.includes('https://chizu.ryogaotake.com/'),'コピーされる');ok(await p.textContent('#done-share')=='コピー済み','ボタンで知らせる');return}
  if(name=='world'){await play(999);await done();await p.waitForTimeout(500);if(shots)await p.screenshot({path:`${shots}/world.png`});
   ok(await vis(),'出る: '+await nm());const m=await p.locator('#layer-placed').boundingBox(),d=await p.locator('#done .panel').boundingBox();ok(m.x>=-1&&m.x+m.width<=361&&m.y+m.height<=d.y+1,'世界地図がパネルの上に収まる');
   const miss=await p.evaluate(()=>G.pieces.filter(x=>!(G.trivia[x.id]||[]).length).map(x=>x.name));ok(!miss.length,'全ピースに豆知識 '+miss);return}
  if(name=='loadfail'){await play(9);await done();ok(!await vis(),'読めないとき欄なし');ok(await p.isVisible('#done-again'),'ボタンは出る');return}
  if(name=='timeup0'){await p.evaluate(()=>timeUp());await done();ok(!await vis(),'0枚は欄なし');return}
  if(name=='timeup'){await play(3);await p.evaluate(()=>timeUp());await done();const placed=await p.evaluate(()=>G.pieces.filter(x=>x.placed).map(x=>x.name));
   const got=[];for(let i=0;i<7;i++){got.push(await nm());await p.click('#trivia-next')}
   ok(got.every(x=>placed.includes(x)),'はめた国だけ '+got);ok(new Set(got.slice(0,3)).size==3,'一巡まで重複なし');return}
  await play(99,true);await done();await p.waitForTimeout(500);
  const h=await p.evaluate(()=>G.pieces.find(x=>x.hints).name);ok(await nm()==h,'ヒント優先 '+h);
  const t1=await tx();if(shots)await p.screenshot({path:`${shots}/${name}.png`});
  const box=await p.locator('#done .panel').boundingBox();const mb=await p.locator('#layer-placed').boundingBox();ok(mb.y+mb.height<=box.y+1&&mb.y>=45,`地図がパネルの上 ${Math.round(mb.y)}〜${Math.round(mb.y+mb.height)} / パネル ${Math.round(box.y)} 高さ${Math.round(box.height)}`);
  const got=[h];for(let i=0;i<6;i++){await p.click('#trivia-next');got.push(await nm())}ok(new Set(got).size==7,'つぎ7件が別々');
  const pos=await p.evaluate(()=>{const q=G.pieces.find(x=>x.name=='栃木県'),m=svg.getScreenCTM();return[q.c[0]*m.a+m.e,q.c[1]*m.d+m.f]});
  if(fx)await p.evaluate(()=>{const q=G.pieces.find(x=>x.name=='栃木県');el('path',{d:q.d,class:'gold'},$('layer-gold'))});   // 制覇の演出が重なっていてもタップできること
  await p.mouse.click(...pos);ok(await nm()=='栃木県','地図タップ');const a=await tx();await p.mouse.click(...pos);ok(a!=await tx(),'もう一度タップで次の話');
  await p.click('#done-share');const sh=await p.evaluate(()=>shared.text);ok(sh.includes('関東')&&!sh.includes(t1),'共有の文面は従来どおり');
  await p.click('#done-again');await p.waitForTimeout(300);ok(!await p.isVisible('#done'),'もういちど');await play(99,true);await done();
  ok(true,'再戦 '+await nm());if(await nm()==h)ok(await tx()!=t1,'2回目は別の話');
 }catch(e){ok(false,e.message)}finally{await b.close();srv.close();process.exitCode=bad?1:0}
});
