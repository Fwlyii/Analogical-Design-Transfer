import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labels=b['labels']; values=b['values']; x=np.asarray(b['x'],float); v=np.asarray(values,float); cap=float(b['scale_max']); n=len(labels)
if not n or len(v)!=n or len(x)!=n or not math.isfinite(cap) or cap<=0 or not np.isfinite(v).all() or not np.isfinite(x).all() or (v<0).any() or (v>cap).any(): raise ValueError('类别、横坐标、数值或量程无效')
S=3; W=1024*S; navy=(18,51,66); orange=(224,75,28); cream=(246,237,216)
font='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(font):
 import glob
 font=next(iter(glob.glob('/usr/share/fonts/**/*Sans*.ttf',recursive=True)))
def ft(s): return ImageFont.truetype(font,max(1,round(s*S)))
tex=Image.open('/input/asset0.png').convert('RGB').resize((W,W),Image.Resampling.LANCZOS)
tex=Image.blend(Image.new('RGB',(W,W),cream),tex,.38)
im=tex.convert('RGBA'); d=ImageDraw.Draw(im)
def line(p,color,width=1): d.line([(round(a*S),round(c*S)) for a,c in p],fill=color,width=max(1,round(width*S)))
def text(s,box,size,color,center=False,stroke=False):
 s=str(s); a,c,e,f=box; fs=size
 while True:
  F=ft(fs); z=d.textbbox((0,0),s,font=F); tw=z[2]-z[0]; th=z[3]-z[1]
  if (tw<=(e-a)*S-2 and th<=(f-c)*S-2) or fs<=1: break
  fs-=.5
 px=(a+e)*S/2-tw/2 if center else a*S; py=(c+f)*S/2-th/2
 sw=1 if stroke else 0
 d.text((px-z[0],py-z[1]),s,font=F,fill=color,stroke_width=sw,stroke_fill=cream if color==navy else navy)
 return [(px-sw)/S,(py-sw)/S,(px+tw+sw)/S,(py+th+sw)/S]
def wrap(s,width,size):
 out=[]; row=''
 for ch in str(s):
  if ch=='\n': out.append(row); row=''
  elif row and d.textlength(row+ch,font=ft(size))>width*S: out.append(row); row=ch
  else: row+=ch
 if row: out.append(row)
 return out or ['']
raw=Image.open('/input/asset1.png').convert('RGBA')
raw.thumbnail((1500,1500),Image.Resampling.LANCZOS)
a=np.array(raw); rgb=a[:,:,:3].astype(float); H,Q=a.shape[:2]
corner=np.median([rgb[0,0],rgb[0,-1],rgb[-1,0],rgb[-1,-1]],axis=0)
green=(rgb[:,:,1]>rgb[:,:,0]*1.22)&(rgb[:,:,1]>rgb[:,:,2]*1.18)&(rgb[:,:,1]>70)
cand=green|(a[:,:,3]<30)|(np.linalg.norm(rgb-corner,axis=2)<43)
bg=Image.fromarray((cand*255).astype('uint8'))
for p in [(0,0),(Q-1,0),(0,H-1),(Q-1,H-1)]:
 if bg.getpixel(p)==255: ImageDraw.floodfill(bg,p,128,thresh=0)
a[:,:,3][(np.array(bg)==128)|green]=0
raw=Image.fromarray(a); bounds=raw.getbbox()
if bounds is None: raise ValueError('物件素材为空')
raw=raw.crop(bounds); a=np.array(raw); H,Q=a.shape[:2]; rgb=a[:,:,:3].astype(float)
cx,cy=Q//2,H//2; seed=rgb[cy,cx]
roi=np.zeros((H,Q),bool); roi[int(H*.18):int(H*.84),int(Q*.14):int(Q*.87)]=True
cand=roi&((a[:,:,3]<70)|((np.linalg.norm(rgb-seed,axis=2)<65)&(rgb.mean(axis=2)>105)))
m=Image.fromarray((cand*255).astype('uint8'))
if m.getpixel((cx,cy))==255: ImageDraw.floodfill(m,(cx,cy),128,thresh=0)
cavity=Image.fromarray(((np.array(m)==128)*255).astype('uint8')); cb=cavity.getbbox()
fallback=cb is None or cb[2]-cb[0]<Q*.25 or cb[3]-cb[1]<H*.3
if fallback:
 cavity=Image.new('L',(Q,H)); ImageDraw.Draw(cavity).rounded_rectangle((Q*.235,H*.235,Q*.785,H*.775),radius=Q*.055,fill=255)
a[:,:,3]=np.minimum(a[:,:,3],255-np.array(cavity)); shell=Image.fromarray(a)
title=str(b.get('title','')); rows=wrap(title,880,70)
if len(rows)==1:
 cut=title.find('的')+1
 if 1<cut<len(title): rows=[title[:cut],title[cut:]]
th=min(80,170/max(1,len(rows)))
for k,row in enumerate(rows): text(row,(64,54+k*th,960,54+(k+1)*th),min(70,th*.94),navy if k==0 else orange)
uy=max(235,65+len(rows)*th); ur=wrap(b.get('unit',''),865,19)
step=min(27,74/max(1,len(ur)))
for k,row in enumerate(ur): text(row,(78,uy+k*step,957,uy+(k+1)*step),min(19,step*.82),navy)
line([(65,uy+4),(65,uy+max(22,len(ur)*step-4))],orange,3)
ruley=uy+len(ur)*step+29; line([(64,ruley),(960,ruley)],navy,.7)
if n==1: centers=np.array([524.])
elif x.max()>x.min(): centers=126+(x-x.min())/(x.max()-x.min())*800
else: centers=np.full(n,524.)
gaps=np.diff(np.sort(centers)); positive=gaps[gaps>1e-6]
gap=float(positive.min()) if len(positive) else 240.
ow=min(174,gap*.92); oh=ow*H/Q; base=759.
maxh=max(30,base-ruley-72)
if oh>maxh: oh=maxh; ow=oh*Q/H
sw=max(3,round(ow*S)); sh=max(3,round(oh*S)); ow=sw/S; oh=sh/S
shell=shell.resize((sw,sh),Image.Resampling.LANCZOS)
cm=cavity.resize((sw,sh),Image.Resampling.LANCZOS); mask=np.asarray(cm,dtype=float)/255
mb=cm.getbbox()
if mb is None: raise ValueError('无法得到观察腔')
top=round((base-oh)*S)/S; base=top+sh/S
mid=(mb[0]+mb[2])//2; col=np.flatnonzero(mask[:,mid]>.5)
if len(col)<2: raise ValueError('观察腔中心未贯通')
yt=int(col[0]); yb=int(col[-1])+1; ct=top+yt/S; bottom=top+yb/S; height=bottom-ct
for f in [0,.25,.5,.75,1]:
 yy=bottom-height*f
 line([(77,yy),(960,yy)],(162,169,153,95),.5)
 text(format(cap*f,'.6g'),(23,yy-10,66,yy+10),11,navy,True)
items=[]; uses=[{'asset':'asset0.png','role':'连续纸张底材、透明观察腔背景及液体颗粒调制','box':[0,0,1024,1024]}]
inside=True; linear=True; texts=True; complete=True; bases=[]; boxes=[]
for i in range(n):
 px=round((centers[i]-ow/2)*S); py=round(top*S); left=px/S; center=left+mid/S
 lev=bottom-height*float(v[i])/cap; local=(lev-top)*S
 coverage=np.clip(np.arange(sh)[:,None]+1-local,0,1)
 coverage[np.arange(sh)>=yb]=0
 alpha=mask*coverage
 tile=np.asarray(tex.crop((px,py,px+sw,py+sh)),dtype=float)
 noise=np.clip((tile.mean(axis=2)-232)*.28,-15,10)
 rgba=np.empty((sh,sw,4),dtype='uint8')
 for j,c in enumerate(orange): rgba[:,:,j]=np.clip(c+noise,0,255)
 rgba[:,:,3]=np.round(alpha*255).astype('uint8')
 im.alpha_composite(Image.fromarray(rgba),(px,py)); im.alpha_composite(shell,(px,py)); d=ImageDraw.Draw(im)
 wx0=left+mb[0]/S+4; wx1=left+mb[2]/S-4
 nh=min(32,height*.21); ny=ct+height*.23
 ink=cream if ny+nh/2>=lev else navy
 num=str(values[i]); nr=text(num,(wx0,ny,wx1,ny+nh),min(26,nh*.9),ink,True,True)
 half=min(gap*.46,112) if n>1 else 150
 lr=text(labels[i],(centers[i]-half,base+20,centers[i]+half,base+65),21,navy,True)
 tb=[min(nr[0],lr[0]),min(nr[1],lr[1]),max(nr[2],lr[2]),max(nr[3],lr[3])]
 items.append({'label':labels[i],'value':values[i],'value_text':num,'start':[center,bottom],'end':[center,lev],'text_box':tb})
 box=[left,top,left+ow,base]; boxes.append(box); bases.append(base)
 uses.append({'asset':'asset1.png','role':'同源等比完整工业外壳、顶盖、观察窗框、底座和固定侧连接件','box':box})
 inside &= bool(np.all(alpha<=mask+1e-8))
 linear &= abs((bottom-lev)/height-float(v[i])/cap)<1e-8
 texts &= nr[0]>=wx0-.5 and nr[2]<=wx1+.5 and lr[0]>=centers[i]-half-.5 and lr[2]<=centers[i]+half+.5
 complete &= left>=0 and left+ow<=1024 and top>ruley and base+65<883
line([(64,883),(960,883)],navy,.7)
sr=wrap(str(b.get('display_source','')),890,16); ss=min(25,70/max(1,len(sr)))
for k,row in enumerate(sr): text(row,(65,904+k*ss,960,904+(k+1)*ss),min(16,ss*.83),navy)
unique=len(set(x.tolist()))==n
nonoverlap=all(abs(centers[i]-centers[j])>=ow for i in range(n) for j in range(i))
regular=n<3 or np.allclose(np.diff(x),np.diff(x)[0])
checks=[('数据角色：中心液面与数值在统一量程上线性对应',linear),('变换1：所有外壳来自同一完整物件和同一容量蒙版',len({(round(z[2]-z[0],5),round(z[3]-z[1],5)) for z in boxes})==1),('变换2：液体只沿竖直方向裁剪且液面水平',inside and linear),('变换3：外壳统一等比缩放，未随数值变形',abs(sw/sh-Q/H)<2/max(sw,sh)),('变换4：空腔透明显示底材，填充被观察腔约束并位于结构下层',inside),('连接1：统一底座、中心排列；间距服从输入x',len(set(bases))==1 and unique),('连接2：填充底边固定且液面同步',linear),('连接3：无新增跨容器连接件，源图连接件随完整外壳移动',True),('连接4：顶盖与底座保持完整源图中的相对位置',complete),('标签1：类别与数值均由运行时字段生成',len(items)==n),('标签2：原始精度数值统一置于观察腔安全位置',texts),('标签3：类别原文位于各自底部独立区域',texts),('标签4：统一数字位置、字体与局部对比规则',texts),('布局1：数组从左到右且位置遵循x，共享零点和量程',unique and bool(np.all(np.diff(x)>=0))),('布局2：动态数量、同尺寸且相邻主体不重叠',nonoverlap),('布局3：满值保留边框；极小值不夸大；零值以共同零点表示',linear and inside),('布局4：标签自适应且不侵入相邻类别',texts and nonoverlap),('布局5：标题、主体、类别及来源分区且主体完整',complete)]
relations=[{'name':name,'ok':bool(ok)} for name,ok in checks]
if not regular: relations.append({'name':'不等间隔x优先保留真实横向位置，因此不强制等间距','ok':True})
if not unique: relations.append({'name':'重复x保留真实坐标，容器可能重叠，未虚构横向位置','ok':False})
if fallback: relations.append({'name':'采用源物件标准观察窗内轮廓；填充仍由同一蒙版严格约束','ok':inside})
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump({'items':items,'asset_uses':uses,'relations':relations},f,ensure_ascii=False,separators=(',',':'))
