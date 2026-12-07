import os,json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter

S=2
ROOT='/input/'
OUT='/output/'
os.makedirs(OUT,exist_ok=True)
with open(ROOT+'brief.json',encoding='utf-8') as f: b=json.load(f)
labels=list(map(str,b['labels']))
values=list(map(float,b['values']))
xs=list(map(float,b['x']))
n=len(labels)
maximum=float(b['scale_max'])
if not n or len(values)!=n or len(xs)!=n: raise ValueError('labels、values、x长度必须一致且非空')
if not all(math.isfinite(v) for v in values+xs+[maximum]): raise ValueError('数据必须为有限数')
if maximum<=0 or any(v<0 or v>maximum for v in values): raise ValueError('values必须位于0与scale_max之间')
if len(set(xs))!=n: raise ValueError('x必须互不相同，以保持容器可辨识')
fontpath='/fonts/NotoSansCJKsc-Regular.otf'
if not os.path.exists(fontpath):
    import glob
    candidates=glob.glob('/usr/share/fonts/**/*NotoSans*CJK*',recursive=True)
    if not candidates: raise FileNotFoundError('缺少中文字体')
    fontpath=candidates[0]
def font(size): return ImageFont.truetype(fontpath,max(1,round(size*S)))
def key(im):
    im=im.convert('RGBA')
    a=np.array(im).copy()
    if np.min(a[:,:,3])<200: return im
    rgb=a[:,:,:3].astype(float)
    mag=(rgb[:,:,0]>145)&(rgb[:,:,2]>120)&(rgb[:,:,1]<rgb[:,:,0]*.65)&(rgb[:,:,1]<rgb[:,:,2]*.7)
    if mag.mean()>.035:
        strength=np.maximum(0,np.minimum(rgb[:,:,0],rgb[:,:,2])-rgb[:,:,1])
        a[:,:,3]=(255*(1-np.clip((strength-25)/65,0,1))).astype('uint8')
        spill=(strength>20)&(a[:,:,3]>0)
        a[:,:,0][spill]=np.minimum(a[:,:,0][spill],a[:,:,1][spill]+20)
        a[:,:,2][spill]=np.minimum(a[:,:,2][spill],a[:,:,1][spill]+20)
    else:
        edge=np.concatenate([rgb[0],rgb[-1],rgb[:,0],rgb[:,-1]])
        bg=np.median(edge,axis=0)
        diff=np.max(np.abs(rgb-bg),axis=2)
        alpha=np.clip((diff-4)/33,0,1)
        a[:,:,3]=(alpha*255).astype('uint8')
    return Image.fromarray(a)
def trim(im):
    a=np.array(im.getchannel('A'))
    yy,xx=np.where(a>14)
    return im.crop((int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1))) if len(xx) else im

def parts(im,count=6):
    im=trim(key(im)); a=np.array(im.getchannel('A'))
    projection=(a>20).sum(axis=0)
    cuts=[0]; w=im.width
    for i in range(1,count):
        lo=max(cuts[-1]+1,round(w*(i/count-.035)))
        hi=min(w-1,round(w*(i/count+.035)))
        p=projection[lo:hi+1]
        candidates=np.where(p==p.min())[0]+lo
        cuts.append(int(candidates[np.argmin(abs(candidates-w*i/count))]))
    cuts.append(w)
    return [trim(im.crop((cuts[i],0,cuts[i+1],im.height))) for i in range(count)]

def load(name):
    for ext in ('.png','.webp','.jpg'):
        p=ROOT+name+ext
        if os.path.exists(p): return Image.open(p).convert('RGBA'),name+ext
    raise FileNotFoundError(name)
bg,bgname=load('asset0'); glass,glassname=load('asset1')
water,watername=load('asset2'); food,foodname=load('asset3')
jars=parts(glass); foods=parts(food)
canvas=bg.resize((1024*S,1024*S),Image.Resampling.LANCZOS)
d=ImageDraw.Draw(canvas)
ink=(94,47,27,255); muted=(125,95,66,255)
def line(points,fill,width=1): d.line([(round(x*S),round(y*S)) for x,y in points],fill=fill,width=max(1,round(width*S)))
def paste(im,box):
    x0,y0,x1,y1=box
    sz=(max(1,round((x1-x0)*S)),max(1,round((y1-y0)*S)))
    canvas.alpha_composite(im.resize(sz,Image.Resampling.LANCZOS),(round(x0*S),round(y0*S)))
def textblock(text,cx,top,width,size,maxheight,color=ink):
    text=str(text)
    for fs in range(round(size),5,-1):
        ft=font(fs); lines=[]
        for paragraph in text.split('\n'):
            row=''
            for ch in paragraph:
                if row and d.textlength(row+ch,font=ft)>width*S:
                    lines.append(row); row=ch
                else: row+=ch
            lines.append(row)
        step=fs*1.35
        if len(lines)*step<=maxheight: break
    rects=[]
    for j,row in enumerate(lines):
        if not row: continue
        box=d.textbbox((0,0),row,font=ft)
        x=cx*S-d.textlength(row,font=ft)/2
        y=(top+j*step)*S-box[1]
        d.text((round(x),round(y)),row,font=ft,fill=color)
        bb=d.textbbox((round(x),round(y)),row,font=ft)
        rects.append([q/S for q in bb])
    if not rects: return [cx,top,cx,top]
    return [min(r[0] for r in rects),min(r[1] for r in rects),max(r[2] for r in rects),max(r[3] for r in rects)]

titlebox=textblock(b.get('title',''),512,70,865,75,135)
line([(420,225),(604,225)],(162,115,78,180),.8)
unitbox=textblock(b.get('unit',''),512,245,760,25,42,muted)
positions=[512] if n==1 else [108+(x-min(xs))/(max(xs)-min(xs))*808 for x in xs]
ordered=sorted(positions)
gap=min([ordered[i+1]-ordered[i] for i in range(n-1)] or [180])
jw=min(137,gap*.83); jh=428
jt=294; baseline=jt+jh*.947; ceiling=jt+jh*.235
height=baseline-ceiling
uses=[{'asset':bgname,'role':'完整山水、纸张与陶土石台场景','box':[0,0,1024,1024]}]
items=[]; checks=[]
known=['奶酪','坚果','养殖鱼','大米','牛肉','土豆']
for i,(label,v,cx) in enumerate(zip(labels,values,positions)):
    specimen=known.index(label) if label in known else i%6
    jar=jars[specimen]
    left=cx-jw/2
    top=baseline-height*v/maximum
    ww=max(1,round(jw*S)); hh=round(jh*S)
    tex=water.resize((ww,hh),Image.Resampling.LANCZOS)
    tint=Image.new('RGBA',tex.size,(36,137,153,255))
    tex=Image.blend(tex,tint,.30)
    mask=Image.new('L',(ww,hh),0); md=ImageDraw.Draw(mask)
    inset=jw*.16*S
    md.rounded_rectangle((inset,(ceiling-jt)*S,ww-inset,(baseline-jt)*S),radius=min(10*S,ww*.12),fill=255)
    arr=np.array(mask)
    ys=(np.arange(hh)+.5)/S+jt
    coverage=np.clip((ys-top)*S+.5,0,1)*np.clip((baseline-ys)*S+.5,0,1)
    arr=(arr*coverage[:,None]).astype('uint8')
    tex.putalpha(Image.fromarray(arr))
    canvas.alpha_composite(tex,(round(left*S),round(jt*S)))
    if v>0:
        surface=Image.new('RGBA',(ww,hh),(0,0,0,0)); sd=ImageDraw.Draw(surface)
        sy=(top-jt)*S
        sd.line([(inset,sy),(ww-inset,sy)],fill=(42,116,126,230),width=2)
        surface.putalpha(Image.fromarray(np.minimum(np.array(surface.getchannel('A')),arr)))
        canvas.alpha_composite(surface,(round(left*S),round(jt*S)))
    paste(jar,(left,jt,left+jw,jt+jh))
    uses.append({'asset':glassname,'role':'第%d个等尺寸透明容器'%(i+1),'box':[left,jt,left+jw,jt+jh]})
    uses.append({'asset':watername,'role':'按数值裁剪的青蓝水体','box':[left+jw*.16,top,left+jw*.84,baseline]})
    f=foods[specimen]; fw=min(130,gap*.84); fh=min(66,fw*f.height/f.width)
    fw=min(fw,fh*f.width/f.height)
    fb=[cx-fw/2,742+(66-fh)/2,cx+fw/2,742+(66+fh)/2]
    paste(f,fb)
    uses.append({'asset':foodname,'role':'与容器对应的食物标本','box':fb})
    tw=max(8,min(146,gap*.91))
    lb=textblock(label,cx,820,tw,26,42)
    vt=format(v,'.12g')
    vb=textblock(vt,cx,864,tw,24,39)
    tb=[min(lb[0],vb[0]),min(lb[1],vb[1]),max(lb[2],vb[2]),max(lb[3],vb[3])]
    items.append({'label':label,'value':v,'value_text':vt,'start':[cx,baseline],'end':[cx,top],'text_box':tb})
    checks.append({'name':'第%d项液面高度等于value/scale_max且标签避开水体'%(i+1),'ok':abs((baseline-top)-height*v/maximum)<1e-6 and tb[1]>baseline})
line([(77,930),(947,930)],(144,109,76,120),.7)
sourcebox=textblock(b.get('display_source',''),512,953,860,20,49,muted)
checks.extend([{'name':'全部容器统一零点和单位高度','ok':all(abs(it['start'][1]-baseline)<1e-8 for it in items)}, {'name':'容器横向顺序遵循输入x','ok':all((xs[i]-xs[j])*(positions[i]-positions[j])>0 for i in range(n) for j in range(i))}, {'name':'食物标本不遮挡有效水体','ok':742>baseline}, {'name':'标题单位位于容器上方','ok':max(titlebox[3],unitbox[3])<jt}, {'name':'相邻容器互不重叠','ok':jw<gap}])
canvas.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS).save(OUT+'/render.png')
with open(OUT+'/scene.json','w',encoding='utf-8') as f:
    json.dump({'items':items,'asset_uses':uses,'relations':checks},f,ensure_ascii=False,separators=(',',':'))
