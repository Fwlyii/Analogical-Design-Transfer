from pathlib import Path
import json
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

random.seed(271828)
rng = np.random.default_rng(271828)
OUT = Path('/output')
OUT.mkdir(parents=True, exist_ok=True)
im = Image.open('/input/design.png').convert('RGB')
W, H = im.size
if (W, H) != (1024, 1536):
    raise ValueError('Expected a 1024x1536 source image')
brief = json.loads(Path('/input/brief.json').read_text(encoding='utf-8'))
def find_data(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get('labels'), list) and isinstance(obj.get('values'), list):
            return obj
        for value in obj.values():
            found = find_data(value)
            if found is not None:
                return found
    return None
data = find_data(brief)
if data is None:
    raise ValueError('brief.json must contain labels and values')
labels = data['labels']
values = data['values']
if len(labels) != len(values):
    raise ValueError('labels and values have different lengths')
lookup = dict(zip(labels, values))
order = ['羊肉', '牛肉', '奶酪', '黑巧克力', '猪肉', '豆腐']
if set(order) != set(labels):
    raise ValueError('Source artwork requires these six categories')
if any(float(lookup[k]) <= 0 for k in order):
    raise ValueError('All land-use values must be positive')
s = W / 800.0
def xy(p):
    return (int(round(p[0] * s)), int(round(p[1] * s)))
def box(b):
    return tuple(int(round(v * s)) for v in b)
def polygon_mask(points, size=(W, H), feather=0):
    m = Image.new('L', size, 0)
    ImageDraw.Draw(m).polygon(points, fill=255)
    if feather:
        m = m.filter(ImageFilter.GaussianBlur(feather))
    return m

def texture_canvas():
    result = im.copy()
    donors = [(282, 883, 314, 945), (281, 960, 313, 1040), (501, 883, 527, 944), (477, 1083, 530, 1113), (277, 1080, 320, 1111)]
    patches = [im.crop(box(b)) for b in donors]
    step = 28
    for yy in range(int(590*s), int(1105*s), step):
        for xx in range(0, W, step):
            patch = patches[int(rng.integers(len(patches)))].copy()
            if rng.random() < .5:
                patch = patch.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            pw, ph = patch.size
            px = max(0, min(W-pw, xx-int(rng.integers(0, 12))))
            py = max(0, min(H-ph, yy-int(rng.integers(0, 12))))
            alpha = Image.new('L', patch.size, 255)
            a = np.asarray(alpha).copy().astype(np.float32)
            edge = 9
            rampx = np.minimum(np.arange(pw)+1, np.arange(pw, 0, -1)) / edge
            rampy = np.minimum(np.arange(ph)+1, np.arange(ph, 0, -1)) / edge
            a *= np.minimum(1, rampy[:, None]) * np.minimum(1, rampx[None, :])
            result.paste(patch, (px, py), Image.fromarray(a.astype(np.uint8)))
    return result

specs = {
    '羊肉': {'poly': [(74,268),(690,268),(780,575),(25,575)], 'front': (25,780,575)},
    '牛肉': {'poly': [(76,630),(700,630),(768,858),(34,858)], 'front': (34,768,850)},
    '奶酪': {'poly': [(68,944),(275,944),(265,1074),(42,1074)], 'front': (42,265,1067)},
    '黑巧克力': {'poly': [(328,965),(487,965),(498,1065),(320,1065)], 'front': (320,498,1057)},
    '猪肉': {'poly': [(554,985),(633,985),(645,1047),(546,1047)], 'front': (546,645,1040)},
    '豆腐': {'poly': [(695,991),(740,991),(747,1037),(690,1037)], 'front': (690,747,1031)}
}
asset_specs = [
    ('牛肉标牌与木桩', [(63,607),(246,607),(253,621),(252,698),(231,704),(228,726),(216,726),(214,704),(80,704),(73,730),(60,730),(64,699),(59,687),(60,623)], (0,0)),
    ('牛肉牧场后方牛', [(434,668),(487,665),(500,678),(497,704),(491,706),(490,689),(466,693),(447,705),(437,701),(430,704),(431,693)], (0,0)),
    ('牛肉牧场左侧牛', [(262,723),(308,722),(339,737),(352,765),(344,780),(336,777),(332,763),(301,757),(286,761),(280,775),(272,774),(272,754),(261,750)], (0,0)),
    ('牛肉牧场前方牛', [(478,770),(503,758),(547,755),(580,764),(591,776),(587,816),(579,821),(575,797),(552,801),(528,796),(519,816),(509,817),(507,800),(493,816),(480,815),(475,804)], (0,0)),
    ('牛肉牧场树木', [(605,620),(627,604),(648,591),(683,590),(706,605),(729,617),(744,643),(743,670),(724,684),(701,680),(685,699),(683,716),(672,718),(671,695),(650,686),(626,685),(607,667)], (0,0)),
    ('奶酪标签与木桩', [(70,881),(199,878),(216,885),(220,940),(207,951),(200,975),(190,975),(191,954),(82,955),(78,977),(66,977),(69,953),(65,944),(67,894)], (0,0)),
    ('奶酪实物', [(143,970),(164,971),(192,981),(215,995),(219,1024),(213,1037),(190,1040),(153,1035),(132,1034),(129,1016),(132,993)], (0,0)),
    ('黑巧克力标签与木桩', [(322,894),(450,891),(468,899),(472,947),(465,962),(452,965),(451,986),(441,986),(440,966),(337,965),(336,988),(326,988),(326,966),(317,955),(317,910)], (0,0)),
    ('巧克力可可豆与叶片', [(357,986),(379,982),(394,986),(415,980),(436,987),(458,994),(474,1010),(468,1036),(448,1043),(426,1041),(408,1046),(381,1045),(368,1037),(345,1032),(348,1014),(337,1007)], (0,0)),
    ('猪肉标签与木桩', [(538,927),(624,925),(639,933),(641,973),(635,984),(625,987),(623,1005),(613,1005),(613,987),(553,986),(552,1006),(542,1006),(542,986),(533,980),(531,941)], (0,0)),
    ('猪肉实物', [(571,1005),(594,1000),(613,1003),(624,1012),(621,1028),(612,1034),(565,1033),(560,1026),(563,1014)], (-14,45)),
    ('豆腐标签与木桩', [(678,939),(745,938),(756,946),(759,983),(754,995),(744,996),(742,1010),(733,1010),(733,996),(689,995),(688,1010),(679,1010),(680,994),(673,984),(673,950)], (0,0)),
    ('豆腐实物', [(708,1007),(720,1005),(733,1011),(731,1024),(720,1028),(705,1023),(704,1013)], (27,3))
]
assets = []
for name, pts, offset in asset_specs:
    p = [xy(t) for t in pts]
    fullmask = polygon_mask(p, feather=.45)
    bounds = fullmask.getbbox()
    if bounds is None:
        continue
    patch = im.crop(bounds)
    localmask = fullmask.crop(bounds)
    dx, dy = xy(offset)
    dest = (bounds[0]+dx, bounds[1]+dy, bounds[2]+dx, bounds[3]+dy)
    assets.append({'name':name,'source_box':bounds,'output_box':dest,'image':patch,'mask_image':localmask,'fullmask':fullmask})

soil = texture_canvas()
canvas = im.copy()
clean_source = im.copy()
grass_patch = im.crop(box((355, 647, 420, 666)))
for asset in assets:
    b = asset['source_box']
    name = asset['name']
    if name in ('猪肉实物', '豆腐实物'):
        replacement = soil.crop(b)
    elif '黑巧克力' in name or '巧克力' in name:
        replacement = im.crop(box((334, 974, 352, 987))).resize((b[2]-b[0], b[3]-b[1]), Image.Resampling.LANCZOS)
    else:
        replacement = grass_patch.resize((b[2]-b[0], b[3]-b[1]), Image.Resampling.LANCZOS)
    clean_source.paste(replacement, b[:2], asset['mask_image'])

base_left, base_right, base_y = specs['羊肉']['front']
base_width = xy((base_right,0))[0] - xy((base_left,0))[0]
base_value = float(lookup['羊肉'])
geometry = []
new_shapes = {}
for label in order:
    spec = specs[label]
    pts = [xy(p) for p in spec['poly']]
    fl, fr, fy = spec['front']
    old_l = xy((fl,0))[0]
    old_r = xy((fr,0))[0]
    old_w = old_r-old_l
    target_w = base_width if label == '羊肉' else max(1, int(round(base_width*float(lookup[label])/base_value)))
    if label == '奶酪':
        target_l = old_l
    else:
        target_l = int(round((old_l+old_r-target_w)/2))
    target_r = target_l+target_w
    scale = target_w/old_w
    transformed = [(int(round(target_l+(x-old_l)*scale)), y) for x,y in pts]
    new_shapes[label] = {'points':transformed,'left':target_l,'right':target_r,'width':target_w}
    geometry.append({'label':label,'value':lookup[label],'encoding':'正面围栏水平跨度（像素）','measure':target_r-target_l,'description':f'正面围栏测量端点({target_l},{xy((0,fy))[1]})至({target_r},{xy((0,fy))[1]})；地块纵深不编码数值。'})
    if label == '羊肉':
        continue
    oldmask = polygon_mask(pts)
    oldmask = oldmask.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(2.0))
    canvas.paste(soil, (0,0), oldmask)

for label in order[1:]:
    spec = specs[label]
    pts = [xy(p) for p in spec['poly']]
    old_l = xy((spec['front'][0],0))[0]
    old_r = xy((spec['front'][1],0))[0]
    shape = new_shapes[label]
    scale = shape['width']/(old_r-old_l)
    inv = 1.0/scale
    transformed_image = clean_source.transform((W,H), Image.Transform.AFFINE, (inv,0,old_l-shape['left']*inv,0,1,0), resample=Image.Resampling.BICUBIC)
    m = polygon_mask(shape['points'], feather=.55)
    canvas.paste(transformed_image, (0,0), m)

for asset in assets:
    if asset['source_box'] != asset['output_box']:
        b = asset['source_box']
        erasemask = asset['mask_image'].filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.7))
        canvas.paste(soil.crop(b), b[:2], erasemask)
for asset in assets:
    canvas.paste(asset['image'], asset['output_box'][:2], asset['mask_image'])

reuse = []
for i, asset in enumerate(assets):
    filename = f'reuse_mask_{i:02d}.png'
    asset['mask_image'].save(OUT/filename)
    reuse.append({'name':asset['name'],'role':'semantic_object','source_box':list(asset['source_box']),'output_box':list(asset['output_box']),'mask':filename})
for name, b, role in [
    ('羊肉原始标牌', (62,248,249,344), 'semantic_object'),
    ('羊肉牧场前方绵羊', (363,487,457,549), 'semantic_object'),
    ('羊肉牧场树木', (533,202,702,342), 'semantic_object'),
    ('顶部原始文字', (20,20,786,185), 'typography'),
    ('底部来源纸张', (150,1138,657,1180), 'typography')
]:
    b = box(b)
    canvas.paste(im.crop(b), b[:2])
    reuse.append({'name':name,'role':role,'source_box':list(b),'output_box':list(b),'mask':None})
canvas.convert('RGB').save(OUT/'render.png')
(OUT/'geometry.json').write_text(json.dumps({'items':geometry},ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'reuse.json').write_text(json.dumps({'assets':reuse},ensure_ascii=False,indent=2),encoding='utf-8')
