from pathlib import Path
import json
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

random.seed(271828)
rng = np.random.default_rng(271828)
out = Path('/output')
out.mkdir(parents=True, exist_ok=True)
im = Image.open('/input/design.png').convert('RGB')
W, H = im.size
if (W, H) != (1024, 1536):
    raise ValueError('Expected 1024x1536 original artwork')
brief = json.loads(Path('/input/brief.json').read_text(encoding='utf-8'))
def find_data(o):
    if isinstance(o, dict):
        if isinstance(o.get('labels'), list) and isinstance(o.get('values'), list):
            return o
        for v in o.values():
            r = find_data(v)
            if r is not None:
                return r
    if isinstance(o, list):
        for v in o:
            r = find_data(v)
            if r is not None:
                return r
    return None
data = find_data(brief)
if data is None:
    raise ValueError('Missing runtime labels and values')
labels, values = data['labels'], data['values']
order = ['羊肉', '牛肉', '奶酪', '黑巧克力', '猪肉', '豆腐']
if len(labels) != len(values) or len(labels) != 6 or set(labels) != set(order):
    raise ValueError('Unexpected categories')
lookup = dict(zip(labels, values))
if any(not np.isfinite(float(v)) or float(v) <= 0 for v in values):
    raise ValueError('Values must be finite and positive')
s = W / 800.0
def point(p):
    return tuple(int(round(v*s)) for v in p)
def rect(b):
    return tuple(int(round(v*s)) for v in b)
def poly(points, feather=0):
    m = Image.new('L', (W,H), 0)
    ImageDraw.Draw(m).polygon([point(p) for p in points], fill=255)
    if feather:
        m = m.filter(ImageFilter.GaussianBlur(feather))
    return m

def tiled_texture(boxes, step=23):
    patches = [im.crop(rect(b)) for b in boxes]
    acc = np.zeros((H,W,3), dtype=np.float32)
    weight = np.zeros((H,W), dtype=np.float32)
    for y in range(-90,H,step):
        for x in range(-90,W,step):
            patch = patches[int(rng.integers(len(patches)))]
            if rng.random() < .5:
                patch = patch.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            a = np.asarray(patch, dtype=np.float32)
            ph,pw = a.shape[:2]
            xx,yy = x+int(rng.integers(-4,5)),y+int(rng.integers(-4,5))
            l,t,r,b = max(0,xx),max(0,yy),min(W,xx+pw),min(H,yy+ph)
            if l >= r or t >= b:
                continue
            wx = np.minimum(np.arange(pw)+1,np.arange(pw,0,-1)).astype(np.float32)
            wy = np.minimum(np.arange(ph)+1,np.arange(ph,0,-1)).astype(np.float32)
            mask = np.minimum(1,wx[None,:]/9)*np.minimum(1,wy[:,None]/9)
            cut = (slice(t-yy,b-yy),slice(l-xx,r-xx))
            m = mask[cut]
            acc[t:b,l:r] += a[cut]*m[:,:,None]
            weight[t:b,l:r] += m
    missing = weight < 1e-6
    weight[missing] = 1
    result = np.clip(acc/weight[:,:,None],0,255).astype(np.uint8)
    result[missing] = np.asarray(im)[missing]
    return Image.fromarray(result,'RGB')

soil = tiled_texture([(282,883,314,945),(281,960,313,1040),(501,883,527,944),(477,1083,530,1113),(277,1080,320,1111)],step=20)
grass = tiled_texture([(110,380,176,426),(340,340,400,382),(365,680,418,715),(385,709,428,741)],step=24)
darksoil = tiled_texture([(333,974,351,991),(332,1011,345,1041),(459,1043,479,1052)],step=12)

asset_specs = [
('牛肉标牌与木桩',[(60,606),(245,606),(254,621),(253,697),(233,705),(231,731),(214,731),(213,705),(81,705),(76,733),(57,733),(62,699),(58,686)],(0,0)),
('牛肉牧场后方牛',[(433,668),(487,665),(501,678),(499,705),(491,708),(489,691),(468,694),(448,707),(435,704),(429,706),(430,690)],(0,0)),
('牛肉牧场左侧牛',[(261,722),(308,721),(340,736),(353,763),(348,780),(335,781),(331,765),(301,760),(288,764),(281,780),(270,778),(270,756),(260,751)],(0,0)),
('牛肉牧场前方牛',[(477,770),(503,757),(548,753),(582,763),(593,776),(589,817),(579,823),(574,800),(552,804),(529,800),(520,820),(508,820),(505,803),(494,820),(478,819),(473,805)],(0,0)),
('牛肉牧场树冠与完整树干',[(603,620),(626,603),(647,589),(684,588),(709,603),(731,616),(746,642),(746,671),(727,686),(704,683),(687,701),(686,722),(670,724),(668,699),(647,690),(623,689),(604,670)],(0,0)),
('奶酪标签与木桩',[(69,880),(200,878),(217,885),(221,940),(208,953),(202,978),(188,978),(189,955),(83,956),(79,980),(64,980),(68,953),(64,943),(66,894)],(0,0)),
('奶酪实物',[(142,969),(166,970),(193,980),(216,994),(221,1025),(214,1039),(191,1042),(152,1037),(130,1035),(127,1015),(130,992)],(0,0)),
('黑巧克力标签与木桩',[(321,893),(451,890),(470,899),(474,948),(466,964),(454,967),(453,989),(439,989),(438,967),(338,967),(337,991),(324,991),(324,967),(315,955),(316,909)],(0,0)),
('巧克力可可豆与叶片',[(355,985),(379,980),(395,984),(416,978),(438,985),(460,992),(477,1009),(471,1038),(449,1046),(426,1044),(409,1049),(380,1048),(366,1040),(343,1035),(345,1014),(335,1007)],(0,0)),
('猪肉标签与木桩',[(537,926),(625,924),(641,932),(643,974),(636,986),(627,989),(625,1008),(611,1008),(611,989),(554,989),(553,1009),(539,1009),(540,988),(531,981),(529,941)],(0,0)),
('猪肉实物',[(570,1004),(594,998),(615,1002),(626,1011),(624,1029),(613,1036),(564,1035),(558,1027),(561,1013)],(-14,45)),
('豆腐标签与木桩',[(677,938),(746,937),(758,945),(761,983),(756,997),(746,998),(744,1013),(731,1013),(731,998),(690,997),(689,1013),(677,1013),(678,996),(671,984),(672,949)],(0,0)),
('豆腐实物',[(707,1006),(720,1003),(735,1010),(733,1026),(720,1030),(703,1025),(702,1012)],(27,18))
]
assets=[]
for name,pts,offset in asset_specs:
    full = poly(pts,feather=.55)
    b = full.getbbox()
    dx,dy = point(offset)
    dest=(b[0]+dx,b[1]+dy,b[2]+dx,b[3]+dy)
    if min(dest[:2]) < 0 or dest[2] > W or dest[3] > H:
        raise ValueError('Asset outside canvas')
    assets.append(dict(name=name,source_box=b,output_box=dest,image=im.crop(b),mask=full.crop(b),fullmask=full))

clean=im.copy()
for a in assets:
    b=a['source_box']
    texture=darksoil if ('巧克力' in a['name'] or '可可' in a['name']) else grass
    m=a['mask'].filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(.7))
    clean.paste(texture.crop(b),b[:2],m)

specs={
'羊肉':dict(front=(25,780,575)),
'牛肉':dict(front=(34,768,850),carrier=[(75,628),(700,628),(768,850),(768,860),(34,860),(34,850)],erase=[(68,620),(710,620),(779,868),(23,868)]),
'奶酪':dict(front=(42,265,1067),carrier=[(68,944),(275,944),(265,1067),(265,1078),(42,1078),(42,1067)],erase=[(61,938),(282,938),(274,1085),(33,1085)]),
'黑巧克力':dict(front=(320,498,1057),carrier=[(328,965),(487,965),(498,1057),(498,1069),(320,1069),(320,1057)],erase=[(320,958),(495,958),(507,1077),(311,1077)]),
'猪肉':dict(front=(546,645,1040),carrier=[(554,985),(633,985),(645,1040),(645,1051),(546,1051),(546,1040)],erase=[(546,979),(640,979),(653,1058),(537,1058)]),
'豆腐':dict(front=(690,747,1031),carrier=[(695,991),(740,991),(747,1031),(747,1040),(690,1040),(690,1031)],erase=[(687,984),(747,984),(756,1047),(682,1047)])
}
canvas=im.copy()
erase_union=Image.new('L',(W,H),0)
for label in order[1:]:
    m=poly(specs[label]['erase'],feather=1.6)
    erase_union=Image.fromarray(np.maximum(np.asarray(erase_union),np.asarray(m)).astype(np.uint8))
    canvas.paste(soil,(0,0),m)
for a in assets:
    if a['source_box'] != a['output_box']:
        b=a['source_box']
        m=a['mask'].filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.8))
        canvas.paste(soil.crop(b),b[:2],m)

base_width=point((780,0))[0]-point((25,0))[0]
base_value=float(lookup['羊肉'])
items=[]
for label in order:
    sp=specs[label]
    fl,fr,fy=sp['front']
    left,right=point((fl,0))[0],point((fr,0))[0]
    oldwidth=right-left
    target=int(round(base_width*float(lookup[label])/base_value))
    if target < 1:
        raise ValueError('Required carrier length is below one pixel')
    newleft=left if label in ('羊肉','奶酪') else int(round((left+right-target)/2))
    newright=newleft+target
    y=point((0,fy))[1]
    if label != '羊肉':
        scale=target/oldwidth
        pts=[(int(round(newleft+(point(p)[0]-left)*scale)),point(p)[1]) for p in sp['carrier']]
        m=Image.new('L',(W,H),0)
        ImageDraw.Draw(m).polygon(pts,fill=255)
        m=m.filter(ImageFilter.GaussianBlur(.45))
        warped=clean.transform((W,H),Image.Transform.AFFINE,(1/scale,0,left-newleft/scale,0,1,0),resample=Image.Resampling.BICUBIC)
        canvas.paste(warped,(0,0),m)
    items.append(dict(label=label,value=lookup[label],encoding='正面围栏水平跨度（像素）',measure=newright-newleft,description=f'正面围栏端点({newleft},{y})至({newright},{y})，按端点坐标差测量；纵深与地块面积不编码数据。'))

reuse=[]
for i,a in enumerate(assets):
    canvas.paste(a['image'],a['output_box'][:2],a['mask'])
    filename=f'reuse_mask_{i:02d}.png'
    a['mask'].save(out/filename)
    reuse.append(dict(name=a['name'],role='semantic_object',source_box=list(a['source_box']),output_box=list(a['output_box']),mask=filename))
for name,b,role in [
('羊肉原始标牌',(62,248,249,344),'semantic_object'),
('羊肉牧场前方绵羊',(363,487,457,549),'semantic_object'),
('羊肉牧场树木',(533,202,702,342),'semantic_object'),
('顶部原始文字',(20,20,786,185),'typography'),
('底部来源纸张',(150,1138,657,1180),'typography')]:
    b=rect(b)
    reuse.append(dict(name=name,role=role,source_box=list(b),output_box=list(b),mask=None))

canvas=canvas.convert('RGB')
canvas.save(out/'render.png')
(out/'geometry.json').write_text(json.dumps(dict(items=items),ensure_ascii=False,indent=2),encoding='utf-8')
(out/'reuse.json').write_text(json.dumps(dict(assets=reuse),ensure_ascii=False,indent=2),encoding='utf-8')
checks=[]
for a in reuse:
    src=np.asarray(im.crop(tuple(a['source_box']))).astype(np.int16)
    dst=np.asarray(canvas.crop(tuple(a['output_box']))).astype(np.int16)
    valid=np.ones(src.shape[:2],dtype=bool) if a['mask'] is None else np.asarray(Image.open(out/a['mask'])) >= 250
    delta=np.abs(src-dst)
    checks.append(dict(name=a['name'],checked_pixels=int(valid.sum()),matching_within_3_fraction=float(np.mean(np.max(delta,axis=2)[valid] <= 3)) if valid.any() else None))
diff=np.max(np.abs(np.asarray(canvas).astype(np.int16)-np.asarray(im).astype(np.int16)),axis=2)
(out/'verification.json').write_text(json.dumps(dict(size=list(canvas.size),mode=canvas.mode,unchanged_pixel_fraction=float(np.mean(diff==0)),reuse_checks=checks,geometry_evidence='drawn_coordinate_report_not_independent_pixel_validation'),ensure_ascii=False,indent=2),encoding='utf-8')
