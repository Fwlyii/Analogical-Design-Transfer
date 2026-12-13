from prepare import *
from poster import Image,ImageDraw,ImageFont,serif
import numpy as np
keys=['eclipse','bridges','ports']
def sheet(name,cols,size):
    p=18
    a=Image.new('RGB',((size+p)*3+p,(size+p)*len(cols)+p+64),'#f3f0e8')
    for j,row in enumerate(cols):
        for i,(f,t) in enumerate(row):
            im=Image.open(f).convert('RGB').resize((size,size),Image.Resampling.LANCZOS)
            x=p+i*(size+p)
            if j==0:ImageDraw.Draw(a).text((x,21),t,font=ImageFont.truetype(str(serif),29),fill='#153538',anchor='lt')
            a.paste(im,(x,64+p+j*(size+p)))
    a.save(D/name,quality=95,subsampling=0)
sheet('gallery.jpg',[[(D/k/'base-poster.jpg',t) for k,t in zip(keys,['01   面积遮挡','02   跨度与连接','03   计数与支撑'])]],790)
sheet('compare.jpg',[[(D/k/f,t) for f,t in zip(['design.png','base-poster.jpg','edit-poster.jpg'],['生图设计稿','三维代码成图','模拟换数'])] for k in keys],630)
# Separate check on the actual JPEG. A red-channel heuristic works for these bright photospheres.
results={}
for mode in ['base','edit']:
    im=np.asarray(Image.open(D/'eclipse'/(mode+'-poster.jpg')))
    n=len(im)
    y,x=np.ogrid[:n,:n]
    out=[]
    for i in range(3):
        region=((x+.5)/n*10-1.763-3.237*i)**2+((y+.5)/n*10-4.017)**2<1.321**2
        out.append([round(float(100*np.mean(im[:,:,0][region]<t)),3) for t in (85,110,135)])
    results[mode]=out
print(results)
save(D/'jpeg.json',dict(red_thresholds=[85,110,135],results=results))
