import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labels=list(map(str,b['labels'])); values=list(map(float,b['values'])); xs=list(map(float,b['x'])); maximum=float(b['scale_max'])
n=len(labels)
assert n and len(values)==len(xs)==n,'数据长度不一致'
assert math.isfinite(maximum) and maximum>0,'scale_max必须为正有限数'
assert all(math.isfinite(v) and 0<=v<=maximum for v in values),'数值必须位于零与scale_max之间'
assert all(math.isfinite(x) for x in xs) and len(set(xs))==n,'x必须为互异有限数'
S=3; N=1024*S; rng=np.random.default_rng(27)
cream=(243,235,220); ink=(54,78,88); coral=(206,101,82); slate=(88,113,122)
fp='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fp): fp='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
fonts={}
def font(z):
 k=max(1,round(z*S))
 if k not in fonts: fonts[k]=ImageFont.truetype(fp,k)
 return fonts[k]
def fit(t,z,w):
 while font(z).getlength(t)>w*S and z>1: z-=0.25
 return max(1,z)
def text(t,x,y,z,color,anchor='lt'):
 p=(round(x*S),round(y*S)); f=font(z)
 d.text(p,t,font=f,fill=color,anchor=anchor)
 return [a/S for a in d.textbbox(p,t,font=f,anchor=anchor)]
def line(points,color,width=1):
 d.line([(round(x*S),round(y*S)) for x,y in points],fill=color,width=max(1,round(width*S)))
def poly(points,color): d.polygon([(round(x*S),round(y*S)) for x,y in points],fill=color)
def rows(t,z,w):
 result=[]; row=''
 for c in t:
  if c=='\n' or font(z).getlength(row+c)>w*S:
   result.append(row); row='' if c=='\n' else c
  else: row+=c
 result.append(row)
 return result
noise=rng.normal(0,1.3,(N,N)).astype('float32')
paper=np.empty((N,N,3),dtype='uint8')
for k,c in enumerate(cream): paper[:,:,k]=np.clip(c+noise,0,255)
del noise
im=Image.fromarray(paper).convert('RGBA'); del paper
d=ImageDraw.Draw(im)
edge=[(0,0),(1024,0),(1024,191)]+[(x,190+5*math.sin(x/105)+float(rng.uniform(-2,2))) for x in range(1024,-1,-8)]
poly([(x,y+6) for x,y in edge],(208,195,175)); poly(edge,coral)
title=str(b['title']); tz=fit(title,49,902)
text(title,60,43,tz,cream)
unit=str(b['unit']); uz=17
while len(rows(unit,uz,895))*uz*1.4>52 and uz>5: uz-=0.5
for j,t in enumerate(rows(unit,uz,895)): text(t,62,115+j*uz*1.4,uz,cream)
line([(62,171),(290,171)],cream,0.7)
for j,color in enumerate([(205,211,202),(141,158,157),slate]):
 pts=[(0,1024),(0,947+j*15)]+[(x,944+j*15+6*math.sin(x/150+j)) for x in range(0,1041,13)]+[(1024,1024)]
 poly(pts,color)
L=64; R=966; base=819; height=560
lo=min(xs); hi=max(xs)
centers=[100+(x-lo)/(hi-lo)*830 if hi>lo else 512 for x in xs]
order=sorted(range(n),key=lambda i:xs[i]); cs=[centers[i] for i in order]
edges=[L]+[(cs[j]+cs[j+1])/2 for j in range(n-1)]+[R]
if n==1: edges=[382,642]
for v in [maximum/2,maximum]:
 y=base-height*v/maximum
 line([(L,y),(R,y)],(190,191,178),0.45)
 text(format(v,'.6g'),52,y,10,slate,'rm')
text('0',52,base,10,slate,'rm')
material=Image.open('/input/asset0.png').convert('RGB')
material.thumbnail((440*S,440*S),Image.Resampling.LANCZOS)
tw,th=material.size
tex=Image.new('RGB',(N,N))
for yy in range(0,N,th):
 for xx in range(0,N,tw): tex.paste(material,(xx,yy))
obj=Image.open('/input/asset1.png').convert('RGBA')
a=np.asarray(obj).copy(); col=a[:,:,:3].astype('float32'); alpha=a[:,:,3].astype('float32')
green=(col[:,:,1]>col[:,:,0]*1.18)&(col[:,:,1]>col[:,:,2]*1.15)
if np.mean(alpha<16)<0.015:
 bg=np.median(np.array([col[0,0],col[0,-1],col[-1,0],col[-1,-1]]),axis=0)
 dist=np.sqrt(np.sum((col-bg)**2,axis=2))
 alpha=np.minimum(alpha,np.clip((dist-22)/20,0,1)*255)
alpha[green]=0; a[:,:,3]=alpha.astype('uint8'); obj=Image.fromarray(a)
assert obj.getbbox(),'物件素材为空'
obj=obj.crop(obj.getbbox())
space=min([cs[j+1]-cs[j] for j in range(n-1)] or [120])
ow=min(33,space*0.36); oh=ow*obj.height/obj.width
if oh>44: ow*=44/oh; oh=44
obj=obj.resize((max(1,round(ow*S)),max(1,round(oh*S))),Image.Resampling.LANCZOS)
items=[None]*n; uses=[]; boxes=[]; objects=[]; geometry=[]
for j,i in enumerate(order):
 left=round(edges[j]*S); right=round(edges[j+1]*S); bottom=round(base*S)
 top=round((base-height*values[i]/maximum)*S)
 if right>left and bottom>top:
  patch=tex.crop((left,top,right,bottom)); im.paste(patch,(left,top))
  uses.append({'asset':'asset0.png','role':'统一颗粒尺度的材质裁切至该项数据正面','box':[left/S,top/S,right/S,bottom/S]})
 d=ImageDraw.Draw(im)
 if bottom>top:
  line([(left/S,top/S+1/(2*S)),((right-1)/S,top/S+1/(2*S))],ink,1/S)
 if (bottom-top)/S>=18 and ow>=12:
  px=round(centers[i]*S-obj.width/2); py=top-obj.height
  im.alpha_composite(obj,(px,py)); d=ImageDraw.Draw(im)
  box=[px/S,py/S,(px+obj.width)/S,(py+obj.height)/S]
  uses.append({'asset':'asset1.png','role':'统一尺寸的完整塑料壶附着于台阶顶部，仅识别塑料主题','box':box})
  objects.append((i,box,top/S))
 value_text=format(values[i],'.10g')
 room=max(1,2*min(centers[i]-edges[j],edges[j+1]-centers[i])-10)
 fs=fit(labels[i],16,room); vs=fit(value_text,23,room)
 tb1=text(labels[i],centers[i],844,fs,ink,'mt')
 tb2=text(value_text,centers[i],873,vs,coral,'mt')
 tb=[min(tb1[0],tb2[0]),min(tb1[1],tb2[1]),max(tb1[2],tb2[2]),max(tb1[3],tb2[3])]
 boxes.append(tb); geometry.append((i,left/S,top/S,right/S,base))
 items[i]={'label':labels[i],'value':values[i],'value_text':value_text,'start':[round(centers[i]*S)/S,base],'end':[round(centers[i]*S)/S,top/S],'text_box':tb}
line([(L,base+1),(R,base+1)],(151,162,155),1/S)
line([(L,920),(R,920)],(181,184,170),0.5)
source=str(b['display_source']); sz=13
while len(rows(source,sz,902))*sz*1.35>42 and sz>3: sz-=0.25
sr=rows(source,sz,902)
for j,t in enumerate(sr): text(t,60,976-len(sr)*sz*0.675+j*sz*1.35,sz,cream)
relations=[{'name':'所有材料段共享水平零点','ok':all(it['start'][1]==base for it in items)}, {'name':'高度使用输入scale_max线性映射，误差不超过半个绘制像素','ok':all(abs(base-it['end'][1]-height*it['value']/maximum)<=0.5/S+1e-6 for it in items)}, {'name':'时间中心按输入x仿射定位，误差不超过半个绘制像素','ok':all(abs(items[i]['start'][0]-centers[i])<=0.5/S+1e-6 for i in range(n))}, {'name':'年份和数值文字均位于数据区下方且相邻文字不重叠','ok':all(z[1]>base for z in boxes) and all(boxes[j][2]<=boxes[j+1][0] for j in range(n-1))}, {'name':'所有塑料壶尺寸一致且底部与材料顶部连接','ok':all(abs(z[3]-top)<1e-6 and abs(z[2]-z[0]-obj.width/S)<1e-6 for i,z,top in objects)}, {'name':'极薄材料段不绘制物件或投影，零线位于材料区域之外','ok':all(base-top>=18 for i,z,top in objects)}, {'name':'所有材料段位于画布内且保留实际正面范围','ok':all(0<=l<r<=1024 and 0<=t<=bot<=1024 for i,l,t,r,bot in geometry)}]
assert all(r['ok'] for r in relations),'输入超出可读布局范围'
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump({'items':items,'asset_uses':uses,'relations':relations},f,ensure_ascii=False,separators=(',',':'))
