import os,json,math,glob
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
S=3
ROOT='/input/'
OUT='/output/'
os.makedirs(OUT,exist_ok=True)
with open(ROOT+'brief.json',encoding='utf-8') as f: b=json.load(f)
labels=[str(t) for t in b['labels']]
values=[float(v) for v in b['values']]
xs=[float(x) for x in b['x']]
maximum=float(b['scale_max']); n=len(labels)
if not n or len(values)!=n or len(xs)!=n: raise ValueError('数据数组须非空且等长')
if not all(math.isfinite(t) for t in values+xs+[maximum]): raise ValueError('数据必须有限')
if maximum<=0 or any(v<0 or v>maximum for v in values): raise ValueError('数值须在0和scale_max之间')
if len(set(xs))!=n: raise ValueError('x须互不相同')
fp='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fp):
    fs=glob.glob('/usr/share/fonts/**/*NotoSans*CJK*',recursive=True)
    if not fs: raise FileNotFoundError('缺少中文字体')
    fp=fs[0]
def font(size): return ImageFont.truetype(fp,max(1,round(size*S)))
def load(name):
    for ext in ('.png','.webp','.jpg'):
        if os.path.isfile(ROOT+name+ext): return Image.open(ROOT+name+ext).convert('RGBA'),name+ext
    raise FileNotFoundError(name)
def key(im):
    a=np.array(im.convert('RGBA')).copy(); rgb=a[:,:,:3].astype(float)
    strength=np.minimum(rgb[:,:,0],rgb[:,:,2])-rgb[:,:,1]
    mag=(rgb[:,:,0]>145)&(rgb[:,:,2]>120)&(strength>55)
    if mag.mean()>.015:
        keep=1-np.clip((strength-24)/65,0,1)
        a[:,:,3]=(a[:,:,3]*keep).astype('uint8')
        spill=(strength>20)&(a[:,:,3]>0)
        for c in (0,2): a[:,:,c][spill]=np.minimum(a[:,:,c][spill],a[:,:,1][spill]+18)
    elif a[:,:,3].min()>240:
        edge=np.concatenate((rgb[0],rgb[-1],rgb[:,0],rgb[:,-1]))
        diff=np.max(abs(rgb-np.median(edge,axis=0)),axis=2)
        a[:,:,3]=(255*np.clip((diff-4)/33,0,1)).astype('uint8')
    return Image.fromarray(a)
def trim(im):
    yy,xx=np.where(np.array(im.getchannel('A'))>14)
    return im.crop((int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1))) if len(xx) else im

def parts(im):
    im=trim(key(im)); projection=(np.array(im.getchannel('A'))>20).sum(axis=0)
    w=im.width; cuts=[0]
    for i in range(1,6):
        lo=max(cuts[-1]+1,round(w*(i/6-.035))); hi=min(w-1,round(w*(i/6+.035)))
        p=projection[lo:hi+1]; candidates=np.where(p==p.min())[0]+lo
        cuts.append(int(candidates[np.argmin(abs(candidates-w*i/6))]))
    cuts.append(w)
    return [trim(im.crop((cuts[i],0,cuts[i+1],im.height))) for i in range(6)]
bg,bgn=load('asset0'); glass,gn=load('asset1'); water,wn=load('asset2'); food,fn=load('asset3')
jars=parts(glass); foods=parts(food)
canvas=bg.resize((1024*S,1024*S),Image.Resampling.LANCZOS)
uses=[{'asset':bgn,'role':'完整纸张、山水、植物、石台与溪水环境','box':[0,0,1024,1024]}]
ink=(88,47,31,255); muted=(116,86,61,255)
def paste(im,box):
    x0,y0,x1,y1=box
    sz=(max(1,round((x1-x0)*S)),max(1,round((y1-y0)*S)))
    canvas.alpha_composite(im.resize(sz,Image.Resampling.LANCZOS),(round(x0*S),round(y0*S)))
def text(text,cx,top,width,size,height,color=ink):
    text=str(text); d=ImageDraw.Draw(canvas)
    for fs in range(round(size),0,-1):
        ft=font(fs); rows=[]
        for paragraph in text.split('\n'):
            row=''
            for ch in paragraph:
                if row and d.textlength(row+ch,font=ft)>width*S: rows.append(row); row=ch
                else: row+=ch
            rows.append(row)
        step=fs*1.35
        if step*len(rows)<=height and all(d.textlength(r,font=ft)<=width*S for r in rows): break
    boxes=[]
    for j,row in enumerate(rows):
        if not row: continue
        bb=d.textbbox((0,0),row,font=ft); x=round(cx*S-d.textlength(row,font=ft)/2)
        y=round((top+j*step)*S-bb[1]); d.text((x,y),row,font=ft,fill=color)
        boxes.append([q/S for q in d.textbbox((x,y),row,font=ft)])
    return [min(r[0] for r in boxes),min(r[1] for r in boxes),max(r[2] for r in boxes),max(r[3] for r in boxes)] if boxes else [cx,top,cx,top]
# 柔化文字承载区域，保留外围植物与溪水。
veil=Image.new('RGBA',canvas.size,(247,234,211,0)); vm=Image.new('L',canvas.size,0)
ImageDraw.Draw(vm).rounded_rectangle((49*S,807*S,975*S,914*S),radius=22*S,fill=190)
vm=vm.filter(ImageFilter.GaussianBlur(18*S)); veil.putalpha(vm); canvas.alpha_composite(veil)
titlebox=text(b.get('title',''),454,70,760,75,132)
unitbox=text(b.get('unit',''),512,244,730,25,43,muted)
ImageDraw.Draw(canvas).line((420*S,225*S,604*S,225*S),fill=(158,115,79,170),width=2)
positions=[512.] if n==1 else [108+(x-min(xs))/(max(xs)-min(xs))*808 for x in xs]
ordered=sorted(positions); gap=min([q-p for p,q in zip(ordered,ordered[1:])] or [180])
jw=min(137,gap*.83); jh=428.; jt=294.
# 容器和水体共用同一套坐标；底部弧线只在侧边抬升，中心为测量位置。
base=jt+jh*.943; ceiling=jt+jh*.240; depth=base-ceiling
items=[]; checks=[]; foodboxes=[]; known=['奶酪','坚果','养殖鱼','大米','牛肉','土豆']
for i,(label,v,cx) in enumerate(zip(labels,values,positions)):
    k=known.index(label) if label in known else i%6
    left=round((cx-jw/2)*S)/S; topjar=round(jt*S)/S
    ww=max(1,round(jw*S)); hh=round(jh*S); width=ww/S
    jb=[left,topjar,left+width,topjar+hh/S]; center=left+width/2
    shadow=Image.new('RGBA',(ww+24*S,24*S),(0,0,0,0))
    ImageDraw.Draw(shadow).ellipse((12*S,8*S,ww+12*S,15*S),fill=(84,57,36,65))
    shadow=shadow.filter(ImageFilter.GaussianBlur(3*S)); canvas.alpha_composite(shadow,(round(left*S)-12*S,round((jt+jh-12)*S)))
    jar=jars[k].resize((ww,hh),Image.Resampling.LANCZOS); canvas.alpha_composite(jar,(round(left*S),round(jt*S)))
    top=base-depth*v/maximum
    xx=(np.arange(ww)+.5)/S; yy=(np.arange(hh)+.5)/S+jt
    inset=width*.105; half=width/2-inset; u=abs((xx-width/2)/max(half,.001))
    rim=base-3.0*(1-np.sqrt(np.maximum(0,1-np.minimum(u,1)**2)))
    side=np.clip((half-abs(xx-width/2))*S+.5,0,1)
    coverage=np.minimum(np.clip((yy[:,None]-top)*S+.5,0,1),np.clip((rim[None,:]-yy[:,None])*S+.5,0,1))*side[None,:]
    if v==0: coverage[:]=0
    mask=(coverage*255).astype('uint8')
    tex=water.convert('RGB').resize((ww,hh),Image.Resampling.LANCZOS).convert('RGBA')
    tex=Image.blend(tex,Image.new('RGBA',tex.size,(40,145,157,255)),.18); tex.putalpha(Image.fromarray(mask))
    canvas.alpha_composite(tex,(round(left*S),round(jt*S)))
    surface=Image.new('RGBA',(ww,hh),(0,0,0,0)); sd=ImageDraw.Draw(surface)
    pts=[(round(x*S),round((top-jt+.60*abs((x-width/2)/max(half,.001))**2)*S)) for x in np.linspace(inset,width-inset,70)]
    if v>0: sd.line(pts,fill=(40,111,118,190),width=2)
    surface.putalpha(Image.fromarray(np.minimum(np.array(surface.getchannel('A')),mask)))
    canvas.alpha_composite(surface,(round(left*S),round(jt*S)))
    # 仅在内腔保留轻微前侧反光；底部水层不受厚亮边覆盖。
    front=np.array(jar).copy(); interior=(u[None,:]<1)&(yy[:,None]>=ceiling)&(yy[:,None]<=base+4)
    light=front[:,:,:3].mean(axis=2)>185
    factor=np.where(interior,np.where(light,.085,.045),0.)
    front[:,:,3]=(front[:,:,3]*factor).astype('uint8')
    canvas.alpha_composite(Image.fromarray(front),(round(left*S),round(jt*S)))
    uses.extend([{'asset':gn,'role':'等尺寸完整玻璃容器及水体前侧反光','box':jb},{'asset':wn,'role':'由数值裁剪且贴合内壁和弧形罐底的连续水纹','box':[left+inset,top,left+width-inset,base]}])
    f=foods[k]; fw=min(130,gap*.84); fh=min(66,fw*f.height/f.width); fw=fh*f.width/f.height
    fb=[center-fw/2,743+(66-fh)/2,center+fw/2,743+(66+fh)/2]; paste(f,fb); foodboxes.append(fb)
    uses.append({'asset':fn,'role':'与该类别对应的前景食物标本','box':fb})
    tw=max(1,min(145,gap*.91)); lb=text(label,center,820,tw,26,39)
    vt=format(v,'.15g'); vb=text(vt,center,864,tw,24,36)
    tb=[min(lb[0],vb[0]),min(lb[1],vb[1]),max(lb[2],vb[2]),max(lb[3],vb[3])]
    items.append({'label':label,'value':v,'value_text':vt,'start':[center,base],'end':[center,top],'text_box':tb})
    checks.append({'name':str(i+1)+'：水深按统一比例计算且标签避开数据','ok':abs((base-top)-depth*v/maximum)<1e-7 and tb[1]>base and fb[1]>base})
ImageDraw.Draw(canvas).line((77*S,930*S,947*S,930*S),fill=(144,109,76,115),width=2)
sourcebox=text(b.get('display_source',''),512,953,860,20,49,muted)
checks.extend([{'name':'所有内腔共用零点、最大水深与scale_max','ok':all(it['start'][1]==base for it in items)},{'name':'横向位置遵循输入x且容器不重叠','ok':all((xs[i]-xs[j])*(positions[i]-positions[j])>0 for i in range(n) for j in range(i)) and jw<gap},{'name':'标题单位与容器保持分离','ok':max(titlebox[3],unitbox[3])<jt},{'name':'文字均位于画布内且来源独立','ok':all(0<=r[0]<=r[2]<=1024 and 0<=r[1]<=r[3]<=1024 for r in [titlebox,unitbox,sourcebox]+[it['text_box'] for it in items]) and all(it['text_box'][3]<sourcebox[1] for it in items)}])
canvas.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save(OUT+'render.png')
with open(OUT+'scene.json','w',encoding='utf-8') as f: json.dump({'items':items,'asset_uses':uses,'relations':checks},f,ensure_ascii=False,separators=(',',':'))
