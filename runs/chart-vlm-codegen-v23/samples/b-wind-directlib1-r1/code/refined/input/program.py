import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

INPUT = Path('/input')
ASSETS = INPUT / 'assets'
OUTPUT = Path('/output')
OUTPUT.mkdir(parents=True, exist_ok=True)
W, H = 1199, 1312
SIZE = (W, H)
FONT_PATH = '/fonts/NotoSansCJKsc-Regular.otf'

def load(path, mode=None):
    with Image.open(path) as im:
        return im.convert(mode) if mode else im.copy()

def find_asset(stem, modes=('clean', 'plain')):
    for suffix in modes:
        p = ASSETS / (stem + '-' + suffix + '.png')
        if p.exists():
            return p
    p = ASSETS / (stem + '.png')
    if p.exists():
        return p
    return None

def text_number(value):
    s = format(float(value), '.10f').rstrip('0').rstrip('.')
    return s if s else '0'

def interp(xs, ys, x):
    return float(np.interp(x, xs, ys))

def polygon_mask(points):
    m = Image.new('L', SIZE, 0)
    ImageDraw.Draw(m).polygon(points, fill=255)
    return np.asarray(m, dtype=np.uint8)

def save_json(name, obj):
    (OUTPUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')

def crop_asset(im, box):
    if im.size == SIZE:
        return im.crop(tuple(box))
    return im

def paste_rgba(base, asset, xy):
    if asset.mode != 'RGBA':
        asset = asset.convert('RGBA')
    base.alpha_composite(asset, tuple(map(int, xy)))

brief = json.loads((INPUT / 'brief.json').read_text(encoding='utf-8'))
if isinstance(brief.get('data'), dict):
    brief = brief['data']
labels = [str(x) for x in brief['labels']]
values = [float(x) for x in brief['values']]
if len(labels) != len(values) or not labels:
    raise ValueError('labels和values长度无效')
if not np.isfinite(values).all() or min(values) < 0:
    raise ValueError('values必须是有限非负数')
years = np.array([float(x) for x in labels], dtype=float)

background_path = ASSETS / 'background.png'
if not background_path.exists():
    background_path = INPUT / 'design.png'
base = load(background_path, 'RGBA')
if base.size != SIZE:
    raise ValueError('背景尺寸必须为1199x1312')

permission_path = ASSETS / 'allowed_edit.png'
permission = np.asarray(load(permission_path, 'L')) > 0 if permission_path.exists() else np.ones((H, W), dtype=bool)
protected = np.zeros((H, W), dtype=bool)
for l, t, r, b in [(0, 0, 870, 620), (0, 620, 620, 780), (0, 780, 360, 852), (0, 1203, 1199, 1227), (0, 1280, 1199, 1312), (775, 1203, 1199, 1279)]:
    protected[t:b, l:r] = True

fix = Image.new('RGBA', SIZE, (0, 0, 0, 0))
fd = ImageDraw.Draw(fix)
for y in range(420, 590):
    k = (y - 420) / 170.0
    c = tuple(int((1-k)*a + k*b) for a, b in zip((145, 198, 214, 255), (183, 211, 218, 255)))
    fd.line((720, y, 825, y), fill=c, width=1)
base.alpha_composite(fix)

x0, x1 = 80.0, 1160.0
y0 = 1140.0
vmax = max(float(max(values)), 1.0)
plot_top = 407.0
plot_height = y0 - plot_top
xs = x0 + (years - years.min()) / max(years.max() - years.min(), 1.0) * (x1 - x0)
ys = y0 - np.asarray(values) / vmax * plot_height
if len(xs) > 1:
    dense_x = np.linspace(xs[0], xs[-1], 1600)
    dense_y = np.interp(dense_x, xs, ys)
else:
    dense_x = np.array([xs[0]])
    dense_y = np.array([ys[0]])

carrier = Image.new('L', SIZE, 0)
cp = [(0, int(y0))] + [(int(x), int(y)) for x, y in zip(dense_x, dense_y)] + [(W - 1, int(y0)), (0, int(y0))]
ImageDraw.Draw(carrier).polygon(cp, fill=255)
carrier_arr = np.asarray(carrier, dtype=np.uint8)
carrier_arr[protected & (np.indices((H, W))[1] < 870)] = 0

texture_path = find_asset('texture_clean') or find_asset('carrier_texture')
if texture_path:
    texture = load(texture_path, 'RGBA')
    if texture.size != SIZE:
        texture = texture.resize(SIZE, Image.Resampling.LANCZOS)
else:
    texture = Image.new('RGBA', SIZE, (36, 135, 126, 255))
tex = np.asarray(texture).copy()
xx = np.arange(W)[None, :]
rel = np.clip((xx - x0) / (x1 - x0), 0, 1)
start = np.array([117, 190, 117], dtype=float)[None, None, :]
end = np.array([0, 93, 105], dtype=float)[None, None, :]
grad = start * (1-rel[..., None]) + end * rel[..., None]
if texture_path:
    tex_rgb = tex[:, :, :3].astype(float)
    tex_rgb = tex_rgb * 0.42 + grad * 0.58
else:
    tex_rgb = np.broadcast_to(grad, (H, W, 3))
tex[:, :, :3] = np.clip(tex_rgb, 0, 255).astype(np.uint8)
tex[:, :, 3] = carrier_arr
carrier_layer = Image.fromarray(tex, 'RGBA')
base.alpha_composite(carrier_layer)

edge = Image.new('RGBA', SIZE, (0, 0, 0, 0))
ed = ImageDraw.Draw(edge)
ed.line([(int(x), int(y)) for x, y in zip(dense_x, dense_y)], fill=(246, 249, 226, 255), width=5, joint='curve')
base.alpha_composite(edge)

font_year = ImageFont.truetype(FONT_PATH, 25)
font_value = ImageFont.truetype(FONT_PATH, 45)
font_unit = ImageFont.truetype(FONT_PATH, 22)
font_dash = ImageFont.truetype(FONT_PATH, 28)
text_layer = Image.new('RGBA', SIZE, (0, 0, 0, 0))
td = ImageDraw.Draw(text_layer)
text_items = []
for i, (label, value, x, y) in enumerate(zip(labels, values, xs, ys)):
    val_text = text_number(value)
    unit = str(brief.get('unit', ''))
    widths = [td.textbbox((0, 0), s, font=f)[2] for s, f in [(label, font_year), (val_text, font_value), (unit, font_unit)]]
    bw = max(widths) + 18
    bh = 25 + 45 + 28 + 18
    if y > 1030:
        top = max(885, y - 92)
        leader_y = y - 4
    else:
        top = y + 13
        leader_y = top
    top = max(620, min(float(top), 1118 - bh))
    left = max(6.0, min(float(x - bw / 2), W - bw - 6.0))
    right = left + bw
    center = (left + right) / 2
    td.text((center - widths[0] / 2, top), label, font=font_year, fill=(250, 250, 239, 255))
    dash_y = top + 29
    td.text((center - td.textbbox((0, 0), '—', font=font_dash)[2] / 2, dash_y), '—', font=font_dash, fill=(250, 250, 239, 255))
    td.text((center - widths[1] / 2, top + 43), val_text, font=font_value, fill=(255, 255, 245, 255))
    td.text((center - widths[2] / 2, top + 91), unit, font=font_unit, fill=(250, 250, 239, 255))
    if y > 1030:
        td.line((center, top + bh, center, leader_y), fill=(245, 247, 224, 210), width=2)
    text_items.append({'label': label, 'value_text': val_text, 'box': [int(left), int(top), int(right), int(top + bh)]})
base.alpha_composite(text_layer)

for i, label in enumerate(labels):
    if label == '2024':
        continue
    stem = 'turbine_' + label
    path = find_asset(stem)
    if not path:
        continue
    obj = load(path, 'RGBA')
    if obj.size == SIZE:
        boxes = {'2003': [65, 1013, 95, 1050], '2006': [163, 981, 196, 1028], '2009': [284, 936, 315, 998], '2012': [401, 873, 441, 954], '2015': [514, 798, 566, 898], '2018': [656, 668, 732, 811], '2021': [791, 458, 925, 681]}
        box = boxes.get(label)
        obj = obj.crop(tuple(box)) if box else obj
    target_w = obj.width
    left = int(round(xs[i] - target_w / 2))
    top = int(round(ys[i] - obj.height))
    paste_rgba(base, obj, (left, top))

grass_path = find_asset('foreground_grass')
if grass_path:
    grass = load(grass_path, 'RGBA')
    if grass.size != SIZE:
        grass = grass.resize(SIZE, Image.Resampling.LANCZOS)
    base.alpha_composite(grass)

final = base.convert('RGB')
final.save(OUTPUT / 'render.png')

grass_top = np.full(W, H, dtype=float)
if grass_path:
    ga = np.asarray(grass)[:, :, 3]
    for x in range(W):
        ys_grass = np.where(ga[:, x] > 32)[0]
        if len(ys_grass):
            grass_top[x] = ys_grass[0]
visible = carrier_arr > 0
for x in range(W):
    visible[int(min(max(grass_top[x], 0), H)):H, x] = False
mask_items = []
geometry_items = []
for i, (label, value) in enumerate(zip(labels, values)):
    m = np.zeros((H, W), dtype=np.uint8)
    m[:, :] = visible.astype(np.uint8) * 255
    mask_name = 'carrier-' + str(i) + '.png'
    Image.fromarray(m, 'L').save(OUTPUT / mask_name)
    ys_m, xs_m = np.where(m > 0)
    measure = int(np.count_nonzero(m))
    mask_items.append({'label': label, 'encoding': 'height', 'mask': mask_name})
    geometry_items.append({'label': label, 'value': value, 'encoding': 'height', 'measure': measure, 'description': '实际可见载体像素面积；统一零基线、实际年份横向位置和运行时值决定上边缘高度'})

save_json('raster.json', {'items': mask_items})
save_json('text.json', {'items': text_items})
save_json('geometry.json', {'items': geometry_items})
save_json('notes.json', {'status': 'rendered', 'canvas': [W, H], 'unit': brief.get('unit', ''), 'vmax_runtime': vmax, 'baseline_y': y0, 'plot_top_y': plot_top, 'excluded_assets': ['turbine_2024_visible'], 'limitations': ['若逆序数据使高值进入标题保护区，载体会按保护区裁切；该输入组合与原资产保护约束存在冲突。', '清洁资产若实际仍含残留，程序只能通过其透明遮罩和最终载体mask限制影响范围。']})