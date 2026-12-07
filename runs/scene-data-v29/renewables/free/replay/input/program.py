import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
os.makedirs('/output',exist_ok=True)
with open('/input/brief.json',encoding='utf-8') as f: b=json.load(f)
labels=list(map(str,b['labels'])); vals=list(map(float,b['values'])); xs=list(map(float,b['x'])); maximum=float(b['scale_max'])
n=len(labels)
if not n or len(vals)!=n or len(xs)!=n or maximum<=0 or not all(math.isfinite(v) for v in vals+xs+[maximum]): raise ValueError('数据长度、数值或量程无效')
if any(v<0 or v>maximum for v in vals): raise ValueError('数值必须位于0与scale_max之间')
S=2; navy='#153c4b'; orange='#eb591e'; muted='#657878'; cream='#f5edda'
font='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(font):
 import glob
 candidates=glob.glob('/usr/share/fonts/**/*Sans*.ttf',recursive=True)
 if not candidates: raise ValueError('未找到字体')
 font=candidates[0]
def ft(z): return ImageFont.truetype(font,max(1,round(z*S)))
def box(q): return tuple(round(t*S) for t in q)
material=Image.open('/input/asset0.png').convert('RGB')
r=max(1024*S/material.width,1024*S/material.height)
tile=material.resize((math.ceil(material.width*r),math.ceil(material.height*r)),Image.Resampling.LANCZOS)
a=(tile.width-1024*S)//2; c=(tile.height-1024*S)//2
tex=tile.crop((a,c,a+1024*S,c+1024*S))
canvas=Image.blend(Image.new('RGB',tex.size,cream),tex,.52).convert('RGBA'); d=ImageDraw.Draw(canvas)
def rect(q,fill): d.rectangle(box(q),fill=fill)
def line(q,fill,width=1): d.line(box(q),fill=fill,width=max(1,round(width*S)))
def text(t,x,y,z,color=navy,anchor='lt'):
 f=ft(z); p=(round(x*S),round(y*S)); d.text(p,str(t),font=f,fill=color,anchor=anchor)
 return [v/S for v in d.textbbox(p,str(t),font=f,anchor=anchor)]
def wrap(t,z,width):
 out=[]; s=''
 for ch in str(t):
  if ch=='\n': out.append(s); s=''; continue
  if s and d.textlength(s+ch,font=ft(z))>width*S: out.append(s); s=ch
  else: s+=ch
 if s: out.append(s)
 return out or ['']
def number(v): return format(v,'.10g')
def union(bs): return [min(q[0] for q in bs),min(q[1] for q in bs),max(q[2] for q in bs),max(q[3] for q in bs)]
def overlap(a,b): return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])
textboxes=[]
rect((48,43,88,49),orange)
textboxes.append(text('0 — '+number(maximum),976,37,13,muted,'rt'))
title=str(b.get('title','')); fs=65
while fs>9 and len(wrap(title,fs,920))*fs*1.25>151: fs-=1
ys=77
for s in wrap(title,fs,920): textboxes.append(text(s,48,ys,fs)); ys+=fs*1.25
unit=str(b.get('unit','')); uz=18
while uz>7 and len(wrap(unit,uz,886))*uz*1.5>65: uz-=1
uy=max(ys+18,238)
rect((49,uy,54,uy+max(23,len(wrap(unit,uz,886))*uz*1.45)),orange)
for j,s in enumerate(wrap(unit,uz,886)): textboxes.append(text(s,69,uy+j*uz*1.45,uz))
obj=Image.open('/input/asset1.png').convert('RGBA'); ar=np.array(obj); rgb=ar[:,:,:3].astype(float)
green=(rgb[:,:,1]>rgb[:,:,0]*1.22)&(rgb[:,:,1]>rgb[:,:,2]*1.15)&(rgb[:,:,1]>70)
ar[:,:,3][green]=0
obj=Image.fromarray(ar); bounds=obj.getbbox()
if not bounds: raise ValueError('物件素材为空')
obj=obj.crop(bounds); ow,oh=obj.size
ar=np.array(obj); rgb=ar[:,:,:3].astype(float)
pale=((rgb.min(2)>130)&((rgb.max(2)-rgb.min(2))<85))|(ar[:,:,3]<40)
def run(q,center):
 lo=hi=center
 if not q[center]: return None
 while lo>0 and q[lo-1]: lo-=1
 while hi<len(q)-1 and q[hi+1]: hi+=1
 return lo,hi
horizontal=run(pale[oh//2],ow//2); vertical=run(pale[:,ow//2],oh//2)
if horizontal and vertical:
 l,r=horizontal; t,bot=vertical
else: l,r,t,bot=map(int,(ow*.23,ow*.78,oh*.24,oh*.77))
if not (.25*ow<r-l<.8*ow and .32*oh<bot-t<.8*oh): l,r,t,bot=map(int,(ow*.23,ow*.78,oh*.24,oh*.77))
l+=2; r-=2; t+=2; bot-=2
inner=(l/ow,t/oh,r/ow,bot/oh)
xlo,xhi=min(xs),max(xs)
centers=[512 if xhi==xlo else 121+(v-xlo)/(xhi-xlo)*782 for v in xs]
ordered=sorted(set(centers)); gaps=[v-u for u,v in zip(ordered,ordered[1:])]
spacing=min(gaps) if gaps else 170
cw=min(145,max(1,spacing*.91)); ch=390 if cw>=80 else max(100,390*cw/80); top=756-ch
chamber_y0=top+inner[1]*ch; chamber_y1=top+inner[3]*ch
chamber_h=chamber_y1-chamber_y0
line((44,chamber_y0,44,chamber_y1),'#9ca7a0')
for k in (0,.25,.5,.75,1):
 yy=chamber_y1-k*chamber_h
 line((44,yy,51,yy),navy)
 textboxes.append(text(number(k*maximum),39,yy,10,muted,'rm'))
line((64,776,977,776),'#a7ada2')
items=[]; uses=[{'asset':'asset0.png','role':'全幅连续纸张底材，并实际用于观察腔及橘红能源填充纹理','box':[0,0,1024,1024]}]
allboxes=[]; data_boxes=[]; shell_boxes=[]
for label,v,cx in zip(labels,vals,centers):
 left=round((cx-cw/2)*S)/S; q=(left,top,left+cw,top+ch)
 shell=obj.resize((max(1,round(cw*S)),round(ch*S)),Image.Resampling.LANCZOS)
 px0=round(inner[0]*shell.width); px1=round(inner[2]*shell.width)
 py0=round(inner[1]*shell.height); py1=round(inner[3]*shell.height)
 px1=max(px0+1,px1); py1=max(py0+1,py1)
 wx0=left+px0/S; wx1=left+px1/S; wy0=top+py0/S; wy1=top+py1/S
 alpha=shell.getchannel('A'); ImageDraw.Draw(alpha).rectangle((px0,py0,px1-1,py1-1),fill=0); shell.putalpha(alpha)
 x0=round(wx0*S); x1=round(wx1*S); y0=round(wy0*S); base=round(wy1*S)
 pane=tex.crop((x0,y0,x1,base)).convert('RGB')
 pane=Image.blend(Image.new('RGB',pane.size,'#d9d9c9'),pane,.35).convert('RGBA')
 canvas.alpha_composite(pane,(x0,y0))
 yf=round(base-v/maximum*(base-y0))
 if yf<base:
  patch=tex.crop((x0,yf,x1,base)).convert('RGB')
  patch=Image.blend(Image.new('RGB',patch.size,orange),patch,.14).convert('RGBA')
  canvas.alpha_composite(patch,(x0,yf))
  if base-yf>=4: line((wx0,yf/S,(x1-1)/S,yf/S),'#ffb370',.5)
 canvas.alpha_composite(shell,(round(left*S),round(top*S)))
 d=ImageDraw.Draw(canvas)
 nz=min(29,max(8,cw*.205)); valtext=number(v); avail=max(2,min(164,spacing-12))
 while nz>3 and d.textlength(valtext,font=ft(nz))>avail*S: nz-=.5
 vb=text(valtext,cx,803,nz,orange,'mt')
 lz=min(17,max(7,cw*.122))
 while lz>3 and len(wrap(label,lz,avail))*lz*1.4>62: lz-=.5
 lbs=[text(s,cx,846+j*lz*1.4,lz,navy,'mt') for j,s in enumerate(wrap(label,lz,avail))]
 tb=union([vb]+lbs); allboxes.append(tb)
 data_boxes.append([x0/S,yf/S,x1/S,base/S]); shell_boxes.append([left,top,left+shell.width/S,top+shell.height/S])
 items.append({'label':label,'value':v,'value_text':valtext,'start':[(x0+x1)/2/S,base/S],'end':[(x0+x1)/2/S,yf/S],'text_box':tb})
 uses.append({'asset':'asset1.png','role':'等尺寸储能容器的外壳、顶盖、边框、底座及连接件，观察腔按数据填充','box':shell_boxes[-1]})
rect((48,922,976,924),navy)
source=str(b.get('display_source','')); sz=15
while sz>3 and len(wrap(source,sz,920))*sz*1.4>67: sz-=.5
for j,s in enumerate(wrap(source,sz,920)): textboxes.append(text(s,48,943+j*sz*1.4,sz))
checks=[('填充高度按数值与统一量程线性映射，误差不超过半个高分辨率像素',all(abs((z['start'][1]-z['end'][1])-v/maximum*(round(chamber_y1*S)-round(chamber_y0*S))/S)<=.251 for z,v in zip(items,vals))),('各容器零点相同',len(set(z['start'][1] for z in items))==1),('容器中心按输入x线性定位',all(abs((q[0]+q[2])/2-c)<=.51 for q,c in zip(shell_boxes,centers))),('类别及数字位于容器下方',all(z[1]>756 for z in allboxes)),('类别及数字互不重叠',not any(overlap(allboxes[i],allboxes[j]) for i in range(n) for j in range(i))),('全部文字位于画布内',all(q[0]>=0 and q[1]>=0 and q[2]<=1024 and q[3]<=1024 for q in textboxes+allboxes)),('标题单位和来源不遮挡容器',not any(overlap(t,q) for t in textboxes for q in shell_boxes))]
canvas.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
scene={'items':items,'asset_uses':uses,'relations':[{'name':k,'ok':bool(v)} for k,v in checks]}
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump(scene,f,ensure_ascii=False,separators=(',',':'))
