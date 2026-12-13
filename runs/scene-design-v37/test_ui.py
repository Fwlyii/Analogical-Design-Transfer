from prepare import *
from playwright.sync_api import sync_playwright
import random
from PIL import Image
test=r"""async ({k,sets})=>{
 await start(k);
 const {t,images}=state, c=document.createElement('canvas');
 c.width=c.height=540;
 const failures=[], radial=[], n=t.labels.length;
 let maxResidual=0;
 for(let [index,values] of sets.entries())for(let alt of [0,1]){
  const {issues,scene}=draw(c,t,images,'D',values,alt,true);
  if(t.family==='radial')radial.push({index,alt,values,scene,old:oldCompile(t,values,alt)});
  for(let i=0;i<n;i++){
   let ms=scene.marks.filter(m=>m.i===i),m=ms[0];
   let found=0;
   if(t.family==='count'){
    found=ms.length;
    ms.forEach((q,j)=>{if(Math.abs(q.y+q.h/2-(j?ms[j-1].y-ms[j-1].h/2:739))>1e-7)issues.push('support')})
   }else if(t.family==='position')found=(m.y+m.offset*m.h/2-(t.dir>0?229:753))*t.dir*t.max/454;
   else if(t.family==='diameter')found=(m?.w||0)*t.max/(n===3?258:203);
   else if(m)found=(Math.hypot(m.x-500,m.y-544)+m.h/2-47)*t.max/257;
   let residual=Math.abs(found-values[i])*100/t.max;
   maxResidual=Math.max(residual,maxResidual);
   if(!Number.isFinite(residual)||residual>1e-7||scene.captions[i].text!==values[i].toFixed(t.dec))issues.push('encoding');
   for(let q of ms){
    const u=Math.abs(Math.cos(q.a)),v=Math.abs(Math.sin(q.a));
    if(Math.min(q.x,1000-q.x)<(u*q.w+v*q.h)/2-1e-7||Math.min(q.y,1000-q.y)<(v*q.w+u*q.h)/2-1e-7)issues.push('edge')
   }
  }
  if(issues.length)failures.push({index,alt,values,issues})
 }
 return {cases:sets.length*2,failures,maxResidual,radial}
}"""
def page(b,name):
    p=b.new_page()
    p.route('https://**/*',lambda r:r.abort())
    p.route('http://**/*',lambda r:r.abort())
    p.goto((OUT/('v37-'+name+'.html')).as_uri(),timeout=90000)
    return p
def editor(b):
    p=page(b,'editor')
    p.evaluate("window.ready")
    p.add_script_tag(content=(D/'layout-first.js').read_text('utf8').replace('function compile(','function oldCompile('))
    summary={}
    for i,(k,t) in enumerate(read(D/'manifest.json').items()):
        seed=37100+i
        rng=random.Random(seed)
        m,n,d=t['max'],len(t['labels']),t['dec']
        sets=[t['values'],[0]*n,[m]*n,[m*(j%2) for j in range(n)]]
        sets.extend([[rng.randint(0,int(m*10**d))/10**d for j in range(n)] for _ in range(96)])
        s=p.evaluate(test,dict(k=k,sets=sets))
        radial=s.pop('radial')
        if radial:save(OUT/('trace-'+k+'.json'),radial)
        s.update(seed=seed,maxResidual=round(s['maxResidual'],9))
        print(k,len(s['failures']),flush=True)
        summary[k]=s
    save(D/'stress.json',summary)
    p.evaluate('start("coins")')
    p.locator('#slots input[type=number]').first.fill("0.01")
    assert "不足" in p.locator('#error').inner_text()
    p.evaluate('start("kite")')
    p.locator('#slots input[type=number]').first.fill("61")
    p.locator("#change").click()
    with p.expect_download() as q:p.locator("#json").click()
    q.value.save_as(D/'sample.json')
    p.locator('#reset').click()
    p.wait_for_function('state.alt===0')
    p.locator('#load').set_input_files(str(D/'sample.json'))
    p.wait_for_function('state.t.values[0]===61&&state.alt===1',timeout=5000)
    with p.expect_download() as q:p.locator("#png").click()
    with Image.open(q.value.path()) as im:assert im.size==(1800,1800)
    p.locator('#plate').set_input_files(str(D/'kite/D.jpg'))
    p.wait_for_function("state.images.plate.src.startsWith('blob:')",timeout=5000)
    p.set_viewport_size({'width':390,'height':844})
    print('mobile width',p.evaluate('document.body.scrollWidth'))
    print('EDITOR OK')
    p.close()
if __name__=='__main__':
    with sync_playwright() as w:
        b=w.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
        if '--rating' in sys.argv:
            from gallery import test_rating
            test_rating(page(b,'ratings'))
        else:editor(b)
        b.close()
