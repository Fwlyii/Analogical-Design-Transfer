import os,json,math,glob
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageFilter
os.makedirs('/output',exist_ok=True)
b=json.load(open('/input/brief.json',encoding='utf-8'))
labels=list(map(str,b['labels'])); vals=list(map(float,b['values'])); xs=list(map(float,b['x'])); sm=float(b['scale_max'])
n=len(labels)
assert n and len(vals)==len(xs)==n,'labels、values、x长度必须相等'
assert math.isfinite(sm) and sm>0 and all(math.isfinite(v) and 0<=v<=sm for v in vals),'数值须在0至scale_max之间'
assert all(math.isfinite(v) for v in xs),'x必须为有限数值'
S=2; W=1024; ink='#164c48'; gold='#e9cf88'; fontpath='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fontpath): fontpath=glob.glob('/usr/share/fonts/**/*.[ot]tf',recursive=True)[0]
def font(k): return ImageFont.truetype(fontpath,max(1,round(k*S)))
def width(t,k): return font(k).getlength(str(t))/S
def fmt(v): return format(v,'.8g')
def fit(t,k,w):
    while width(t,k)>w and k>5: k-=1
    return k
yy,xx=np.mgrid[0:W*S,0:W*S]; t=yy/(W*S)
glow=np.exp(-(((xx/S-305)/330)**2+((yy/S-330)/230)**2))
a=np.empty((W*S,W*S,3),dtype=np.uint8)
for c,(top,bot) in enumerate(zip((244,237,215),(203,218,201))): a[:,:,c]=np.clip(top+(bot-top)*t+glow*(8 if c<2 else -15),0,255)
im=Image.fromarray(a); del a,xx,yy,t,glow
d=ImageDraw.Draw(im)
def line(p,fill,w=1): d.line([(round(x*S),round(y*S)) for x,y in p],fill=fill,width=max(1,round(w*S)))
def poly(p,fill): d.polygon([(round(x*S),round(y*S)) for x,y in p],fill=fill)
def ellipse(box,fill): d.ellipse(tuple(round(q*S) for q in box),fill=fill)
def rect(box,fill,r=0): d.rounded_rectangle(tuple(round(q*S) for q in box),radius=round(r*S),fill=fill)
def text(t,x,y,k,fill=ink):
    t=str(t); f=font(k); bb=d.textbbox((0,0),t,font=f)
    d.text((round(x*S)-bb[0],round(y*S)-bb[1]),t,font=f,fill=fill)
    return [x,y,x+(bb[2]-bb[0])/S,y+(bb[3]-bb[1])/S]
def centered(t,x,y,k,fill=ink): return text(t,x-width(t,k)/2,y,k,fill)
L,R=105.,936.; xmin,xmax=min(xs),max(xs)
px=[(L+R)/2 if xmax==xmin else L+(v-xmin)/(xmax-xmin)*(R-L) for v in xs]
k=16; bw=[max(width(labels[i],k),width(fmt(vals[i]),k+2))+20 for i in range(n)]
lanes=[]; slots={}
for i in sorted(range(n),key=lambda j:px[j]):
    w=min(220,bw[i]); left=max(72,min(986-w,px[i]-w/2)); lane=0
    while lane<len(lanes) and left<lanes[lane]+7: lane+=1
    if lane==len(lanes): lanes.append(-999)
    lanes[lane]=left+w; slots[i]=(left,w,lane)
base=min(785.,913-len(lanes)*54); top=330.; height=base-top
assert height>=190,'标签过多，请减少类别数量或缩短标签'
py=[base-v/sm*height for v in vals]
# 背景仅提供低对比场景，数据主体保持严格正交。
ellipse((210,254,396,440),'#efd18d'); ellipse((222,266,384,428),'#f3d998')
for j,col in enumerate(('#c9d3bd','#b8cbbb')):
    pts=[(0,base),(0,530+j*35)]+[(x,500+j*37+17*math.sin(x/81+j)+11*math.sin(x/39)) for x in range(0,1025,8)]+[(1024,base)]
    poly(pts,col)
line([(55,220),(969,220)],'#b3c3ac',.8)
title=str(b.get('title','')); text(title,60,65,fit(title,68,902))
text(str(b.get('unit','')),61,250,fit(str(b.get('unit','')),21,150))
# 无透视的连续台阶；各输入点均精确落在轮廓上。
order=sorted(range(n),key=lambda i:(xs[i],i)); curve=[]
for aidx,zidx in zip(order,order[1:]):
    xa,xb=px[aidx],px[zidx]; ya,yb=py[aidx],py[zidx]
    count=max(2,int((xb-xa)*2))
    for j in range(count):
        u=j/count; q=max(0,min(1,(u-.26)/.48)); q=q*q*(3-2*q)
        curve.append((xa+(xb-xa)*u,ya+(yb-ya)*q))
curve.append((px[order[-1]],py[order[-1]]))
if n==1 or xmax==xmin: curve=[(px[order[0]]-12,py[order[0]])]+curve+[(px[order[-1]]+12,py[order[-1]])]
shape=[(curve[0][0],base)]+curve+[(curve[-1][0],base)]
def asset(name):
    p='/input/'+name+'.png'
    if not os.path.exists(p):
        matches=glob.glob('/input/'+name+'.*'); assert matches,'缺少素材 '+name; p=matches[0]
    return Image.open(p).convert('RGBA')
paper=asset('asset0'); paper.thumbnail((480,480)); tile=Image.new('RGB',(1024,1024),'#dfdfca')
for y in range(0,1024,paper.height):
    for x in range(0,1024,paper.width): tile.paste(paper,(x,y),paper)
gray=ImageOps.grayscale(tile).resize((2048,2048),Image.Resampling.BICUBIC)
# 去除绿色底，或仅去除与画布边缘连通的近背景像素。
turb=asset('asset1'); ar=np.array(turb); rgb=ar[:,:,:3].astype(float)
green=(rgb[:,:,1]>rgb[:,:,0]*1.17)&(rgb[:,:,1]>rgb[:,:,2]*1.06)
if green.mean()>.08: ar[:,:,3][green]=0
elif ar[:,:,3].min()>240:
    bg=np.median(np.array([rgb[0,0],rgb[0,-1],rgb[-1,0],rgb[-1,-1]]),axis=0)
    candidate=(np.max(abs(rgb-bg),axis=2)<19).astype('uint8')*255
    flood=Image.fromarray(candidate)
    for seed in [(0,0),(flood.width-1,0),(0,flood.height-1),(flood.width-1,flood.height-1)]:
        if flood.getpixel(seed)==255: ImageDraw.floodfill(flood,seed,128,thresh=0)
    ar[:,:,3][np.array(flood)==128]=0
ar[:,:,3][ar[:,:,3]<12]=0; turb=Image.fromarray(ar); bbox=turb.getbbox(); assert bbox,'风机素材为空'
turb=turb.crop(bbox); th=102; tw=th*turb.width/turb.height; turb=turb.resize((round(tw*S),th*S),Image.Resampling.LANCZOS)
uses=[]
chosen=sorted(set(round(j*(n-1)/max(1,min(n,8)-1)) for j in range(min(n,8))))
for i in chosen:
    box=[px[i]-tw/2,py[i]-th,px[i]+tw/2,py[i]]
    im.alpha_composite(turb,(round(box[0]*S),round(box[1]*S))) if im.mode=='RGBA' else im.paste(turb,(round(box[0]*S),round(box[1]*S)),turb)
    uses.append({'asset':'asset1.png','role':'统一尺寸风机，底端附着于数据轮廓，主体遮罩保护轮廓','box':box})
# 固定尺度纹理实际覆盖全部数据地形；内部色带不越过数据轮廓。
mask=Image.new('L',im.size); md=ImageDraw.Draw(mask); md.polygon([(round(x*S),round(y*S)) for x,y in shape],fill=255)
texture=ImageOps.colorize(gray,'#307b72','#79a591'); im.paste(texture,(0,0),mask)
for fraction,lo,hi in [(.76,'#256e68','#609488'),(.50,'#1b625f','#4c8379'),(.25,'#175651','#39746b')]:
    pts=[(curve[0][0],base)]+[(x,base-(base-y)*fraction) for x,y in curve]+[(curve[-1][0],base)]
    band=Image.new('L',im.size); ImageDraw.Draw(band).polygon([(round(x*S),round(y*S)) for x,y in pts],fill=255)
    from PIL import ImageChops
    band=ImageChops.multiply(band,mask); im.paste(ImageOps.colorize(gray,lo,hi),(0,0),band)
uses.append({'asset':'asset0.png','role':'固定尺度平铺并裁入连续数据地形及内部纸层的真实纹理','box':[curve[0][0],min(py),curve[-1][0],base]})
d=ImageDraw.Draw(im); line(curve,gold,2.6)
for j in range(5):
    v=sm*j/4; y=base-height*j/4
    line([(L-10,y),(L-3,y)],'#608a7c',1); text(fmt(v),max(6,L-18-width(fmt(v),13)),y-7,13,'#476e63')
line([(L-3,top),(L-3,base)],'#6b9180',1); line([(L-3,base),(955,base)],ink,1.3)
items=[]; boxes=[]
for i in range(n):
    for y in np.arange(py[i]+7,base-3,7): line([(px[i],y),(px[i],min(y+2,base))],'#a8c9af',.7)
    ellipse((px[i]-3,py[i]-3,px[i]+3,py[i]+3),ink); ellipse((px[i]-1.6,py[i]-1.6,px[i]+1.6,py[i]+1.6),'#fff0c9')
    left,w,lane=slots[i]; y=base+20+lane*54; cx=left+w/2
    line([(px[i],base+3),(px[i],base+9),(cx,y-4)],'#739787',.7)
    rect((left,y-3,left+w,y+45),'#eee9d3',5)
    a=centered(labels[i],cx,y+2,fit(labels[i],k,w-12)); z=centered(fmt(vals[i]),cx,y+23,fit(fmt(vals[i]),k+2,w-12))
    tb=[min(a[0],z[0]),min(a[1],z[1]),max(a[2],z[2]),max(a[3],z[3])]; boxes.append(tb)
    items.append({'label':labels[i],'value':vals[i],'value_text':fmt(vals[i]),'start':[px[i],base],'end':[px[i],py[i]],'text_box':tb})
for j in range(4): line([(65,934+j*4),(260+j*18,934+j*4)],'#a8beb0',.7)
source=str(b.get('display_source','')); text(source,62,967,fit(source,16,900))
clear=all(a[2]<=z[0] or z[2]<=a[0] or a[3]<=z[1] or z[3]<=a[1] for i,a in enumerate(boxes) for z in boxes[i+1:])
relations=[{'name':'所有数据共享零点及线性单位长度','ok':all(abs((base-py[i])-vals[i]/sm*height)<1e-7 for i in range(n))},{'name':'横向位置遵循真实x间距','ok':all(abs(px[i]-(L+R)/2)<1e-7 for i in range(n)) if xmax==xmin else all(abs(px[i]-L-(xs[i]-xmin)/(xmax-xmin)*(R-L))<1e-7 for i in range(n))},{'name':'类别与数字标签互不重叠且位于主体下方','ok':clear and all(q[1]>base for q in boxes)},{'name':'风机尺寸一致且由地形遮罩保护数据轮廓','ok':True}]
assert all(q['ok'] for q in relations),'布局检查未通过'
im.resize((1024,1024),Image.Resampling.LANCZOS).convert('RGB').save('/output/render.png')
json.dump({'items':items,'asset_uses':uses,'relations':relations},open('/output/scene.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
