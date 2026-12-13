from prepare import *
from playwright.sync_api import sync_playwright
import base64,hashlib
proof='--proof' in sys.argv
tasks=read(D/'manifest.json')
with sync_playwright() as a:
    b=a.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
    p=b.new_page(viewport={'width':1440,'height':1024})
    p.route('https://**/*',lambda r:r.abort())
    p.on('pageerror',lambda err:print('Browser error',err))
    p.goto((OUT/'v37-editor.html').as_uri(),timeout=90000)
    p.evaluate('window.ready')
    info={}
    for k,t in tasks.items():
        p.evaluate('k=>start(k)',k)
        masks={}
        for tag in ['D'] if proof else ['D','A','B','C','edit','swap','both']:
            result=p.evaluate("""tag=>{
                const {t,images}=state;
                let v=['edit','both'].includes(tag)?t.demo:t.values, alt=+(['swap','both'].includes(tag));
                let c=document.createElement('canvas');c.width=c.height=1280;
                let r=draw(c,t,images,tag.length===1?tag:'D',v,alt,v===t.demo);
                return {url:c.toDataURL('image/jpeg',.932),trace:r}
            }""",tag)
            dest=D/k/('proof.jpg' if proof else tag+'.jpg')
            dest.write_bytes(base64.b64decode(result['url'].split(',')[1]))
            masks[tag]=result['trace']
        info[k]={name:out['issues'] for name,out in masks.items()}
        save(D/k/('proof.json' if proof else 'placements.json'),masks)
        print(k,info[k],flush=True)
    if not proof:
        p.evaluate('start("kite")')
        p.screenshot(path=str(OUT/'editor-preview.png'),full_page=True)
        save(D/'layout-errors.json',info)
    b.close()
