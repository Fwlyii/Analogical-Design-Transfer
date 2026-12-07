import json
import random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

random.seed(41)
np.random.seed(41)
O=Path('/output')
O.mkdir(parents=True,exist_ok=True)
src=Image.open('/input/design.png').convert('RGB')
W,H=src.size
if (W,H)!=(1199,1312):
    raise ValueError('Expected 1199x1312 source')
b=json.loads(Path('/input/brief.json').read_text(encoding='utf-8'))
if 'labels' not in b and isinstance(b.get('data'),dict):
    b=b['data']
labels=[str(x) for x in b['labels']]
values=np.asarray(b['values'],dtype=float)
if len(labels)!=8 or len(values)!=8 or not np.all(np.isfinite(values)) or np.any(values<=0):
    raise ValueError('Expected eight finite positive values')
a=np.asarray(src).copy()
xs=np.arange(W,dtype=float)
knots=np.array([0,122,217,323,440,574,735,927,1198],dtype=float)
guess_x=np.array([0,122,217,323,440,574,735,840,927,1000,1080,1140,1198],dtype=float)
guess_y=np.array([1067,1035,1017,985,945,881,778,685,584,492,432,411,405],dtype=float)
expected=np.interp(xs,guess_x,guess_y)
raw=[]
f=a.astype(float)
for x in range(W):
    lo=max(0,int(expected[x])-28)
    hi=min(H-20,int(expected[x])+29)
    yy=np.arange(lo,hi)
    p=f[yy,x]
    below=f[yy+10,x]
    bright=p.min(axis=1)
    contrast=p.mean(axis=1)-below.mean(axis=1)
    score=bright+1.8*contrast-2.2*np.abs(yy-expected[x])
    raw.append(float(yy[int(np.argmax(score))]))
raw=np.asarray(raw)
oldtop=np.array([np.median(raw[max(0,x-5):min(W,x+6)]) for x in range(W)])
oldtop=np.convolve(np.pad(oldtop,(3,3),mode='edge'),np.ones(7)/7,mode='valid')
front=np.array([1138,1150,1157,1162,1174,1180,1169,1141,1089],dtype=float)
bottom=np.interp(xs,knots,front)
label_boxes=[(49,1051,105,1139),(137,1030,204,1137),(235,1006,311,1122),(347,976,424,1099),(467,930,561,1084),(601,869,714,1061),(765,792,917,1002),(964,744,1177,983)]
turbines=[(62,1009,98,1051),(159,977,198,1038),(282,925,322,997),(394,871,449,957),(509,794,570,904),(652,665,741,814),(786,454,930,694),(896,19,1199,437)]
feet=[(80,1049),(177,1036),(299,994),(417,954),(536,900),(686,810),(841,689),(1084,434)]
clean=a.copy()
label_assets=[]
for i,box in enumerate(label_boxes):
    x0,y0,x1,y1=box
    patch=a[y0:y1,x0:x1]
    pf=patch.astype(float)
    lum=pf.min(axis=2)
    spread=pf.max(axis=2)-lum
    alpha=np.clip((lum-183)/43,0,1)*np.clip((78-spread)/25,0,1)
    label_assets.append((patch.copy(),np.uint8(alpha*255)))
    left=clean[y0:y1,x0-5:x0].astype(float).mean(axis=1)
    right=clean[y0:y1,x1:x1+5].astype(float).mean(axis=1)
    t=np.linspace(0,1,x1-x0)[None,:,None]
    fill=left[:,None,:]*(1-t)+right[:,None,:]*t
    clean[y0:y1,x0:x1]=np.uint8(np.clip(fill,0,255))

wind_assets=[]
for i,box in enumerate(turbines):
    x0,y0,x1,y1=box
    patch=a[y0:y1,x0:x1]
    p=patch.astype(float)
    yy,xx=np.mgrid[y0:y1,x0:x1]
    light=p.min(axis=2)
    spread=p.max(axis=2)-light
    alpha=np.clip((light-168)/53,0,1)*np.clip((93-spread)/35,0,1)
    alpha[yy>=oldtop[xx]-5]=0
    mask=Image.fromarray(np.uint8(alpha*255))
    wind_assets.append((patch.copy(),mask,box))
    if i<7:
        for row in range(y0,y1):
            m=np.asarray(mask)[row-y0]>8
            if not np.any(m):
                continue
            ids=np.flatnonzero(m)
            groups=np.split(ids,np.where(np.diff(ids)>1)[0]+1)
            for g in groups:
                l=max(0,x0+int(g[0])-2)
                r=min(W,x0+int(g[-1])+3)
                lv=clean[row,max(0,l-3):max(1,l)].astype(float).mean(axis=0)
                rv=clean[row,r:min(W,r+3)].astype(float).mean(axis=0) if r<W else lv
                t=np.linspace(0,1,r-l)[:,None]
                clean[row,l:r]=np.uint8(lv*(1-t)+rv*t)

maxheight=float(bottom[-1]-oldtop[-1])
heights=values/values.max()*maxheight
height_nodes=np.r_[0.0,heights]

def pchip(x,y,q):
    h=np.diff(x)
    d=np.diff(y)/h
    m=np.zeros(len(x),dtype=float)
    m[0]=d[0]
    m[-1]=d[-1]
    for j in range(1,len(x)-1):
        if d[j-1]*d[j]>0:
            w1=2*h[j]+h[j-1]
            w2=h[j]+2*h[j-1]
            m[j]=(w1+w2)/(w1/d[j-1]+w2/d[j])
    j=np.clip(np.searchsorted(x,q,side='right')-1,0,len(x)-2)
    t=(q-x[j])/h[j]
    return (2*t**3-3*t**2+1)*y[j]+(t**3-2*t**2+t)*h[j]*m[j]+(-2*t**3+3*t**2)*y[j+1]+(t**3-t**2)*h[j]*m[j+1]

thickness=pchip(knots,height_nodes,xs)
newtop=bottom-thickness
result=clean.copy()
ys=np.arange(H,dtype=float)
for x in range(W):
    ot=float(oldtop[x])
    nt=float(newtop[x])
    bt=float(bottom[x])
    start=max(530.0,min(ot,nt)-115.0)
    if start>=min(ot,nt)-10:
        start=max(0.0,min(ot,nt)-55.0)
    sy=ys.copy()
    bg=(ys>=start)&(ys<nt)
    sy[bg]=start+(ys[bg]-start)*(ot-9-start)/max(1e-8,nt-start)
    body=(ys>=nt)&(ys<bt)
    sy[body]=ot+8+(ys[body]-nt)*(bt-ot-8)/max(1e-8,bt-nt)
    sy=np.clip(sy,0,H-1)
    il=np.floor(sy).astype(int)
    ih=np.minimum(il+1,H-1)
    t=(sy-il)[:,None]
    result[:,x]=np.uint8(np.clip(clean[il,x]*(1-t)+clean[ih,x]*t,0,255))
canvas=Image.fromarray(result)
restore=np.arange(H)[:,None]>=bottom[None,:]
arr=np.asarray(canvas).copy()
arr[restore]=a[restore]
canvas=Image.fromarray(arr)
S=3
edge=Image.new('RGBA',(W*S,H*S),(0,0,0,0))
ed=ImageDraw.Draw(edge)
ed.line([(x*S,int(round(newtop[x]*S))) for x in range(W)],fill=(255,252,233,255),width=2*S,joint='curve')
canvas=Image.alpha_composite(canvas.convert('RGBA'),edge.resize((W,H),Image.Resampling.LANCZOS)).convert('RGB')
assets=[]
for i,(patch,mask,box) in enumerate(wind_assets):
    x0,y0,x1,y1=box
    fx,fy=feet[i]
    dy=0 if i==7 else int(round(newtop[fx]-fy))
    oy=y0+dy
    if oy<0 or oy+(y1-y0)>H:
        raise ValueError('Turbine placement out of bounds')
    canvas.paste(Image.fromarray(patch),(x0,oy),mask)
    mask_name='wind_mask_'+str(i+1)+'.png'
    mask.save(O/mask_name)
    assets.append({'name':'原图风机'+str(i+1)+'完整可提取轮廓','role':'semantic_object','source_box':list(box),'output_box':[x0,oy,x1,y1+dy],'mask':mask_name})

for i,((patch,alpha),box) in enumerate(zip(label_assets,label_boxes)):
    x0,y0,x1,y1=box
    mask=Image.fromarray(alpha)
    if i<5:
        tx=x0
        ty=int(min(newtop[(x0+x1)//2]-18,turbines[i][1]+int(round(newtop[feet[i][0]]-feet[i][1]))-14)-(y1-y0))
        ty=max(535,ty)
        solid=Image.new('RGB',(x1-x0,y1-y0),(13,65,68))
        canvas.paste(solid,(tx,ty),mask)
    else:
        canvas.paste(Image.fromarray(patch),(x0,y0),mask)

for name,box,role in [('落日与山脊',(165,819,270,875),'semantic_object'),('左侧近景草叶',(20,1185,320,1220),'semantic_object'),('右侧近景草叶',(850,1185,1170,1220),'semantic_object'),('原始标题与说明',(0,0,870,520),'typography'),('原始来源',(0,1223,1199,1312),'typography')]:
    canvas.paste(src.crop(box),(box[0],box[1]))
    assets.append({'name':name,'role':role,'source_box':list(box),'output_box':list(box),'mask':None})
items=[]
for i,(lab,val) in enumerate(zip(labels,values)):
    x=int(knots[i+1])
    top=float(newtop[x])
    base=float(bottom[x])
    items.append({'label':lab,'value':float(val),'encoding':'坡顶至草地接触边界的可见垂直厚度，像素','measure':round(base-top,6),'description':f'第{i+1}段横向范围[{int(knots[i])},{x}]；实际绘制白色坡顶中心在(x={x},y={top:.6f})，草地接触下边界y={base:.6f}。测量为该竖直截面的厚度；下边界沿原草坡起伏。'})
canvas.convert('RGB').save(O/'render.png')
(O/'geometry.json').write_text(json.dumps({'items':items},ensure_ascii=False,indent=2),encoding='utf-8')
(O/'reuse.json').write_text(json.dumps({'assets':assets},ensure_ascii=False,indent=2),encoding='utf-8')
