import fs from 'node:fs/promises';
const out=new URL('../build/showcase/',import.meta.url);await fs.mkdir(out,{recursive:true});
const pages=await (await fetch('http://127.0.0.1:9237/json/list')).json();
const ws=new WebSocket(pages.find(p=>p.type==='page').webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});
let seq=0;const pending=new Map(),errors=[];
ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(m.error):p.resolve(m.result);}else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text+' '+(m.params.exceptionDetails.exception?.description||''));};
const send=(method,params={})=>new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));});
const evaluate=async expression=>{const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value;};
const ready=()=>evaluate(`new Promise(resolve=>{const check=()=>{if(window.EXPERIMENT&&document.querySelectorAll('.comparison-card').length===3)document.fonts.ready.then(()=>resolve(true));else setTimeout(check,40)};check()})`);
const images=()=>evaluate(`Promise.all([...document.images].filter(img=>img.getAttribute('src')).map(async img=>{img.loading='eager';try{await img.decode();return {ok:true}}catch{return {ok:false,src:img.currentSrc?.slice(0,90)}}}))`);
function assert(ok,message){if(!ok)throw Error(message);}
await send('Page.enable');await send('Runtime.enable');await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1050,deviceScaleFactor:1,mobile:false});
await send('Page.navigate',{url:'http://127.0.0.1:8127/'});await ready();
let bad=(await images()).filter(x=>!x.ok);assert(!bad.length,'Initial images failed '+JSON.stringify(bad));
const stats=await evaluate(`({title:document.title,cases:EXPERIMENT.cases.length,rows:document.querySelectorAll('#result-rows tr').length,overflow:document.documentElement.scrollWidth>innerWidth,body:document.body.innerText.includes('64')})`);assert(stats.cases===11&&stats.rows===3&&!stats.overflow,'Desktop structure/overflow '+JSON.stringify(stats));
const cases=await evaluate('EXPERIMENT.cases.map(c=>c.id)');let visited=0;
for(const id of cases){
 await evaluate(`document.querySelector('[data-case="${id}"]').click();true`);
 for(const repeat of [1,2])for(const stage of ['first','selected']){
  const rendered=await evaluate(`document.querySelector('[data-repeat="${repeat}"]').click();document.querySelector('[data-stage="${stage}"]').click();document.querySelectorAll('.comparison-card').length`);assert(rendered===3,'Missing comparison cards '+id);bad=(await images()).filter(x=>!x.ok);assert(!bad.length,'Images '+id+JSON.stringify(bad));visited++;
 }
}
await evaluate(`document.querySelector('[data-case="I07"]').click();document.querySelector('[data-repeat="1"]').click();document.querySelector('[data-stage="selected"]').click();document.querySelector('[data-action="details"][data-method="intent_analogy"]').click();true`);
assert(await evaluate(`document.querySelector('#detail-dialog').open&&document.querySelector('#detail-body').innerText.includes('字段怎样控制图形')`),'Details modal failed');
await evaluate(`document.querySelector('#detail-close').click();document.querySelector('[data-action="repair"][data-method="intent_analogy"]').click();true`);assert(await evaluate(`document.querySelector('.repair-grid')!==null`),'Repair comparison failed');await images();
await evaluate(`document.querySelector('#detail-close').click();document.querySelector('[data-action="data"]').click();true`);assert(await evaluate(`document.querySelector('#detail-body .mini-table tbody').rows.length===4`),'Data table failed');
await evaluate(`document.querySelector('#detail-close').click();document.querySelector('#hero-open').click();true`);assert(await evaluate(`document.querySelector('#image-dialog').open`),'Image dialog failed');await images();await evaluate(`document.querySelector('#zoom-in').click();true`);assert(await evaluate(`document.querySelector('#zoom-value').textContent==='125%'`),'Zoom failed');await evaluate(`document.querySelector('#image-close').click();window.scrollTo(0,0);true`);
await images();let shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await fs.writeFile(new URL('desktop.png',out),Buffer.from(shot.data,'base64'));
await evaluate(`window.scrollTo({top:document.querySelector('#cases').offsetTop-95,behavior:'instant'});true`);shot=await send('Page.captureScreenshot',{format:'png'});await fs.writeFile(new URL('desktop-cases.png',out),Buffer.from(shot.data,'base64'));
await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});await evaluate(`document.querySelector('[data-case="I04"]').click();window.scrollTo(0,0);true`);await images();const mobile=await evaluate(`({overflow:document.documentElement.scrollWidth>innerWidth,width:innerWidth,scroll:document.documentElement.scrollWidth})`);assert(!mobile.overflow,'Mobile overflow '+JSON.stringify(mobile));
shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await fs.writeFile(new URL('mobile.png',out),Buffer.from(shot.data,'base64'));
await evaluate(`window.scrollTo({top:document.querySelector('#case-content').getBoundingClientRect().top+scrollY-85,behavior:'instant'});true`);shot=await send('Page.captureScreenshot',{format:'png'});await fs.writeFile(new URL('mobile-cases.png',out),Buffer.from(shot.data,'base64'));
await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1050,deviceScaleFactor:1,mobile:false});await send('Page.navigate',{url:'http://127.0.0.1:8127/analogy-experiment-report.html'});await ready();bad=(await images()).filter(x=>!x.ok);assert(!bad.length,'Offline document image failure');assert(await evaluate(`EXPERIMENT.assets[Object.keys(EXPERIMENT.assets)[0]].startsWith('data:')`),'Offline assets not embedded');
assert(!errors.length,'Browser exceptions '+JSON.stringify(errors));
const report={passed:true,cases_checked:cases.length,case_version_states_checked:visited,comparison_cards_checked:visited*3,desktop:stats,mobile,offline_html:true,interactions:['case selection','initial/final toggle','repetition toggle','scene and review modal','repair comparison','data table','image zoom'],browser_exceptions:errors};
await fs.writeFile(new URL('qa.json',out),JSON.stringify(report,null,2));console.log(JSON.stringify(report));ws.close();
