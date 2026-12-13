from bundle import *
from PIL import Image,ImageDraw,ImageFont
import shutil
groups=[['macaron','books','steam'],['citrus','coins','vinyl'],['kite','lift','reef'],['sun','island','wind']]
keys=sum(groups,[])
font=D.parent/'scene-design-v31/resources/NotoSerifCJKsc-Bold.otf'
def sheet(name,labels,grid,w=512):
    gap=12
    W=(gap+w)*len(labels)+gap
    H=80+len(grid)*(w+gap)
    dst=Image.new('RGB',(W,H),'#f5f0e8')
    ctx=ImageDraw.Draw(dst)
    for j,label in enumerate(labels):
        x=gap+(w+gap)*j
        ctx.text((x+w/2,37),label,font=ImageFont.truetype(str(font),32),anchor='mm',fill='#183b3a')
    for i,row in enumerate(grid):
        for j,(k,tag) in enumerate(row):
            path=D/k/(tag+('.png' if tag=='draft' else '.jpg'))
            with Image.open(path) as im:
                dst.paste(im.convert('RGB').resize((w,w),Image.Resampling.LANCZOS),(gap+j*(w+gap),80+i*(w+gap)))
    dst.save(D/(name+'.jpg'),quality=93,subsampling=0)
    shutil.copyfile(D/(name+'.jpg'),OUT/('v37-'+name+'.jpg'))
def test_rating(p):
    p.wait_for_function('Array.from(document.images).every(i=>i.naturalWidth===1280)')
    p.locator('img').first.click()
    p.keyboard.press('Escape')
    for i in range(24):
        for btn in p.get_by_text('相近',exact=True).all():btn.click()
        p.locator('#next').click()
    with p.expect_download() as q:p.locator('#download').click()
    rr=read(q.value.path())['rows']
    assert len(rr)==24 and all(r['beauty']==r['clarity']=='tie' for r in rr)
    assert all(sum(r['left']=='D' and r['right']==x for r in rr)==6 for x in 'BC')
    print('Rating interaction and download passed. Test choices discarded.')
if __name__=='__main__':
    sheet('overview',['开发题','迁移题  01','迁移题  02'],[[(k,'D') for k in g] for g in groups],600)
    for j in range(3):
        sample=[g[j] for g in groups]
        sheet('control'+str(j),['A   程序背景 · 二维','B   程序背景 · 三维','C   生图背景 · 二维','D   生图背景 · 三维'],[[(k,t) for t in 'ABCD'] for k in sample])
        sheet('replace'+str(j),['原图','仅换数值','仅换部件','同时替换'],[[(k,t) for t in ['D','edit','swap','both']] for k in sample])
    sheet('rounds',['首次合成','按轮廓限制宽度后'],[[(k,t) for t in ('proof','D')] for k in ['sun','island']],710)
    sheet('direct',['生图模型整稿','分层执行'],[[(k,t) for t in ('draft','D')] for k in [g[0] for g in groups]],600)
    db={k:{t:url(D/k/(t+'.jpg')) for t in 'BCD'} for k in keys}
    (OUT/'v37-ratings.html').write_bytes((D/'rating.html').read_text('utf8').replace('@@DATA@@',json.dumps(db)).encode())
