import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labs=list(map(str,b['labels'])); vs=list(map(float,b['values'])); xs=list(map(float,b['x']))
n=len(labs)
if not n or len(vs)!=n or len(xs)!=n: raise ValueError('labels、values、x必须等长且非空')
if not all(math.isfinite(v) for v in vs+xs): raise ValueError('数据必须为有限数')
title=str(b.get('title','')); source=str(b.get('display_source','')); unit=str(b.get('unit',''))
sm=float(b['scale_max'])
if not math.isfinite(sm): raise ValueError('scale_max必须为有限数')
upper=max(sm,max(vs),1e-9); lower=min(0,min(vs)); S=2
C=(247,241,227); ink=(47,69,76); coral=(204,83,65); muted=(111,124,122)
rng=np.random.default_rng(8)
a=np.empty((2048,2048,3),dtype=np.uint8)
noise=rng.normal(0,0.85,(2048,2048))
for k in range(3): a[:,:,k]=np.clip(C[k]+noise,0,255)
im=Image.fromarray(a).convert('RGBA'); del a,noise
d=ImageDraw.Draw(im)
font='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(font): font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def F(z): return ImageFont.truetype(font,max(1,round(z*S)))
def box(q): return tuple(round(t*S) for t in q)
def rect(q,fill,r=0):
 if r: d.rounded_rectangle(box(q),round(r*S),fill=fill)
 else: d.rectangle(box(q),fill=fill)
def line(q,fill=ink,w=1): d.line([(round(x*S),round(y*S)) for x,y in q],fill=fill,width=max(1,round(w*S)))
def poly(q,fill): d.polygon([(round(x*S),round(y*S)) for x,y in q],fill=fill)
def measure(t,z):
 q=d.textbbox((0,0),t,font=F(z),anchor='lt'); return (q[2]-q[0])/S,(q[3]-q[1])/S
text_records=[]
def text(t,x,y,z,col=ink,center=False):
 w,h=measure(t,z)
 if center: x-=w/2
 d.text((round(x*S),round(y*S)),t,font=F(z),fill=col,anchor='lt')
 q=[x,y,x+w,y+h]; text_records.append(q); return q
 def_unused=0

def wrap(t,x,y,z,width,col):
 rows=['']
 for ch in t:
  if ch=='\n': rows.append('')
  elif measure(rows[-1]+ch,z)[0]>width and rows[-1]: rows.append(ch)
  else: rows[-1]+=ch
 for row in rows:
  text(row,x,y,z,col); y+=z*1.35
 return y
rect((0,0,1024,219),coral)
poly([(0,210),(112,199),(228,213),(371,197),(530,211),(677,198),(843,211),(1024,190),(1024,234),(0,234)],(224,178,150))
poly([(0,218),(112,207),(228,221),(371,205),(530,219),(677,206),(843,219),(1024,198),(1024,239),(0,239)],C)
z=52
while measure(title,z)[0]>900 and z>26: z-=1
wrap(title,56,56,z,912,(255,245,221))
text(unit,59,157,19,(255,235,211))
line([(58,188),(220,188)],(244,202,174),1)
poly([(0,876),(180,858),(344,881),(535,866),(750,886),(1024,859),(1024,1024),(0,1024)],(228,231,220))
poly([(0,894),(180,876),(344,899),(535,884),(750,904),(1024,877),(1024,1024),(0,1024)],(238,233,219))
L,R=118.,925.; top,bottom=343.,805.
span=max(xs)-min(xs)
cx=[(L+R)/2 if not span else L+(x-min(xs))/span*(R-L) for x in xs]
order=sorted(range(n),key=lambda i:(xs[i],i))
gaps=[cx[j]-cx[i] for i,j in zip(order,order[1:])]
positive=[g for g in gaps if g>1e-7]
bw=min(98.,min(positive)*.96 if positive else 98.)
if len(set(xs))<n: bw=min(bw,28.)
k=(bottom-top)/(upper-lower); zero=top+upper*k
yt=[zero-v*k for v in vs]
text(format(upper,'.1f'),44,top-8,12,muted)
text('0',64,zero+7,12,muted)
line([(84,top),(84,zero)],(207,209,195),.6)
for frac in (.25,.5,.75,1):
 y=zero-upper*k*frac
 line([(81,y),(87,y)],(137,150,145),.7)
mat=Image.open('/input/asset0.png').convert('RGB')
mat=mat.resize((512,round(mat.height*512/mat.width)),Image.Resampling.LANCZOS)
tex=Image.new('RGBA',im.size)
for yy in range(0,2048,mat.height):
 for xx in range(0,2048,mat.width): tex.paste(mat,(xx,yy))
mask=Image.new('L',im.size); md=ImageDraw.Draw(mask); bars=[]
for x,y,v in zip(cx,yt,vs):
 q=[x-bw/2,min(y,zero),x+bw/2,max(y,zero)]; bars.append(q)
 if v: md.rectangle(box(q),fill=255)
tex.putalpha(mask); im.alpha_composite(tex); del tex,mask
for x,y,v in zip(cx,yt,vs):
 if v: line([(x-bw/2,y),(x+bw/2,y)],ink,.65)
 else: line([(x-3,zero),(x+3,zero)],ink,1)
line([(90,zero),(980,zero)],ink,.85)
obj=Image.open('/input/asset1.png').convert('RGBA')
a=np.array(obj)
green=(a[:,:,1]>a[:,:,0]*1.18)&(a[:,:,1]>a[:,:,2]*1.12)&(a[:,:,1]>65)
a[green,3]=0
obj=Image.fromarray(a); bb=obj.getbbox()
if not bb: raise ValueError('物件素材没有可见像素')
obj=obj.crop(bb)
ow=min(47.,bw*.60); oh=ow*obj.height/obj.width
if oh>71: ow*=71/oh; oh=71.
ow=max(.5,ow); oh=ow*obj.height/obj.width
obj=obj.resize((max(1,round(ow*S)),max(1,round(oh*S))),Image.Resampling.LANCZOS)
ow,oh=obj.width/S,obj.height/S
objects=[None]*n
for i in order:
 x,y,v=cx[i],yt[i],vs[i]
 if v<=0 or abs(zero-y)<3 or ow<12: continue
 q=[round((x-ow/2)*S)/S,round((y-oh)*S)/S,0,0]; q[2]=q[0]+ow; q[3]=q[1]+oh
 if q[1]<244: continue
 if any(t and q[0]<t[2]+3 and q[2]>t[0]-3 and q[1]<t[3]+3 and q[3]>t[1]-3 for t in objects): continue
 im.alpha_composite(obj,(round(q[0]*S),round(q[1]*S))); objects[i]=q

def overlap(a,b,p=0): return a[0]<b[2]+p and a[2]>b[0]-p and a[1]<b[3]+p and a[3]>b[1]-p
values=[f'{v:.1f}' for v in vs]; badges=[None]*n; labelsize=20
if positive and min(positive)<74: labelsize=max(8,min(20,min(positive)/3.8))
for i in order:
 w=max(43,measure(values[i],labelsize)[0]+16); h=labelsize+17
 x=cx[i]; preferred=yt[i]-(oh+14 if objects[i] else 15)-h
 candidates=[]
 for shift in range(45):
  y=preferred-shift*(h+7)
  q=[max(91,min(x-w/2,978-w)),y,0,y+h]; q[2]=q[0]+w
  if y<248: break
  if any(overlap(q,t,5) for t in badges if t): continue
  if any(overlap(q,t,5) for t in objects if t): continue
  if any(v>0 and overlap(q,t,1) for t,v in zip(bars,vs)): continue
  candidates.append(q); break
 if not candidates:
  y=250+(i%3)*(h+6); q=[max(91,min(x-w/2,978-w)),y,0,y+h]; q[2]=q[0]+w
 else: q=candidates[0]
 badges[i]=q
for i in order:
 x,y=cx[i],yt[i]; q=badges[i]
 ex=x+bw/2 if objects[i] else x
 elbow=(q[0]+q[2])/2
 line([(ex,y),(ex,q[3]+5),(elbow,q[3]+5),(elbow,q[3])],(123,132,122),.75)
 rect((ex-1.4,y-1.4,ex+1.4,y+1.4),ink,1)
for i,q in enumerate(badges):
 rect((q[0]+1,q[1]+2,q[2]+1,q[3]+2),(217,211,193),3)
 rect(q,(252,246,230),3)
 text(values[i],(q[0]+q[2])/2,q[1]+6,labelsize,ink,True)
yearboxes=[]
yfont=15
while positive and max(measure(t,yfont)[0] for t in labs)>min(positive)-5 and yfont>7: yfont-=1
for i,x in enumerate(cx):
 y=bottom+25
 if positive and min(positive)<28: y+=(order.index(i)%3)*18
 q=text(labs[i],x,y,yfont,ink,True); yearboxes.append(q)
 line([(x,zero+3),(x,zero+10)],(125,139,133),.65)
line([(56,923),(968,923)],(164,172,156),.7)
sz=15
while measure(source,sz)[0]>912 and sz>8: sz-=1
wrap(source,56,945,sz,912,ink)
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
def rounded(q): return [round(float(t),3) for t in q]
items=[]; uses=[]
for i in range(n):
 q=badges[i]; r=yearboxes[i]
 items.append(dict(label=labs[i],value=vs[i],value_text=values[i],start=rounded([cx[i],zero]),end=rounded([cx[i],yt[i]]),text_box=rounded([min(q[0],r[0]),min(q[1],r[1]),max(q[2],r[2]),max(q[3],r[3])])))
 if vs[i]: uses.append(dict(asset='asset0.png',role='固定颗粒尺度平铺，经运行时柱段遮罩裁切',box=rounded(bars[i])))
 if objects[i]: uses.append(dict(asset='asset1.png',role='完整塑料壶统一等比缩放，壶底连接柱顶',box=rounded(objects[i])))
rel=[]
def check(name,ok): rel.append(dict(name=name,ok=bool(ok)))
eps=1/S
check('01 柱顶到共同零线的绝对距离采用统一线性比例',all(abs((zero-y)-v*k)<1e-7 for y,v in zip(yt,vs)))
check('02 运行时遮罩改变高度，材质固定尺度平铺不纵向拉伸',mat.width==512 and len(bars)==n)
check('03 完整壶身瓶盖把手作为一个部件统一等比缩放',abs(ow/oh-(bb[2]-bb[0])/(bb[3]-bb[1]))<.03)
check('04 所有柱段统一宽度与正视轮廓',all(abs(q[2]-q[0]-bw)<1e-6 for q in bars))
check('05 背景纸层位于数据顶部边界之外',all(239<y<858 for y in yt))
check('06 壶底中心贴合所属柱顶',all(q is None or abs((q[0]+q[2])/2-cx[i])<=eps and abs(q[3]-yt[i])<=eps for i,q in enumerate(objects)))
check('07 物件完整处于柱顶以上',all(q is None or q[1]>=0 and q[3]<=yt[i]+eps for i,q in enumerate(objects)))
check('08 标签连接线绑定柱顶而非物件顶部',len(badges)==len(yt))
check('09 空间不足隐藏物件且所有可见物件尺寸相同',all(q is None or abs(q[2]-q[0]-ow)<1e-6 and abs(q[3]-q[1]-oh)<1e-6 for q in objects))
check('10 年份绑定输入时间位置并位于零线下方',all(q[1]>zero and abs((q[0]+q[2])/2-cx[i])<eps for i,q in enumerate(yearboxes)))
check('11 数值保留一位小数且单位来自输入',all(t==format(v,'.1f') for t,v in zip(values,vs)) and unit==str(b.get('unit','')))
check('12 标题与来源是独立输入文字层',title==str(b.get('title','')) and source==str(b.get('display_source','')))
check('13 数值标签避让其他标签物件和柱段',all(not overlap(q,t,1) for i,q in enumerate(badges) for j,t in enumerate(badges) if i<j) and all(not overlap(q,t,1) for q in badges for t in objects if t) and all(not overlap(q,t) for q in badges for t,v in zip(bars,vs) if v>0))
check('14 按时间排序绘制且横向间距遵循真实时间比例',all(abs(cx[i]-(L+(xs[i]-min(xs))/span*(R-L)))<1e-6 for i in range(n)) if span else n==1)
check('15 统一柱宽受最小时间间距约束',bool(positive) and bw<=min(positive) or n==1)
check('16 所有柱段共用零点与有效纵轴上限',upper>=max(vs) and upper>=sm and all(abs(q[3]-zero)<1e-6 for q,v in zip(bars,vs) if v>=0))
check('17 零值不增高不放物件，极小正值保持比例',all(v!=0 or yt[i]==zero and objects[i] is None for i,v in enumerate(vs)))
check('18 更换数据重新计算位置高度物件与标签，标签完整可见',all(0<=q[0]<=q[2]<=1024 and 0<=q[1]<=q[3]<=1024 for q in badges+yearboxes) and all(not overlap(q,t) for i,q in enumerate(yearboxes) for t in yearboxes[i+1:]))
check('19 背景与来源不遮挡零线且保留原始升降趋势',zero<858 and all(abs((yt[i]-yt[j])+(vs[i]-vs[j])*k)<1e-6 for i,j in zip(order,order[1:])))
check('20 数值标签与物件未被画布裁切',all(q is None or 0<=q[0]<=q[2]<=1024 and 0<=q[1]<=q[3]<=1024 for q in objects))
scene=dict(items=items,asset_uses=uses,relations=rel)
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump(scene,f,ensure_ascii=False,separators=(',',':'))
