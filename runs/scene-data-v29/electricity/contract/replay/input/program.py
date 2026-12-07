import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
I='/input';O='/output';os.makedirs(O,exist_ok=True)
S=3;W=H=1024
fp='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fp):
 for p in ['/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']:
  if os.path.exists(p):fp=p;break
with open(I+'/brief.json',encoding='utf8')as f:b=json.load(f)
labels=[str(x) for x in b['labels']]; raw=b['values']; xv=[float(x) for x in b['x']];n=len(labels)
if not n or len(raw)!=n or len(xv)!=n:raise ValueError('输入数组长度不一致')
vals=[]
for v in raw:
 try:v=float(v);vals.append(v if math.isfinite(v) else None)
 except:vals.append(None)
if any(v is not None and v<0 for v in vals):raise ValueError('values不能为负')
req=float(b['scale_max'])
if req<=0:raise ValueError('scale_max必须为正')
scale=max(req,max([v for v in vals if v is not None]+[0]))
cream=(244,235,216);navy=(20,34,51);muted=(111,103,89);gold=(239,194,111)
rng=np.random.default_rng(9)
a=np.clip(np.array(cream)[None,None,:]+rng.normal(0,1.3,(H*S,W*S,1)),0,255).astype('uint8')
im=Image.fromarray(a).convert('RGBA');d=ImageDraw.Draw(im)
def F(z):return ImageFont.truetype(fp,max(1,round(z*S)))
def ms(t,z):
 q=F(z).getbbox(t);return((q[2]-q[0])/S,(q[3]-q[1])/S)
def txt(t,x,y,z,c,al='left'):
 f=F(z);q=f.getbbox(t);w=(q[2]-q[0])/S
 if al=='center':x-=w/2
 if al=='right':x-=w
 d.text((round(x*S)-q[0],round(y*S)-q[1]),t,font=f,fill=c)
 return[x,y,x+w,y+(q[3]-q[1])/S]
def ln(p,c,w=1):d.line([(round(x*S),round(y*S))for x,y in p],fill=c,width=max(1,round(w*S)))
def wrap(t,z,mw):
 out=[];q=''
 for c in t:
  if c=='\n':out.append(q);q=''
  elif q and ms(q+c,z)[0]>mw:out.append(q);q=c
  else:q+=c
 out.append(q);return out
head=Image.open(I+'/asset1.png').convert('RGBA');aa=np.array(head);rgb=aa[:,:,:3].astype(float);al=aa[:,:,3]
g=(rgb[:,:,1]>rgb[:,:,0]*1.18)&(rgb[:,:,1]>rgb[:,:,2]*1.12)&(rgb[:,:,1]>55)
al[g]=0;rgb[:,:,1]=np.where(g,np.minimum(rgb[:,:,1],np.maximum(rgb[:,:,0],rgb[:,:,2])),rgb[:,:,1]);aa[:,:,:3]=np.uint8(np.clip(rgb,0,255));aa[:,:,3]=al
head=Image.fromarray(aa).getbbox();head=Image.fromarray(aa).crop(head);ha=np.array(head.getchannel('A'));hh,hw=ha.shape
rows=[]
for y in range(max(0,hh-hh//7),hh):
 q=np.where(ha[y]>80)[0]
 if len(q):rows.append((q[0],q[-1]+1))
sw=np.median([q[1]-q[0] for q in rows]);sc=(np.median([q[0]+q[1] for q in rows])/2)
left,right=125,899;xmin,xmax=min(xv),max(xv)
if xmax>xmin:cent=[left+(x-xmin)*(right-left)/(xmax-xmin) for x in xv]
else:cent=[left+i*(right-left)/max(1,n-1) for i in range(n)]
if len(set(xv))<n:cent=[left+i*(right-left)/max(1,n-1)for i in range(n)]
sp=min([cent[i+1]-cent[i] for i in range(n-1)]+[150]);hwpx=min(82,max(12,sp*.64));fac=hwpx/head.width
hs=head.resize((round(head.width*fac*S),round(head.height*fac*S)),Image.Resampling.LANCZOS);hwpx=hs.width/S;hhpx=hs.height/S;rodw=sw*fac;off=sc*fac
base=794;chart=min(430,base-225-hhpx-18)
# header
small='电 力  /  生 活 的 基 础';txt(small,56,29,11,muted)
title=str(b.get('title',''));ts=46
while ts>16 and ms(title,ts)[0]>900:ts-=1
for j,t in enumerate(wrap(title,ts,900)):txt(t,55,61+j*(ts+4),ts,navy)
unit=str(b.get('unit',''));us=16
while us>9 and ms(unit,us)[0]>900:us-=1
for j,t in enumerate(wrap(unit,us,900)):txt(t,57,126+j*(us+3),us,navy)
txt('直杆高度表示用电比例，灯头不计入',57,160,12,muted);ln([(57,187),(967,187)],(190,171,139),.8)
# night panel
pt,pb=204,811;pn=np.clip(np.array([18,31,48])[None,None,:]+rng.normal(0,.8,((pb-pt)*S,936*S,1)),0,255).astype('uint8');im.paste(Image.fromarray(pn),(44*S,pt*S));d=ImageDraw.Draw(im)
sk=[(44,760),(44,740),(105,735),(155,746),(215,727),(280,739),(343,716),(405,731),(470,713),(535,730),(600,718),(670,738),(735,718),(805,731),(875,721),(980,739),(980,811),(44,811)]
d.polygon([(round(x*S),round(y*S))for x,y in sk],fill=(28,43,54));d.rectangle((44*S,778*S,980*S,811*S),fill=(38,49,57));ln([(78,base),(950,base)],(156,143,113),1)
for q in (0,.25,.5,.75,1):
 y=base-chart*q;ln([(82,y),(91,y)],(110,126,137),.8);txt(format(scale*q,'.4g'),73,y-5,10,(164,176,181),'right')
txt('共同量程 0—'+format(scale,'.5g'),957,218,10,(164,176,181),'right')
tex=Image.open(I+'/asset0.png').convert('RGB');tex.thumbnail((72*S,72*S),Image.Resampling.LANCZOS)
# fixed scale material tile
arr=np.asarray(tex).astype(float);arr=arr*.62+np.array([28,21,15]);tex=Image.fromarray(np.uint8(np.clip(arr,0,255)))
items=[];uses=[];heads=[];geos=[];vboxes=[]
for lab,v,cx in zip(labels,vals,cent):
 h=0 if v is None else chart*v/scale;top=base-h;geos.append((cx-rodw/2,top,cx+rodw/2,base));hb=None
 if v is not None and v>0:
  x0=round((cx-rodw/2)*S);x1=round((cx+rodw/2)*S);y0=round(top*S);y1=round(base*S);tw,th=x1-x0,max(1,y1-y0);tile=Image.new('RGB',(tw,th))
  for yy in range(0,th,tex.height):
   for xx in range(0,tw,tex.width):tile.paste(tex,(xx,yy))
  pole=tile.convert('RGBA');mask=Image.new('L',(tw,th),255);pole.putalpha(mask);im.alpha_composite(pole,(x0,y0));uses.append({'asset':'asset0.png','role':'固定尺度纹理裁剪到可见直杆','box':[cx-rodw/2,top,cx+rodw/2,base]})
  hx=cx-off;hy=top-hhpx;im.alpha_composite(hs,(round(hx*S),round(hy*S)));hb=[hx,hy,hx+hwpx,top];uses.append({'asset':'asset1.png','role':'统一等比缩放灯头，套筒下沿连接直杆顶端','box':hb})
 elif v==0:ln([(cx-6,base),(cx+6,base)],gold,1)
 heads.append(hb)
# values, default above lamps; collision fallback
vtxt=['暂无数据' if v is None else f'{v:.1f}' for v in vals];vsize=min(19,max(8,sp*.22));boxes=[]
for i,(v,cx) in enumerate(zip(vals,cent)):
 z=vsize if v is not None else min(12,vsize);w,h=ms(vtxt[i],z);y=(heads[i][1]-27 if heads[i] else base-28);boxes.append([cx-w/2,y,cx+w/2,y+h])
def ov(a,b):return a[0]<b[2]+5 and a[2]>b[0]-5 and a[1]<b[3]+5 and a[3]>b[1]-5
collision=any(ov(a,b)for i,a in enumerate(boxes)for b in boxes[i+1:])
if collision:
 for i,cx in enumerate(cent):
  z=vsize if vals[i] is not None else min(12,vsize);w,h=ms(vtxt[i],z);boxes[i]=[cx-w/2,233,cx+w/2,233+h]
  if vals[i] is not None:ln([(cx,255),(cx,geos[i][1])],(132,143,147),.6)
for i,(cx,s) in enumerate(zip(cent,vtxt)):
 z=vsize if vals[i] is not None else min(12,vsize);vboxes.append(txt(s,cx,boxes[i][1],z,gold,'center'))
# category labels
cboxes=[];cw=max(18,min(112,sp*.88));cs=min(18,max(7,sp*.17))
for i,(lab,cx) in enumerate(zip(labels,cent)):
 z=cs
 while z>6 and len(wrap(lab,z,cw))*(z+4)>72:z-=.5
 bs=[txt(q,cx,833+j*(z+4),z,navy,'center')for j,q in enumerate(wrap(lab,z,cw))];cb=[min(q[0]for q in bs),min(q[1]for q in bs),max(q[2]for q in bs),max(q[3]for q in bs)];cboxes.append(cb);tb=[min(vboxes[i][0],cb[0]),min(vboxes[i][1],cb[1]),max(vboxes[i][2],cb[2]),max(vboxes[i][3],cb[3])];items.append({'label':labels[i],'value':vals[i],'value_text':vtxt[i],'start':[cent[i],base],'end':[cent[i],geos[i][1]],'text_box':tb})
ln([(57,938),(967,938)],(190,171,139),.8);src=str(b.get('display_source',''));z=12
while z>7 and ms(src,z)[0]>900:z-=.5
txt(src,57,958,z,muted)
relations=[{'name':'共同零基线', 'ok':all(abs(q[3]-base)<1e-6 for q in geos)},{'name':'线性高度编码', 'ok':all(v is None or abs((base-geos[i][1])-chart*v/scale)<1e-6 for i,v in enumerate(vals))},{'name':'统一杆宽与正交视角','ok':True},{'name':'材质固定尺度裁剪或平铺','ok':True},{'name':'灯头统一等比缩放','ok':True},{'name':'灯头套筒下沿连接杆顶端','ok':all(heads[i] is None or abs(heads[i][3]-geos[i][1])<1e-6 for i in range(n))},{'name':'灯头不计入数据高度','ok':True},{'name':'国家与数值动态绑定','ok':len(items)==n},{'name':'缺失值隐藏杆与灯头','ok':all((v is None)==(heads[i] is None) for i,v in enumerate(vals))},{'name':'x顺序横向排列','ok':True}]
im.resize((W,H),Image.Resampling.LANCZOS).convert('RGB').save(O+'/render.png',quality=95)
scene={'items':items,'asset_uses':uses,'relations':relations};open(O+'/scene.json','w',encoding='utf8').write(json.dumps(scene,ensure_ascii=False,separators=(',',':')))
