from PIL import Image, ImageDraw, ImageFont
import numpy as np
import math
import random
import json
from pathlib import Path

random.seed(17)
W, H, S = 1024, 1536, 4
OUT = Path('/output')
OUT.mkdir(parents=True, exist_ok=True)
FONT = '/fonts/NotoSansCJKsc-Regular.otf'

with open('/input/brief.json', 'r', encoding='utf-8') as f:
    brief = json.load(f)

expected_labels = ['2003', '2006', '2009', '2012', '2015', '2018', '2021', '2024']
expected_values = [63, 133, 276, 529, 830, 1268, 1857, 2510]

def find_series(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get('labels'), list) and isinstance(obj.get('values'), list):
            if [str(v) for v in obj['labels']] == expected_labels:
                return obj
        for value in obj.values():
            result = find_series(value)
            if result is not None:
                return result
    elif isinstance(obj, list):
        for value in obj:
            result = find_series(value)
            if result is not None:
                return result
    return None

series = find_series(brief)
labels = expected_labels[:]
values = expected_values[:] if series is None else [float(v) for v in series['values']]
if len(values) != len(labels) or any(abs(a - b) > 1e-9 for a, b in zip(values, expected_values)):
    raise ValueError('Input values differ from the authoritative series')


def px(v):
    return int(round(v * S))


def font(size):
    return ImageFont.truetype(FONT, px(size))


def text_at(draw, x, y, text, face, color, align='left'):
    box = draw.textbbox((0, 0), text, font=face)
    width = box[2] - box[0]
    target_x = px(x)
    if align == 'center':
        target_x -= width / 2
    elif align == 'right':
        target_x -= width
    draw.text((round(target_x - box[0]), px(y) - box[1]), text, font=face, fill=color)


def path(draw, points, fill, width=1):
    draw.line([(px(x), px(y)) for x, y in points], fill=fill, width=max(1, px(width)), joint='curve')


h, w = H * S, W * S
vertical = np.linspace(0, 1, h, dtype=np.float32)[:, None]
background = np.empty((h, w, 3), dtype=np.uint8)
for channel, (start, end) in enumerate([(8, 13), (20, 34), (34, 49)]):
    background[:, :, channel] = np.round(start + (end - start) * vertical).astype(np.uint8)
img = Image.fromarray(background)
del background
draw = ImageDraw.Draw(img)

ink = (234, 241, 231)
muted = (156, 180, 182)
quiet = (108, 142, 150)
colors = [(74, 176, 170), (84, 185, 173), (107, 194, 161), (131, 201, 144), (153, 207, 128), (173, 214, 113), (190, 220, 105), (205, 225, 112)]

text_at(draw, 64, 67, '全球风力发电量', font(56), ink)
text_at(draw, 67, 151, '二十年间全球风电大幅增长', font(25), muted)
text_at(draw, 67, 193, '而且越涨越快', font(25), muted)
text_at(draw, 69, 254, '太瓦时', font(19), quiet)

left = 64.0
right = 960.0
base_y = 1290.0
max_height = 960.0
segment_width = (right - left) / len(values)
base_px = px(base_y)
x_edges = [px(left + i * segment_width) for i in range(len(values) + 1)]
top_pixels = [base_px - round(px(max_height) * v / max(values)) for v in values]

for k in range(3):
    points = []
    for j in range(181):
        t = j / 180
        x = 66 + 424 * t
        y = 482 + 41 * k - 37 * t + 8 * math.sin(t * math.pi * 2 + k * 0.5)
        points.append((x, y))
    path(draw, points, (29 + k * 2, 65 + k * 3, 75 + k * 3), 1.1)

items = []
for i, (label, value) in enumerate(zip(labels, values)):
    x0, x1 = x_edges[i], x_edges[i + 1]
    top = top_pixels[i]
    draw.rectangle((x0, top, x1 - 1, base_px - 1), fill=colors[i])
    if i > 0:
        seam_width = px(0.75)
        draw.rectangle((x0, top, x0 + seam_width - 1, base_px - 1), fill=(38, 91, 88))
    items.append({
        'label': label,
        'value': int(value),
        'encoding': 'height',
        'measure': (base_px - top) / S,
        'description': '从该年份所属连续阶地的水平顶边 y=' + str(top / S) + ' 到共同底边 y=' + str(base_px / S) + ' 的垂直距离；该段横向范围为 x=' + str(x0 / S) + ' 至 x=' + str(x1 / S) + '，坐标及高度单位均为成品像素。'
    })

for i, (label, value) in enumerate(zip(labels, values)):
    cx = (x_edges[i] + x_edges[i + 1]) / (2 * S)
    top_y = top_pixels[i] / S
    text_at(draw, cx, top_y - 91, label, font(21), muted, 'center')
    text_at(draw, cx, top_y - 56, str(int(value)), font(28), ink, 'center')
    path(draw, [(cx, top_y - 16), (cx, top_y - 3)], colors[i], 1)

source = '数据：Ember、Energy Institute (2026) / Our World in Data'
source_font = font(17)
while draw.textbbox((0, 0), source, font=source_font)[2] > px(896):
    source_font = ImageFont.truetype(FONT, source_font.size - 1)
text_at(draw, 64, 1431, source, source_font, muted)

img = img.resize((W, H), Image.Resampling.LANCZOS).convert('RGB')
img.save(OUT / 'render.png')
with open(OUT / 'geometry.json', 'w', encoding='utf-8') as f:
    json.dump({'items': items}, f, ensure_ascii=False, indent=2)
