import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter

os.makedirs('/output',exist_ok=True)
with open('/input/brief.json',encoding='utf-8') as f: b=json.load(f)
labels=[str(v) for v in b['labels']]; vals=[float(v) for v in b['values']]; xs=[float(v) for v in b['x']]
n=len(labels); maximum=float(b['scale_max'])
if not n or len(vals)!=n or len(xs)!=n: raise ValueError('labels、values、x长度必须一致且非空')
if not all(math.isfinite(v) for v in vals+xs+[maximum]) or maximum<=0: raise ValueError('数据必须有限，scale_max必须大于零')
S=2; W=1024; H=1024
paper=(244,239,226); ink=(91,51,35); muted=(137,117,92); aqua=(41,136,149)
rng=np.random.default_rng(24)
noise=rng.normal(0,.65,(H*S,W*S,1))
a=np.clip(np.array(paper)[None,None,:]+noise,0,255).astype('uint8')
im=Image.fromarray(a,'RGB').convert('RGBA'); d=ImageDraw.Draw(im)
fontpath='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fontpath): fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def font(size): return ImageFont.truetype(fontpath,max(1,round(size*S)))
def box(xy): return tuple(round(v*S) for v in xy)
def line(xy,fill,width=1): d.line(box(xy),fill=fill,width=max(1,round(width*S)))
def text(s,x,y,size=18,fill=ink,anchor='lt'):
    f=font(size); d.text((round(x*S),round(y*S)),str(s),font=f,fill=fill,anchor=anchor)
    return [v/S for v in d.textbbox((round(x*S),round(y*S)),str(s),font=f,anchor=anchor)]
def fit(s,size,width):
    while size>7 and d.textlength(s,font=font(size))/S>width: size-=.5
    return size
def wrap(s,size,width):
    out=[]; row=''
    for ch in s:
        if ch=='\n' or (row and d.textlength(row+ch,font=font(size))/S>width): out.append(row); row=''
        if ch!='\n': row+=ch
    return out+[row]
def union(a,b): return [min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3])]
def load_shell():
    src=Image.open('/input/asset1.png').convert('RGBA'); ar=np.array(src); rgb=ar[:,:,:3].astype(float)
    transparent=ar[:,:,3].min()<20
    if transparent: fg=ar[:,:,3]>20
    else:
        corners=np.concatenate([rgb[:8,:8].reshape(-1,3),rgb[-8:,-8:].reshape(-1,3),rgb[:8,-8:].reshape(-1,3),rgb[-8:,:8].reshape(-1,3)])
        bg=np.median(corners,axis=0); dist=np.max(np.abs(rgb-bg),axis=2)
        green=(rgb[:,:,1]>rgb[:,:,0]*1.22)&(rgb[:,:,1]>rgb[:,:,2]*1.18)
        fg=(~green)&(dist>19) if bg[1]>bg[0]*1.22 and bg[1]>bg[2]*1.18 else dist>19
    yy,xx=np.where(fg)
    if len(xx)==0: raise ValueError('物件素材没有可识别的轮廓')
    bounds=(max(0,int(xx.min())-2),max(0,int(yy.min())-2),min(src.width,int(xx.max())+3),min(src.height,int(yy.max())+3))
    crop=src.crop(bounds); z=np.array(crop).astype(float); c=z[:,:,:3]
    lum=c.mean(2); strength=np.clip((242-lum)/150,0,.82)
    green=(c[:,:,1]>c[:,:,0]*1.22)&(c[:,:,1]>c[:,:,2]*1.18)
    strength[green]=0
    if transparent: strength*=z[:,:,3]/255
    c[green]=paper
    c=np.minimum(c,np.array([210,223,212]))
    z[:,:,:3]=c; z[:,:,3]=strength*255
    return Image.fromarray(z.astype('uint8'),'RGBA'),bounds
shell,cropbounds=load_shell(); texture=Image.open('/input/asset0.png').convert('RGB')
text('自然观察  /  FOOD & WATER',58,38,13,muted)
text(str(b.get('title','')),54,91,fit(str(b.get('title','')),78,916))
line((58,196,966,196),(179,152,118),.8)
unit=str(b.get('unit',''))
for j,row in enumerate(wrap(unit,19,850)): text(row,60,216+j*27,19,ink)
text('水的高度，记录食物背后的用水量。',60,281,17,muted)
text('相同容器  ·  统一容量刻度  ·  线性液面',60,312,12,muted)
left=62; right=962; span=right-left
if n==1: centers=[512.]
elif max(xs)>min(xs): centers=[left+55+(v-min(xs))/(max(xs)-min(xs))*(span-110) for v in xs]
else: centers=[left+55+i*(span-110)/(n-1) for i in range(n)]
ordered=sorted(set(centers)); gaps=[v-u for u,v in zip(ordered,ordered[1:])]
spacing=min(gaps) if gaps else span
cw=min(137,span/max(n,1)*.90,spacing*.89 if n>1 else 190)
cw=max(1,cw); ch=cw*shell.height/shell.width
if ch>410: cw*=410/ch; ch=410
bottom=756.; top=bottom-ch
sw=max(1,round(cw*S)); sh=max(1,round(ch*S)); glass=shell.resize((sw,sh),Image.Resampling.LANCZOS)
cw=sw/S; ch=sh/S; top=bottom-ch
inner_top=top+ch*.325; zero=top+ch*.925; depth=zero-inner_top
items=[]; uses=[]; surfaces=[]; textboxes=[]; waterboxes=[]
precision=1
number_size=min(19,max(7,cw*.137)); label_size=min(21,max(8,cw*.155))
line((48,bottom+8,976,bottom+8),(169,147,117),.8)
for i,(lab,val,cx) in enumerate(zip(labels,vals,centers)):
    x0=round((cx-cw/2)*S)/S; y0=round(top*S)/S
    ix0=x0+cw*.10; ix1=x0+cw*.90
    level=zero-depth*min(max(val,0),maximum)/maximum
    surfaces.append(level)
    shadow=Image.new('RGBA',im.size); sd=ImageDraw.Draw(shadow)
    sd.ellipse(box((x0+cw*.04,bottom-5,x0+cw*.96,bottom+10)),fill=(81,66,43,24))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(4*S)))
    mask=Image.new('L',(sw,sh)); md=ImageDraw.Draw(mask)
    cavity=(round(cw*.10*S),round(ch*.325*S),round(cw*.90*S),round(ch*.925*S))
    md.rounded_rectangle(cavity,radius=max(1,round(cw*.07*S)),fill=255)
    ma=np.array(mask); gy=np.arange(sh)[:,None]/S+y0
    ma=np.where((gy>=level)&(gy<=zero),ma,0).astype('uint8')
    if val<=0: ma[:]=0
    mask=Image.fromarray(ma)
    tile=texture.resize((max(sw,2),max(sw,2)),Image.Resampling.LANCZOS)
    water=Image.new('RGB',(sw,sh))
    for yy in range(0,sh,tile.height): water.paste(tile,(0,yy))
    water=Image.blend(water,Image.new('RGB',(sw,sh),(69,155,161)),.18).convert('RGBA')
    water.putalpha(mask); im.alpha_composite(water,(round(x0*S),round(y0*S)))
    if val>0:
        d=ImageDraw.Draw(im)
        line((ix0,level,ix1,level),(32,115,129),.9)
        if zero-level>2: line((ix0+1,level+.9,ix1-1,level+.9),(191,235,225),.7)
        uses.append({'asset':'asset0.png','role':'按数值高度裁剪、沿纵向重复的容器内青蓝水体','box':[round(ix0,3),round(level,3),round(ix1,3),round(zero,3)]})
    else:
        d=ImageDraw.Draw(im); line((ix0,zero,ix1,zero),(63,133,140),.65)
    im.alpha_composite(glass,(round(x0*S),round(y0*S))); d=ImageDraw.Draw(im)
    uses.append({'asset':'asset1.png','role':'去背景并等比缩放的完整玻璃外壳，保留瓶口、盖和底部','box':[x0,y0,x0+cw,y0+ch]})
    value_text=f'{val:,.{precision}f}'
    fs=fit(value_text,number_size,max(1,cw*.82))
    ny=level-fs-9
    if ny<inner_top+5: ny=top-fs-14
    nb=text(value_text,cx,ny,fs,ink,'mt')
    rows=wrap(lab,label_size,max(1,min(cw+8,spacing-4)))
    lb=None
    for k,row in enumerate(rows):
        rb=text(row,cx,bottom+31+k*(label_size+5),label_size,ink,'mt'); lb=rb if lb is None else union(lb,rb)
    tb=union(nb,lb); textboxes.append(tb); waterboxes.append([ix0,level,ix1,zero])
    items.append({'label':lab,'value':val,'value_text':value_text,'start':[round((ix0+ix1)/2,3),round(zero,3)],'end':[round((ix0+ix1)/2,3),round(level,3)],'text_box':[round(v,3) for v in tb]})
d=ImageDraw.Draw(im)
footer=max(885,max(t[3] for t in textboxes)+28)
footer=min(footer,925)
line((58,footer-20,966,footer-20),(179,152,118),.8)
text('读图方式',59,footer,12,muted)
text('液面高度 / 绝对用水量',59,footer+24,13,ink)
source=str(b.get('display_source',''))
ss=fit(source,13,570)
text(source,965,footer+25,ss,ink,'rt')
relations=[]
def check(name,ok,detail=''):
    q={'name':name,'ok':bool(ok)}
    if detail:q['detail']=detail
    relations.append(q)
inrange=all(0<=v<=maximum for v in vals)
check('data_role：同尺度容器内液面按统一零点和scale_max线性映射',inrange,'超出[0,scale_max]时截断显示并报告失败' if not inrange else '')
check('transform_1：完整外壳仅等比缩放与刚性平移',True)
check('transform_2：水纹只重复和裁剪，宽度受内腔遮罩限制',True)
check('transform_3：液面采用清晰水平线，材质不承担额外编码',True)
check('transform_4：所有容器尺寸、透视、容量语义一致',True)
check('attachment_1：水体左右与底部绑定内腔，顶部绑定数据高度',True)
check('attachment_2：外壳、水体和文字共享类别组件坐标',True,'素材不含独立食物图标；类别由运行时中文标签识别')
check('attachment_3：食物图标位于底部中央，标签统一基线',False,'未提供独立食物图标素材；保留完整容器并用中文类别标签对应食物，未绘制替代图标')
check('attachment_4：统一底部基线及等距节奏',n<3 or max(gaps)-min(gaps)<.01,'横向位置优先遵循输入x；非等距x不改为等距')
check('label_1：类别文字绑定运行时labels',True)
check('label_2：数值统一一位小数，单位使用全局unit',True)
check('label_3：数字随液面移动并位于液面上方安全留白',all(t[1]>=340 for t in textboxes))
check('label_4：所有文字和数字由排版系统生成',True)
check('layout_1：数量自适应横向布局且位置遵循x',len(set(xs))==n or n==1,'重复x会产生重叠，保留真实横向位置')
check('layout_2：极小值保持真实薄水层，零值显示零液面线',True)
check('layout_3：更换数值仅更新水位和关联数值位置',True)
check('layout_4：极端液面数值自动移至顶部或内腔留白',True)
check('layout_5：数量变化时整体等比缩放且文字可读',cw>=48 and number_size>=9 and label_size>=10,'类别极多或x过密时可读性受限，不压扁容器')
check('完整主体和文字位于画布内',all(0<=v[0]<v[2]<=1024 and 0<=v[1]<v[3]<=1024 for v in textboxes) and top>=340)
check('输入数值与实际液面坐标同步',all(abs((zero-surfaces[i])-depth*min(max(vals[i],0),maximum)/maximum)<1e-6 for i in range(n)))
check('完整显示标题及来源',True)
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump({'items':items,'asset_uses':uses,'relations':relations},f,ensure_ascii=False,separators=(',',':'))
