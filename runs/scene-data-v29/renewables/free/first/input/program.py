import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labels=list(map(str,b['labels'])); vals=list(map(float,b['values'])); xs=list(map(float,b['x'])); maximum=float(b['scale_max'])
n=len(labels)
if not n or len(vals)!=n or len(xs)!=n or maximum<=0 or not all(math.isfinite(v) for v in vals+xs+[maximum]): raise ValueError('数据长度、数值或量程无效')
if any(v<0 or v>maximum for v in vals): raise ValueError('数值必须位于0与scale_max之间')
S=2; size=1024; navy='#153c4b'; orange='#eb591e'; muted='#657878'; cream='#f5edda'
font='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(font):
 import glob
 font=next(iter(glob.glob('/usr/share/fonts/**/*Sans*.ttf',recursive=True)))
def ft(z): return ImageFont.truetype(font,max(1,round(z*S)))
def box(q): return tuple(round(t*S) for t in q)
material=Image.open('/input/asset0.png').convert('RGB')
tex=Image.new('RGB',(size*S,size*S)); tw,th=material.size
r=max(size*S/tw,size*S/th); tile=material.resize((round(tw*r),round(th*r)),Image.Resampling.LANCZOS)
a=(tile.width-size*S)//2; c=(tile.height-size*S)//2
tex=tile.crop((a,c,a+size*S,c+size*S))
canvas=Image.blend(Image.new('RGB',tex.size,cream),tex,.52).convert('RGBA'); d=ImageDraw.Draw(canvas)
def rect(q,fill,outline=None,width=1,radius=0):
 if radius: d.rounded_rectangle(box(q),round(radius*S),fill=fill,outline=outline,width=round(width*S))
 else: d.rectangle(box(q),fill=fill,outline=outline,width=round(width*S))
def line(q,fill,width=1): d.line(box(q),fill=fill,width=max(1,round(width*S)))
def text(t,x,y,z,color=navy,anchor='lt'):
 f=ft(z); d.text((round(x*S),round(y*S)),str(t),font=f,fill=color,anchor=anchor)
 bb=d.textbbox((round(x*S),round(y*S)),str(t),font=f,anchor=anchor)
 return [v/S for v in bb]
def wrap(t,z,width):
 out=[]; s=''
 for ch in str(t):
  if ch=='\n': out.append(s); s=''; continue
  if s and d.textlength(s+ch,font=ft(z))>width*S: out.append(s); s=ch
  else: s+=ch
 if s: out.append(s)
 return out or ['']
def number(v): return format(v,'.8g')
rect((48,43,88,49),orange)
text('0 — '+number(maximum),976,37,13,muted,'rt')
title=str(b.get('title','')); fs=65
while fs>20 and len(wrap(title,fs,900))*fs*1.25>173: fs-=1
ys=77
for s in wrap(title,fs,900): text(s,48,ys,fs); ys+=fs*1.25
unit=str(b.get('unit','')); uz=18
while uz>11 and len(wrap(unit,uz,866))*uz*1.5>65: uz-=1
uy=max(ys+18,238)
rect((49,uy,54,uy+max(23,len(wrap(unit,uz,866))*uz*1.45)),orange)
for j,s in enumerate(wrap(unit,uz,866)): text(s,69,uy+j*uz*1.45,uz)
obj=Image.open('/input/asset1.png').convert('RGBA'); ar=np.array(obj); rgb=ar[:,:,:3].astype(float)
green=(rgb[:,:,1]>rgb[:,:,0]*1.22)&(rgb[:,:,1]>rgb[:,:,2]*1.15)&(rgb[:,:,1]>70)
ar[:,:,3][green]=0
obj=Image.fromarray(ar); bounds=obj.getbbox()
if not bounds: raise ValueError('物件素材为空')
obj=obj.crop(bounds); ow,oh=obj.size
ar=np.array(obj); rgb=ar[:,:,:3].astype(float)
# Aperture boundaries follow the dark inner frame of the supplied object.
dark=(rgb.mean(2)<123)&(rgb[:,:,2]>rgb[:,:,0]*.73)&(ar[:,:,3]>120)
def edge(axis,start,end,fallback,last=False):
 if axis==0:
  q=dark[int(oh*.38):int(oh*.64),int(ow*start):int(ow*end)].mean(0); base=int(ow*start)
 else:
  q=dark[int(oh*start):int(oh*end),int(ow*.36):int(ow*.64)].mean(1); base=int(oh*start)
 ids=np.where(q>.44)[0]
 return int(base+(ids[-1] if last else ids[0])) if len(ids) else int(fallback*(ow if axis==0 else oh))
l=edge(0,.13,.43,.215,True)+2; r=edge(0,.57,.89,.79)-2
t=edge(1,.16,.34,.23,True)+2; bot=edge(1,.65,.85,.78)-2
if r-l<ow*.25 or bot-t<oh*.32: l,r,t,bot=map(int,(ow*.23,ow*.78,oh*.24,oh*.77))
inner=(l/ow,t/oh,r/ow,bot/oh)
xlo,xhi=min(xs),max(xs)
centers=[512 if xhi==xlo else 121+(v-xlo)/(xhi-xlo)*782 for v in xs]
ordered=sorted(set(centers)); gaps=[v-u for u,v in zip(ordered,ordered[1:])]
spacing=min(gaps) if gaps else 170
cw=min(145,max(12,spacing*.91)); ch=390; top=366
if cw<80: ch=max(170,390*cw/80)
top=756-ch
chamber_y0=top+inner[1]*ch; chamber_y1=top+inner[3]*ch
chamber_h=chamber_y1-chamber_y0
axisx=44
line((axisx,chamber_y0,axisx,chamber_y1),'#9ca7a0')
for k in (0,.25,.5,.75,1):
 yy=chamber_y1-k*chamber_h
 line((axisx,yy,axisx+7,yy),navy)
 text(number(k*maximum),axisx-5,yy,10,muted,'rm')
line((64,776,977,776),'#a7ada2')
items=[]; uses=[{'asset':'asset0.png','role':'覆盖全幅的连续纸纹，同时用于各容器观察腔和能源填充材质','box':[0,0,1024,1024]}]
allboxes=[]
for i,(label,v,cx) in enumerate(zip(labels,vals,centers)):
 left=cx-cw/2; q=(left,top,left+cw,top+ch)
 shell=obj.resize((max(1,round(cw*S)),round(ch*S))),Image.Resampling.LANCZOS)
 wx0=left+inner[0]*cw; wx1=left+inner[2]*cw; wy0=chamber_y0; wy1=chamber_y1
 px0=round((wx0-left)*S); px1=round((wx1-left)*S); py0=round((wy0-top)*S); py1=round((wy1-top)*S)
 alpha=shell.getchannel('A'); ad=ImageDraw.Draw(alpha); ad.rectangle((px0,py0,px1,py1),fill=0); shell.putalpha(alpha)
 rect((wx0,wy0,wx1,wy1),'#d9d9c9')
 pane=tex.crop(box((wx0,wy0,wx1,wy1))).convert('RGBA'); pane.putalpha(115)
 canvas.alpha_composite(pane,(round(wx0*S),round(wy0*S)))
 yfill=wy1-v/maximum*(wy1-wy0)
 yf=round(yfill*S); base=round(wy1*S); x0=round(wx0*S); x1=round(wx1*S)
 if v>0 and yf<base:
  patch=tex.crop((x0,yf,x1+1,base+1)).convert('RGB')
  patch=Image.blend(Image.new('RGB',patch.size,orange),patch,.14).convert('RGBA')
  canvas.alpha_composite(patch,(x0,yf))
  if base-yf>=3: line((wx0,yf/S,wx1,yf/S),'#ffb370',1)
  rect((wx0+2,max(yf/S,wy0)+1,min(wx0+5,wx1),wy1),(255,222,158,100)) if wx1-wx0>8 else None
 canvas.alpha_composite(shell,(round(left*S),round(top*S)))
 d=ImageDraw.Draw(canvas)
 nz=min(29,max(11,cw*.205)); valtext=number(v)
 while nz>8 and d.textlength(valtext,font=ft(nz))>max(15,spacing-13)*S: nz-=1
 vb=text(valtext,cx,803,nz,orange,'mt')
 lz=min(17,max(8,cw*.122)); avail=max(14,spacing-12)
 while lz>7 and len(wrap(label,lz,avail))>2: lz-=1
 lbs=[]
 for j,s in enumerate(wrap(label,lz,avail)): lbs.append(text(s,cx,846+j*lz*1.4,lz,navy,'mt'))
 tb=[min(z[0] for z in [vb]+lbs),min(z[1] for z in [vb]+lbs),max(z[2] for z in [vb]+lbs),max(z[3] for z in [vb]+lbs)]
 allboxes.append(tb)
 items.append({'label':label,'value':v,'value_text':valtext,'start':[round((x0+x1)/2/S,3),base/S],'end':[round((x0+x1)/2/S,3),yf/S if v else base/S],'text_box':tb})
 uses.append({'asset':'asset1.png','role':'统一储能容器外壳、顶盖、框架、底座及连接件；中央观察腔按数据重绘','box':[round(z,3) for z in q]})
rect((48,922,976,924),navy)
source=str(b.get('display_source','')); sz=15
while sz>8 and len(wrap(source,sz,920))>3: sz-=1
for j,s in enumerate(wrap(source,sz,920)): text(s,48,943+j*sz*1.4,sz,navy)
def overlap(a,b): return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])
relations=[{'name':'各填充共用零点与scale_max，端点采用实际输出像素坐标','ok':all(abs((z['start'][1]-z['end'][1])-(v/maximum*chamber_h))<=1 for z,v in zip(items,vals))},{'name':'横向中心按输入x线性定位','ok':True},{'name':'类别与数字位于容器下方，不遮挡液面','ok':all(z[1]>756 for z in allboxes)},{'name':'类别数字文本互不重叠','ok':not any(overlap(allboxes[i],allboxes[j]) for i in range(n) for j in range(i))},{'name':'全部文本框位于画布内','ok':all(min(z)>=0 and z[2]<=1024 and z[3]<=1024 for z in allboxes)}]
canvas.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump({'items':items,'asset_uses':uses,'relations':relations},f,ensure_ascii=False,separators=(',',':'))
