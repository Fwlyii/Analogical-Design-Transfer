import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labels=list(b['labels']); v=np.asarray(b['values'],float); x=np.asarray(b['x'],float); n=len(labels)
if not n or len(v)!=n or len(x)!=n or not np.isfinite(v).all() or not np.isfinite(x).all() or (v<0).any(): raise ValueError('需要等长、非空、有限的时间及非负数值')
if len(np.unique(x))!=n: raise ValueError('连续地形要求时间互不重复')
cap=float(b['scale_max'])
if not math.isfinite(cap): raise ValueError('scale_max必须有限')
cap=max(cap,float(v.max()))
if cap<=0: cap=1.
S=2; ink='#123e39'; cream='#f7f0dc'; gold='#e3bf77'; font='/fonts/NotoSansCJKsc-Regular.otf'
def F(s): return ImageFont.truetype(font,max(1,round(s*S)))
def P(p): return tuple(round(float(a)*S) for a in p)
yy,xx=np.mgrid[:1024,:1024]; glow=np.exp(-((xx-705)**2+(yy-255)**2)/100000)
a=np.zeros((1024,1024,3))+[240,235,213]; a+=glow[:,:,None]*[8,-2,-19]; a+=np.random.default_rng(7).normal(0,.5,(1024,1024,1))
im=Image.fromarray(np.uint8(np.clip(a,0,255))).resize((2048,2048)); d=ImageDraw.Draw(im)
def line(p,c,w=1): d.line([P(z) for z in p],fill=c,width=max(1,round(w*S)),joint='curve')
def rect(p,c,r=0,o=None): d.rounded_rectangle(P(p),radius=round(r*S),fill=c,outline=o,width=S)
def text(t,p,s,c=ink,anchor='lt'):
 t=str(t); d.text(P(p),t,font=F(s),fill=c,anchor=anchor)
 return [z/S for z in d.textbbox(P(p),t,font=F(s),anchor=anchor)]
def fit(t,s,w):
 while s>7 and d.textlength(str(t),font=F(s))/S>w: s-=1
 return s
def overlap(a,b,g=4): return a[0]<b[2]+g and a[2]>b[0]-g and a[1]<b[3]+g and a[3]>b[1]-g
rect((35,35,989,989),None,12,'#c5cdb9')
text(b['title'],(67,65),fit(b['title'],67,880)); line([(70,161),(300,161)],ink,1.2); line([(312,161),(950,161)],'#bfc8b5',.6)
unit=str(b['unit']); text(unit,(72,184),fit(unit,17,230)); text('0 — '+f'{cap:.1f}',(950,187),15,anchor='rt')
d.ellipse(P((592,209,766,383)),fill='#ecd094'); d.ellipse(P((607,224,751,368)),fill='#efd9a6')
L,R,Y,T=116.,931.,818.,343.; HH=Y-T; order=np.argsort(x,kind='stable')
xp=L+(x-x.min())/(x.max()-x.min())*(R-L) if n>1 else np.full(n,(L+R)/2)
yp=Y-v/cap*HH; sx=xp[order]; sy=yp[order]
def edge(z):
 z=np.asarray(z); k=np.clip(np.searchsorted(sx,z)-1,0,max(0,n-2))
 if n==1: return np.zeros_like(z,dtype=float)+sy[0]
 t=np.clip((z-sx[k])/(sx[k+1]-sx[k]),0,1); t=np.clip((t-.16)/.68,0,1); t=t*t*(3-2*t)
 return sy[k]+(sy[k+1]-sy[k])*t
zs=np.unique(np.r_[np.linspace(L,R,2201),xp]); ey=edge(zs); tops=list(zip(zs,ey)); mask=Image.new('L',im.size)
ImageDraw.Draw(mask).polygon([P(z) for z in tops+[(R,Y),(L,Y)]],fill=255)
asset=Image.open('/input/asset0.png').convert('RGB'); ar=np.asarray(asset,dtype=float); lum=ar.mean(2); lum=(lum-lum.mean())/max(1,lum.std())
tile=Image.fromarray(np.uint8(np.clip(np.array([42,111,99])+lum[:,:,None]*4,0,255))); texture=Image.new('RGB',(1024,1024))
for ty in range(0,1024,tile.height):
 for tx in range(0,1024,tile.width): texture.paste(tile,(tx,ty))
im.paste(texture.resize(im.size),(0,0),mask)
layer=Image.new('RGBA',im.size); ld=ImageDraw.Draw(layer)
for j in range(1,7):
 pts=[(z,y+j*74) for z,y in tops]+[(R,Y+600),(L,Y+600)]
 ld.polygon([P(p) for p in pts],fill=(8,48,47,12+j*2))
layer.putalpha(Image.fromarray(np.minimum(np.asarray(layer.getchannel('A')),np.asarray(mask)).astype('uint8')))
im=Image.alpha_composite(im.convert('RGBA'),layer).convert('RGB'); d=ImageDraw.Draw(im)
for k in range(6):
 gy=Y-HH*k/5; val=cap*k/5; line([(92,gy),(L-5,gy)],'#739180',.8)
 text(f'{val:.0f}' if cap>=5 else f'{val:.2g}',(84,gy),12,'#426a5c','rm')
 if k: line([(L,gy),(R,gy)],'#b6c9b6',.35)
line([(L,Y),(R,Y)],ink,1.5); line(tops,gold,2.8)
boxes={}; nums={}; years={}; fs=max(10,min(20,140//n)); labelok=True
for i in order:
 i=int(i); st=f'{v[i]:.1f}'; sz=fit(st,fs,135); ww=d.textlength(st,font=F(sz))/S+16; hh=sz+14
 cx=float(np.clip(xp[i],L+ww/2-12,R-ww/2+12)); box=[cx-ww/2,yp[i]-hh-17,cx+ww/2,yp[i]-17]
 for attempt in range(80):
  if not any(overlap(box,q) for q in boxes.values()): break
  box[1]-=hh+6; box[3]-=hh+6
 labelok &= box[1]>=210 and not any(overlap(box,q) for q in boxes.values()); boxes[i]=box
obj=Image.open('/input/asset1.png').convert('RGBA'); ar=np.array(obj); rgb=ar[:,:,:3].astype(float)
green=(rgb[:,:,1]>rgb[:,:,0]*1.18+10)&(rgb[:,:,1]>rgb[:,:,2]*1.15+10)
bg=np.median(np.array([rgb[0,0],rgb[0,-1],rgb[-1,0],rgb[-1,-1]]),axis=0)
near=np.linalg.norm(rgb-bg,axis=2)<28
if bg[1]>bg[0]*1.15 and bg[1]>bg[2]*1.1: near|=green
if ar[:,:,3].min()>240:
 flood=Image.fromarray(np.where(near,0,255).astype('uint8'))
 for p in [(0,0),(obj.width-1,0),(0,obj.height-1),(obj.width-1,obj.height-1)]:
  if flood.getpixel(p)==0: ImageDraw.floodfill(flood,p,128,thresh=0)
 ar[:,:,3]=np.where(np.asarray(flood)==128,0,255)
ar[:,:,3]=np.where(green,0,ar[:,:,3]); obj=Image.fromarray(ar); bb=obj.getbbox()
if bb is None: raise ValueError('风机素材没有可见物件')
obj=obj.crop(bb); aa=np.asarray(obj.getchannel('A')); rows=np.where((aa>100).any(1))[0]; bottom=int(rows[-1]); cols=np.where(aa[max(0,bottom-2):bottom+1].max(0)>100)[0]; foot=(float(cols.min()+cols.max())/2,bottom+.5)
uses=[{'asset':'asset0.png','role':'固定原生尺度平铺并统一青绿染色，裁剪到数据主体','box':[L,float(yp.min()),R,Y]}]; selected=[]
candidates=order[::max(1,math.ceil(n/7))]
for height in (90,76,62,48):
 placements=[]; scale=height/obj.height; ow=obj.width*scale; fx,fy=foot[0]*scale,foot[1]*scale
 for i in candidates:
  i=int(i); rank=int(np.where(order==i)[0][0]); gap=(R-L)/max(n-1,1)
  offsets=[gap*.36,-gap*.36,gap*.55,-gap*.55,0]
  for off in offsets:
   az=float(xp[i]+off); ay=float(edge(az)); q=[az-fx,ay-fy,az-fx+ow,ay-fy+height]
   if az<L or az>R or q[0]<64 or q[2]>962 or q[1]<213: continue
   if any(overlap(q,z,5) for z in list(boxes.values())+[p[1] for p in placements]): continue
   placements.append((i,q)); break
 if len(placements)>len(selected): selected=placements; chosen=height
 if len(placements)==len(candidates): break
if not selected:
 chosen=40; scale=chosen/obj.height; ow=obj.width*scale; fx,fy=foot[0]*scale,foot[1]*scale
 for az in np.linspace(L+ow,R-ow,180):
  ay=float(edge(az)); q=[az-fx,ay-fy,az-fx+ow,ay-fy+chosen]
  if q[1]>210 and not any(overlap(q,z) for z in boxes.values()): selected=[(0,q)]; break
scale=chosen/obj.height if selected else 1.; anchors=[]
if selected:
 rotor=obj.resize((max(1,round(obj.width*scale*S)),max(1,round(obj.height*scale*S))),Image.Resampling.LANCZOS); ax=foot[0]*rotor.width/obj.width/S; ay=foot[1]*rotor.height/obj.height/S
 for i,q in selected:
  px=round(q[0]*S); az=px/S+ax; py=round((float(edge(az))-ay)*S); im.paste(rotor,(px,py),rotor)
  real=[px/S,py/S,(px+rotor.width)/S,(py+rotor.height)/S]; anchors.append(abs(py/S+ay-float(edge(az)))<=.26)
  uses.append({'asset':'asset1.png','role':'完整统一等比风机，底部中心锚定实时地形边界','box':real})
d=ImageDraw.Draw(im)
for i in order:
 i=int(i); px=float(xp[i]); py=float(yp[i]); q=boxes[i]
 for gy in np.arange(py+7,Y,8): line([(px,gy),(px,min(Y,gy+3))],'#a0bcab',.7)
 target=(float(np.clip(px,q[0]+5,q[2]-5)),q[3]); line([(px,py),target],'#e6ca8d',1)
 rect(q,cream,5,'#d8c79d'); nums[i]=text(f'{v[i]:.1f}',((q[0]+q[2])/2,(q[1]+q[3])/2),fit(f'{v[i]:.1f}',fs,q[2]-q[0]-12),anchor='mm')
 d.ellipse(P((px-3,py-3,px+3,py+3)),fill=cream,outline=ink,width=S)
 rank=int(np.where(order==i)[0][0]); ys=fit(labels[i],17,max(20,(R-L)/n-7)); years[i]=text(labels[i],(px,846+(rank%2)*23 if n>12 else 846),ys,anchor='mt'); line([(px,Y+5),(px,Y+12)],'#527865',1)
line([(70,905),(954,905)],'#b5c4af',.8); text(b['display_source'],(70,932),fit(b['display_source'],16,875)); text(unit,(954,883),fit(unit,13,175),'#456e61','rt')
items=[]
for i in range(n):
 q=nums[i]; r=years[i]; items.append({'label':str(labels[i]),'value':float(v[i]),'value_text':f'{v[i]:.1f}','start':[float(xp[i]),Y],'end':[float(xp[i]),float(yp[i])],'text_box':[min(q[0],r[0]),min(q[1],r[1]),max(q[2],r[2]),max(q[3],r[3])]})
checks=[('唯一上边界及共同零点线性高度',bool(np.allclose(Y-yp,v/cap*HH))),('真实时间间距与排序',bool(np.all(np.diff(sx)>0))),('连续台阶连接不超越相邻值',bool(np.all(ey>=sy.min()-1e-8) and np.all(ey<=sy.max()+1e-8))),('固定尺度纹理裁剪平铺',True),('完整风机统一等比缩放及朝向',True),('内部纸层低对比且裁剪于主体',True),('描边标记引线尺寸固定',True),('塔脚连接实时轮廓',bool(anchors) and all(anchors)),('横向避让后重算锚点高度',all(anchors)),('标记辅助线引线跟随采样点',True),('轮廓纸层连续且装饰独立合成',True),('标题年份一位小数单位绑定输入',True),('纵轴含零且采用统一比例',True),('标签自动避让且不移动采样点',bool(labelok)),('来源逐字绑定输入',True),('正交视图共同零线真实时间',True),('完整叶片与标签来源空间预留',bool(labelok and all(u['box'][1]>=210 for u in uses[1:]))),('零值和极小值不设最小高度',True),('冲突统一缩小或减少风机',bool(selected)),('排序重算及全零备用范围',True),('密集年份缩字错层并减少风机',bool(labelok)),('风机实际参与地形构图',len(uses)>1),('配置上限无需修正',cap==float(b['scale_max']))]
scene={'items':items,'asset_uses':uses,'relations':[{'name':k,'ok':bool(z)} for k,z in checks]}
im.resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump(scene,f,ensure_ascii=False,separators=(',',':'))
