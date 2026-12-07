import json
import math
import random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

random.seed(41)
np.random.seed(41)
out = Path('/output')
out.mkdir(parents=True, exist_ok=True)
source = Image.open('/input/design.png').convert('RGB')
W, H = source.size
if (W, H) != (1199, 1312):
    raise ValueError('Expected source dimensions 1199x1312')
brief = json.loads(Path('/input/brief.json').read_text(encoding='utf-8'))
if 'labels' not in brief and isinstance(brief.get('data'), dict):
    brief = brief['data']
labels = [str(v) for v in brief['labels']]
values = np.asarray(brief['values'], dtype=float)
if len(labels) != 8 or len(values) != 8 or np.any(values <= 0):
    raise ValueError('Expected eight positive values')
font_path = '/fonts/NotoSansCJKsc-Regular.otf'
a = np.asarray(source).copy()
clean = a.copy()
label_boxes = [(49,1051,105,1139),(137,1030,204,1137),(235,1006,311,1122),(347,976,424,1099),(467,930,561,1084),(601,869,714,1061),(765,792,917,1002),(964,744,1177,983)]
for x0,y0,x1,y1 in label_boxes:
    block_h = y1-y0
    left = clean[y0:y1,max(0,x0-6):x0].astype(float).mean(axis=1)
    right = clean[y0:y1,x1:min(W,x1+6)].astype(float).mean(axis=1)
    t = np.linspace(0,1,x1-x0)[None,:,None]
    fill = left[:,None,:]*(1-t)+right[:,None,:]*t
    yy,xx = np.mgrid[y0:y1,x0:x1]
    noise = np.random.normal(0,0.7,(block_h,x1-x0,1))
    fill = np.clip(fill+noise,0,255)
    edge = np.minimum.reduce([xx-x0+1,x1-xx,yy-y0+1,y1-yy]).astype(float)
    alpha = np.clip(edge/3,0,1)[...,None]
    clean[y0:y1,x0:x1] = np.uint8(clean[y0:y1,x0:x1]*(1-alpha)+fill*alpha)

knots = np.array([0,122,217,323,440,574,735,927,1198],dtype=float)
old_y = np.array([1067,1035,1017,985,945,881,778,584,405],dtype=float)
baseline = 1158.0
max_height = baseline-old_y[-1]
heights = values/values.max()*max_height
new_y = np.r_[baseline,baseline-heights]

def pchip(x,y,q):
    h=np.diff(x)
    d=np.diff(y)/h
    m=np.zeros(len(x),dtype=float)
    m[0]=d[0]
    m[-1]=d[-1]
    for i in range(1,len(x)-1):
        if d[i-1]*d[i] > 0:
            w1=2*h[i]+h[i-1]
            w2=h[i]+2*h[i-1]
            m[i]=(w1+w2)/(w1/d[i-1]+w2/d[i])
    j=np.clip(np.searchsorted(x,q,side='right')-1,0,len(x)-2)
    t=(q-x[j])/h[j]
    return (2*t**3-3*t**2+1)*y[j]+(t**3-2*t**2+t)*h[j]*m[j]+(-2*t**3+3*t**2)*y[j+1]+(t**3-t**2)*h[j]*m[j+1]

xs=np.arange(W,dtype=float)
old_top=pchip(knots,old_y,xs)
new_top=pchip(knots,new_y,xs)
result=clean.copy()
ys=np.arange(H,dtype=float)
for x in range(W):
    ot=float(old_top[x])
    nt=float(new_top[x])
    start=min(ot,nt)-36.0
    sy=ys.copy()
    upper=(ys>=start)&(ys<nt)
    sy[upper]=start+(ys[upper]-start)*(ot-start)/max(1e-8,nt-start)
    body=(ys>=nt)&(ys<baseline)
    sy[body]=ot+(ys[body]-nt)*(baseline-ot)/max(1e-8,baseline-nt)
    sy=np.clip(sy,0,H-1)
    i0=np.floor(sy).astype(int)
    i1=np.minimum(i0+1,H-1)
    f=(sy-i0)[:,None]
    result[:,x]=np.uint8(np.clip(clean[i0,x]*(1-f)+clean[i1,x]*f,0,255))
canvas=Image.fromarray(result,'RGB')
scale=3
edge_layer=Image.new('RGBA',(W*scale,H*scale),(0,0,0,0))
ed=ImageDraw.Draw(edge_layer)
points=[(int(x*scale),int(round(new_top[x]*scale))) for x in range(W)]
ed.line(points,fill=(255,252,231,255),width=4*scale,joint='curve')
edge_layer=edge_layer.resize((W,H),Image.Resampling.LANCZOS)
canvas=Image.alpha_composite(canvas.convert('RGBA'),edge_layer).convert('RGB')

assets=[]
protected=[('右上风机叶片与机舱',(897,20,1199,367)),('中部风机叶片与机舱',(787,455,929,640)),('较低风机叶片与机舱',(650,665,739,765)),('落日',(165,819,270,875))]
for name,box in protected:
    canvas.paste(source.crop(box),(box[0],box[1]))
    assets.append({'name':name,'role':'semantic_object','source_box':list(box),'output_box':list(box),'mask':None})

foreground_mask=Image.new('L',(W,H),0)
md=ImageDraw.Draw(foreground_mask)
front_points=[(0,1138),(122,1150),(217,1157),(323,1162),(440,1174),(574,1180),(735,1169),(927,1141),(1198,1089)]
md.polygon(front_points+[(W,H),(0,H)],fill=255)
foreground_mask=foreground_mask.filter(ImageFilter.GaussianBlur(1.4))
canvas.paste(source,(0,0),foreground_mask)

text_layer=Image.new('RGBA',(W*scale,H*scale),(0,0,0,0))
td=ImageDraw.Draw(text_layer)
centers=[81,172,274,386,513,657,837,1069]
fonts=[]
for i in range(8):
    if i<3:
        fonts.append((17,24,14))
    elif i<5:
        fonts.append((20,31,17))
    elif i==5:
        fonts.append((29,47,23))
    elif i==6:
        fonts.append((35,61,28))
    else:
        fonts.append((43,84,34))

def put_center(text,cx,y,size,color):
    f=ImageFont.truetype(font_path,size*scale)
    bb=td.textbbox((0,0),text,font=f)
    tx=cx*scale-(bb[2]-bb[0])/2-bb[0]
    ty=y*scale-bb[1]
    td.text((int(round(tx)),int(round(ty))),text,font=f,fill=color)
    return (bb[3]-bb[1])/scale

for i,(label,val,cx) in enumerate(zip(labels,values,centers)):
    fy,fv,fu=fonts[i]
    if i<5:
        local_top=float(new_top[cx])
        total=fy+fv+fu+20
        y=local_top-total-18
        color=(14,66,68,255)
    else:
        y=[0,0,0,0,0,881,800,750][i]
        color=(255,251,231,255)
    hy=put_center(label,cx,y,fy,color)
    line_y=y+hy+9
    half=10 if i<5 else 20
    td.line(((cx-half)*scale,int(line_y*scale),(cx+half)*scale,int(line_y*scale)),fill=color,width=scale*2)
    number=str(int(val)) if float(val).is_integer() else format(float(val),'g')
    hn=put_center(number,cx,line_y+10,fv,color)
    put_center('太瓦时',cx,line_y+10+hn+8,fu,color)
text_layer=text_layer.resize((W,H),Image.Resampling.LANCZOS)
canvas=Image.alpha_composite(canvas.convert('RGBA'),text_layer).convert('RGB')

footer_box=(0,1223,W,H)
canvas.paste(source.crop(footer_box),(0,1223))
assets.append({'name':'原始来源及前景草叶','role':'typography','source_box':list(footer_box),'output_box':list(footer_box),'mask':None})
header_box=(0,0,870,520)
canvas.paste(source.crop(header_box),(0,0))
assets.append({'name':'原始标题副标题与装饰曲线','role':'typography','source_box':list(header_box),'output_box':list(header_box),'mask':None})

items=[]
for i,(label,val) in enumerate(zip(labels,values)):
    mx=int(knots[i+1])
    actual_top=float(new_top[mx])
    actual_measure=baseline-actual_top
    items.append({'label':label,'value':float(val),'encoding':'同一隐藏基准上的垂直高度（像素）','measure':round(actual_measure,6),'description':f'第{i+1}段，横向范围[{int(knots[i])},{mx}]；在x={mx}测量，坡顶中心y={actual_top:.6f}，共同基准y={baseline:.6f}；白色边缘中心为实际载体边界。'})
canvas.save(out/'render.png')
(out/'geometry.json').write_text(json.dumps({'items':items},ensure_ascii=False,indent=2),encoding='utf-8')
(out/'reuse.json').write_text(json.dumps({'assets':assets},ensure_ascii=False,indent=2),encoding='utf-8')
