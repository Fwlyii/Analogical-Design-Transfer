"""Render the actual offline UI; use a temporary local Chromium profile only."""
from prepare import *
from playwright.sync_api import sync_playwright
import base64
out=OUT
with sync_playwright() as a:
    b=a.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
    p=b.new_page(viewport={'width':1430,'height':980},accept_downloads=True)
    p.on('pageerror',lambda err:print('Browser error:',err))
    p.route('https://**/*',lambda r:r.abort())
    p.goto((out/'v36-editor.html').as_uri(),timeout=60000)
    p.evaluate('window.ready')
    print(p.title())
    quick='--quick' in sys.argv
    for k in read(D/'settings.json'):
        p.evaluate('(k)=>API.start(k)',k)
        data={}
        for mode in (['base'] if quick else ['base','plain','flat','swap','edit','both','zero','max']):
            obj=p.evaluate("""async ([k,m])=>{
                await API.start(k);
                const z=API.db.scenes[k], s=API.state;
                if(['swap','both'].includes(m))s.alt=true;
                if(['edit','both'].includes(m)){s.sim=true;s.data.values=[...z.s.demo]}
                if(['zero','max'].includes(m)){s.sim=true;s.data.values.fill(m==='zero'?0:z.s.max)}
                if(['flat','plain'].includes(m))s.mode=m;
                API.entries();
                let a=await API.paint();
                let c=document.getElementById('art');
                if(m==='base')return {trace:a,url:c.toDataURL('image/png')};
                let small=document.createElement('canvas');small.width=small.height=1000;
                small.getContext('2d').drawImage(c,0,0,1000,1000);
                return {trace:a,url:small.toDataURL('image/jpeg',.947)}
            }""",[k,mode])
            data[mode]=obj['trace']
            if obj['trace']['issues']:print(k,mode,obj['trace']['issues'])
            assert not obj['trace']['issues']
            dest=D/k/(mode+('.png' if mode=='base' else '.jpg'))
            dest.write_bytes(base64.b64decode(obj['url'].split(',')[1]))
        save(D/k/'geometry.json',data)
        print(k,'ok',flush=True)
    p.evaluate('API.start("deep")')
    p.screenshot(path=str(out/'v36-ui.png'))
    if not quick:
        p.locator('#entries input[type=number]').first.fill('9100')
        assert p.evaluate('audit.layout[0].v')==9100
        p.locator('#entries input[type=text]').first.fill('样品甲')
        p.locator('#swap').click()
        assert p.evaluate('audit.layout[0].asset')=='rov'
        for button in ['json','save']:
            with p.expect_download() as info:p.locator('#'+button).click()
            file=info.value.path()
            assert file.stat().st_size>100
            if button=='json':
                saved=read(file)
                assert saved['data']['labels'][0]=='样品甲' and saved['data']['values'][0]==9100
                p.locator('#reset').click()
                p.locator('#jsonfile').set_input_files(str(file))
                p.wait_for_function('audit.layout[0].v===9100 && audit.layout[0].name==="样品甲"')
        p.locator('#file').set_input_files(str(D/'sky/plate.png'))
        p.wait_for_function('!!API.state.user')
        p.locator('#clear').click()
        assert p.evaluate('!API.state.user')
        for width in [390,1024,1440]:
            p.set_viewport_size({'width':width,'height':880})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        print('Round trip, buttons, file input, widths verified')
    b.close()
