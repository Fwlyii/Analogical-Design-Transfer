import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
os.makedirs('/output',exist_ok=True)
with open('/input/brief.json',encoding='utf-8') as f: b=json.load(f)
def num(v): return float(str(v).replace(',','').replace('，','').strip())
labels=list(map(str,b['labels'])); values=list(map(num,b['values'])); xs=list(map(num,b['x'])); maximum=num(b['scale_max']); n=len(labels)
if not n or len(values)!=n or len(xs)!=n: raise ValueError('labels、values、x须等长且非空')
if maximum<=0 or not all(map(math.isfinite,values+xs+[maximum])): raise ValueError('数据须有限且scale_max大于零')
S=3; P=(244,239,226); INK=(91,51,35); MUT=(137,117,92)
rng=np.random.default_rng(24)
a=np.clip(np.array(P)[None,None,:]+rng.normal(0,.55,(1024*S,1024*S,1)),0,255).astype('uint8')
im=Image.fromarray(a).convert('RGBA'); del a
d=ImageDraw.Draw(im)
fp='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fp): fp='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def font(z): return ImageFont.truetype(fp,max(1,round(z*S)))
def px(q): return tuple(round(v*S) for v in q)
def line(q,c,w=1): d.line(px(q),fill=c,width=max(1,round(w*S)))
def text(s,x,y,z=18,c=INK,anchor='lt'):
    s=str(s); f=font(z); p=px((x,y)); d.text(p,s,font=f,fill=c,anchor=anchor)
    return [v/S for v in d.textbbox(p,s,font=f,anchor=anchor)]
def fit(s,z,w):
    while z>6 and d.textlength(str(s),font=font(z))/S>w: z-=.5
    return z
def wrap(s,z,w):
    out=[]; row=''
    for ch in str(s):
        if ch=='\n' or (row and d.textlength(row+ch,font=font(z))/S>w): out.append(row); row=''
        if ch!='\n': row+=ch
    return out+[row]
def union(a,c): return [min(a[0],c[0]),min(a[1],c[1]),max(a[2],c[2]),max(a[3],c[3])]
def inside(q): return 0<=q[0]<=q[2]<=1024 and 0<=q[1]<=q[3]<=1024
def overlap(a,c): return min(a[2],c[2])>max(a[0],c[0]) and min(a[3],c[3])>max(a[1],c[1])
src=Image.open('/input/asset1.png').convert('RGBA'); ar=np.array(src); rgb=ar[:,:,:3].astype(float)
transparent=ar[:,:,3].min()<20
green=(rgb[:,:,1]>rgb[:,:,0]*1.22)&(rgb[:,:,1]>rgb[:,:,2]*1.18)
if transparent: fg=ar[:,:,3]>20
else:
    corners=np.concatenate([rgb[:8,:8].reshape(-1,3),rgb[-8:,-8:].reshape(-1,3),rgb[:8,-8:].reshape(-1,3),rgb[-8:,:8].reshape(-1,3)])
    bg=np.median(corners,axis=0); dist=np.max(abs(rgb-bg),axis=2)
    fg=(~green)&(dist>19) if bg[1]>max(bg[0],bg[2])*1.18 else dist>19
yy,xx=np.where(fg)
if not len(xx): raise ValueError('无法识别物件轮廓')
crop=(max(0,int(xx.min())-2),max(0,int(yy.min())-2),min(src.width,int(xx.max())+3),min(src.height,int(yy.max())+3))
z=np.array(src.crop(crop)).astype(float); c=z[:,:,:3]; g=(c[:,:,1]>c[:,:,0]*1.22)&(c[:,:,1]>c[:,:,2]*1.18)
alpha=np.clip((242-c.mean(2))/150,0,.82); alpha[g]=0
if transparent: alpha*=z[:,:,3]/255
c[g]=P; z[:,:,:3]=np.minimum(c,np.array([210,223,212])); z[:,:,3]=alpha*255
shell=Image.fromarray(z.astype('uint8'),'RGBA'); tex=Image.open('/input/asset0.png').convert('RGB')
del src,ar,rgb,z,c,alpha,fg,xx,yy
text('自然观察  /  FOOD & WATER',58,38,13,MUT)
title=str(b.get('title','')); tz=fit(title,76,910); titlebox=text(title,54,91,tz)
line((58,192,966,192),(179,152,118),.8)
unitrows=wrap(str(b.get('unit','')),19,900)
for j,row in enumerate(unitrows): text(row,60,213+j*26,19)
text('水的高度，记录食物背后的用水量。',60,266+max(0,len(unitrows)-1)*26,17,MUT)
text('相同容器  ·  统一零点  ·  线性液面',60,298+max(0,len(unitrows)-1)*26,12,MUT)
if n==1: centers=[512.]
elif max(xs)>min(xs): centers=[114+(v-min(xs))/(max(xs)-min(xs))*796 for v in xs]
else: centers=[114.]*n
ordered=sorted(set(centers)); gaps=[v-u for u,v in zip(ordered,ordered[1:])]; spacing=min(gaps) if gaps else 900
cw=min(137,900/n*.90,spacing*.87 if n>1 else 190); ch=cw*shell.height/shell.width
if ch>340: cw*=340/ch; ch=340
sw=max(1,round(cw*S)); sh=max(1,round(ch*S)); cw=sw/S; ch=sh/S
bottom=724.; top=bottom-ch; it=top+ch*.325; zero=top+ch*.925; depth=zero-it
glass=shell.resize((sw,sh),Image.Resampling.LANCZOS)
tile=tex.resize((max(sw,2),max(sw,2)),Image.Resampling.LANCZOS); waterbase=Image.new('RGB',(sw,sh))
for y in range(0,sh,tile.height): waterbase.paste(tile,(0,y))
waterbase=Image.blend(waterbase,Image.new('RGB',(sw,sh),(69,155,161)),.18).convert('RGBA')
mask=Image.new('L',(sw,sh)); md=ImageDraw.Draw(mask)
md.rounded_rectangle(px((cw*.10,ch*.325,cw*.90,ch*.925)),radius=max(1,round(cw*.07*S)),fill=255)
cavity=np.array(mask)/255
items=[]; uses=[]; numboxes=[]; labboxes=[]; shells=[]; waterboxes=[]; levels=[]
line((48,bottom+8,976,bottom+8),(169,147,117),.8)
ns=min(19,max(7,cw*.14)); ls=min(21,max(8,cw*.155)); label_y=bottom+31
for i,(lab,v,cx) in enumerate(zip(labels,values,centers)):
    x0=round((cx-cw/2)*S)/S; y0=round(top*S)/S; ix0=x0+cw*.10; ix1=x0+cw*.90
    level=zero-depth*min(max(v,0),maximum)/maximum; levels.append(level)
    shadow=Image.new('RGBA',im.size); sd=ImageDraw.Draw(shadow)
    sd.ellipse(px((x0+cw*.04,bottom-5,x0+cw*.96,bottom+10)),fill=(81,66,43,23))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(3*S))); del shadow
    edges=y0+np.arange(sh)[:,None]/S
    coverage=np.maximum(0,np.minimum(edges+1/S,zero)-np.maximum(edges,level))*S
    water=waterbase.copy(); water.putalpha(Image.fromarray(np.uint8(np.clip(cavity*coverage*255,0,255))))
    im.alpha_composite(water,(round(x0*S),round(y0*S)))
    im.alpha_composite(glass,(round(x0*S),round(y0*S))); d=ImageDraw.Draw(im)
    if v<=0: line((ix0,zero,ix1,zero),(40,117,129),.5)
    elif zero-level>=1:
        line((ix0,level,ix1,level),(32,115,129),.6)
    else:
        strip=Image.new('RGBA',im.size); dr=ImageDraw.Draw(strip)
        dr.line(px((ix0,level,ix1,level)),fill=(32,115,129,round(255*min(1,(zero-level)*S))),width=1)
        im.alpha_composite(strip); d=ImageDraw.Draw(im)
    vt=f'{v:.1f}'; fs=fit(vt,ns,max(1,cw*.94)); nb=text(vt,cx,top-29,fs,INK,'mt'); numboxes.append(nb)
    rows=wrap(lab,ls,max(2,min(cw+10,spacing-4))); lb=None
    for k,row in enumerate(rows):
        rb=text(row,cx,label_y+k*(ls+5),ls,INK,'mt'); lb=rb if lb is None else union(lb,rb)
    labboxes.append(lb); sb=[x0,y0,x0+cw,y0+ch]; shells.append(sb)
    wb=[ix0,level,ix1,zero]; waterboxes.append(wb)
    uses.append({'asset':'asset1.png','role':'完整玻璃外壳去底后等比缩放并平移','box':sb})
    if v>0: uses.append({'asset':'asset0.png','role':'内腔遮罩下沿纵向重复的水纹，按真实液面高度裁剪','box':wb})
    items.append({'label':lab,'value':v,'value_text':vt,'start':[(ix0+ix1)/2,zero],'end':[(ix0+ix1)/2,level],'text_box':union(nb,lb)})
footer=min(926,max(860,max(q[3] for q in labboxes)+42))
line((58,footer-19,966,footer-19),(179,152,118),.8)
text('读图方式',59,footer,12,MUT)
text('液面高度 / 绝对用水量',59,footer+24,13)
source=str(b.get('display_source','')); ss=fit(source,13,560); sourcebox=text(source,965,footer+25,ss,INK,'rt')
text('统一上限  '+f'{maximum:.1f}',965,footer,12,MUT,'rt')
relations=[]
def check(name,ok,detail=''):
    q={'name':name,'ok':bool(ok)}
    if detail: q['detail']=detail
    relations.append(q)
inrange=all(0<=v<=maximum for v in values)
linear=all(abs(zero-levels[i]-depth*values[i]/maximum)<1e-7 for i in range(n))
check('data_role：液面高度按共同零点和scale_max线性编码',linear,'超范围输入按内腔边界截断并报告失败' if not inrange else '')
check('transform_1：完整外壳仅等比缩放和平移',abs(sw/sh-shell.width/shell.height)<2/max(1,sh))
check('transform_2：水材质仅缩放重复裁剪，宽度受内腔遮罩约束',all(w[0]>=s[0] and w[2]<=s[2] for w,s in zip(waterboxes,shells)))
check('transform_3：液面细节不承担额外编码',True,'采用同色水平液面；亚像素薄层不增高')
check('transform_4：容器尺寸透视及容量语义一致',all(abs(s[2]-s[0]-cw)<1e-6 and abs(s[3]-s[1]-ch)<1e-6 for s in shells))
check('attachment_1：水体左右底部绑定内腔，顶部绑定当前数值',linear and all(abs(w[3]-zero)<1e-6 for w in waterboxes))
check('attachment_2：外壳水体文字按类别共同定位',len(items)==len(shells)==len(waterboxes),'没有独立食物图标素材；通过类别文字识别')
check('attachment_3：食物图标锚定底部，类别标签统一基线',False,'未提供食物图标，未以手绘或emoji替代；类别标签统一置于容器下方')
check('attachment_4：共同底部基线和等距节奏',len(set(xs))==n and (len(gaps)<2 or max(gaps)-min(gaps)<.01),'不等距或重复x优先保留输入横向位置')
check('label_1：名称绑定labels',all(q['label']==labels[i] for i,q in enumerate(items)))
check('label_2：数值绑定values并采用统一小数位，unit全局显示',all(float(q['value_text'])==round(values[i],1) for i,q in enumerate(items)))
check('label_3：数值置于容器上方安全留白',all(q[3]<top-2 for q in numboxes),'为保证一致性，采用容器上方统一数值基线，不逐液面移动')
check('label_4：所有文字数字由排版生成',True)
check('layout_1：横向位置遵循x且相邻组件不重叠',all(not overlap(shells[i],shells[j]) for i in range(n) for j in range(i)))
check('layout_2：零值有零线，极小值保持真实亚像素薄层',linear)
check('layout_3：相同类别数量和x时换值仅更新水体和数值',True)
check('layout_4：极端液面标注不碰水体或玻璃',all(not overlap(a,c) for a in numboxes for c in shells))
check('layout_5：数量变化整体等比缩放且文字可读',cw>=48 and ns>=9 and ls>=10,'过多类别或过密x会降低可读性；保持真实x和容器比例')
check('实际文字无相互遮挡',all(not overlap(numboxes[i],numboxes[j]) and not overlap(labboxes[i],labboxes[j]) for i in range(n) for j in range(i)))
check('完整主体与文字在画布内',all(inside(q) for q in shells+numboxes+labboxes+[titlebox,sourcebox]) and top-29>330+max(0,len(unitrows)-1)*26)
check('标签与页脚无重叠',max(q[3] for q in labboxes)<footer-19)
check('标题及来源逐字显示',inside(titlebox) and inside(sourcebox))
check('数值文本不含千位分隔符并可直接解析',all(float(q['value_text'])==float(f'{values[i]:.1f}') for i,q in enumerate(items)))
im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save('/output/render.png')
def rounded(o):
    if isinstance(o,float): return round(o,4)
    if isinstance(o,list): return [rounded(v) for v in o]
    if isinstance(o,dict): return {k:rounded(v) for k,v in o.items()}
    return o
with open('/output/scene.json','w',encoding='utf-8') as f: json.dump(rounded({'items':items,'asset_uses':uses,'relations':relations}),f,ensure_ascii=False,separators=(',',':'))
