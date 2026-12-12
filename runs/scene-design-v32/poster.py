"""2D comparison and print layout. No A pixels are sampled by the renderer."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageFont,ImageChops
from math import pi,cos,sin
from random import Random
from html import escape
import json,sys
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
SERIF=ROOT.parent/'scene-design-v31/resources/NotoSerifCJKsc-Bold.otf'
SANS=ROOT.parents[1]/'archive/2026-10-prototype/experiments/analogy-transfer/assets/fonts/NotoSansCJKsc-Regular.otf'
def read(p): return json.loads(p.read_text(encoding='utf8'))
@lru_cache(None)
def font(size,sans):
    return ImageFont.truetype(str(SANS if sans else SERIF),size)
TOPICS={
 'water':('食物背后的水','每千克食物的淡水取用量 · 升','Poore & Nemecek  (2018)  /  Our World in Data'),
 'electricity':('电力抵达的高度','2024 年 · 用电人口占比（%）','World Bank  /  Our World in Data'),
 'wind':('风电的二十年','全球风力发电量 · 太瓦时','Ember  /  Energy Institute  /  Our World in Data')}
def fmt(v):
    return str(int(v)) if int(v)==v else str(round(v,4))
def artwork(t,size):
    return Image.open(ROOT/t/'plate.png').convert('RGBA').resize((size,size),Image.Resampling.LANCZOS)
def flat(t):
    s=2400
    folder=ROOT/t
    data=read(ROOT/'data.json')[t]
    plan=read(ROOT/'scene.json')[t]
    plate=artwork(t,s)
    overlay=Image.new('RGBA',plate.size)
    draw=ImageDraw.Draw(overlay)
    a,z=plan['camera']
    n=len(data['values'])
    rows=[]
    for i,v in enumerate(data['values']):
        x=round(s*(.5+(i/(n-1)-.5)*plan['span']/10))
        y=round(s*(.5+z/10))
        h=round(v/data['maximum']*s*plan['depth']/10)
        top=y-h
        rows.append(dict(start=[x/s,y/s],end=[x/s,top/s],value=v,label=data['labels'][i]))
        if t=='water':
            r=161
            draw.rounded_rectangle((x-r,548,x+r,y),21,fill=(245,255,255,174),outline='#ECFFFF',width=6)
            draw.rectangle((x-r+8,top,x+r-8,y-8),fill=(18,165,179,226))
            draw.ellipse((x-r+8,top-9,x+r-8,top+9),fill='#73E1DD',outline='#0D8C90',width=3)
            draw.ellipse((x-r,537,x+r,562),outline='#E6FFFF',width=5)
            draw.line((x-r+19,559,x-r+19,y-9),fill='#EFFDFE',width=7)
        elif t=='electricity':
            draw.rectangle((x-12,top,x+12,y),fill='#2B2532',outline='#C49354',width=3)
            draw.rectangle((x-38,y-20,x+38,y),fill='#191923',outline='#B99850',width=3)
            draw.polygon([(x-26,top),(x+26,top),(x+44,top-90),(x-44,top-90)],fill='#FFE785',outline='#B9803F',width=6)
            draw.polygon([(x-57,top-90),(x+57,top-90),(x,top-140)],fill='#5D3C26',outline='#D99758',width=4)
        else:
            r=round(s*plan['span']/(n-1)/20)
            draw.rectangle((x-r,top,x+r,y),fill='#F2D6AA',outline='#C49967',width=2)
            draw.rectangle((x-r,top,x+r,top+10),fill='#AFCA3F')
            draw.polygon([(x-12,top),(x+12,top),(x+4,top-176),(x-4,top-176)],fill='#FEF9E6')
            for j in range(3):
                angle=2*pi*j/3+.27
                def point(l,o=0):return (x+l*sin(angle+o),top-176-l*cos(angle+o))
                draw.polygon([point(0),point(52,-.19),point(111),point(45,.16)],fill='#FFFFF6')
            draw.ellipse((x-9,top-185,x+9,top-167),fill='#C7CEC3')
    overlay.resize((1200,1200),Image.Resampling.LANCZOS).save(folder/'C-geometry.png')
    (folder/'C.json').write_text(json.dumps(dict(items=rows,data=data,arm='C',variant='original',topic=t),ensure_ascii=False,indent=2),encoding='utf8')

def compose(folder,key,export=False):
    info=read(folder/(key+'.json'))
    t=info['topic']
    arm=info['arm']
    data=info['data']
    is_b=arm=='B'
    improved=arm=='E'
    geom=Image.open(folder/(key+'-geometry.png')).convert('RGBA')
    s=1200
    geom=geom.resize((s,s),Image.Resampling.LANCZOS)
    plate=Image.new('RGBA',(s,s),'#EAE6DB') if is_b else artwork(t,s)
    k=2
    layer=Image.new('RGBA',(s*k,s*k))
    tags=[]
    boxes=[]
    def shadow(x,y,rx,ry,color,blur):
        nonlocal plate
        r=Image.new('RGBA',(s,s))
        ImageDraw.Draw(r).ellipse((x-rx,y-ry,x+rx,y+ry),fill=color)
        plate=Image.alpha_composite(plate,r.filter(ImageFilter.GaussianBlur(blur)))
    def text(x,y,string,size,maxw,color,shade=None,sans=False,group='type'):
        nonlocal layer
        x,y=round(x),round(y)
        f=font(size*k,sans)
        l,top,r,b=f.getbbox(string)
        while r-l>maxw*k:
            size-=1
            f=font(size*k,sans)
            l,top,r,b=f.getbbox(string)
        w=(r-l)/k
        h=(b-top)/k
        pos=(round(x*k-(r+l)/2),round(y*k-(top+b)/2))
        if shade:
            pad=28
            tmp=Image.new('RGBA',(round(w*k)+pad*k*2,round(h*k)+pad*k*2))
            ImageDraw.Draw(tmp).text((pad*k-l,pad*k-top),string,font=f,fill=shade,stroke_width=3*k)
            layer.alpha_composite(tmp.filter(ImageFilter.GaussianBlur(6*k)),(round((x-w/2-pad)*k),round((y-h/2-pad+3)*k)))
        ImageDraw.Draw(layer).text(pos,string,font=f,fill=color)
        family='Noto Sans CJK SC' if sans else 'Noto Serif CJK SC'
        tags.append(f'<text x="{x}" y="{y}" font-family="{family}" font-weight="{400 if sans else 700}" font-size="{size}" fill="{color}" text-anchor="middle" dominant-baseline="central">{escape(string)}</text>')
        boxes.append([string,x-w/2,y-h/2,x+w/2,y+h/2])
    def line(x1,y1,x2,y2,col,width=1):
        ImageDraw.Draw(layer).line((x1*k,y1*k,x2*k,y2*k),fill=col,width=round(width*k))
        tags.append(f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{col}" stroke-width="{width}"/>')
    title,sub,source=TOPICS[t]
    if info['variant'] in ('half','zero','rotate','tiny'):
        source='合成数据变体  /  '+info['variant']
    if is_b:
        ink='#1C343E'
        text(600,101,title,96,1040,ink)
        text(600,197,sub,32,1080,ink,sans=True)
        n=len(data['values'])
        for i,(label,v) in enumerate(zip(data['labels'],data['values'])):
            x=600+(i-(n-1)/2)*1008/n
            text(x,1008,label,26,994/n,ink)
            text(x,1060,fmt(v),32,988/n,ink)
        text(600,1154,source,18,1050,ink,sans=True)
    else:
        dark='#073C33'
        cream='#FFF3CE'
        navy='#06182F'
        if t=='water':
            if improved:
                text(541,132,title[:-1],120,696,dark)
                text(903,132,title[-1],123,152,'#00868C')
            else:text(600,132,title,120,896,dark)
            text(600,249,sub,34,810,dark)
            line(141,249,316,249,dark)
            line(884,249,1059,249,dark)
            text(600,1149,source,21,920,'#FFFFFF','#032D33',True)
        elif t=='electricity':
            text(657,114,title,111,954,cream,'#503526')
            text(662,217,sub,32,830,'#FFE8AF',navy)
            line(300,217,414,217,'#FFCF79')
            line(910,217,1024,217,'#FFCF79')
            text(600,1157,source,20,1020,cream,navy,True)
        else:
            text(445,129,title,128,826,'#FFF1D5','#0C3A56')
            text(339,262,sub,37,570,'#FFF5DC','#084864')
            text(353,1155,source,20,650,'#FFFFFF','#07353A',True)
        for i,row in enumerate(info['items']):
            x,y=[u*s for u in row['end']]
            base=row['start'][1]*s
            label=row['label']
            val=fmt(row['value'])
            if t=='water':
                shadow(x,base+11,93,8,(3,34,26,203),7)
                if improved:
                    shadow(x,y-71,91,74,(243,255,255,209),22)
                text(x,y-95,label,34,146,dark,'#F3FFFF')
                text(x,y-46,val,39,148,dark,'#F3FFFF')
            elif t=='electricity':
                if improved:
                    rng=Random(65+i)
                    shadow(x,base+1,65,11,(255,175,46,104),12)
                    for j in range(36):
                        dx=rng.gauss(0,15)
                        dy=rng.uniform(7,117)
                        alpha=round((125-dy)*rng.random()*1.28)
                        tw=rng.uniform(1,12)
                        line(x+dx-tw,base+dy,x+dx+tw,base+dy,'#FFB442%02X'%alpha,1.45)
                shadow(x,base+2,42,6,(3,3,12,242),4)
                shadow(x,y-29,35,34,(255,137,32,154),28)
                text(x,y-161,label,29,168,'#FFF7E0',navy)
                text(x,y-110,val,48,145,'#FFDA80',navy)
            else:
                if improved:
                    shadow(x,base+57,126,56,(2,39,52,190),24)
                    line(x-39,base+1,x+39,base+1,'#F5E2B8',2)
                text(x,base+39,label,24,122,'#FBF5DE','#042B31')
                text(x,base+85,val,35,124,'#FFFFFF','#052A32')
    fg=Image.alpha_composite(plate,geom)
    type_layer=layer.resize((s,s),Image.Resampling.LANCZOS)
    final=Image.alpha_composite(fg,type_layer).convert('RGB')
    final.save(folder/(key+'.jpg'),quality=94,subsampling=0)
    if export:
        type_layer.save(folder/'lettering.png')
        (folder/'lettering.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1200" viewBox="0 0 1200 1200">'+''.join(tags)+'</svg>',encoding='utf8')
    return boxes
if __name__=='__main__':
    for topic in TOPICS:
        folder=ROOT/topic
        for key in sys.argv[1:] or ['B','C','D']:
            if key=='C':flat(topic)
            if (folder/(key+'.json')).exists():compose(folder,key,key=='E')
