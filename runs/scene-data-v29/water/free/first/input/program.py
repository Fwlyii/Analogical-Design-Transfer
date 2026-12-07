import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labels=list(map(str,b['labels'])); vals=list(map(float,b['values'])); xs=list(map(float,b['x'])); cap=float(b['scale_max'])
n=len(labels)
if not n or len(vals)!=n or len(xs)!=n: raise ValueError('labels、values、x必须非空且等长')
if not math.isfinite(cap) or cap<=0 or any(not math.isfinite(v) or v<0 or v>cap for v in vals): raise ValueError('数值必须位于0与scale_max之间')
if any(not math.isfinite(x) for x in xs) or len(set(xs))!=n: raise ValueError('x必须有限且互不相同')
S=2; W=1024; rng=np.random.default_rng(19)
paper=np.array([244,239,226],dtype=float)
noise=rng.normal(0,.65,(W*S,W*S,1))
yy,xx=np.mgrid[0:W*S,0:W*S]
shade=((xx/(W*S)-.4)**2+(yy/(W*S)-.3)**2)[...,None]*3
im=Image.fromarray(np.uint8(np.clip(paper+noise-shade,0,255)),'RGB').convert('RGBA'); d=ImageDraw.Draw(im)
fontpath='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fontpath):
 import glob
 candidates=glob.glob('/usr/share/fonts/**/*.[ot]tf',recursive=True)
 fontpath=next((p for p in candidates if 'CJK' in p or 'NotoSans' in p),candidates[0])
def font(z): return ImageFont.truetype(fontpath,max(1,round(z*S)))
ink=(91,49,33,255); muted=(137,111,87,255); teal=(40,123,132,255)
def line(points,c,w=1): d.line([(round(x*S),round(y*S)) for x,y in points],fill=c,width=max(1,round(w*S)))
def text(t,cx,y,size,color=ink,maxw=None):
 t=str(t); f=font(size)
 while maxw and d.textbbox((0,0),t,font=f)[2]-d.textbbox((0,0),t,font=f)[0]>maxw*S and size>5:
  size-=.5; f=font(size)
 bb=d.textbbox((0,0),t,font=f); tw=bb[2]-bb[0]; th=bb[3]-bb[1]
 px=cx*S-tw/2-bb[0]; py=y*S-bb[1]
 d.text((px,py),t,font=f,fill=color)
 return [(px+bb[0])/S,(py+bb[1])/S,(px+bb[2])/S,(py+bb[3])/S]
def block(t,cx,y,size,width):
 f=font(size); rows=[]; row=''
 for ch in str(t):
  if ch=='\n' or (row and d.textlength(row+ch,font=f)>width*S): rows.append(row); row='' if ch=='\n' else ch
  else: row+=ch
 if row: rows.append(row)
 boxes=[text(r,cx,y+j*size*1.42,size,ink,width) for j,r in enumerate(rows)]
 return [min(q[0] for q in boxes),min(q[1] for q in boxes),max(q[2] for q in boxes),max(q[3] for q in boxes)] if boxes else [cx,y,cx,y]
def clean(path):
 a=Image.open(path).convert('RGBA'); ar=np.asarray(a).copy(); rgb=ar[:,:,:3].astype(float)
 if ar[:,:,3].min()<240:
  alpha=ar[:,:,3].astype(float)
 else:
  green=(rgb[:,:,1]>rgb[:,:,0]*1.18)&(rgb[:,:,1]>rgb[:,:,2]*1.12)&(rgb[:,:,1]>80)
  if green.mean()>.025:
   strength=np.clip((rgb[:,:,1]-np.maximum(rgb[:,:,0],rgb[:,:,2])-8)/40,0,1)
   alpha=255*(1-strength); rgb[:,:,1]=np.minimum(rgb[:,:,1],np.maximum(rgb[:,:,0],rgb[:,:,2])+12)
  else:
   corners=np.concatenate([rgb[:12,:12].reshape(-1,3),rgb[-12:,-12:].reshape(-1,3)])
   bg=np.median(corners,axis=0); delta=np.sqrt(np.mean((rgb-bg)**2,axis=2))
   alpha=255*np.clip((delta-4)/65,0,1)
 ar[:,:,:3]=np.uint8(np.clip(rgb,0,255)); ar[:,:,3]=np.uint8(alpha)
 a=Image.fromarray(ar); mask=Image.fromarray(np.uint8(alpha>28)*255); box=mask.getbbox()
 if not box: raise ValueError('物件素材未检测到有效轮廓')
 return a.crop(box)
jar=clean('/input/asset1.png'); material=Image.open('/input/asset0.png').convert('RGB')
title=str(b.get('title','')); unit=str(b.get('unit','')); source=str(b.get('display_source',''))
line([(58,47),(966,47)],(172,136,104,160),.8)
text(title,512,76,68,ink,904)
unitbox=block(unit,512,174,18,760)
line([(365,unitbox[3]+19),(659,unitbox[3]+19)],(171,127,91,180),.8)
d.ellipse((507*S,(unitbox[3]+16)*S,517*S,(unitbox[3]+22)*S),fill=(160,105,72,255))
lo=min(xs); hi=max(xs)
centers=[512 if n==1 else 123+(x-lo)/(hi-lo)*778 for x in xs]
gaps=[abs(a-c) for i,a in enumerate(centers) for c in centers[i+1:]]
width=min(133,min(gaps)*.85 if gaps else 145)
if width<14: raise ValueError('x间距过小，1024像素内无法清楚排列容器')
top=278.; height=502.; base=752.; fulltop=425.; H=base-fulltop
jw=round(width*S); jh=round(height*S); shell=jar.resize((jw,jh),Image.Resampling.LANCZOS)
sa=np.asarray(shell)[:,:,3]
texture=material.resize((max(jw,2),round(H*S)+4),Image.Resampling.LANCZOS).convert('RGBA')
items=[]; uses=[]; checks=[]
line([(64,base+33),(960,base+33)],(152,119,87,140),.9)
line([(64,base+37),(960,base+37)],(255,255,250,200),.8)
for i,(label,v,cx) in enumerate(zip(labels,vals,centers)):
 left=cx-width/2; level=base-H*v/cap
 cavity=Image.new('L',(jw,jh),0); cd=ImageDraw.Draw(cavity)
 y0=round((fulltop-top)*S); y1=round((base-top)*S)
 spans=[]
 for row in range(y0,y1+1):
  hit=np.flatnonzero(sa[min(row,jh-1)]>45)
  if len(hit)>3:
   l=max(round(jw*.035),int(hit[0])+max(2,round(jw*.025))); r=min(round(jw*.965),int(hit[-1])-max(2,round(jw*.025)))
  else: l=round(jw*.08); r=round(jw*.92)
  if l>=r: l=round(jw*.1); r=round(jw*.9)
  spans.append((l,r))
  cd.line((l,row,r,row),fill=255)
 watermask=Image.new('L',(jw,jh),0); wm=ImageDraw.Draw(watermask)
 if v>0: wm.rectangle((0,round((level-top)*S),jw,y1),fill=255)
 from PIL import ImageChops
 watermask=ImageChops.multiply(watermask,cavity)
 water=Image.new('RGBA',(jw,jh),(0,0,0,0)); water.paste(texture,(0,y0))
 tint=Image.new('RGBA',(jw,jh),(18,121,137,40)); water=Image.alpha_composite(water,tint); water.putalpha(watermask)
 shadow=Image.new('RGBA',im.size,(0,0,0,0)); sd=ImageDraw.Draw(shadow)
 sd.ellipse(((left-4)*S,(base+11)*S,(left+width+4)*S,(base+24)*S),fill=(82,62,38,35))
 im=Image.alpha_composite(im,shadow.filter(ImageFilter.GaussianBlur(4*S)))
 im.alpha_composite(water,(round(left*S),round(top*S)))
 d=ImageDraw.Draw(im)
 if v>0:
  rr=max(0,min(len(spans)-1,round((level-fulltop)*S))); l,r=spans[rr]
  line([(left+l/S,level+.45),(left+r/S,level+.45)],(207,242,235,240),.8)
 im.alpha_composite(shell,(round(left*S),round(top*S)))
 d=ImageDraw.Draw(im)
 line([(cx,base+40),(cx,base+49)],(155,113,79,180),.8)
 tw=min(150,min(gaps)*.94 if gaps else 220)
 size=min(22,max(9,tw/3.5)); lb=block(label,cx,814,size,tw)
 value_text=format(v,',.1f')
 vb=text(value_text,cx,max(858,lb[3]+13),min(25,max(10,tw/4.5)),ink,tw)
 box=[min(lb[0],vb[0]),min(lb[1],vb[1]),max(lb[2],vb[2]),max(lb[3],vb[3])]
 start=[round(cx,3),base]; end=[round(cx,3),round(level,3)]
 items.append({'label':label,'value':v,'value_text':value_text,'start':start,'end':end,'text_box':[round(z,3) for z in box]})
 uses.extend([{'asset':'asset0.png','role':'容器内部按数值高度裁切的水纹材质','box':[round(left,3),round(level,3),round(left+width,3),base]},{'asset':'asset1.png','role':'去底透明玻璃容器外壳，所有类别采用统一尺寸','box':[round(left,3),top,round(left+width,3),top+height]}])
 checks.append({'name':label+'：水位线性映射、文字位于水体下方','ok':abs((base-level)-H*v/cap)<1e-7 and box[1]>base})
d=ImageDraw.Draw(im)
line([(64,932),(960,932)],(172,136,104,140),.8)
sb=block(source,512,954,15,860)
checks.extend([{'name':'所有容器采用同一零点与scale_max','ok':all(t['start'][1]==base for t in items)},{'name':'横向中心遵循输入x的线性位置','ok':all((centers[i]-centers[j])*(xs[i]-xs[j])>0 for i in range(n) for j in range(i))},{'name':'类别数字与来源互不遮挡','ok':all(t['text_box'][3]<932 for t in items) and sb[3]<1024}])
if not all(c['ok'] for c in checks): raise ValueError('布局保护检查未通过，请缩短过长文本或调整类别数量')
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
json.dump({'items':items,'asset_uses':uses,'relations':checks},open('/output/scene.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)
