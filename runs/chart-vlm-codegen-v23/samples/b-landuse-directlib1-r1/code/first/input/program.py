import json
import math
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path('/input')
ASSET = ROOT / 'assets'
OUT = Path('/output')
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1024, 1536
FONT_PATH = '/fonts/NotoSansCJKsc-Regular.otf'

with open(ROOT / 'brief.json', 'r', encoding='utf-8') as f:
    brief = json.load(f)
labels = list(brief['labels'])
values = [float(v) for v in brief['values']]
if len(labels) != 6 or len(values) != 6:
    raise ValueError('brief must contain six labels and six values')

base = Image.open(ASSET / 'background.png').convert('RGBA')
if base.size != (W, H):
    base = base.resize((W, H), Image.Resampling.LANCZOS)
canvas = base.copy()

slots = {
    labels[0]: (25, 340, 1005, 760),
    labels[1]: (40, 800, 985, 1110),
    labels[2]: (50, 1200, 350, 1380),
    labels[3]: (405, 1228, 642, 1368),
    labels[4]: (695, 1260, 829, 1348),
    labels[5]: (879, 1274, 961, 1329)
}
label_boxes = {
    labels[0]: [74, 315, 323, 484],
    labels[1]: [77, 777, 323, 934],
    labels[2]: [86, 1125, 282, 1251],
    labels[3]: [407, 1142, 603, 1265],
    labels[4]: [680, 1186, 824, 1291],
    labels[5]: [860, 1200, 971, 1297]
}
ids = {
    labels[0]: ('land_plot_lamb', 'label_lamb', 'sheep_flock', 'tree_large_upper'),
    labels[1]: ('land_plot_beef', 'label_beef', 'cow_herd', 'tree_large_lower'),
    labels[2]: ('land_plot_cheese', 'label_cheese', 'cheese_food', None),
    labels[3]: ('land_plot_chocolate', 'label_chocolate', 'chocolate_food', None),
    labels[4]: ('land_plot_pork', 'label_pork', 'pork_food', None),
    labels[5]: ('land_plot_tofu', 'label_tofu', 'tofu_food', None)
}

def read_asset(asset_id):
    clean = ASSET / (asset_id + '-clean.png')
    raw = ASSET / (asset_id + '.png')
    path = clean if clean.exists() else raw
    if not path.exists():
        raise FileNotFoundError(str(path))
    image = Image.open(path).convert('RGBA')
    mask_path = ASSET / (asset_id + '-mask.png')
    mask = Image.open(mask_path).convert('L') if mask_path.exists() else None
    if mask is not None and mask.size != image.size:
        mask = mask.resize(image.size, Image.Resampling.LANCZOS)
    return image, mask

def paste_asset(dst, asset_id, box, limit_mask=None):
    image, mask = read_asset(asset_id)
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    tw, th = max(1, x1 - x0), max(1, y1 - y0)
    image = image.resize((tw, th), Image.Resampling.LANCZOS)
    alpha = image.getchannel('A')
    if mask is not None:
        mask = mask.resize((tw, th), Image.Resampling.LANCZOS)
        alpha = ImageChops.multiply(alpha, mask)
    if limit_mask is not None:
        local = limit_mask.crop((x0, y0, x1, y1))
        alpha = ImageChops.multiply(alpha, local)
    image.putalpha(alpha)
    dst.alpha_composite(image, (x0, y0))

def polygon_area(points):
    return abs(sum(points[i][0] * points[(i + 1) % len(points)][1] - points[(i + 1) % len(points)][0] * points[i][1] for i in range(len(points))) / 2.0)

def fit_capacity(slot):
    x0, y0, x1, y1 = slot
    return max(16.0, (x1 - x0) * (y1 - y0) * 0.86)

max_value = max(values)
base_area = min(fit_capacity(slots[label]) * max_value / max(value, 0.000001) for label, value in zip(labels, values))
base_area = max(16.0, base_area)

try:
    from PIL import ImageChops
except ImportError:
    raise

items = []
text_items = []
for index, (label, value) in enumerate(zip(labels, values)):
    sx0, sy0, sx1, sy1 = slots[label]
    target_area = base_area * value / max_value if max_value > 0 else 1.0
    aspect = max(0.35, min(3.8, (sx1 - sx0) / max(1.0, sy1 - sy0)))
    tw = max(1, int(round(math.sqrt(target_area * aspect))))
    th = max(1, int(round(target_area / tw)))
    tw = min(tw, sx1 - sx0)
    th = min(th, sy1 - sy0)
    while tw * th < target_area * 0.985 and tw < sx1 - sx0:
        tw += 1
    while tw * th < target_area * 0.985 and th < sy1 - sy0:
        th += 1
    cx = (sx0 + sx1) / 2.0
    cy = (sy0 + sy1) / 2.0
    x0 = int(round(cx - tw / 2.0))
    y0 = int(round(cy - th / 2.0))
    x0 = max(sx0, min(x0, sx1 - tw))
    y0 = max(sy0, min(y0, sy1 - th))
    x1, y1 = x0 + tw, y0 + th
    carrier = Image.new('L', (W, H), 0)
    ImageDraw.Draw(carrier).rectangle((x0, y0, x1 - 1, y1 - 1), fill=255)
    carrier_name = 'carrier-%d.png' % index
    carrier.save(OUT / carrier_name)
    plot_id, label_id, object_id, tree_id = ids[label]
    texture, texture_mask = read_asset(plot_id)
    texture = texture.resize((tw, th), Image.Resampling.LANCZOS)
    texture_alpha = texture.getchannel('A')
    if texture_mask is not None:
        texture_mask = texture_mask.resize((tw, th), Image.Resampling.LANCZOS)
        texture_alpha = ImageChops.multiply(texture_alpha, texture_mask)
    local_carrier = carrier.crop((x0, y0, x1, y1))
    texture_alpha = ImageChops.multiply(texture_alpha, local_carrier)
    texture.putalpha(texture_alpha)
    canvas.alpha_composite(texture, (x0, y0))
    object_box = (x0, y0, x1, y1)
    if object_id:
        object_image, object_mask = read_asset(object_id)
        ow, oh = object_image.size
        scale = min((tw * 0.68) / max(1, ow), (th * 0.62) / max(1, oh), 1.0)
        if label in (labels[0], labels[1]):
            scale = min((tw * 0.72) / max(1, ow), (th * 0.66) / max(1, oh), 1.0)
        nw, nh = max(1, int(ow * scale)), max(1, int(oh * scale))
        ox = int(round(cx - nw / 2.0))
        oy = int(round(cy - nh / 2.0 + th * 0.04))
        ox = max(x0, min(ox, x1 - nw))
        oy = max(y0, min(oy, y1 - nh))
        paste_asset(canvas, object_id, (ox, oy, ox + nw, oy + nh), carrier)
    if tree_id and tw > 80 and th > 55:
        tree_image, tree_mask = read_asset(tree_id)
        scale = min((tw * 0.30) / max(1, tree_image.width), (th * 0.74) / max(1, tree_image.height), 1.0)
        nw, nh = max(1, int(tree_image.width * scale)), max(1, int(tree_image.height * scale))
        tx = x1 - nw - max(4, int(tw * 0.04))
        ty = y0 + max(0, int(th * 0.02))
        paste_asset(canvas, tree_id, (tx, ty, tx + nw, ty + nh), carrier)
    bx0, by0, bx1, by1 = label_boxes[label]
    paste_asset(canvas, label_id, (bx0, by0, bx1, by1))
    draw = ImageDraw.Draw(canvas)
    plate_h = by1 - by0
    inner_x = bx0 + (int(plate_h * 0.72) if plate_h > 100 else int(plate_h * 0.52))
    inner_y0 = by0 + int(plate_h * 0.10)
    inner_y1 = by1 - int(plate_h * 0.10)
    draw.rectangle((inner_x, inner_y0, bx1 - 8, inner_y1), fill=(244, 222, 174, 255))
    label_size = max(13, int(plate_h * (0.19 if plate_h < 115 else 0.22)))
    value_size = max(15, int(plate_h * (0.27 if plate_h < 115 else 0.31)))
    font_label = ImageFont.truetype(FONT_PATH, label_size)
    font_value = ImageFont.truetype(FONT_PATH, value_size)
    value_text = format(value, '.1f')
    draw.text((inner_x + 3, inner_y0), label, font=font_label, fill=(35, 23, 12, 255), stroke_width=0)
    draw.text((inner_x + 3, inner_y0 + label_size + 2), value_text, font=font_value, fill=(25, 17, 10, 255), stroke_width=0)
    text_items.append({'label': label, 'value_text': value_text, 'box': [inner_x + 3, inner_y0, bx1 - 8, inner_y1]})
    measure = int(carrier.getbbox()[2] * 0 + sum(1 for px in carrier.getdata() if px > 0))
    items.append({'label': label, 'value': value, 'encoding': 'area', 'measure': measure, 'description': 'carrier-%d.png的全画布可见土地载体像素面积' % index})

canvas = canvas.convert('RGB')
canvas.save(OUT / 'render.png', quality=95)
with open(OUT / 'raster.json', 'w', encoding='utf-8') as f:
    json.dump({'items': [{'label': label, 'encoding': 'area', 'mask': 'carrier-%d.png' % i} for i, label in enumerate(labels)]}, f, ensure_ascii=False, indent=2)
with open(OUT / 'text.json', 'w', encoding='utf-8') as f:
    json.dump({'items': text_items}, f, ensure_ascii=False, indent=2)
with open(OUT / 'geometry.json', 'w', encoding='utf-8') as f:
    json.dump({'items': items}, f, ensure_ascii=False, indent=2)
with open(OUT / 'notes.json', 'w', encoding='utf-8') as f:
    json.dump({'source': brief.get('source', {}), 'unit': brief.get('unit', ''), 'message': brief.get('message', ''), 'canvas': [W, H], 'encoding': 'area'}, f, ensure_ascii=False, indent=2)