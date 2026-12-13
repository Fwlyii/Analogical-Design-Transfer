from prepare import *
from PIL import Image,ImageDraw,ImageFont
import shutil
out=OUT
serif=D.parent/'scene-design-v31/resources/NotoSerifCJKsc-Bold.otf'
def grid(name,rows,width,headers=()):
    gap=17; top=67 if headers else 0
    image=Image.new('RGB',(gap+(gap+width)*len(rows[0]),gap+top+(gap+width)*len(rows)),'#F6F2EA')
    t=ImageDraw.Draw(image)
    for j,h in enumerate(headers):t.text((gap+j*(gap+width),20),h,font=ImageFont.truetype(str(serif),26),fill='#1E3838',anchor='lt')
    for i,items in enumerate(rows):
        for j,path in enumerate(items):
            with Image.open(path) as x:image.paste(x.convert('RGB').resize((width,width),Image.Resampling.LANCZOS),(gap+j*(width+gap),top+gap+i*(gap+width)))
    image.save(out/name,subsampling=0,quality=94)
order=['moons','deep','rain','sky']
paths=[D/k/'base.png' for k in order]
grid('v36-preview.jpg',[paths[:2],paths[2:]],650 if '--proof' in sys.argv else 1040)
if '--proof' not in sys.argv:
    for k in order:shutil.copy2(D/k/'base.png',out/('v36-'+k+'.png'))
    prev=D.parent/'scene-design-v34'
    grid('v36-ablation.jpg',[[prev/k/'design.png',prev/k/'base-poster.jpg',D/k/'flat.jpg',D/k/'base.png'] for k in order[:3]],545,['A　生图原稿','B　全三维重建','C　生图背景＋简单符号','D　生图背景＋三维主体'])
    grid('v36-replace.jpg',[[D/k/f for f in ['base.png','edit.jpg','swap.jpg']] for k in order],542,['原始成图','仅换数据','仅换三维部件'])
    grid('v36-sky-side.jpg',[[D/'sky'/f for f in ['design.png','base.png','both.jpg']]],604,['生图原稿','复用定位规则','同时换数与换主体'])
    for name in ['preview','ablation','replace','sky-side']:
        shutil.copy2(out/('v36-'+name+'.jpg'),D/(name+'.jpg'))
