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
 if(f.startsWith('/data/trivia')&&name=='loadfail'){r.statusCode=500;return r.end()}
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
  if(name=='hist'){for(const y of ['h117','h1279','h1500','h1700']){   // 昔の世界のパズル
     await p.evaluate(async y=>{level='normal';goHome();await startGame(GROUPS.flatMap(g=>g.sets).find(s=>s.key==y))},y);await p.waitForTimeout(200);if(shots)await p.screenshot({path:`${shots}/${y}-start.png`});
     const r=await p.evaluate(y=>{const G0=G.pieces,ids=new Set(G0.map(q=>q.id));return{n:G0.length==COUNTS[y],u:ids.size==G0.length,s:STARTS[y].filter(i=>!ids.has(i)),sym:G0.every(q=>q.n.every(k=>G0[k].n.includes(q.k))),d:G0.every(q=>q.d.length>10&&q.b[2]>0)}},y);ok(r.n&&r.u&&!r.s.length&&r.sym&&r.d,`${y} データ `+JSON.stringify(r));
     await play(999);await done();await p.waitForTimeout(1100);if(shots)await p.screenshot({path:`${shots}/${y}-done.png`});ok(await vis()&&(await p.textContent('#done-head')).includes('かんせい'),y+' 完成・豆知識 '+await nm());
     const t=await p.evaluate(()=>{const ks=G.triviaOrder.map(triviaKey);return{miss:G.pieces.filter(q=>!G.trivia[triviaKey(q)]).map(q=>q.name),dup:ks.length-new Set(ks).size,ids:G.triviaOrder.length}});ok(!t.miss.length&&!t.dup&&t.ids>10,`${y} 全ピースに豆知識・「つぎ」で同じ国が続かない `+JSON.stringify(t));
     await p.click('#trivia-next');ok((await tx()).length>9,'つぎの話 '+await nm());const en=await p.evaluate(()=>G.pieces.filter(q=>/[A-Za-zÀ-ỹ]/.test(q.name)||!q.name).map(q=>q.name)),dn=await p.evaluate(()=>G.pieces.length-new Set(G.pieces.map(q=>q.name)).size);ok(!en.length&&!dn,`${y} 国名は全部日本語で、同じ名前が無い `+en);
     // いちばん長い見出しといちばん長い文でも、パネルが画面に収まり、地図と重ならない
     const w=await p.evaluate(()=>{const L=q=>q.name.length,q=G.pieces.reduce((a,b)=>L(a)>L(b)?a:b);showTrivia(q);const T=Object.values(G.trivia).flat().reduce((a,b)=>a.length>b.length?a:b);$('trivia-text').textContent=T;const d=document.querySelector('#done .panel').getBoundingClientRect(),n=$('trivia-next').getBoundingClientRect(),h=document.querySelector('#done h2').getBoundingClientRect();return{name:$('trivia-name').textContent,ok:d.left>=0&&d.right<=innerWidth&&d.bottom<=innerHeight&&n.right<=d.right&&n.height<44&&h.top>=d.top,top:d.top}});const mb=await p.locator('#layer-placed').boundingBox();ok(w.ok,`${y} 長い見出しが収まる ${w.name}`);ok(mb.y+mb.height<=w.top+1,`${y} 長い見出しでも地図と重ならない ${Math.round(mb.y+mb.height)}/${Math.round(w.top)}`);if(shots)await p.screenshot({path:`${shots}/${y}-long.png`});
     await p.evaluate(async y=>{level='hard';goHome();await startGame(GROUPS.flatMap(g=>g.sets).find(s=>s.key==y))},y);ok(await p.evaluate(()=>G.placedCount==1),y+' むずかしいで始まる')}return}
  if(name.startsWith('trip')||name.startsWith('hist')){   // 陸路の旅。trip=指で運ぶ操作つきの最短、trip-detour=余分な国・最難関・名前なし、trip-long=遠回り・むずかしい、trip-fly=フランスから飛ぶ大陸間、trip-ask=出題の検査
   const go=async key=>{await p.evaluate(k=>startGame(GROUPS.flatMap(g=>g.sets).find(s=>s.key==k)),key)};
   const shot=async n=>{if(shots)await p.screenshot({path:`${shots}/${name}-${n}.png`})};
   if(name.endsWith('-ask')){for(const key of name=='hist-ask'?['trip-h117','trip-h1279','trip-h1500','trip-h1700']:['trip-world','trip-europe','trip-asia_west','trip-africa']){
     const r=await p.evaluate(async key=>{const set=GROUPS.flatMap(g=>g.sets).find(s=>s.key==key),err=[],seen=new Set();await startGame(set);const w=set.hist?G.data:await loadFile('world');
      const fly=(a,b)=>a.id+b.id=='FRAFRA_X'||a.id+b.id=='FRA_XFRA'||a!=b&&a.f&&a.f==b.f,near=(a,b)=>fly(a,b)||a.n.includes(b.k)&&!(a.id+b.id=='NAMZWE'||a.id+b.id=='ZWENAM');let lo=99,hi=0,deck=99;
      for(let i=0;i<60;i++){const t=makeTrip(set,G.pieces,w);if(!t){err.push('出題なし');break}
       const n=t.best.length;lo=Math.min(lo,n);hi=Math.max(hi,n);deck=Math.min(deck,t.deck.length);seen.add(t.from.id+t.to.id);
       if(t.best[0]!=t.from||t.best.at(-1)!=t.to||!t.best.slice(1).every((q,j)=>near(t.best[j],q)))err.push('道すじ '+t.best.map(q=>q.id));
       if(n<set.trip[0]+1||n>set.trip[1]+1)err.push('長さ '+n);
       // 幅優先の結果を、別の方法(1歩ずつ広げる)で確かめる
       let cur=new Set([t.from]),d=1;while(!cur.has(t.to)){const nx=new Set(cur);for(const a of cur)for(const q of G.pieces)if(near(a,q))nx.add(q);cur=nx;d++}
       if(d!=n)err.push(`最短 ${d}≠${n}`);
       if(t.deck.length>TRIP_DECK||t.deck.includes(t.from)||t.deck.includes(t.to)||t.best.slice(1,-1).some(q=>!t.deck.includes(q)))err.push('置き場')}
      // 最短の道すじの国は、最初の表示のまま指が地図の中で届くこと
      for(let i=0;i<25;i++){await startGame(set);const m=svg.getScreenCTM(),b=svg.getBoundingClientRect();
       for(const q of G.trip.ways){if(q.placed)continue;const c=center(q),x=c[0]*m.a+m.e,y=c[1]*m.d+m.f;if(y+LIFT_PX>b.bottom||y<$('trip').getBoundingClientRect().bottom||x<0||x>b.right)err.push('指が届かない '+q.name)}}
      return{err,lo,hi,deck,kinds:seen.size}},key);
     ok(!r.err.length&&r.kinds>25,`${key} ${r.lo}〜${r.hi}か国・置き場${r.deck}枚以上・${r.kinds}通り ${r.err.slice(0,3)}`)}return}
   const detour=name=='trip-detour',long=name=='trip-long';
   if(long)await p.evaluate(()=>{level='hard'});
   if(detour)await p.evaluate(()=>{level='oni';showNames=false});
   const hist=name=='hist-trip';
   if(hist)await go('trip-h1700');else await p.click('.set-btn:has-text("か国の旅")');await p.waitForFunction(()=>G&&G.trip);
   if(name=='trip-fly')ok(await p.evaluate(async()=>{for(let i=0;i<150;i++){const b=G.trip.best.map(q=>q.id),f=b.indexOf('FRA'),x=b.indexOf('FRA_X');if(f>0&&x>0&&f<b.length-1&&x<b.length-1)return true;await startGame(G.set)}return false}),'大陸間の問題が出る');
   ok(await p.isVisible('#trip')&&!await p.isVisible('#hud'),'問題が出る '+await p.textContent('#trip'));
   ok(await p.evaluate(()=>{const b=$('trip').getBoundingClientRect().bottom,w=svg.getBoundingClientRect();return [...document.querySelectorAll('.trip-dot')].every(e=>{const r=e.getBoundingClientRect();return r.top>=b&&r.bottom<=w.bottom&&r.left>=0&&r.right<=360})}),'出発と目的が見える');
   await shot('start');
   if(long){
    // 最短の国を1つ避けた、置き場の国だけで行ける長い道を置く。無い問題なら次の問題へ
    let len=0;for(let i=0;i<30&&!len;i++){len=await p.evaluate(()=>{const t=G.trip,inDeck=q=>q==t.from||q==t.to||t.deck.includes(q);
      for(const x of t.best.slice(1,-1)){const r=tripPath(G.pieces,t.from,t.to,q=>q!=x&&inDeck(q));if(r&&r.length>t.best.length){r.slice(1,-1).forEach(q=>place(q,true));return r.length}}return 0});
     if(!len){await p.evaluate(()=>startGame(G.set));await p.waitForTimeout(200)}}
    ok(len>0,'遠回りの道 '+len+'か国');await done();await p.waitForTimeout(1900);await shot('done');
    ok((await p.textContent('#done-route')).startsWith('点線は最短の例')&&await p.locator('.route.best').count()>0,'最短の例が点線で出る '+await p.textContent('#done-stats'));
    // いちばん長い文でも、地図の場所が残る
    const top=await p.evaluate(async()=>{const w=await loadFile('world');let s='';for(let i=0;i<150;i++){const x='点線は最短の例: '+makeTrip(G.set,G.pieces,w).best.map(q=>q.name).join(' → ');if(x.length>s.length)s=x}
     const e=$('done-route'),old=e.textContent;e.textContent=s;const y=document.querySelector('#done .panel').getBoundingClientRect().top;e.textContent=old;return y});ok(top>240,'最長の文のときのパネル上端 '+Math.round(top));
   }else if(detour){
    await p.evaluate(async()=>{for(let i=0;i<30;i++){const t=G.trip,way=t.best.slice(1,-1),extra=t.deck.find(q=>!t.ways.includes(q)&&q.n.includes(t.from.k)&&!q.n.includes(t.to.k)&&!way.at(-1).n.includes(q.k));if(!extra){await startGame(G.set);continue}place(extra,true);for(const q of way.slice(0,-1))place(q,true);return}throw new Error('余分な国が無い')});
    ok(!await p.evaluate(()=>G.finished),'つながるまで終わらない');
    await p.evaluate(()=>{const t=G.trip;t.best.slice(1,-1).forEach(q=>q.placed||place(q,true))});await done();await p.waitForTimeout(1600);await shot('done');
    ok((await p.textContent('#done-route')).startsWith('道すじは最短。寄り道')&&!await p.locator('.route.best').count()&&!(await p.textContent('#done-best')),'寄り道を知らせる '+await p.textContent('#done-stats'));
   }else{
    // カードをつかんで地図まで運ぶ
    const n=await p.evaluate(()=>G.trip.best.length);
    const carry=async i=>{
     const at=await p.evaluate(i=>{const q=G.trip.best[i];q.card.scrollIntoView({inline:'center'});const r=q.card.getBoundingClientRect(),c=center(q),m=svg.getScreenCTM();return[r.x+42,r.y+50,c[0]*m.a+m.e,c[1]*m.d+m.f+LIFT_PX]},i);
     await p.mouse.move(at[0],at[1]);await p.mouse.down();await p.mouse.move(at[0],at[1]-20);await p.mouse.move(at[2],at[3],{steps:4});await p.waitForTimeout(350);await p.mouse.up();await p.waitForTimeout(100)};
    for(const [i,m] of [[2,'1つ先の国'],[n-2,'目的の隣の国']]){await carry(i);
     ok(await p.evaluate(i=>{const q=G.trip.best[i];return !q.placed&&!q.loose&&!q.card.classList.contains('out')&&G.placedCount==2},i)&&(await p.textContent('#toast')).includes('つながっていません'),m+'は、いきなり置けず置き場に戻る');if(i==2)await shot('refuse')}
    // 最難関で、地図の上で回して向きが合ったときも同じ
    ok(await p.evaluate(()=>{const q=G.trip.best[2],l=level;level='oni';q.rot=315;putLoose(q,0,0);tapLoose(q);level=l;return !q.placed&&!q.loose}),'回して向きが合っても置けない');
    for(let i=1;i<n-1;i++){await carry(i);
     if(i==2)await shot('mid');
     if(name=='trip-fly'&&await p.evaluate(i=>FLIGHT.includes(G.trip.best[i].id)&&FLIGHT.includes(G.trip.best[i+1].id),i)){ok((await p.textContent('#toast')).includes('飛べる'),'飛べると知らせる '+await p.textContent('#toast'));await shot('note')}
     ok(await p.evaluate(i=>G.trip.best[i].placed,i),`${i}枚目がはまる`)}
    await done();await p.waitForTimeout(1600);await shot('done');
    if(name=='trip-fly')ok(await p.locator('.route.fly').count()==1,'飛ぶ道が弧で出る');
    ok((await p.textContent('#done-best')).includes('最短')&&!await p.isVisible('#done-route'),'最短で到着 '+await p.textContent('#done-stats'));
   }
   const m=await p.locator('#layer-trip').boundingBox(),d=await p.locator('#done .panel').boundingBox();ok(m.y+m.height<=d.y+1&&m.y>=46&&d.x>=0,`道すじがパネルの上に収まる ${Math.round(m.y+m.height)}/${Math.round(d.y)}`);
   ok(await vis(),'豆知識が出る '+await nm());await p.click('#done-share');const sh=await p.evaluate(()=>shared.text);ok(sh.includes('陸路の旅')&&sh.includes('→'),'共有 '+sh.replace(/\n/g,' / '));
   const old=await p.evaluate(()=>tripTitle());await p.click('#done-again');await p.waitForFunction(()=>!G.finished);ok(old!=await p.evaluate(()=>tripTitle()),'つぎの旅は別の問題');
   await p.click('#back');await p.waitForSelector('#home',{state:'visible'});await shot('home');ok((await p.textContent('#groups')).includes(`最短で到着 ${detour||long?0:1}回 / 1回`),'記録が残る');
   await p.click('text=関東');await p.waitForFunction(()=>G&&!G.trip);ok(!await p.isVisible('#trip')&&await p.textContent('#progress')==(detour||long?'1/7':'0/7'),'ふつうのパズルに戻れる');return}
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
