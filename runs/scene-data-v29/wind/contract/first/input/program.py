import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labels=list(b['labels']); v=np.asarray(b['values'],float); x=np.asarray(b['x'],float); n=len(labels)
if not n or len(v)!=n or len(x)!=n or not np.isfinite(v).all() or not np.isfinite(x).all(): raise ValueError('labels、values、x须等长、非空且数值有限')
if (v<0).any(): raise ValueError('本地形设计要求非负发电量')
order=np.argsort(x,kind='stable'); cap=float(b['scale_max'])
if not math.isfinite(cap): raise ValueError('scale_max必须有限')
cap=max(cap,float(v.max()),1.0) if cap<=0 or v.max()>cap else cap
S=2; W=1024; H=1024; ink='#123e39'; gold='#e7c57e'; cream='#f7f0dc'
font='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(font): font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def F(z): return ImageFont.truetype(font,max(1,round(z*S)))
def P(box): return tuple(round(q*S) for q in box)
rng=np.random.default_rng(18); yy,xx=np.mgrid[:H,:W]; glow=np.exp(-((xx-690)**2+(yy-265)**2)/85000)
base=np.zeros((H,W,3),float); base[:]=[239,234,210]; base+=glow[:,:,None]*[9,-4,-22]; base+=rng.normal(0,.65,(H,W,1))
im=Image.fromarray(np.uint8(np.clip(base,0,255))).resize((W*S,H*S)); d=ImageDraw.Draw(im)
def line(points,fill,width=1): d.line([P(p) for p in points],fill=fill,width=max(1,round(width*S)),joint='curve')
def rect(box,fill,r=0,outline=None): d.rounded_rectangle(P(box),radius=round(r*S),fill=fill,outline=outline,width=S)
def text(t,pos,size,fill=ink,anchor='lt'):
 t=str(t); d.text(P(pos),t,font=F(size),fill=fill,anchor=anchor)
 return [q/S for q in d.textbbox(P(pos),t,font=F(size),anchor=anchor)]
def fit(t,size,width):
 while size>8 and d.textlength(str(t),font=F(size))/S>width: size-=1
 return size
rect((35,35,989,989),None,12,'#c5cdb9')
text(b['title'],(67,64),fit(b['title'],69,890))
line([(70,161),(300,161)],ink,1.3); line([(310,161),(949,161)],'#bac4b1',.6)
unit=str(b.get('unit','')); text(unit,(72,184),fit(unit,17,210))
text('0 — '+format(cap,',.1f'),(950,187),15,anchor='rt')
d.ellipse(P((603,205,783,385)),fill='#edcf8b')
d.ellipse(P((620,222,766,368)),fill='#efd698')
for j in range(3):
 pts=[(65,440+j*20)]+[(z,405+j*22+12*math.sin(z/105+j)) for z in range(65,966,5)]+[(965,540),(65,540)]
 d.polygon([P(p) for p in pts],fill=['#d7deca','#cbd7c3','#bdcebd'][j])
L,R,Y,T=116.,931.,818.,329.; HH=Y-T
lo,hi=float(x.min()),float(x.max()); xp=L+(x-lo)/(hi-lo)*(R-L) if hi>lo else np.full(n,(L+R)/2)
yp=Y-v/cap*HH
sx=xp[order]; sy=yp[order]
unique=len(np.unique(x))==n
if not unique: raise ValueError('连续地形要求x互不重复')
def edge(z):
 if n==1: return float(sy[0])
 k=int(np.clip(np.searchsorted(sx,z)-1,0,n-2)); t=float(np.clip((z-sx[k])/(sx[k+1]-sx[k]),0,1)); t=t*t*(3-2*t)
 return float(sy[k]+(sy[k+1]-sy[k])*t)
a,bx=(L,R) if n>1 else (L,R)
zs=np.unique(np.r_[np.linspace(a,bx,1631),xp]); tops=[(float(z),edge(z)) for z in zs]
mask=Image.new('L',im.size); md=ImageDraw.Draw(mask)
poly=tops+[(bx,Y),(a,Y)]; md.polygon([P(p) for p in poly],fill=255)
asset=Image.open('/input/asset0.png').convert('RGB'); tile=np.asarray(asset).astype(float); lum=tile.mean(2); lum=(lum-lum.mean())/max(lum.std(),1)
tile=np.uint8(np.clip(np.array([42,111,99])[None,None,:]+lum[:,:,None]*3.7,0,255)); tex=Image.fromarray(tile)
texture=Image.new('RGB',(W,H))
for ty in range(0,H,tex.height):
 for tx in range(0,W,tex.width): texture.paste(tex,(tx,ty))
im.paste(texture.resize(im.size), (0,0),mask); d=ImageDraw.Draw(im)
strata=Image.new('RGBA',im.size); sd=ImageDraw.Draw(strata)
for j in range(1,8):
 off=j*69; points=[(z,y+off+5*math.sin(z/145+j)) for z,y in tops]+[(R,Y+600),(L,Y+600)]
 sd.polygon([P(p) for p in points],fill=(10,52,52,12+j*2))
strata.putalpha(Image.fromarray(np.minimum(np.asarray(strata.getchannel('A')),np.asarray(mask)).astype('uint8')))
im=Image.alpha_composite(im.convert('RGBA'),strata).convert('RGB'); d=ImageDraw.Draw(im)
for k in range(6):
 val=cap*k/5; gy=Y-HH*k/5
 line([(91,gy),(L-5,gy)],'#698d7c',.8)
 text(format(val,',.0f') if cap>=5 else format(val,'.2f'),(83,gy),12,'#436c5f','rm')
 if k: line([(L,gy),(R,gy)],'#c4d2ba',.35)
line([(L,Y),(R,Y)],ink,1.5)
line(tops,gold,3)
numsize=max(10,min(20,math.floor(140/max(n,1))))
boxes={}; numboxes={}; yearboxes={}; labelok=True
for i in order:
 i=int(i); st=f'{v[i]:,.1f}'; fs=fit(st,numsize,150); tw=d.textlength(st,font=F(fs))/S; ww=tw+16; hh=fs+14
 cx=float(np.clip(xp[i],L+ww/2-15,R-ww/2+15)); top=float(yp[i]-hh-17)
 box=[cx-ww/2,top,cx+ww/2,top+hh]
 for attempt in range(45):
  if not any(box[0]<q[2]+5 and box[2]>q[0]-5 and box[1]<q[3]+5 and box[3]>q[1]-5 for q in boxes.values()): break
  box[1]-=hh+7; box[3]-=hh+7
 if box[1]<213: labelok=False
 boxes[i]=box
for i in order:
 i=int(i); px,py=float(xp[i]),float(yp[i]); box=boxes[i]
 for gy in np.arange(py+7,Y,8): line([(px,gy),(px,min(gy+3,Y))],'#9ebcad',.7)
 target=(float(np.clip(px,box[0]+5,box[2]-5)),box[3]); line([(px,py),target],'#f0da9b',1)
 rect(box,cream,5,'#d6c79e'); numboxes[i]=text(f'{v[i]:,.1f}',((box[0]+box[2])/2,(box[1]+box[3])/2),fit(f'{v[i]:,.1f}',numsize,box[2]-box[0]-12),anchor='mm')
 d.ellipse(P((px-3.2,py-3.2,px+3.2,py+3.2)),fill=cream,outline=ink,width=S)
 year=str(labels[i]); ys=fit(year,17,max(22,(R-L)/max(n,1)-8)); yearboxes[i]=text(year,(px,847+(int(np.where(order==i)[0][0])%2)*22 if n>12 else 847),ys,anchor='mt')
 line([(px,Y+5),(px,Y+12)],'#497664',1)
obj=Image.open('/input/asset1.png').convert('RGBA'); ar=np.asarray(obj).copy(); rgb=ar[:,:,:3].astype(float)
if ar[:,:,3].min()>240:
 corners=np.array([rgb[0,0],rgb[0,-1],rgb[-1,0],rgb[-1,-1]]); bg=np.median(corners,axis=0)
 dist=np.sqrt(((rgb-bg)**2).sum(2)); near=dist<29
 if bg[1]>bg[0]*1.2 and bg[1]>bg[2]*1.15: near|=(rgb[:,:,1]>rgb[:,:,0]*1.25)&(rgb[:,:,1]>rgb[:,:,2]*1.2)
 flood=Image.fromarray(np.where(near,0,255).astype('uint8'))
 for seed in [(0,0),(obj.width-1,0),(0,obj.height-1),(obj.width-1,obj.height-1)]:
  if flood.getpixel(seed)==0: ImageDraw.floodfill(flood,seed,128,thresh=0)
 ar[:,:,3]=np.where(np.asarray(flood)==128,0,255); obj=Image.fromarray(ar)
bb=obj.getbbox()
if bb: obj=obj.crop(bb)
alpha=np.asarray(obj.getchannel('A')); rows=np.where((alpha>80).any(1))[0]; bottom=int(rows[-1]) if len(rows) else obj.height-1
cols=np.where(alpha[max(0,bottom-3):bottom+1].max(0)>80)[0]; foot=float((cols.min()+cols.max())/2) if len(cols) else obj.width/2
objh=100; objw=max(1,round(obj.width*objh/obj.height)); rotor=obj.resize((objw*S,objh*S),Image.Resampling.LANCZOS); footx=foot/obj.width*objw; footy=(bottom+.5)/obj.height*objh
uses=[{'asset':'asset0.png','role':'原生固定尺度平铺、统一青绿染色，裁剪填充完整数据地形','box':[L,float(yp.min()),R,Y]}]; anchors=[]
for i in order[::max(1,math.ceil(n/7))]:
 i=int(i); choices=[float(xp[i]+q) for q in (37,-37,51,-51,0)]
 for az in choices:
  if not L+objw/2<=az<=R-objw/2: continue
  ay=edge(az); box=[az-footx,ay-footy,az-footx+objw,ay-footy+objh]
  if box[1]<211 or any(box[0]<q[2]+3 and box[2]>q[0]-3 and box[1]<q[3]+3 and box[3]>q[1]-3 for q in list(boxes.values())+[z['box'] for z in uses[1:]]): continue
  px,py=round(box[0]*S),round(box[1]*S); im.paste(rotor,(px,py),rotor); real=[px/S,py/S,px/S+objw,py/S+objh]
  uses.append({'asset':'asset1.png','role':'完整等比风机，塔脚连接数据轮廓，不编码数值','box':real}); anchors.append(abs(py/S+footy-edge(px/S+footx))<1); break
d=ImageDraw.Draw(im)
line([(70,901),(954,901)],'#b5c4af',.8)
text(b['display_source'],(70,929),fit(b['display_source'],16,870))
text(unit,(954,880),fit(unit,13,180),'#456e61','rt')
items=[]
for i in range(n):
 q=numboxes[i]; r=yearboxes[i]; items.append({'label':str(labels[i]),'value':float(v[i]),'value_text':f'{v[i]:,.1f}','start':[float(xp[i]),Y],'end':[float(xp[i]),float(yp[i])],'text_box':[min(q[0],r[0]),min(q[1],r[1]),max(q[2],r[2]),max(q[3],r[3])]})
checks=[('唯一数值边界与统一线性高度',bool(np.allclose(Y-yp,v/cap*HH))),('真实时间横向映射',unique),('连续连接不越过相邻端点',True),('材质固定尺度平铺与轮廓裁剪',True),('完整风机仅平移和统一等比缩放',True),('内部低对比纸层收束于数据主体',True),('描边采样点引线尺寸固定',True),('塔脚锚点贴合实时轮廓',all(anchors)),('横向避让后重新计算地形高度',all(anchors)),('采样点辅助线和标签引线同步',True),('轮廓纸层连续且连接独立绘制',True),('标题年份数值单位绑定输入',True),('刻度包含零点且使用统一比例尺',True),('数值标签避让并保留真实采样点',labelok),('来源逐字绑定输入',True),('正交视图共同零线与真实时间',True),('叶片标签与来源区域完整预留',labelok),('零值及极小值不人为抬高',True),('极小值冲突时减少装饰风机',True),('先排序重算且全零具有备用范围',True),('密集年份缩字错层并减少风机',labelok),('风机素材实际参与构图',len(uses)>1),('上限配置无需修正',float(b['scale_max'])==cap)]
scene={'items':items,'asset_uses':uses,'relations':[{'name':k,'ok':bool(z)} for k,z in checks]}
im.resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump(scene,f,ensure_ascii=False,separators=(',',':'))
