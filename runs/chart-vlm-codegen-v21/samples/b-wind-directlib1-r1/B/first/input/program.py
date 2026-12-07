from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
import math
import random
import json
from pathlib import Path

random.seed(17)
S = 3
W, H = 1024, 1536
w, h = W * S, H * S
out_dir = Path('/output')
out_dir.mkdir(parents=True, exist_ok=True)
font_path = '/fonts/NotoSansCJKsc-Regular.otf'

def font(size):
    return ImageFont.truetype(font_path, int(size * S))

def sc(v):
    return int(round(v * S))

def line_points(points):
    return [(sc(x), sc(y)) for x, y in points]

def text_center(draw, xy, text, fnt, fill):
    box = draw.textbbox((0, 0), text, font=fnt)
    tw = box[2] - box[0]
    th = box[3] - box[1]
    draw.text((sc(xy[0]) - tw // 2, sc(xy[1]) - th // 2 - box[1]), text, font=fnt, fill=fill)

def rounded_box(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(tuple(sc(v) for v in box), radius=sc(radius), fill=fill, outline=outline, width=sc(width) if outline else 1)

labels = ['2003', '2006', '2009', '2012', '2015', '2018', '2021', '2024']
values = [63.0, 133.0, 276.0, 529.0, 830.0, 1268.0, 1857.0, 2510.0]
max_value = max(values)

arr = np.zeros((h, w, 3), dtype=np.uint8)
for yy in range(h):
    t = yy / max(1, h - 1)
    r = int(8 + 7 * t)
    g = int(18 + 17 * t)
    b = int(34 + 27 * t)
    arr[yy, :, :] = (r, g, b)
img = Image.fromarray(arr, 'RGB')
draw = ImageDraw.Draw(img)

ink = (232, 241, 231)
muted = (151, 171, 174)
soft = (104, 129, 137)
cyan = (74, 186, 181)
lime = (177, 215, 113)
deep = (14, 51, 62)
edge = (205, 232, 191)

for i in range(9):
    x0 = 42 + i * 118
    y0 = 285 + int(14 * math.sin(i * 1.2))
    pts = []
    for j in range(90):
        x = x0 + j * 11
        y = y0 + 10 * math.sin(j / 13 + i * 0.8) + 3 * math.sin(j / 5.5)
        pts.append((x, y))
    draw.line(line_points(pts), fill=(34, 76, 87), width=sc(2))

for i in range(5):
    pts = []
    for j in range(120):
        x = 35 + j * 8
        y = 520 + i * 35 + 13 * math.sin(j / 18 + i * 0.9) + 4 * math.sin(j / 7)
        pts.append((x, y))
    draw.line(line_points(pts), fill=(24, 66, 77), width=sc(2))

text_center(draw, (512, 82), '全球风力发电量', font(55), ink)
text_center(draw, (512, 153), '二十年间全球风电大幅增长，而且越涨越快', font(25), muted)
draw.line(line_points([(90, 214), (934, 214)]), fill=(63, 104, 108), width=sc(1))
text_center(draw, (512, 247), '太瓦时', font(17), soft)

base_y = 1265.0
max_height = 570.0
left = 62.0
segment_w = 112.5
heights = [max_height * v / max_value for v in values]
tops = [base_y - z for z in heights]
colors = [(73, 171, 167), (82, 185, 177), (111, 195, 157), (136, 204, 133), (157, 211, 117), (176, 216, 105), (188, 220, 99), (200, 224, 103)]

for i in range(8):
    x0 = left + i * segment_w
    x1 = x0 + segment_w + (1 if i < 7 else 0)
    skew = 7 if i % 2 == 0 else -5
    top = tops[i]
    poly = [(sc(x0), sc(base_y)), (sc(x0), sc(top + 5)), (sc(x0 + skew), sc(top)), (sc(x1), sc(top)), (sc(x1), sc(base_y))]
    draw.polygon(poly, fill=colors[i])
    draw.line(poly + [poly[0]], fill=(218, 239, 196), width=sc(2))
    if i > 0:
        x = x0
        draw.line(line_points([(x, top + 5), (x, base_y)]), fill=(18, 66, 71), width=sc(2))

for i in range(8):
    x0 = left + i * segment_w
    x1 = x0 + segment_w
    top = tops[i]
    cx = (x0 + x1) / 2
    label_y = 348 if i % 2 == 0 else 405
    box_w = 96
    box_h = 67
    rounded_box(draw, (cx - box_w / 2, label_y - box_h / 2, cx + box_w / 2, label_y + box_h / 2), 9, (15, 43, 52), (66, 113, 116), 1)
    draw.ellipse((sc(cx - 37), sc(label_y - 9), sc(cx - 27), sc(label_y + 1)), fill=colors[i])
    text_center(draw, (cx + 8, label_y - 16), labels[i], font(20), ink)
    text_center(draw, (cx + 8, label_y + 14), str(int(values[i])), font(19), colors[i])
    anchor_x = cx
    anchor_y = top + 2
    elbow_y = label_y + box_h / 2 + 13 if label_y < 380 else label_y - box_h / 2 - 13
    draw.line(line_points([(cx, label_y + box_h / 2 if label_y < 380 else label_y - box_h / 2), (cx, elbow_y), (anchor_x, anchor_y)]), fill=(105, 157, 154), width=sc(1))
    draw.ellipse((sc(anchor_x - 3), sc(anchor_y - 3), sc(anchor_x + 3), sc(anchor_y + 3)), fill=edge)

for i in range(7):
    x = left + (i + 1) * segment_w
    draw.line(line_points([(x, base_y - 4), (x, base_y + 13)]), fill=(15, 56, 65), width=sc(2))

draw.line(line_points([(63, base_y), (961, base_y)]), fill=(14, 51, 62), width=sc(3))

for i in range(3):
    pts = []
    for j in range(150):
        x = 90 + j * 6
        y = 1340 + i * 29 + 9 * math.sin(j / 17 + i) + 3 * math.sin(j / 6)
        pts.append((x, y))
    draw.line(line_points(pts), fill=(24, 68, 77), width=sc(2))

text_center(draw, (512, 1430), '数据：Ember、Energy Institute (2026) / Our World in Data', font(17), muted)
text_center(draw, (512, 1470), '全球风力发电量 · 时间序列', font(16), soft)

img = img.resize((W, H), Image.Resampling.LANCZOS).convert('RGB')
img.save(out_dir / 'render.png')

items = []
for i, label in enumerate(labels):
    items.append({
        'label': label,
        'value': values[i],
        'encoding': 'height',
        'measure': round(heights[i], 3),
        'description': f'主体剖面第{i + 1}段的实际垂直高度：从共享基准面 y={base_y:.1f} 到该段顶部 y={tops[i]:.1f}，单位为超采样前像素'
    })
geometry = {'items': items}
with open(out_dir / 'geometry.json', 'w', encoding='utf-8') as f:
    json.dump(geometry, f, ensure_ascii=False, indent=2)