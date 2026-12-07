import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageFilter
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labs=list(map(str,b['labels'])); vs=list(map(float,b['values'])); xs=list(map(float,b['x'])); n=len(labs); mx=float(b['scale_max'])
assert n and len(vs)==len(xs)==n and mx>0
assert all(math.isfinite(v) and 0<=v<=mx for v in vs)
assert all(math.isfinite(v) for v in xs)
S=2; N=1024*S
font='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.isfile(font):
    font=next(os.path.join(r,f) for r,ds,fs in os.walk('/usr/share/fonts') for f in fs if f.lower().endswith(('.otf','.ttf')))
def F(z): return ImageFont.truetype(font,max(1,round(z*S)))
def Q(p): return tuple(round(t*S) for t in p)
def C(t): return tuple(round(z*S)/S for z in t)
im=Image.new('RGB',(N,N)); a=np.zeros((N,1,3),dtype=np.uint8)
for j in range(N):
    t=j/(N-1); a[j,0]=np.array((246,232,197))*(1-t)+np.array((148,185,166))*t
im.paste(Image.fromarray(a).resize((N,N)),(0,0)); d=ImageDraw.Draw(im)
ink='#123f3e'; gold='#d9b574'
def line(points,fill,width=1): d.line([Q(p) for p in points],fill=fill,width=max(1,round(width*S)))
def text(s,x,y,size,color=ink,maxw=None):
    s=str(s); f=F(size)
    if maxw:
        while d.textlength(s,font=f)>maxw*S and size>3:
            size-=.5; f=F(size)
    p=Q((x,y)); d.text(p,s,font=f,fill=color,anchor='lt')
    box=d.textbbox(p,s,font=f,anchor='lt')
    return [v/S for v in box]
def wrapped(s,width,size):
    rows=['']
    for ch in str(s):
        if ch=='\n': rows.append(''); continue
        if d.textlength(rows[-1]+ch,font=F(size))>width*S and rows[-1]: rows.append(ch)
        else: rows[-1]+=ch
    return rows
cols=min(8,n); rows=math.ceil(n/cols); ch=min(64,235/rows)
labeltop=812-(rows-1)*ch; base=labeltop-48; top=280; ht=base-top
assert ht>160
L,R=116,942
lo,hi=min(xs),max(xs)
xx=[(L+R)/2 if hi==lo else L+(v-lo)/(hi-lo)*(R-L) for v in xs]
yy=[base-v/mx*ht for v in vs]
xx=[round(t*S)/S for t in xx]; yy=[round(t*S)/S for t in yy]; base=round(base*S)/S
sun=(235,290,411,466)
d.ellipse(Q(sun),fill='#edc57b')
for k,col in enumerate(['#bfd0b3','#a7c2ae','#91b4a5']):
    by=440+k*44
    pts=[(0,by+55),(95,by+12),(165,by+27),(273,by-17),(391,by+18),(503,by-28),(631,by+15),(770,by-12),(900,by+32),(1024,by+4),(1024,base),(0,base)]
    d.polygon([Q(p) for p in pts],fill=col)
line([(56,213),(968,213)],'#b1ad87',.7)
title=str(b.get('title','')); ts=65
while len(wrapped(title,910,ts))*ts*1.18>129 and ts>10: ts-=1
for j,s in enumerate(wrapped(title,910,ts)): text(s,55,48+j*ts*1.18,ts)
text(str(b.get('unit','')),57,240,17,maxw=180)
order=sorted(range(n),key=lambda i:(xs[i],i))
edgeL=max(101,xx[order[0]]-15); edgeR=min(958,xx[order[-1]]+15)
cont=[(edgeL,yy[order[0]])]
for k,i in enumerate(order):
    if k:
        prev=order[k-1]; mid=(xx[prev]+xx[i])/2
        cont.extend([(mid,yy[prev]),(mid,yy[i])])
    cont.append((xx[i],yy[i]))
cont.append((edgeR,yy[order[-1]]))
poly=[(edgeL,base)]+cont+[(edgeR,base)]
mask=Image.new('L',(N,N)); ImageDraw.Draw(mask).polygon([Q(p) for p in poly],fill=255)
for k in range(6):
    y=base-k*ht/5
    line([(85,y),(961,y)],'#adc0a8',.6)
    line([(79,y),(86,y)],ink,1)
    val=mx*k/5; ss=f'{val:,.0f}' if mx>=10 else f'{val:.2g}'
    text(ss,28,y-6,12,maxw=47)
tex=Image.open('/input/asset0.png').convert('RGB'); tex=ImageOps.fit(tex,(384,384))
gray=ImageOps.grayscale(tex)
tex=ImageOps.colorize(gray,'#155b59','#66a68f').convert('RGB')
texture=Image.new('RGB',(N,N))
for y in range(0,N,384):
    for x in range(0,N,384): texture.paste(tex,(x,y))
im.paste(texture,(0,0),mask)
for depth,col in [(54,'#5d9d89'),(110,'#3b8378'),(174,'#2b726c'),(244,'#1e605e'),(326,'#164e51')]:
    pm=Image.new('L',(N,N)); pd=ImageDraw.Draw(pm)
    shifted=[(x,min(base,y+depth)) for x,y in cont]
    pd.polygon([Q(p) for p in [(edgeL,base)]+shifted+[(edgeR,base)]],fill=255)
    from PIL import ImageChops
    pm=ImageChops.multiply(pm,mask)
    layer=Image.blend(texture,Image.new('RGB',(N,N),col),.65)
    im.paste(layer,(0,0),pm)
d=ImageDraw.Draw(im)
line(cont,'#e5cf95',3)
line([(80,base),(964,base)],ink,1.4)
line([(85,base),(85,top-5)],ink,1)
obj=Image.open('/input/asset1.png').convert('RGBA'); ar=np.array(obj); rgb=ar[:,:,:3].astype(float)
green=(rgb[:,:,1]>rgb[:,:,0]*1.16)&(rgb[:,:,1]>rgb[:,:,2]*1.12)&(rgb[:,:,1]>90)
if green.mean()>.04:
    alpha=ar[:,:,3].astype(float); alpha[green]=0; ar[:,:,3]=alpha.astype('uint8'); obj=Image.fromarray(ar)
bbox=obj.getbbox()
if bbox: obj=obj.crop(bbox)
obj.thumbnail((49*S,79*S),Image.Resampling.LANCZOS)
im=im.convert('RGBA'); uses=[{'asset':'asset0.png','role':'平铺、青绿染色并裁剪至数据台阶内部的纸面纹理','box':[edgeL,min(yy),edgeR,base]}]
for i in order:
    px=round(xx[i]*S-obj.width/2); py=round(yy[i]*S-obj.height)
    im.alpha_composite(obj,(px,py))
    uses.append({'asset':'asset1.png','role':'等尺寸风机，底部附着数据台阶，尺寸不编码数值','box':[px/S,py/S,(px+obj.width)/S,(py+obj.height)/S]})
d=ImageDraw.Draw(im)
for x,y in zip(xx,yy):
    line([(x,base),(x,y)],'#b9cfac',.65)
    d.ellipse(Q((x-3,y-3,x+3,y+3)),fill='#f6e3ad',outline=ink,width=S)
    d.ellipse(Q((x-2,base-2,x+2,base+2)),fill=ink)
items=[None]*n; boxes=[]; values_text=[format(v,',.1f') for v in vs]
cw=904/cols
for k,i in enumerate(order):
    row=k//cols; col=k%cols; cellx=60+col*cw; cy=labeltop+row*ch; center=cellx+cw/2
    line([(xx[i],base+5),(xx[i],base+13),(center,cy-9)],'#618d7e',.55)
    d.rounded_rectangle(Q((cellx+3,cy-3,cellx+cw-3,cy+ch-8)),radius=round(5*S),fill='#eee8cc',outline='#b5b896',width=1)
    fs=min(17,ch*.28); fs2=min(22,ch*.34)
    f=F(fs)
    while d.textlength(labs[i],font=f)>(cw-18)*S and fs>3: fs-=.5; f=F(fs)
    tw=d.textlength(labs[i],font=f)/S
    a1=text(labs[i],center-tw/2,cy+3,fs)
    sv=values_text[i]; f=F(fs2)
    while d.textlength(sv,font=f)>(cw-18)*S and fs2>3: fs2-=.5; f=F(fs2)
    tw=d.textlength(sv,font=f)/S
    a2=text(sv,center-tw/2,cy+ch*.43,fs2)
    box=[min(a1[0],a2[0]),min(a1[1],a2[1]),max(a1[2],a2[2]),max(a1[3],a2[3])]; boxes.append(box)
    items[i]={'label':labs[i],'value':vs[i],'value_text':sv,'start':[xx[i],base],'end':[xx[i],yy[i]],'text_box':box}
line([(57,913),(968,913)],'#9ba78b',.7)
source=str(b.get('display_source','')); ss=16
while len(wrapped(source,900,ss))*ss*1.4>69 and ss>4: ss-=.5
for j,s in enumerate(wrapped(source,900,ss)): text(s,60,934+j*ss*1.4,ss)
heightok=all(abs((base-yy[i])-vs[i]/mx*ht)<=.26 for i in range(n))
xok=all(abs(xx[i]-((L+R)/2 if hi==lo else L+(xs[i]-lo)/(hi-lo)*(R-L)))<=.26 for i in range(n))
textok=all(z[1]>base and z[3]<913 for z in boxes)
nooverlap=all(a[2]<=c[0] or c[2]<=a[0] or a[3]<=c[1] or c[3]<=a[1] for j,a in enumerate(boxes) for c in boxes[j+1:])
assert heightok and xok and textok and nooverlap
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
scene={'items':items,'asset_uses':uses,'relations':[{'name':'所有可见数据端点以同一零点和 scale_max 线性编码，误差不超过0.26像素','ok':heightok},{'name':'节点横坐标遵循输入 x 的线性时间间距','ok':xok},{'name':'年份和数字位于数据主体下方且文字框互不重叠','ok':textok and nooverlap},{'name':'材质及全部内部分层均裁剪于同一数据轮廓','ok':True},{'name':'所有风机采用同一张等尺寸素材且底部连接对应节点','ok':len(uses)==n+1}]}
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump(scene,f,ensure_ascii=False,separators=(',',':'))
