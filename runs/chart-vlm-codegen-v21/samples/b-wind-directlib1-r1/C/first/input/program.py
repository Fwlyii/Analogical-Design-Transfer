import json
import math
import random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

random.seed(2403)
rng = np.random.default_rng(2403)
OUT = Path('/output')
OUT.mkdir(parents=True, exist_ok=True)
FONT = '/fonts/NotoSansCJKsc-Regular.otf'
W, H, S = 1024, 1536, 2
YEARS = ['2003', '2006', '2009', '2012', '2015', '2018', '2021', '2024']
VALUES = [63, 133, 276, 529, 830, 1268, 1857, 2510]
brief_path = Path('/input/brief.json')
if brief_path.exists():
    with brief_path.open('r', encoding='utf-8') as f:
        brief = json.load(f)
    def check_series(node):
        if isinstance(node, dict):
            labels = node.get('labels')
            values = node.get('values')
            if isinstance(labels, list) and isinstance(values, list):
                if [str(v) for v in labels] == YEARS and len(values) == len(VALUES):
                    if any(float(a) != float(b) for a, b in zip(values, VALUES)):
                        raise ValueError('输入数据与题目指定的权威数据不一致')
            for child in node.values():
                check_series(child)
        elif isinstance(node, list):
            for child in node:
                check_series(child)
    check_series(brief)

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
t = np.clip(yy / 1320.0, 0.0, 1.0)[..., None]
top = np.array([212, 232, 233], dtype=np.float32)
bottom = np.array([244, 238, 214], dtype=np.float32)
bg = top[None, None, :] * (1.0 - t) + bottom[None, None, :] * t
cool = np.exp(-((xx - 990.0) / 750.0) ** 2 - ((yy - 300.0) / 850.0) ** 2)[..., None]
bg = bg * (1.0 - 0.29 * cool) + np.array([112, 172, 185], dtype=np.float32) * 0.29 * cool
warm = np.exp(-((xx - 110.0) / 470.0) ** 2 - ((yy - 1010.0) / 370.0) ** 2)[..., None]
bg = bg * (1.0 - 0.48 * warm) + np.array([255, 239, 205], dtype=np.float32) * 0.48 * warm
noise = rng.normal(0.0, 0.48, (H, W, 1)).astype(np.float32)
bg = np.clip(bg + noise, 0, 255).astype(np.uint8)
image = Image.fromarray(bg, 'RGB').resize((W*S, H*S), Image.Resampling.BICUBIC)
draw = ImageDraw.Draw(image)

def font(size):
    return ImageFont.truetype(FONT, round(size*S))

def text_at(x, y, text, size, color, anchor='lt'):
    draw.text((round(x*S), round(y*S)), text, font=font(size), fill=color, anchor=anchor)

def line(points, fill, width=1):
    draw.line([(round(x*S), round(y*S)) for x, y in points], fill=fill, width=max(1, round(width*S)))

ink = (7, 57, 65)
muted = (56, 85, 87)
text_at(64, 64, '全球风电', 78, ink)
text_at(64, 166, '二十年，风起更劲', 51, ink)
line([(66, 259), (110, 259)], (88, 131, 101), 3)
text_at(64, 288, '全球风力发电量', 27, ink)
text_at(64, 332, '二十年间大幅增长，而且越涨越快。', 22, muted)
text_at(64, 378, '单位：太瓦时', 18, muted)

wind_layer = Image.new('RGBA', image.size, (0, 0, 0, 0))
wd = ImageDraw.Draw(wind_layer)
for k in range(3):
    pts = []
    for u in np.linspace(0.0, 1.0, 220):
        x = 64 + 540*u
        y = 566 + k*16 - 36*math.sin(u*math.pi) + 13*math.sin(u*2*math.pi)
        pts.append((round(x*S), round(y*S)))
    wd.line(pts, fill=(255, 251, 230, 115-k*28), width=max(1, round((1.8-k*0.3)*S)))
image = Image.alpha_composite(image.convert('RGBA'), wind_layer).convert('RGB')
draw = ImageDraw.Draw(image)

left, right, baseline = 64.0, 960.0, 1232.0
max_height = 850.0
cell = (right-left)/len(VALUES)
heights = [max_height*float(v)/float(max(VALUES)) for v in VALUES]
endpoints = [(left+(i+1)*cell, baseline-heights[i]) for i in range(len(VALUES))]
palette = [(166, 185, 115), (143, 176, 111), (114, 166, 113), (83, 154, 119), (55, 142, 126), (33, 128, 132), (17, 109, 122), (5, 85, 103)]
items = []
for i, (year, value) in enumerate(zip(YEARS, VALUES)):
    x0 = left+i*cell
    x1, y1 = endpoints[i]
    y0 = baseline-heights[0] if i == 0 else endpoints[i-1][1]
    polygon = [(x0, baseline), (x0, y0), (x1, y1), (x1, baseline)]
    mask = Image.new('L', image.size, 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(round(x*S), round(y*S)) for x, y in polygon], fill=255)
    c = np.array(palette[i], dtype=np.float32)
    vertical = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    tint = c[None, None, :] + (1.0-vertical)*np.array([6.0, 9.0, 8.0], dtype=np.float32)[None, None, :]
    tint = np.broadcast_to(tint, (H, W, 3)).copy()
    tint += rng.normal(0.0, 0.32, (H, W, 1)).astype(np.float32)
    layer = Image.fromarray(np.clip(tint, 0, 255).astype(np.uint8), 'RGB').resize(image.size, Image.Resampling.BICUBIC)
    image.paste(layer, (0, 0), mask)
    items.append({'label': year, 'value': value, 'encoding': 'height', 'measure': float(baseline-y1), 'description': '从左向右第' + str(i+1) + '个着色截面。测量该截面右端上轮廓至共同水平底边的垂直高度；右端横坐标为' + format(x1, '.3f') + '像素，轮廓纵坐标为' + format(y1, '.6f') + '像素，底边纵坐标为' + format(baseline, '.3f') + '像素。坐标均以最终图像左上角为原点，单位为像素。'})

draw = ImageDraw.Draw(image)
for i in range(1, len(VALUES)):
    x = left+i*cell
    top_y = endpoints[i-1][1]
    line([(x, top_y+1.5), (x, baseline-0.8)], (188, 216, 187), 0.65)
outline = [(left, baseline-heights[0])] + endpoints
line(outline, (251, 249, 226), 2.4)

for i, (year, value) in enumerate(zip(YEARS, VALUES)):
    cx = left+(i+0.5)*cell
    text_at(cx, 1260, year, 21, muted, 'mt')
    text_at(cx, 1298, str(value), 30, ink, 'mt')

text_at(64, 1384, '风的力量，正在改变能源的地形。', 22, ink)
line([(64, 1442), (960, 1442)], (155, 175, 166), 0.8)
text_at(64, 1464, '数据：Ember、Energy Institute (2026) / Our World in Data', 17, muted)

image = image.resize((W, H), Image.Resampling.LANCZOS).convert('RGB')
image.save(OUT/'render.png')
with (OUT/'geometry.json').open('w', encoding='utf-8') as f:
    json.dump({'items': items}, f, ensure_ascii=False, indent=2)
