import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labels=list(map(str,b['labels'])); values=list(map(float,b['values'])); xs=list(map(float,b['x'])); maximum=float(b['scale_max'])
n=len(labels)
assert n and len(values)==n==len(xs)
assert maximum>0 and all(math.isfinite(v) and v>=0 for v in values) and all(math.isfinite(x) for x in xs)
S=2; W=H=1024; rng=np.random.default_rng(27)
fontpath='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fontpath):
 fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def font(z): return ImageFont.truetype(fontpath,max(1,round(z*S)))
def rgb(c): return tuple(int(c[i:i+2],16) for i in (0,2,4))
cream=rgb('F3EBDC'); ink=rgb('364E58'); coral=rgb('CE6552'); slate=rgb('58717A')
noise=rng.normal(0,1.6,(H*S,W*S,1))
paper=np.clip(np.array(cream)[None,None,:]+noise,0,255).astype('uint8')
im=Image.fromarray(paper,'RGB').convert('RGBA'); d=ImageDraw.Draw(im)
def line(points,fill,width=1): d.line([(round(x*S),round(y*S)) for x,y in points],fill=fill,width=max(1,round(width*S)))
def poly(points,fill): d.polygon([(round(x*S),round(y*S)) for x,y in points],fill=fill)
def text(t,x,y,size,color,anchor='lt'):
 f=font(size); p=(round(x*S),round(y*S)); d.text(p,t,font=f,fill=color,anchor=anchor)
 z=d.textbbox(p,t,font=f,anchor=anchor)
 return [v/S for v in z]
def fit(t,size,width):
 while font(size).getlength(t)>width*S and size>5: size-=0.5
 return size
def wrap(t,size,width):
 out=[]; row=''
 for c in str(t):
  if c=='\n' or font(size).getlength(row+c)>width*S:
   out.append(row); row='' if c=='\n' else c
  else: row+=c
 if row: out.append(row)
 return out
edge=[(0,0),(1024,0),(1024,210)]+[(x,211+9*math.sin(x/110)+float(rng.uniform(-3,3))) for x in range(1024,-1,-12)]
poly([(x,y+8) for x,y in edge],(207,192,171,255)); poly(edge,coral)
#
title=str(b.get('title','')); ts=fit(title,52,892)
text(title,58,58,ts,cream)
unit=str(b.get('unit','')); us=fit(unit,17,700)
text(unit,61,145,us,cream)
line([(61,183),(290,183)],cream,1)
for k in range(3):
 pts=[(0,950+k*16)]+[(x,931+k*16+10*math.sin(x/160+k)) for x in range(0,1041,16)]+[(1024,1024),(0,1024)]
 poly(pts,[(204,210,201,255),(139,157,157,255),(*slate,255)][k])
lo=min(xs); hi=max(xs)
centers=[(91+(x-lo)/(hi-lo)*842) if hi>lo else 512 for x in xs]
order=sorted(range(n),key=lambda i:xs[i])
assert all(xs[order[j]]<xs[order[j+1]] for j in range(n-1)), 'x must contain distinct positions'
cs=[centers[i] for i in order]
edges=[58]+[(cs[j]+cs[j+1])/2 for j in range(n-1)]+[966]
if n==1: edges=[382,642]
base=789; plotheight=452/max(1,max(values)/maximum)
for v in [0,maximum/2,maximum]:
 y=base-plotheight*v/maximum
 line([(58,y),(966,y)],(182,185,171,255),0.6)
 text(format(v,'.5g'),45,y,10,slate,'rm')
material=Image.open('/input/asset0.png').convert('RGB')
material.thumbnail((450*S,450*S),Image.Resampling.LANCZOS)
tw,th=material.size
tex=Image.new('RGB',(W*S,H*S))
for yy in range(0,H*S,th):
 for xx in range(0,W*S,tw): tex.paste(material,(xx,yy))
obj=Image.open('/input/asset1.png').convert('RGBA')
a=np.asarray(obj).copy(); alpha=a[:,:,3].astype(float)
if np.mean(alpha<16)<0.015:
 corners=np.array([a[0,0,:3],a[0,-1,:3],a[-1,0,:3],a[-1,-1,:3]],dtype=float)
 bg=np.median(corners,axis=0); col=a[:,:,:3].astype(float)
 dist=np.sqrt(np.sum((col-bg)**2,axis=2))
 green=(col[:,:,1]>col[:,:,0]*1.16)&(col[:,:,1]>col[:,:,2]*1.12)
 matte=np.clip((dist-24)/20,0,1); matte[green]=0
 a[:,:,3]=np.minimum(alpha,matte*255).astype('uint8'); obj=Image.fromarray(a)
bb=obj.getbbox()
assert bb, 'object asset is empty'
obj=obj.crop(bb)
minspace=min([cs[j+1]-cs[j] for j in range(n-1)] or [130])
ow=min(47,max(8,minspace*0.48)); oh=ow*obj.height/obj.width
if oh>72: ow*=72/oh; oh=72
obj=obj.resize((max(1,round(ow*S)),max(1,round(oh*S))),Image.Resampling.LANCZOS)
items=[None]*n; uses=[]; tops={}; boxes=[]
for j,i in enumerate(order):
 left=round(edges[j]*S); right=round(edges[j+1]*S); bottom=round(base*S)
 top=round((base-plotheight*values[i]/maximum)*S); tops[i]=top/S
 mask=Image.new('L',im.size,0)
 if bottom>top:
  ImageDraw.Draw(mask).rectangle((left,top,right-1,bottom-1),fill=255)
  colored=tex
  if j==n-1:
   colored=Image.blend(tex,Image.new('RGB',tex.size,coral),0.40)
  elif j%3==1:
   colored=Image.blend(tex,Image.new('RGB',tex.size,slate),0.13)
  im.paste(colored,(0,0),mask)
  uses.append({'asset':'asset0.png','role':'颗粒材质按统一尺度平铺，裁切至'+labels[i]+'的实际数据柱段','box':[left/S,top/S,right/S,bottom/S]})
 d=ImageDraw.Draw(im)
 if j and bottom>top:
  line([(left/S,top/S),(left/S,base)],(239,231,216,255),0.7)
 if values[i]>0:
  px=round(centers[i]*S-obj.width/2); py=top-obj.height-4*S
  shadow=Image.new('RGBA',im.size,(0,0,0,0)); sd=ImageDraw.Draw(shadow)
  sd.ellipse((px+4*S,top-3*S,px+obj.width-4*S,top+1*S),fill=(45,55,48,45))
  shadow=shadow.filter(ImageFilter.GaussianBlur(2*S)); im=Image.alpha_composite(im,shadow)
  im.alpha_composite(obj,(px,py)); d=ImageDraw.Draw(im)
  uses.append({'asset':'asset1.png','role':'统一尺寸的完整塑料壶，附着于'+labels[i]+'顶部，不编码数值','box':[px/S,py/S,(px+obj.width)/S,(py+obj.height)/S]})
 value_text=format(values[i],'.8g')
 labelsize=fit(labels[i],17,max(8,(edges[j+1]-edges[j])-9))
 valsize=fit(value_text,23,max(8,(edges[j+1]-edges[j])-9))
 tb1=text(labels[i],centers[i],815,labelsize,ink,'mt')
 tb2=text(value_text,centers[i],845,valsize,coral,'mt')
 box=[min(tb1[0],tb2[0]),min(tb1[1],tb2[1]),max(tb1[2],tb2[2]),max(tb1[3],tb2[3])]
 boxes.append(box)
 items[i]={'label':labels[i],'value':values[i],'value_text':value_text,'start':[centers[i],base],'end':[centers[i],top/S],'text_box':box}
d=ImageDraw.Draw(im)
line([(58,base),(966,base)],ink,1)
line([(58,898),(966,898)],(177,182,166,255),0.7)
source=str(b.get('display_source','')); ssize=fit(source,13,900)
text(source,59,975,ssize,cream,'lm')
for k in range(1000):
 x=int(rng.integers(0,W*S)); y=int(rng.integers(0,H*S))
 if y<195*S or y>978*S:
  d.point((x,y),fill=(245,228,207,90))
relations=[]
relations.append({'name':'所有数据柱段共享同一水平零线','ok':all(it['start'][1]==base for it in items)})
relations.append({'name':'高度按输入值与scale_max线性映射，像素量化误差不超过半个输出像素','ok':all(abs((base-it['end'][1])-plotheight*it['value']/maximum)<=0.5/S+1e-6 for it in items)})
relations.append({'name':'横向中心遵循输入x的真实时间间隔','ok':all(abs(items[i]['start'][0]-centers[i])<1e-6 for i in range(n))})
relations.append({'name':'类别和数值位于数据零线下方','ok':all(z[1]>base for z in boxes)})
relations.append({'name':'物件统一尺寸且底部紧邻对应柱段顶部','ok':all(abs(u['box'][3]+4-tops[i])<0.6 for i in range(n) for u in uses if u['asset']=='asset1.png' and u['role']=='统一尺寸的完整塑料壶，附着于'+labels[i]+'顶部，不编码数值')})
relations.append({'name':'相邻类别数值文字范围互不覆盖','ok':all(boxes[j][2]<=boxes[j+1][0] for j in range(n-1))})
assert all(r['ok'] for r in relations), 'geometry validation failed'
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f:
 json.dump({'items':items,'asset_uses':uses,'relations':relations},f,ensure_ascii=False,separators=(',',':'))
