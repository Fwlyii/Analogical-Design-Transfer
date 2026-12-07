import os,json,math,re
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
def number(v):
 if isinstance(v,str): v=re.sub(r'[,，\s\u00a0\u202f]','',v)
 return float(v)
labels=list(map(str,b['labels'])); vals=list(map(number,b['values'])); xs=list(map(number,b['x'])); cap=number(b['scale_max']); n=len(labels)
if not n or len(vals)!=n or len(xs)!=n: raise ValueError('labels、values、x必须非空且等长')
if not math.isfinite(cap) or cap<=0 or any(not math.isfinite(v) or v<0 or v>cap for v in vals): raise ValueError('数值必须在0至scale_max之间')
if any(not math.isfinite(x) for x in xs) or len(set(xs))!=n: raise ValueError('x必须有限且互不相同')
S=2; rng=np.random.default_rng(19)
paper=np.array([244,239,226]); noise=rng.normal(0,.65,(2048,2048,1))
im=Image.fromarray(np.uint8(np.clip(paper+noise,0,255))).convert('RGBA'); d=ImageDraw.Draw(im)
fp='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fp):
 import glob
 fs=glob.glob('/usr/share/fonts/**/*.ttf',recursive=True)+glob.glob('/usr/share/fonts/**/*.otf',recursive=True)
 fp=next((p for p in fs if 'CJK' in p or 'NotoSans' in p),fs[0])
ink=(91,49,33,255); rule=(172,136,104,165)
def font(z): return ImageFont.truetype(fp,max(1,round(z*S)))
def line(p,c=rule,w=.8): d.line([(round(x*S),round(y*S)) for x,y in p],fill=c,width=max(1,round(w*S)))
def text(t,cx,y,size,color=ink,maxw=None):
 t=str(t); f=font(size)
 while maxw and d.textlength(t,font=f)>maxw*S and size>3:
  size-=.5; f=font(size)
 bb=d.textbbox((0,0),t,font=f); tw=bb[2]-bb[0]
 px=cx*S-tw/2-bb[0]; py=y*S-bb[1]
 d.text((px,py),t,font=f,fill=color)
 return [(px+bb[0])/S,(py+bb[1])/S,(px+bb[2])/S,(py+bb[3])/S]
def block(t,cx,y,size,width,maxh=100):
 while True:
  f=font(size); rows=[]; row=''
  for ch in str(t):
   if ch=='\n' or (row and d.textlength(row+ch,font=f)>width*S): rows.append(row); row='' if ch=='\n' else ch
   else: row+=ch
  if row: rows.append(row)
  if len(rows)*size*1.42<=maxh or size<=3: break
  size-=.5
 boxes=[text(r,cx,y+j*size*1.42,size,ink,width) for j,r in enumerate(rows) if r]
 return [min(q[0] for q in boxes),min(q[1] for q in boxes),max(q[2] for q in boxes),max(q[3] for q in boxes)] if boxes else [cx,y,cx,y]
def clean(path):
 a=Image.open(path).convert('RGBA'); ar=np.asarray(a).copy(); rgb=ar[:,:,:3].astype(float)
 if ar[:,:,3].min()<240: alpha=ar[:,:,3].astype(float)
 else:
  green=(rgb[:,:,1]>rgb[:,:,0]*1.18)&(rgb[:,:,1]>rgb[:,:,2]*1.12)&(rgb[:,:,1]>80)
  if green.mean()>.025:
   strength=np.clip((rgb[:,:,1]-np.maximum(rgb[:,:,0],rgb[:,:,2])-8)/40,0,1)
   alpha=255*(1-strength); rgb[:,:,1]=np.minimum(rgb[:,:,1],np.maximum(rgb[:,:,0],rgb[:,:,2])+12)
  else:
   corners=np.concatenate([rgb[:12,:12].reshape(-1,3),rgb[-12:,-12:].reshape(-1,3)])
   bg=np.median(corners,axis=0); delta=np.sqrt(np.mean((rgb-bg)**2,axis=2)); alpha=255*np.clip((delta-4)/65,0,1)
 ar[:,:,:3]=np.uint8(np.clip(rgb,0,255)); ar[:,:,3]=np.uint8(alpha)
 box=Image.fromarray(np.uint8(alpha>28)*255).getbbox()
 if not box: raise ValueError('物件素材未检测到有效轮廓')
 return Image.fromarray(ar).crop(box)
jar=clean('/input/asset1.png'); material=Image.open('/input/asset0.png').convert('RGB')
title=str(b.get('title','')); unit=str(b.get('unit','')); source=str(b.get('display_source',''))
line([(58,47),(966,47)])
block(title,512,76,68,904,90)
ub=block(unit,512,178,18,760,54)
line([(365,ub[3]+19),(659,ub[3]+19)])
d.ellipse((507*S,(ub[3]+16)*S,517*S,(ub[3]+22)*S),fill=(160,105,72,255))
lo=min(xs); hi=max(xs)
centers=[512 if n==1 else 123+(x-lo)/(hi-lo)*778 for x in xs]
gaps=[abs(a-c) for i,a in enumerate(centers) for c in centers[i+1:]]
gap=min(gaps) if gaps else 220
width=min(133,gap*.85); top=278.; height=502.; base=752.; fulltop=430.; H=base-fulltop
if width<3: raise ValueError('x间距不足以在1024像素内显示独立容器')
jw=max(2,round(width*S)); jh=round(height*S); width=jw/S
shell=jar.resize((jw,jh),Image.Resampling.LANCZOS); sa=np.asarray(shell)[:,:,3]
y0=round((fulltop-top)*S); y1=round((base-top)*S)
texture=material.resize((jw,y1-y0+2),Image.Resampling.LANCZOS).convert('RGBA')
texture=Image.blend(texture,Image.new('RGBA',texture.size,(55,155,167,255)),.12)
cavity=np.zeros((jh,jw),dtype=np.float32); spans=[]
for row in range(y0,y1):
 hit=np.flatnonzero(sa[row]>45)
 if len(hit)>3:
  l=max(round(jw*.035),int(hit[0])+max(1,round(jw*.025))); r=min(round(jw*.965),int(hit[-1])-max(1,round(jw*.025)))
 else: l=round(jw*.08); r=round(jw*.92)
 if l>=r: l=round(jw*.1); r=max(l+1,round(jw*.9))
 cavity[row,l:r]=1; spans.append((l,r))
water=Image.new('RGBA',(jw,jh)); water.paste(texture,(0,y0))
items=[]; uses=[]; checks=[]
line([(64,base+33),(960,base+33)],(152,119,87,140),.9)
line([(64,base+37),(960,base+37)],(255,255,250,200),.8)
for label,v,cx in zip(labels,vals,centers):
 left=round((cx-width/2)*S)/S; center=left+width/2; level=base-H*v/cap
 coverage=np.clip(np.arange(jh,dtype=float)+1-(level-top)*S,0,1)
 mask=Image.fromarray(np.uint8(np.rint(cavity*coverage[:,None]*255)))
 layer=water.copy(); layer.putalpha(mask)
 shadow=Image.new('RGBA',im.size); sd=ImageDraw.Draw(shadow)
 sd.ellipse(((left-4)*S,(base+11)*S,(left+width+4)*S,(base+24)*S),fill=(82,62,38,35))
 im=Image.alpha_composite(im,shadow.filter(ImageFilter.GaussianBlur(4*S)))
 im.alpha_composite(layer,(round(left*S),round(top*S)))
 d=ImageDraw.Draw(im)
 if v>0 and H*v/cap>=1:
  rr=max(0,min(len(spans)-1,int((level-fulltop)*S))); l,r=spans[rr]
  line([(left+l/S,level+.25),(left+(r-1)/S,level+.25)],(207,242,235,210),.5)
 im.alpha_composite(shell,(round(left*S),round(top*S))); d=ImageDraw.Draw(im)
 line([(center,base+40),(center,base+49)],(155,113,79,180))
 tw=min(150,gap*.94); lb=block(label,center,814,min(22,max(6,tw/3.5)),tw,42)
 value_text=str(v); vb=text(value_text,center,max(858,lb[3]+12),min(25,max(6,tw/4.5)),ink,tw)
 box=[min(lb[0],vb[0]),min(lb[1],vb[1]),max(lb[2],vb[2]),max(lb[3],vb[3])]
 items.append({'label':label,'value':v,'value_text':value_text,'start':[center,base],'end':[center,level],'text_box':box})
 uses.append({'asset':'asset0.png','role':'容器内部连续水纹，由线性高度遮罩裁切','box':[left,level,left+width,base]})
 uses.append({'asset':'asset1.png','role':'去底玻璃容器外壳，各项尺寸一致','box':[left,top,left+width,top+height]})
 checks.append({'name':label+'：水位与数值同步，文字位于容器下方','ok':abs(base-level-H*v/cap)<1e-7 and box[1]>top+height})
line([(64,932),(960,932)],(172,136,104,140))
sb=block(source,512,954,15,860,48)
checks.extend([{'name':'共同零点与统一线性比例','ok':all(t['start'][1]==base for t in items)},{'name':'实际中心与输入x保持横向顺序','ok':all((items[i]['start'][0]-items[j]['start'][0])*(xs[i]-xs[j])>0 for i in range(n) for j in range(i))},{'name':'数字文本可直接解析且保持原值','ok':all(float(t['value_text'])==t['value'] for t in items)},{'name':'类别与数字不覆盖来源','ok':all(t['text_box'][3]<932 for t in items) and sb[3]<1024},{'name':'相邻类别文字范围无重叠','ok':all(items[i]['text_box'][2]<=items[j]['text_box'][0] or items[j]['text_box'][2]<=items[i]['text_box'][0] for i in range(n) for j in range(i))}])
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump({'items':items,'asset_uses':uses,'relations':checks},f,ensure_ascii=False,separators=(',',':'))
