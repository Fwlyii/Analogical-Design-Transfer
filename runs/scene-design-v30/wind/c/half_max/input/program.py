import os,json,glob,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageFilter,ImageEnhance
os.makedirs('/output',exist_ok=True)
with open('/input/brief.json',encoding='utf-8') as f:b=json.load(f)
labels=list(map(str,b['labels']));v=np.array(b['values'],float);x=np.array(b['x'],float);n=len(labels);scale=float(b['scale_max'])
if not n or len(v)!=n or len(x)!=n or not np.isfinite(v).all() or not np.isfinite(x).all() or not math.isfinite(scale):raise ValueError('数据必须非空、等长且有限')
if scale<=0 or (v<0).any() or (v>scale).any():raise ValueError('要求0≤values≤scale_max且scale_max>0')
S=2;N=1024*S;R=Image.Resampling.LANCZOS
font='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.isfile(font):font=next(p for p in glob.glob('/usr/share/fonts/**/*',recursive=True) if p.endswith(('.otf','.ttf')))
uses=[]
def load(i,cut=False):
 p=next(iter(sorted(glob.glob('/input/asset'+str(i)+'.*'))),None)
 if not p:raise FileNotFoundError('缺少素材asset'+str(i))
 im=Image.open(p).convert('RGBA')
 if cut:
  a=np.array(im);c=a[:,:,:3].astype(float)
  if a[:,:,3].min()>245:
   mag=(c[:,:,0]>150)&(c[:,:,2]>130)&(c[:,:,1]<120)
   if mag.mean()>.03:alpha=1-np.clip((np.minimum(c[:,:,0],c[:,:,2])-c[:,:,1]-25)/50,0,1)
   else:
    bg=np.median(np.concatenate([c[0],c[-1],c[:,0],c[:,-1]]),axis=0);alpha=np.clip((np.linalg.norm(c-bg,axis=2)-12)/24,0,1)
   a[:,:,3]=(alpha*255).astype('uint8');im=Image.fromarray(a)
  box=im.getchannel('A').getbbox()
  if box is None:raise ValueError('空素材')
  im=im.crop(box)
 return im,os.path.basename(p)
bg,bgn=load(0);tex,tn=load(1);turb,wn=load(2,True);shore,sn=load(3,True)
canvas=ImageOps.fit(bg,(N,N),method=R).convert('RGBA')
uses.append({'asset':bgn,'role':'完整天空、落日、云层与远山底景','box':[0,0,1024,1024]})
# 只削弱左侧中景中细窄的暖色轮廓，保留落日和整体纸纹。
a=np.asarray(canvas).copy();rgb=a[:,:,:3].astype(np.float32);blur=np.asarray(canvas.convert('RGB').filter(ImageFilter.GaussianBlur(3*S))).astype(float)
yy,xx=np.ogrid[:N,:N];warm=(rgb[:,:,0]-rgb[:,:,1]>18)&(rgb[:,:,1]-rgb[:,:,2]>12)
sel=warm&(rgb[:,:,0]-blur[:,:,0]>4)&(xx<620*S)&(yy>485*S)&(yy<690*S)
rgb[sel]=rgb[sel]*.25+blur[sel]*.75;a[:,:,:3]=rgb.astype('uint8');canvas=Image.fromarray(a)
def rect(box,fill,r=0):
 layer=Image.new('RGBA',(N,N));d=ImageDraw.Draw(layer);q=[round(z*S) for z in box]
 if r:d.rounded_rectangle(q,radius=round(r*S),fill=fill)
 else:d.rectangle(q,fill=fill)
 canvas.alpha_composite(layer)
def line(im,pts,color,w=1):ImageDraw.Draw(im).line([(round(a*S),round(c*S)) for a,c in pts],fill=color,width=max(1,round(w*S)),joint='curve')
def text(t,box,size,color='#123f39',center=False):
 t=str(t);l,top,r,bot=box;d=ImageDraw.Draw(canvas)
 for sz in range(max(4,int(size)),2,-1):
  ft=ImageFont.truetype(font,sz*S);rows=['']
  for ch in t:
   if ch=='\n':rows.append('');continue
   if rows[-1] and d.textlength(rows[-1]+ch,font=ft)>(r-l)*S:rows.append(ch)
   else:rows[-1]+=ch
  if len(rows)*sz*1.32<=bot-top:break
 boxes=[]
 for j,s in enumerate(rows):
  if not s:continue
  px=(l+r-d.textlength(s,font=ft)/S)/2 if center else l;py=top+j*sz*1.32
  pos=(round(px*S),round(py*S));d.text(pos,s,font=ft,fill=color,anchor='lt');boxes.append([z/S for z in d.textbbox(pos,s,font=ft,anchor='lt')])
 return [min(z[0] for z in boxes),min(z[1] for z in boxes),max(z[2] for z in boxes),max(z[3] for z in boxes)] if boxes else [l,top,l,top]
def num(z):
 if z and abs(z)<.1:return format(z,'.3g')
 return format(z,',.1f') if abs(z)<1e7 else format(z,'.5g')
rect((0,0,1024,235),(248,241,218,65));text(b.get('title',''),(64,53,965,184),70)
text('发电量 · '+str(b.get('unit','')),(68,201,930,250),22);line(canvas,[(68,259),(261,259)],'#ad8d4e',1.6)
cols=min(n,10);rows=math.ceil(n/cols);lh=min(270,max(65,rows*48));base=round((825-lh)*S)/S;height=base-340
if height<130:raise ValueError('标签数量超过单张海报容量')
left,right=139.,953.;xp=left+(x-x.min())/np.ptp(x)*(right-left) if np.ptp(x) else np.full(n,(left+right)/2)
xp=np.round(xp*S)/S;yp=np.round((base-v/scale*height)*S)/S;order=np.argsort(x,kind='stable')
for k in range(5):
 val=scale*k/4;y=base-height*k/4
 line(canvas,[(116,y),(966,y)],(219,225,202,150),.65)
 rect((17,y-11,106,y+12),(246,238,214,220),3);text(num(val),(20,y-9,103,y+11),12,center=True)
line(canvas,[(116,340),(116,base)],'#315f53',1.1)
path=[(float(xp[i]),float(yp[i])) for i in order];path=[(left-12,path[0][1])]+path+[(right+12,path[-1][1])]
t=np.asarray(ImageOps.fit(tex.convert('RGB'),(N,N),method=R)).astype(np.float32);lum=t.mean(axis=2)/255;gain=np.clip(.89+(lum-lum.mean())*.62,.7,1.13);del t,rgb,blur,a
terrain=Image.new('RGBA',(N,N))
def material(color,mask):
 im=Image.fromarray(np.clip(gain[:,:,None]*np.array(color),0,255).astype('uint8')).convert('RGBA');im.putalpha(mask);return im
for j,color in enumerate([(112,166,132),(83,151,124),(53,132,113),(30,112,100),(16,91,85)]):
 edge=[(a,base-(base-c)*(1-j*.19)) for a,c in path];m=Image.new('L',(N,N))
 ImageDraw.Draw(m).polygon([(round(a*S),round(c*S)) for a,c in edge+[(path[-1][0],base),(path[0][0],base)]],fill=255)
 terrain.alpha_composite(material(color,m))
 if j:line(terrain,edge,(174,198,157,65),.5)
uses.append({'asset':tn,'role':'真实线性高度剖面的五层青绿纸纹材质','box':[left-12,float(yp.min()),right+12,base]})
m=Image.new('L',(N,N));line(m,path,255,4);terrain.alpha_composite(material((247,220,153),m))
uses.append({'asset':tn,'role':'沿真实数据顶缘的加粗奶油金纸纹','box':[left-14,float(yp.min())-2,right+14,float(yp.max())+2]})
canvas.alpha_composite(terrain)
ux=np.unique(xp);gap=float(np.diff(ux).min()) if len(ux)>1 else 100;th=min(102,max(18,gap*.9));tw=th*turb.width/turb.height
sprite=ImageEnhance.Contrast(turb).enhance(1.2).resize((max(1,round(tw*S)),max(1,round(th*S))),R)
wind=Image.new('RGBA',(N,N));windboxes=[]
for i in order:
 px=round(xp[i]*S-sprite.width/2);py=round(yp[i]*S-sprite.height);wind.alpha_composite(sprite,(px,py));box=[px/S,py/S,(px+sprite.width)/S,(py+sprite.height)/S];windboxes.append(box)
 uses.append({'asset':wn,'role':'同尺寸完整三叶风机，塔脚锚定'+labels[i]+'数据点','box':box})
canvas.alpha_composite(wind)
line(canvas,[(116,base),(967,base)],'#234f46',2.5);line(canvas,[(116,base-.5),(967,base-.5)],'#eddbad',1)
d=ImageDraw.Draw(canvas)
for a,c in zip(xp,yp):
 d.ellipse(((a-3.5)*S,(c-3.5)*S,(a+3.5)*S,(c+3.5)*S),fill='#fff0c7',outline='#123f39',width=2*S)
 line(canvas,[(a,base+1),(a,base+6)],'#315f53',1)
items=[];tboxes=[];centers=np.linspace(left,right,n) if n>1 else np.array([(left+right)/2]);cw=min(100,(right-left)/max(1,min(n,10)-1)*.88)
for i in range(n):
 row=i//cols;col=i%cols;cell=lh/rows;cx=float(centers[i]) if n<=10 else left-30+(col+.5)*(right-left+60)/cols
 if n>10:cw=(right-left+60)/cols-5
 cy=base+19+row*cell;box=[cx-cw/2,cy,cx+cw/2,cy+cell-5]
 if abs(cx-xp[i])>2:line(canvas,[(float(xp[i]),base+7),(cx,cy-3)],'#678a74',.6)
 rect(box,(247,237,205,245),6);t1=text(labels[i],(box[0]+3,cy+5,box[2]-3,cy+cell*.46),min(18,cell*.27),center=True)
 t2=text(num(float(v[i])),(box[0]+3,cy+cell*.48,box[2]-3,box[3]-3),min(17,cell*.25),center=True)
 tb=[min(t1[0],t2[0]),min(t1[1],t2[1]),max(t1[2],t2[2]),max(t1[3],t2[3])];tboxes.append(tb)
 items.append({'label':labels[i],'value':float(v[i]),'value_text':num(float(v[i])),'start':[float(xp[i]),base],'end':[float(xp[i]),float(yp[i])],'text_box':tb})
sh=min(139,1000*shore.height/shore.width);sw=sh*shore.width/shore.height;fg=shore.resize((round(sw*S),round(sh*S)),R);sx=round((1024-sw)*S/2);sy=round((1015-sh)*S)
canvas.alpha_composite(fg,(sx,sy));uses.append({'asset':sn,'role':'完整湖面、岸线、岩石及植物前景','box':[sx/S,sy/S,(sx+fg.width)/S,(sy+fg.height)/S]})
# 从已绘制的数据地形和同尺寸风机生成倒影，限制在中央湖水。
terrain.alpha_composite(wind);ref=ImageOps.flip(terrain.crop((116*S,230*S,967*S,round(base*S)))).resize((851*S,64*S),R)
ra=np.array(ref.getchannel('A')).astype(float);ry=np.arange(64*S)[:,None]/S;rx=np.arange(851*S)[None,:]/S
mask=np.clip((rx-85)/70,0,1)*np.clip((740-rx)/70,0,1)*np.clip(1-ry/64,0,1)*(.65+.35*np.cos(ry*2.4))
ref.putalpha(Image.fromarray((ra*mask*.19).astype('uint8')));canvas.alpha_composite(ref,(116*S,889*S))
uses.append({'asset':tn,'role':'实际地形图层翻转压缩后的低透明度湖面倒影','box':[116,889,967,953]})
uses.append({'asset':wn,'role':'实际风机图层同步翻转后的湖面倒影','box':[116,889,967,953]})
source=str(b.get('display_source',''));ft=ImageFont.truetype(font,18*S);width=min(902,max(100,ImageDraw.Draw(canvas).textlength(source,font=ft)/S+36));bx=(1024-width)/2
rect((bx,958,bx+width,1006),(248,239,214,239),9);text(source,(bx+18,970,bx+width-18,999),18,center=True)
def overlap(a,c):return min(a[2],c[2])>max(a[0],c[0]) and min(a[3],c[3])>max(a[1],c[1])
relations=[{'name':'实际栅格端点与共同零点线性高度误差不超过四分之一像素','ok':bool(np.max(np.abs(yp-(base-v/scale*height)))<=.251)}, {'name':'横坐标遵循真实时间间隔，栅格误差不超过四分之一像素','ok':bool(not np.ptp(x) or np.max(np.abs(xp-(left+(x-x.min())/np.ptp(x)*(right-left))))<=.251)}, {'name':'所有风机图像宽高一致且底部锚定数据点','ok':len({(q[2]-q[0],q[3]-q[1]) for q in windboxes})==1 and all(abs(q[3]-yp[i])<.01 for q,i in zip(windboxes,order))}, {'name':'类别与数值均位于零线下方，且互不遮挡','ok':all(t[1]>base for t in tboxes) and not any(overlap(tboxes[i],tboxes[j]) for i in range(n) for j in range(i))}, {'name':'湖岸及倒影不遮挡零线和数据文字','ok':sy/S>base and all(t[3]<min(sy/S,889) for t in tboxes)}]
canvas.convert('RGB').resize((1024,1024),R).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f:json.dump({'items':items,'asset_uses':uses,'relations':relations},f,ensure_ascii=False,separators=(',',':'))
