import json
import math
import random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

random.seed(2718)
rng = np.random.default_rng(2718)
OUT = Path('/output')
OUT.mkdir(parents=True, exist_ok=True)
with open('/input/brief.json', 'r', encoding='utf-8') as f:
    brief = json.load(f)

labels = ['羊肉', '牛肉', '奶酪', '黑巧克力', '猪肉', '豆腐']
expected_values = [369.8, 326.2, 87.8, 69.0, 17.4, 3.5]
printed = ['369.8', '326.2', '87.8', '69', '17.4', '3.5']

def find_data(obj):
    if isinstance(obj, dict):
        ls, vs = obj.get('labels'), obj.get('values')
        if isinstance(ls, list) and isinstance(vs, list) and len(ls) == len(vs) == len(labels) and set(ls) == set(labels):
            return dict(zip(ls, vs))
        for child in obj.values():
            result = find_data(child)
            if result is not None:
                return result
    elif isinstance(obj, list):
        for child in obj:
            result = find_data(child)
            if result is not None:
                return result
    return None

found = find_data(brief)
values = [float(found[k]) for k in labels] if found is not None else expected_values[:]
if any(abs(a - b) > 1e-8 for a, b in zip(values, expected_values)):
    raise ValueError('输入数据与题目权威数值不一致')

W, H, S = 1024, 1536, 4
FONT = '/fonts/NotoSansCJKsc-Regular.otf'
noise = rng.normal(0, 0.8, (H, W))
yy, xx = np.mgrid[0:H, 0:W]
wash = 1.5 * np.sin(xx / 230.0 + yy / 590.0) + 1.1 * np.cos(yy / 170.0)
bg = np.empty((H, W, 3), dtype=np.uint8)
for c, base in enumerate((242, 238, 225)):
    bg[:, :, c] = np.clip(base + noise + wash, 0, 255).astype(np.uint8)
canvas = Image.fromarray(bg).resize((W * S, H * S), Image.Resampling.BICUBIC)
draw = ImageDraw.Draw(canvas)
ink = (39, 54, 35)
muted = (104, 107, 85)
font_cache = {}

def font(size):
    pixels = int(round(size * S))
    if pixels not in font_cache:
        font_cache[pixels] = ImageFont.truetype(FONT, pixels)
    return font_cache[pixels]

def text(x, y, value, size, fill=ink, right=False):
    face = font(size)
    anchor = 'rt' if right else 'lt'
    pos = (round(x * S), round(y * S))
    bounds = draw.textbbox(pos, value, font=face, anchor=anchor)
    if bounds[0] < 0 or bounds[1] < 0 or bounds[2] > W * S or bounds[3] > H * S:
        raise ValueError('文字超出画布：' + value)
    draw.text(pos, value, font=face, fill=fill, anchor=anchor)

def line(points, fill, width=1):
    draw.line([(round(x * S), round(y * S)) for x, y in points], fill=fill, width=max(1, round(width * S)))

text(72, 65, '食物背后的', 57)
text(69, 137, '土地占用', 89)
line([(75, 259), (143, 259)], (130, 139, 84), 3)
text(74, 292, '生产一千克羊肉或牛肉要占用的土地，', 25)
text(74, 332, '远超其他食物。', 25)
text(75, 397, '生产每千克食物所需的土地', 19, muted)
text(950, 397, '平方米 / 每千克食物', 18, muted, right=True)

def turf_patch(pixel_width, pixel_height, seed):
    local = np.random.default_rng(seed)
    ph, pw = pixel_height, pixel_width
    gy, gx = np.mgrid[0:ph, 0:pw]
    x = gx / S
    y = gy / S
    coarse_h = max(2, int(math.ceil(ph / (13 * S))))
    coarse_w = max(2, int(math.ceil(pw / (13 * S))))
    coarse = local.integers(30, 225, (coarse_h, coarse_w), dtype=np.uint8)
    cloud = np.asarray(Image.fromarray(coarse).resize((pw, ph), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
    fine = local.normal(0, 3.2, (ph, pw))
    fiber = np.sin(y * 1.55 + 0.8 * np.sin(x / 26.0))
    grooves = np.maximum(0, np.cos(y * 0.59 + 0.30 * np.sin(x / 47.0))) ** 12
    tones = cloud * 32 + fine + fiber * 2 - grooves * 10
    arr = np.empty((ph, pw, 3), dtype=np.uint8)
    for channel, base in enumerate((91, 106, 55)):
        arr[:, :, channel] = np.clip(base + tones, 0, 255).astype(np.uint8)
    patch = Image.fromarray(arr)
    pd = ImageDraw.Draw(patch)
    count = int(pw * ph / (S * S) * 0.050)
    colors = [(145, 151, 84), (122, 133, 65), (65, 84, 42), (170, 164, 100)]
    for k in range(count):
        px = float(local.uniform(0, pw))
        py = float(local.uniform(0, ph))
        dx = float(local.uniform(0.8, 3.0) * S)
        dy = float(local.uniform(-2.0, 0.4) * S)
        pd.line([(px, py), (px + dx, py + dy)], fill=colors[k % len(colors)], width=max(1, S // 3))
    for k in range(max(2, int(pw / S * 0.13))):
        px = float(local.uniform(0, pw))
        py = float(local.uniform(0, ph))
        rr = float(local.uniform(0.3, 0.75) * S)
        pd.ellipse((px - rr, py - rr, px + rr, py + rr), fill=(151, 133, 83))
    return patch

items = []
left = 76
max_length = 824
patch_height = 62
rows = [491, 644, 797, 950, 1103, 1256]
for index, (label, value, top) in enumerate(zip(labels, values, rows)):
    text(left, top - 46, label, 27)
    text(950, top - 48, printed[index], 34, right=True)
    pixel_width = int(round(max_length * value / max(values) * S))
    pixel_height = patch_height * S
    if pixel_width <= 0:
        raise ValueError('数据载体宽度必须为正')
    patch = turf_patch(pixel_width, pixel_height, 3400 + index)
    x0 = int(left * S)
    y0 = int(top * S)
    canvas.paste(patch, (x0, y0))
    actual_length = patch.width / S
    items.append({
        'label': label,
        'value': value,
        'encoding': 'length',
        'measure': actual_length,
        'description': '自上而下第' + ['一', '二', '三', '四', '五', '六'][index] + '块绿色草皮矩形的水平长度；左边界x=' + str(x0 / S) + '像素，右边界x=' + str((x0 + patch.width) / S) + '像素，顶部y=' + str(y0 / S) + '像素，高度为' + str(patch.height / S) + '像素。测量不含文字，取实际粘贴矩形宽度除以超采样倍数。'
    })

text(76, 1372, '同样的食物重量，不同的土地需求。', 23)
line([(76, 1425), (948, 1425)], (194, 191, 172), 0.7)
text(76, 1452, '数据：Poore & Nemecek (2018) / Our World in Data', 16, muted)
result = canvas.resize((W, H), Image.Resampling.LANCZOS).convert('RGB')
if result.size != (1024, 1536) or result.mode != 'RGB':
    raise ValueError('输出图像尺寸或模式不正确')
result.save(OUT / 'render.png')
with open(OUT / 'geometry.json', 'w', encoding='utf-8') as f:
    json.dump({'items': items}, f, ensure_ascii=False, indent=2)
