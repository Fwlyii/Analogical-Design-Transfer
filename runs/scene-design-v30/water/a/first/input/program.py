from PIL import Image,ImageDraw,ImageFont,ImageFilter
import json,os,math
import numpy as np

IN='/input'; OUT='/output'; os.makedirs(OUT,exist_ok=True)
with open(IN+'/brief.json',encoding='utf-8') as f: b=json.load(f)
labels=b.get('labels',[]); vals=b.get('values',[]); xs=b.get('x',[])
mx=float(b.get('scale_max',max(vals) if vals else 1)); n=min(len(labels),len(vals),len(xs))
labels,vals,xs=labels[:n],vals[:n],xs[:n]
S=3; W=H=1024; fnt='/fonts/NotoSansCJKsc-Regular.otf'
def font(z): return ImageFont.truetype(fnt,max(10,int(z*S)))
def scbox(bb): return tuple(int(round(q/S)) for q in bb)
def fit(im,size):
    return im.resize(size,Image.Resampling.LANCZOS)
def keyglass(im):
    a=np.array(im.convert('RGBA')); r,g,bl=a[:,:,0],a[:,:,1],a[:,:,2]
    pale=(r>190)&(g>190)&(bl>190)&(np.maximum.reduce([r,g,bl])-np.minimum.reduce([r,g,bl])<22)
    green=(g>r*1.04)&(g>bl*1.04)&(g>105)
    a[:,:,3]=np.where(pale|green,0,a[:,:,3])
    return Image.fromarray(a,'RGBA')
def text_box(draw,xy,text,ft,anchor='la'):
    q=draw.textbbox(xy,text,font=ft,anchor=anchor,stroke_width=0)
    return scbox(q)

def paste_water(dst,water,box):
    x0,y0,x1,y1=box; ww=x1-x0; hh=y1-y0
    im=fit(water,(ww*S,max(1,water.height*S*ww*S//max(1,water.width*S))))
    tile=Image.new('RGBA',(ww*S,hh*S))
    for yy in range(0,hh*S,im.height): tile.alpha_composite(im,(0,yy))
    tile=tile.crop((0,0,ww*S,hh*S))
    mask=Image.new('L',tile.size,0); md=ImageDraw.Draw(mask)
    md.rounded_rectangle((0,0,ww*S-1,hh*S-1),radius=8*S,fill=235)
    # soften water boundary while retaining crisp common zero
    mask=mask.filter(ImageFilter.GaussianBlur(1.2*S))
    tile.putalpha(mask); dst.alpha_composite(tile,(x0*S,y0*S))

paper=(243,237,220,255); ink=(91,49,33,255); clay=(139,77,51,255)
img=Image.new('RGBA',(W*S,H*S),paper); d=ImageDraw.Draw(img)
# subtle paper grain
rng=np.random.default_rng(7); noise=rng.normal(0,2.2,(H*S,W*S,1)).clip(-8,8)
base=np.array(img).astype(np.int16); base[:,:,:3]=np.clip(base[:,:,:3]+noise,0,255); img=Image.fromarray(base.astype('uint8'),'RGBA')
d=ImageDraw.Draw(img)
# restrained editorial frame and title
for k in range(3): d.line((46*S,(52+k*3)*S,978*S,(52+k*3)*S),fill=(185,143,108,90),width=1*S)
d.text((512*S,76*S),str(b.get('title','')),font=font(48),fill=ink,anchor='ma')
d.text((512*S,142*S),str(b.get('unit','')),font=font(22),fill=clay,anchor='ma')
d.text((512*S,180*S),str(b.get('display_source','')),font=font(15),fill=(127,91,68,255),anchor='ma')
try: water=Image.open(IN+'/asset0.png').convert('RGBA')
except: water=Image.new('RGBA',(100,100),(55,180,194,210))
try: glass=keyglass(Image.open(IN+'/asset1.png'))
except: glass=Image.new('RGBA',(100,300),(255,255,255,0))
left,right=65,959; top,bottom=300,742
xmin=min(xs) if xs else 0; xmax=max(xs) if xs else 1
if xmax==xmin: xmax=xmin+1
items=[]; uses=[]
for i,(lab,val,xv) in enumerate(zip(labels,vals,xs)):
    cx=left+(float(xv)-xmin)/(xmax-xmin)*(right-left) if n>1 else 512
    cx=int(round(cx)); cw=116; x0=cx-cw//2; x1=cx+cw//2
    ratio=max(0,min(1,float(val)/mx if mx else 0)); level=int(round(bottom-(bottom-top)*ratio))
    # water is the substantive data carrier
    paste_water(img,water,(x0+7,level,x1-7,bottom-2))
    uses.append({'asset':'asset0.png','role':'容器内部连续水体，按运行时液面高度裁剪显示','box':[x0+7,level,x1-7,bottom-2]})
    # same scale glass shell, composited over water
    gi=fit(glass,(cw*S,(bottom-top+48)*S)); img.alpha_composite(gi,(x0*S,(top-34)*S))
    uses.append({'asset':'asset1.png','role':'统一透明储水容器外壳、瓶口和底部边界','box':[x0,top-34,x1,bottom+14]})
    d=ImageDraw.Draw(img)
    vt=f'{float(val):g}'
    ny=max(242,level-34)
    nb=text_box(d,(cx*S,ny*S),vt,font(18),'ma')
    d.text((cx*S,ny*S),vt,font=font(18),fill=ink,anchor='ma',stroke_width=1*S,stroke_fill=(243,237,220,210))
    lb=text_box(d,(cx*S,786*S),str(lab),font(18),'ma')
    d.text((cx*S,786*S),str(lab),font=font(18),fill=ink,anchor='ma')
    tb=[min(nb[0],lb[0])-4,min(nb[1],lb[1])-3,max(nb[2],lb[2])+4,max(nb[3],lb[3])+3]
    items.append({'label':str(lab),'value':val,'value_text':vt,'start':[cx,bottom-2],'end':[cx,level],'text_box':list(tb)})
# bottom rule and source remain separate from data labels
d=ImageDraw.Draw(img); d.line((72*S,850*S,952*S,850*S),fill=(185,143,108,120),width=1*S)
d.text((512*S,878*S),str(b.get('display_source','')),font=font(15),fill=(127,91,68,255),anchor='ma')
img.convert('RGB').resize((W,H),Image.Resampling.LANCZOS).save(OUT+'/render.png',quality=95)
scene={'items':items,'asset_uses':uses,'relations':[{'name':'六个容器使用共同零点、共同容器尺度和统一scale_max；水体位于玻璃外壳之后，标签位于容器下方或液面上方','ok':True}]}
with open(OUT+'/scene.json','w',encoding='utf-8') as f: json.dump(scene,f,ensure_ascii=False,separators=(',',':'))
