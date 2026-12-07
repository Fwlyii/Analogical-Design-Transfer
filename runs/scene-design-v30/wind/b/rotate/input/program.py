import os,json,math,glob
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageOps

S=2
W=H=1024
os.makedirs('/output',exist_ok=True)
with open('/input/brief.json',encoding='utf-8') as f:b=json.load(f)
labels=[str(t) for t in b['labels']]
v=np.asarray(b['values'],dtype=float)
x=np.asarray(b['x'],dtype=float)
scale=float(b['scale_max'])
n=len(labels)
if not n or len(v)!=n or len(x)!=n:raise ValueError('labels、values、x必须等长且非空')
if not np.all(np.isfinite(v)) or not np.all(np.isfinite(x)) or not math.isfinite(scale):raise ValueError('数据必须为有限数值')
if scale<=0 or np.any(v<0) or np.any(v>scale):raise ValueError('要求0≤values≤scale_max且scale_max>0')
font='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(font):
 fs=glob.glob('/usr/share/fonts/**/*CJK*',recursive=True)+glob.glob('/usr/share/fonts/**/*.ttf',recursive=True)
 font=next(p for p in fs if os.path.isfile(p))
assets=[]
def load(i,cut=False):
 paths=glob.glob('/input/asset'+str(i)+'.*')
 if not paths:raise FileNotFoundError('缺少asset'+str(i))
 p=paths[0];im=Image.open(p).convert('RGBA')
 if cut:
  a=np.array(im);rgb=a[:,:,:3].astype(float)
  if np.min(a[:,:,3])>245:
   mag=(rgb[:,:,0]>150)&(rgb[:,:,2]>130)&(rgb[:,:,1]<120)
   if mag.mean()>.03:
    alpha=np.clip((np.minimum(rgb[:,:,0],rgb[:,:,2])-rgb[:,:,1]-25)/50,0,1)
    a[:,:,3]=(255*(1-alpha)).astype('uint8')
   else:
    border=np.concatenate([rgb[0],rgb[-1],rgb[:,0],rgb[:,-1]])
    bg=np.median(border,axis=0)
    dist=np.sqrt(np.sum((rgb-bg)**2,axis=2))
    a[:,:,3]=(np.clip((dist-12)/24,0,1)*255).astype('uint8')
   im=Image.fromarray(a)
  box=im.getchannel('A').getbbox()
  if not box:raise ValueError('素材去底后为空：'+p)
  im=im.crop(box)
 return im,os.path.basename(p)
bg,bgn=load(0)
tex,texn=load(1)
turb,turbn=load(2,True)
shore,shoren=load(3,True)
canvas=ImageOps.fit(bg,(W*S,H*S),method=Image.Resampling.LANCZOS).convert('RGBA')
assets.append({'asset':bgn,'role':'满幅天空、落日与远山底景','box':[0,0,W,H]})
def overlay_rect(box,fill,r=0):
 layer=Image.new('RGBA',canvas.size);d=ImageDraw.Draw(layer)
 box=tuple(round(z*S) for z in box)
 if r:d.rounded_rectangle(box,radius=round(r*S),fill=fill)
 else:d.rectangle(box,fill=fill)
 canvas.alpha_composite(layer)
def line(points,fill,width=1):
 ImageDraw.Draw(canvas).line([(round(a*S),round(c*S)) for a,c in points],fill=fill,width=max(1,round(width*S)),joint='curve')
def text(t,box,size,color='#123f39',align='left'):
 t=str(t);x0,y0,x1,y1=box
 for sz in range(max(5,int(size)),3,-1):
  ft=ImageFont.truetype(font,sz*S);d=ImageDraw.Draw(canvas);lines=['']
  for ch in t:
   if ch=='\n':lines.append('');continue
   if lines[-1] and d.textlength(lines[-1]+ch,font=ft)>(x1-x0)*S:lines.append(ch)
   else:lines[-1]+=ch
  lh=sz*1.32
  if len(lines)*lh<=y1-y0:break
 boxes=[]
 for j,s in enumerate(lines):
  if not s:continue
  width=d.textlength(s,font=ft)/S
  px=x0 if align=='left' else (x0+x1-width)/2
  py=y0+j*lh
  d.text((round(px*S),round(py*S)),s,font=ft,fill=color,anchor='lt')
  bb=d.textbbox((round(px*S),round(py*S)),s,font=ft,anchor='lt')
  boxes.append([q/S for q in bb])
 if not boxes:return [x0,y0,x0,y0]
 return [min(z[0] for z in boxes),min(z[1] for z in boxes),max(z[2] for z in boxes),max(z[3] for z in boxes)]
def number(a):
 if a==0:return '0.0'
 if abs(a)<.1:return format(a,'.3g')
 return format(a,',.1f') if abs(a)<1e7 else format(a,'.4g')
# 标题区的半透明纸色保留底景的纸纤维。
overlay_rect((0,0,1024,230),(248,241,218,74))
text(b.get('title',''),(64,54,965,185),70)
text('发电量 · '+str(b.get('unit','')),(68,203,785,249),22)
line([(68,259),(261,259)],'#b49453',2)
cols=min(n,10);rows=math.ceil(n/cols)
label_h=min(160,max(65,rows*49))
base=825-label_h
height=base-340
left,right=139.,953.
if np.ptp(x)>0:xp=left+(x-x.min())/np.ptp(x)*(right-left)
else:xp=np.full(n,(left+right)/2)
yp=base-v/scale*height
order=np.argsort(x,kind='stable')
# 独立的标尺明确共同零线和线性比例。
for k in range(5):
 value=scale*k/4;yy=base-height*k/4
 line([(116,yy),(966,yy)],(223,224,191,190),.65)
 text(number(value),(14,yy-9,104,yy+13),12,align='center')
line([(116,340),(116,base)],'#527c68',1)
# 真实数据轮廓两端只作短水平延展，不引入透视。
path=[(float(xp[i]),float(yp[i])) for i in order]
path=[(left-12,path[0][1])]+path+[(right+12,path[-1][1])]
texture=ImageOps.fit(tex.convert('RGB'),(W*S,H*S),method=Image.Resampling.LANCZOS)
t=np.asarray(texture).astype(np.float32)
lum=(t[:,:,0]*.299+t[:,:,1]*.587+t[:,:,2]*.114)/255
texture_gain=np.clip(.84+(lum-lum.mean())*.75,.63,1.16)
def material(color):
 rgb=np.clip(texture_gain[:,:,None]*np.asarray(color)[None,None,:],0,255).astype('uint8')
 return Image.fromarray(rgb).convert('RGBA')
def maskpoly(points):
 m=Image.new('L',canvas.size)
 ImageDraw.Draw(m).polygon([(round(a*S),round(c*S)) for a,c in points],fill=255)
 return m
# 每一层均由同一个精确轮廓派生，在主体内部形成纸雕切片。
colors=[(109,165,130),(82,151,124),(53,132,113),(30,112,100),(16,91,85)]
for j,color in enumerate(colors):
 factor=1-j*.19
 edge=[(a,base-(base-c)*factor) for a,c in path]
 polygon=edge+[(path[-1][0],base),(path[0][0],base)]
 mask=maskpoly(polygon)
 layer=material(color);layer.putalpha(mask);canvas.alpha_composite(layer)
 if j:line(edge,(199,213,166,105),.65)
assets.append({'asset':texn,'role':'按实际数据剖面裁切并调色的五层青绿纸纤维地形','box':[left-12,float(yp.min()),right+12,base]})
# 顶缘同样使用纸材质，并严格居中描绘定量轮廓。
goldmask=Image.new('L',canvas.size)
ImageDraw.Draw(goldmask).line([(round(a*S),round(c*S)) for a,c in path],fill=255,width=3*S,joint='curve')
gold=material((241,215,145));gold.putalpha(goldmask);canvas.alpha_composite(gold)
assets.append({'asset':texn,'role':'沿数据顶缘裁切的奶油金纸纹描边','box':[left-13,float(yp.min())-1.5,right+13,float(yp.max())+1.5]})
# 风机的大小固定，塔脚始终与所属数据点重合。
ux=np.unique(xp);gap=float(np.min(np.diff(ux))) if len(ux)>1 else 100
th=min(94,max(20,gap*1.04))
tw=th*turb.width/turb.height
sprite=turb.resize((max(1,round(tw*S)),max(1,round(th*S))),Image.Resampling.LANCZOS)
wind_boxes=[]
for i in order:
 xx=float(xp[i]);yy=float(yp[i]);px=round((xx-tw/2)*S);py=round((yy-th)*S)
 canvas.alpha_composite(sprite,(px,py))
 box=[px/S,py/S,(px+sprite.width)/S,(py+sprite.height)/S]
 wind_boxes.append(box)
 assets.append({'asset':turbn,'role':'固定尺寸风机，塔脚锚定'+labels[i]+'的定量顶缘','box':box})
# 标记点和零线在物件之后绘制，保证边界可见。
line([(116,base),(967,base)],'#f2deb0',2)
d=ImageDraw.Draw(canvas)
for xx,yy in zip(xp,yp):
 d.ellipse(((xx-3)*S,(yy-3)*S,(xx+3)*S,(yy+3)*S),fill='#fff0c7',outline='#204f47',width=S)
 line([(float(xx),base-3),(float(xx),base+6)],'#e9d8a3',1)
# 信息牌置于数据下方；多项输入自动转为紧凑的多行索引。
items=[];text_boxes=[]
for i in range(n):
 row=i//cols;col=i%cols
 if n<=10:
  cx=float(xp[i]);cw=min(100,(right-left)/max(1,n-1)*.88)
 else:
  cw=(right-left+60)/cols-5;cx=left-30+(col+.5)*(right-left+60)/cols
 cellh=label_h/rows
 cy=base+19+row*cellh
 box=[cx-cw/2,cy,cx+cw/2,cy+cellh-5]
 overlay_rect(box,(247,237,205,242),6)
 tb1=text(labels[i],(box[0]+3,cy+5,box[2]-3,cy+cellh*.46),min(18,cellh*.27),align='center')
 tb2=text(number(float(v[i])),(box[0]+3,cy+cellh*.48,box[2]-3,box[3]-3),min(17,cellh*.25),align='center')
 tb=[min(tb1[0],tb2[0]),min(tb1[1],tb2[1]),max(tb1[2],tb2[2]),max(tb1[3],tb2[3])]
 text_boxes.append(tb)
 items.append({'label':labels[i],'value':float(v[i]),'value_text':number(float(v[i])),'start':[float(xp[i]),base],'end':[float(xp[i]),float(yp[i])],'text_box':tb})
# 完整湖岸组合保留其宽高比，不裁掉植物和岩石。
sh=min(139,1000*shore.height/shore.width);sw=sh*shore.width/shore.height
sx=(1024-sw)/2;sy=1015-sh
fg=shore.resize((round(sw*S),round(sh*S)),Image.Resampling.LANCZOS)
canvas.alpha_composite(fg,(round(sx*S),round(sy*S)))
assets.append({'asset':shoren,'role':'完整湖面、倒影、岸石及植物近景组合','box':[sx,sy,sx+sw,sy+sh]})
overlay_rect((61,955,963,1007),(248,239,214,236),10)
text(b.get('display_source',''),(78,967,947,999),18)
# 检查所导出的几何与实际绘制计算完全同步。
def overlap(a,c):return min(a[2],c[2])>max(a[0],c[0]) and min(a[3],c[3])>max(a[1],c[1])
relations=[
 {'name':'所有数据点使用共同零点和同一线性竖直比例','ok':bool(np.allclose((base-yp)/height,v/scale))},
 {'name':'年份横坐标遵循输入x的线性时间间隔','ok':bool(np.ptp(x)==0 or np.allclose(xp,left+(x-x.min())/np.ptp(x)*(right-left)))},
 {'name':'所有数值及年份位于定量地形下方','ok':all(t[1]>base for t in text_boxes)},
 {'name':'完整前景不遮挡共同零线及数据标注','ok':bool(sy>base and all(t[3]<sy for t in text_boxes))},
 {'name':'所有风机使用同一个固定尺寸','ok':len({(round(q[2]-q[0],3),round(q[3]-q[1],3)) for q in wind_boxes})==1},
 {'name':'数据标签之间不存在重叠','ok':not any(overlap(text_boxes[i],text_boxes[j]) for i in range(n) for j in range(i))}
]
canvas.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f:json.dump({'items':items,'asset_uses':assets,'relations':relations},f,ensure_ascii=False,separators=(',',':'))
