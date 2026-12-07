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
FONT_PATH = '/fonts/NotoSansCJKsc-Regular.otf'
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
                if [str(v) for v in labels] == YEARS:
                    if len(values) != len(VALUES) or any(float(a) != float(b) for a, b in zip(values, VALUES)):
                        raise ValueError('输入数据与指定的权威数据不一致')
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
bg += rng.normal(0.0, 0.48, (H, W, 1)).astype(np.float32)
image = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).resize((W*S, H*S), Image.Resampling.BICUBIC)
draw = ImageDraw.Draw(image)
font_cache = {}

def font(size):
    key = round(size*S)
    if key not in font_cache:
        font_cache[key] = ImageFont.truetype(FONT_PATH, key)
    return font_cache[key]

def text_at(x, y, text, size, color, anchor='lt'):
    draw.text((round(x*S), round(y*S)), text, font=font(size), fill=color, anchor=anchor)

def line(points, color, width=1):
    draw.line([(round(x*S), round(y*S)) for x, y in points], fill=color, width=max(1, round(width*S)))

ink = (7, 57, 65)
muted = (56, 85, 87)
text_at(64, 64, '全球风电', 78, ink)
text_at(64, 166, '二十年，风起更劲', 51, ink)
line([(66, 259), (110, 259)], (88, 131, 101), 3)
text_at(64, 288, '全球风力发电量', 27, ink)
text_at(64, 332, '二十年间大幅增长，而且越涨越快。', 22, muted)
text_at(64, 378, '单位：太瓦时', 18, muted)
text_at(64, 412, '每段右端高度，对应该年发电量', 17, muted)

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

left, right, baseline = 64.0, 960.0, 1232.0
max_height = 850.0
cell = (right-left)/len(VALUES)
heights = [max_height*value/max(VALUES) for value in VALUES]
endpoints = [(left+(i+1)*cell, baseline-heights[i]) for i in range(len(VALUES))]
palette = [(166,185,115), (143,176,111), (114,166,113), (83,154,119), (55,142,126), (33,128,132), (17,109,122), (5,85,103)]
items = []
body_mask = Image.new('L', image.size, 0)
body_draw = ImageDraw.Draw(body_mask)
vertical = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
for i, (year, value) in enumerate(zip(YEARS, VALUES)):
    x0 = left+i*cell
    x1, y1 = endpoints[i]
    y0 = baseline-heights[0] if i == 0 else endpoints[i-1][1]
    polygon = [(x0, baseline), (x0, y0), (x1, y1), (x1, baseline)]
    scaled_polygon = [(x*S, y*S) for x, y in polygon]
    mask = Image.new('L', image.size, 0)
    ImageDraw.Draw(mask).polygon(scaled_polygon, fill=255)
    body_draw.polygon(scaled_polygon, fill=255)
    color = np.array(palette[i], dtype=np.float32)
    tint = color[None, None, :] + (1.0-vertical)*np.array([6.0,9.0,8.0], dtype=np.float32)[None, None, :]
    tint = np.broadcast_to(tint, (H, W, 3)).copy()
    tint += rng.normal(0.0, 0.32, (H, W, 1)).astype(np.float32)
    layer = Image.fromarray(np.clip(tint, 0, 255).astype(np.uint8)).resize(image.size, Image.Resampling.BICUBIC)
    image.paste(layer, (0, 0), mask)
    items.append({
        'label': year,
        'value': value,
        'encoding': 'height',
        'measure': float(polygon[3][1]-polygon[2][1]),
        'description': '从左向右第' + str(i+1) + '个着色截面，取其右端上轮廓到底边的垂直距离。右端横坐标为' + format(x1, '.3f') + '像素，上轮廓纵坐标为' + format(y1, '.6f') + '像素，共同底边纵坐标为' + format(baseline, '.3f') + '像素；坐标以最终图像左上角为原点。下方折线将该截面右端与对应年份关联。'
    })

contours = image.copy()
cd = ImageDraw.Draw(contours)
for i in range(1, len(VALUES)):
    x = left+i*cell
    top_y = endpoints[i-1][1]
    cd.line([(x*S, (top_y+1.5)*S), (x*S, (baseline-0.8)*S)], fill=(188,216,187), width=1)
outline = [(left, baseline-heights[0])] + endpoints
cd.line([(x*S, y*S) for x, y in outline], fill=(251,249,226), width=round(2.4*S))
image.paste(contours, (0, 0), body_mask)
draw = ImageDraw.Draw(image)

for i, (year, value) in enumerate(zip(YEARS, VALUES)):
    cx = left+(i+0.5)*cell
    end_x = endpoints[i][0]
    line([(end_x, baseline+5), (end_x, baseline+12), (cx, baseline+23)], (116,145,133), 0.8)
    text_at(cx, 1272, year, 21, muted, 'mt')
    text_at(cx, 1310, str(value), 30, ink, 'mt')

text_at(64, 1384, '风的力量，正在改变能源的地形。', 22, ink)
line([(64, 1442), (960, 1442)], (155,175,166), 0.8)
source = '数据：Ember、Energy Institute (2026) / Our World in Data'
source_size = 17
while draw.textbbox((0, 0), source, font=font(source_size))[2] > (right-left)*S:
    source_size -= 0.5
text_at(64, 1464, source, source_size, muted)

image = image.resize((W, H), Image.Resampling.LANCZOS).convert('RGB')
image.save(OUT/'render.png')
with (OUT/'geometry.json').open('w', encoding='utf-8') as f:
    json.dump({'items': items}, f, ensure_ascii=False, indent=2)
