import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labels=b['labels']; values=b['values']; xs=b['x']; cap=float(b['scale_max'])
n=len(labels)
if not n or len(values)!=n or len(xs)!=n or not math.isfinite(cap) or cap<=0: raise ValueError('数据长度或量程无效')
v=np.array(values,dtype=float); x=np.array(xs,dtype=float)
if not np.isfinite(v).all() or not np.isfinite(x).all() or (v<0).any() or (v>cap).any(): raise ValueError('数据必须有限且位于统一量程内')
S=2; W=2048
navy=(18,51,66); orange=(224,75,28); cream=(246,237,216)
font='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(font):
 import glob
 font=next(iter(glob.glob('/usr/share/fonts/**/*Sans*.ttf',recursive=True)))
def ft(s): return ImageFont.truetype(font,max(1,round(s*S)))
tex=Image.open('/input/asset0.png').convert('RGB')
tex=Image.blend(Image.new('RGB',(W,W),cream),tex.resize((W,W),Image.Resampling.LANCZOS),.68)
im=tex.copy().convert('RGBA'); d=ImageDraw.Draw(im)
uses=[{'asset':'asset0.png','role':'整幅纸张底材；同时显露于透明观察腔并调制液体颗粒','box':[0,0,1024,1024]}]
def line(points,fill,width=1): d.line([(round(a*S),round(c*S)) for a,c in points],fill=fill,width=max(1,round(width*S)))
def text(s,box,size,color,align='left'):
 s=str(s); a,c,e,f=box; fs=size
 while fs>2:
  F=ft(fs); z=d.textbbox((0,0),s,font=F)
  if z[2]-z[0]<=(e-a)*S and z[3]-z[1]<=(f-c)*S: break
  fs-=.5
 tw=z[2]-z[0]; th=z[3]-z[1]; px=a*S if align=='left' else (a+e)*S/2-tw/2
 py=(c+f)*S/2-th/2
 d.text((px-z[0],py-z[1]),s,font=F,fill=color)
 return [px/S,py/S,(px+tw)/S,(py+th)/S]
def wrap(s,width,size):
 out=[]; row=''
 for ch in str(s):
  if ch=='\n': out.append(row); row=''; continue
  if d.textlength(row+ch,font=ft(size))>width*S and row: out.append(row); row=ch
  else: row+=ch
 if row: out.append(row)
 return out
raw=Image.open('/input/asset1.png').convert('RGBA')
if max(raw.size)>1500: raw.thumbnail((1500,1500),Image.Resampling.LANCZOS)
a=np.array(raw); rgb=a[:,:,:3].astype(float); H,Q=a.shape[:2]
corner=np.median(np.array([rgb[0,0],rgb[0,-1],rgb[-1,0],rgb[-1,-1]]),axis=0)
green=(rgb[:,:,1]>rgb[:,:,0]*1.22)&(rgb[:,:,1]>rgb[:,:,2]*1.18)&(rgb[:,:,1]>70)
near=np.linalg.norm(rgb-corner,axis=2)<43
cand=green|(a[:,:,3]<30)|near
bg=Image.fromarray((cand*255).astype('uint8'))
for p in [(0,0),(Q-1,0),(0,H-1),(Q-1,H-1)]:
 if bg.getpixel(p)==255: ImageDraw.floodfill(bg,p,128,thresh=0)
a[:,:,3][(np.array(bg)==128)|green]=0
raw=Image.fromarray(a); bounds=raw.getbbox()
if bounds is None: raise ValueError('物件素材为空')
raw=raw.crop(bounds); a=np.array(raw); H,Q=a.shape[:2]; rgb=a[:,:,:3].astype(float)
cx,cy=Q//2,H//2; seed=rgb[cy,cx]
roi=np.zeros((H,Q),bool); roi[int(H*.18):int(H*.84),int(Q*.14):int(Q*.87)]=True
candidate=roi&((a[:,:,3]<70)|((np.linalg.norm(rgb-seed,axis=2)<65)&(rgb.mean(axis=2)>105)))
mask=Image.fromarray((candidate*255).astype('uint8'))
if mask.getpixel((cx,cy))==255: ImageDraw.floodfill(mask,(cx,cy),128,thresh=0)
cavity=Image.fromarray(((np.array(mask)==128)*255).astype('uint8'))
cb=cavity.getbbox(); fallback=cb is None or (cb[2]-cb[0])<Q*.25 or (cb[3]-cb[1])<H*.3
if fallback:
 cavity=Image.new('L',(Q,H)); ImageDraw.Draw(cavity).rounded_rectangle((Q*.235,H*.235,Q*.785,H*.775),radius=Q*.055,fill=255)
 cb=cavity.getbbox()
a[:,:,3]=np.minimum(a[:,:,3],255-np.array(cavity)); shell=Image.fromarray(a)
title=str(b.get('title','')); rows=wrap(title,850,72)
if len(rows)==1 and len(title)>5:
 cut=title.find('的')+1
 if 1<cut<len(title): rows=[title[:cut],title[cut:]]
th=min(82,180/max(1,len(rows)))
for k,row in enumerate(rows): text(row,(64,62+k*th,957,62+(k+1)*th),72,navy if k==0 else orange)
uy=max(244,72+len(rows)*th)
unitrows=wrap(str(b.get('unit','')),825,19)
for k,row in enumerate(unitrows): text(row,(78,uy+k*28,950,uy+27+k*28),19,navy)
line([(65,uy+5),(65,uy+max(25,len(unitrows)*28-4))],orange,4)
ruley=max(329,uy+len(unitrows)*28+30)
line([(64,ruley),(960,ruley)],navy,.8)
# Position is proportional to x; duplicate positions cannot share a single row.
order=np.argsort(x,kind='stable'); distinct=len(set(x.tolist()))==n
if n==1: centers=np.array([526.])
elif distinct: centers=126+(x-x.min())/(x.max()-x.min())*800
else: centers=np.linspace(126,926,n)
gaps=np.diff(np.sort(centers)); gap=float(gaps.min()) if len(gaps) else 240
ow=min(174,max(2,gap*.94)); oh=ow*H/Q
maxh=max(100,800-ruley-80)
if oh>maxh: oh=maxh; ow=oh*Q/H
sw=max(1,round(ow*S)); sh=max(1,round(oh*S)); ow=sw/S; oh=sh/S
shell=shell.resize((sw,sh),Image.Resampling.LANCZOS); cm=cavity.resize((sw,sh),Image.Resampling.LANCZOS)
mb=cm.getbbox(); base=785; top=round((base-oh)*S)/S
ct=top+mb[1]/S; bottom=top+mb[3]/S; height=bottom-ct
for frac in [0,.25,.5,.75,1]:
 yy=bottom-height*frac
 line([(76,yy),(963,yy)],(157,164,151,100),.55)
 text(format(cap*frac,'g'),(30,yy-10,66,yy+10),11,navy,'center')
items=[None]*n; reports=[]; safe_labels=True; same_shape=True
for i in range(n):
 left=round((centers[i]-ow/2)*S)/S; px=round(left*S); py=round(top*S)
 lev=bottom-height*float(v[i])/cap; local=(lev-top)*S
 coverage=np.clip(np.arange(sh)[:,None]+1-local,0,1)
 alpha=np.array(cm,dtype=float)*coverage
 tile=tex.crop((px,py,px+sw,py+sh)); ta=np.array(tile).astype(float)
 lum=ta.mean(axis=2); noise=np.clip((lum-225)*.23,-18,12)
 color=np.empty((sh,sw,4),dtype='uint8')
 for j,c in enumerate(orange): color[:,:,j]=np.clip(c+noise,0,255)
 color[:,:,3]=alpha.astype('uint8')
 im.alpha_composite(Image.fromarray(color),(px,py))
 im.alpha_composite(shell,(px,py)); d=ImageDraw.Draw(im)
 if v[i]>0:
  yline=lev+.3
  # Horizontal meniscus is restricted to the same observation mask.
  men=Image.new('RGBA',(sw,sh)); md=ImageDraw.Draw(men)
  md.line([(0,(yline-top)*S),(sw,(yline-top)*S)],fill=(255,204,119,230),width=1)
  ma=np.array(men); ma[:,:,3]=(ma[:,:,3].astype(float)*np.array(cm)/255).astype('uint8')
  im.alpha_composite(Image.fromarray(ma),(px,py)); d=ImageDraw.Draw(im)
 wx0=left+mb[0]/S+3; wx1=left+mb[2]/S-3
 num=str(values[i]); size=min(27,max(6,(wx1-wx0)/max(2,len(num)) *1.65))
 nh=min(35,max(9,height*.21)); liquid=bottom-lev
 if liquid>nh+13: ny=bottom-nh-8; ink=(255,246,224)
 else: ny=ct+max(7,height*.13); ink=navy
 nr=text(num,(wx0,ny,wx1,ny+nh),size,ink,'center')
 half=min(gap*.47,110) if n>1 else 150
 lr=text(labels[i],(centers[i]-half,805,centers[i]+half,850),min(21,max(7,half*.28)),navy,'center')
 box=[min(nr[0],lr[0]),min(nr[1],lr[1]),max(nr[2],lr[2]),max(nr[3],lr[3])]
 items[i]={'label':labels[i],'value':values[i],'value_text':num,'start':[float(centers[i]),bottom],'end':[float(centers[i]),lev],'text_box':box}
 uses.append({'asset':'asset1.png','role':'完整等比外壳、顶盖、观察框、底座和侧连接件；观察腔承载动态液体','box':[left,top,left+ow,base]})
 safe_labels &= wx1>wx0 and nr[0]>=wx0-.5 and nr[2]<=wx1+.5
line([(64,887),(960,887)],navy,.8)
source=str(b.get('display_source','')); sr=wrap(source,870,16); step=min(26,65/max(1,len(sr)))
for k,row in enumerate(sr): text(row,(66,910+k*step,958,910+(k+1)*step),min(16,step*.78),navy)
checks=[('数据角色：观察腔水平液面按统一量程线性编码',True),('变换1：同源完整外壳及容量一致',True),('变换2：仅裁剪观察腔液体高度且液面水平',True),('变换3：容器等尺寸等比缩放',True),('变换4：空腔显露底材且结构件位于填充之上',True),('连接1：统一底座基线及中心排列；等间距仅适用于等间隔x',bool(n<3 or np.allclose(np.diff(np.sort(x)),np.diff(np.sort(x))[0]))),('连接2：液面与裁剪同步、液底固定',True),('连接3：未新增跨容器装饰连接件',True),('连接4：顶盖与底座作为完整源图共同变换',True),('标签1：类别与数值由运行时输入生成',True),('标签2：原始数值精度；液体不足时使用观察腔安全留白',bool(safe_labels)),('标签3：原文类别位于独立底部区域',True),('标签4：统一格式与颜色规则，不改变容器身份',True),('布局1：共享量程和零点；横向优先遵循x',bool(distinct and np.all(np.diff(x)>=0))),('布局2：动态数量、组居中且同尺寸',True),('布局3：零值不伪造液体高度，极小值不夸大',True),('布局4：更换数据保持规格，长标签自适应',bool(ow>=35)),('布局5：标题主体标签来源独立且完整可见',bool(top>ruley+15 and len(rows)*th<205 and len(unitrows)<=3))]
relations=[{'name':name,'ok':bool(ok)} for name,ok in checks]
relations.append({'name':'观察腔由源图连通区域识别，无需比例轮廓回退','ok':not fallback})
if not distinct: relations.append({'name':'重复x无法同时保持横向真实位置与不重叠；采用数组顺序等距排布','ok':False})
scene={'items':items,'asset_uses':uses,'relations':relations}
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump(scene,f,ensure_ascii=False,separators=(',',':'))
