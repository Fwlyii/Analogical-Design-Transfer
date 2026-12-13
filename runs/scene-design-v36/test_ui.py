from prepare import *
from playwright.sync_api import sync_playwright
out=OUT
with sync_playwright() as a:
    b=a.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
    p=b.new_page(viewport={'width':1470,'height':1050},accept_downloads=True)
    p.route('https://**/*',lambda r:r.abort())
    p.goto((out/'v36-ratings.html').as_uri())
    for j in range(15):
        p.wait_for_function('document.getElementById("left").naturalWidth && document.getElementById("right").naturalWidth')
        for row in p.locator('main div').all():row.locator('button').last.click()
        if j<14:p.locator('#go').click()
        else:
            with p.expect_download() as info:p.locator('#go').click()
            assert len(read(info.value.path()))==15
    # All-tie responses above are ephemeral click tests only.
    p.goto((out/'v36-editor.html').as_uri())
    p.evaluate('window.ready')
    report=p.evaluate("""async ()=>{
    let seed=36001213;function random(){seed=(1664525*seed+1013904223)>>>0;return seed/4294967296}
    const report={};const c=document.createElement('canvas');c.width=c.height=600;
    for(let k of Object.keys(db.scenes)){
     await API.start(k);
     let d=clone(API.state.data),s=db.scenes[k].s,problems=0,maxErr=0,anchors=0;
     let pc={plate:await pic(k)};for(let name of [...s.shape,s.alt])pc[name]=await pic(name);
     for(let n=0;n<100;n++){
      d.values=d.values.map((_,j)=> +(s.max*(n===0?0:n===1?1:n===2?j%2:random())).toFixed(s.dec||0));
      const {layout,issues}=renderPoster(c,s,d,pc,{alt:n%2===1,sim:true});
      if(issues.length)problems++;
      for(const m of layout){
        let len=s.encoding==='position'?s.dir*((m.y-s.offset*m.h)-s.baseline):m.h;
        maxErr=Math.max(maxErr,Math.abs(m.v-len/s.scale*s.max));
        anchors++
      }
     }
     report[k]={edits:100,text_issues:problems,anchors,max_roundtrip_error:maxErr};
    }return report}""")
    print(report);save(D/'stress.json',report)
    p.evaluate('API.start("sky")')
    p.locator('#entries input[type=number]').first.fill('680')
    p.locator('#swap').click()
    with p.expect_download() as dl:p.locator('#json').click()
    dl.value.save_as(D/'sample-edit.json')
    b.close()
