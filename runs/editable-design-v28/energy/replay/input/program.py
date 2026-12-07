import base64
import html
import io
import json
import math
import os
from collections import deque
from pathlib import Path
from PIL import Image, ImageFont

INPUT = Path('/input')
OUTPUT = Path('/output')
OUTPUT.mkdir(parents=True, exist_ok=True)
brief = json.loads((INPUT / 'brief.json').read_text(encoding='utf-8'))
labels = [str(x) for x in brief['labels']]
values = [int(x) for x in brief['values']]
if len(labels) != 2 or len(values) != 2:
    raise ValueError('Exactly two categories are required.')
if any(x < 0 or x > 9 for x in values):
    raise ValueError('Values must be integers from zero through nine.')

def prepare_asset(path):
    image = Image.open(path).convert('RGBA')
    w, h = image.size
    pixels = list(image.getdata())
    green_count = sum(1 for r, g, b, a in pixels if a and g > 100 and g > r * 1.45 and g > b * 1.35)
    if green_count > w * h * 0.025:
        cleaned = []
        for r, g, b, a in pixels:
            excess = g - max(r, b)
            if g > 90 and excess > 35:
                # Recover edge coverage against a pure green screen.
                coverage = max(0.0, min(1.0, 1.0 - excess / 255.0))
                if excess > 170:
                    coverage = 0.0
                if coverage > 0:
                    r = min(255, round(r / coverage))
                    b = min(255, round(b / coverage))
                    g = min(255, max(0, round((g - 255 * (1 - coverage)) / coverage)))
                a = round(a * coverage)
            cleaned.append((r, g, b, a))
        image.putdata(cleaned)
    elif image.getextrema()[3][0] == 255:
        # Also support supplied assets with a flat neutral studio background.
        corners = [pixels[0], pixels[w - 1], pixels[(h - 1) * w], pixels[-1]]
        bg = tuple(sorted(p[c] for p in corners)[len(corners) // 2] for c in range(3))
        mask = bytearray(w * h)
        queue = deque()
        def add(index):
            if mask[index]:
                return
            p = pixels[index]
            if max(abs(p[c] - bg[c]) for c in range(3)) <= 18:
                mask[index] = 1
                queue.append(index)
        for x in range(w):
            add(x)
            add((h - 1) * w + x)
        for y in range(h):
            add(y * w)
            add(y * w + w - 1)
        while queue:
            i = queue.popleft()
            x, y = i % w, i // w
            if x:
                add(i - 1)
            if x + 1 < w:
                add(i + 1)
            if y:
                add(i - w)
            if y + 1 < h:
                add(i + w)
        image.putdata([(r, g, b, 0 if mask[i] else a) for i, (r, g, b, a) in enumerate(pixels)])
    bbox = image.getchannel('A').getbbox()
    if bbox is None:
        raise ValueError('An asset has no visible subject.')
    # Trim empty background only; preserve the entire subject and its proportions.
    image = image.crop(bbox)
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode('ascii'), image.width / image.height

assets = [prepare_asset(INPUT / ('asset%d.png' % i)) for i in range(2)]
font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
if not os.path.exists(font_path):
    font_path = '/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf'

def fitted_size(text, preferred, width):
    if not os.path.exists(font_path):
        return min(preferred, width / max(1, len(text) * 0.72))
    for size in range(int(preferred), 11, -1):
        font = ImageFont.truetype(font_path, size)
        box = font.getbbox(text)
        if box[2] - box[0] <= width:
            return size
    return 12

def esc(value):
    return html.escape(str(value), quote=True)

layers = []
manifest = []

def shape(identity, label, cls, x, y, w, h, extra=''):
    layers.append(f'<div class="{cls}" data-layer-type="shape" data-layer-id="{identity}" data-layer-label="{esc(label)}" style="left:{x:.2f}px;top:{y:.2f}px;width:{w:.2f}px;height:{h:.2f}px;{extra}"></div>')

def text(identity, label, value, x, y, w, h, size, cls='', extra=''):
    layers.append(f'<div class="text {cls}" contenteditable="true" spellcheck="false" data-layer-type="text" data-layer-id="{identity}" data-layer-label="{esc(label)}" style="left:{x:.2f}px;top:{y:.2f}px;width:{w:.2f}px;height:{h:.2f}px;font-size:{size:.2f}px;{extra}">{esc(value)}</div>')

shape('paper', 'Warm cream paper', 'paper', 0, 0, 1024, 1024)
title = str(brief.get('title', 'CLEAN ENERGY'))
subtitle = str(brief.get('subtitle', 'Synthetic scenario - not real statistics'))
legend = str(brief.get('legend', 'One icon = one unit'))
unit = str(brief.get('unit', 'units'))
text('title', 'Title', title, 40, 24, 944, 110, fitted_size(title, 91, 935), 'title')
shape('title-underline', 'Amber clay underline', 'underline', 166, 133, 692, 8)
text('subtitle', 'Subtitle', subtitle, 45, 153, 934, 44, fitted_size(subtitle, 29, 925), 'subtitle')
legend_width = min(700, max(390, len(legend) * 18 + 68))
shape('legend-plaque', 'Legend cream plaque', 'plaque legend-plaque', (1024 - legend_width) / 2, 204, legend_width, 54)
text('legend', 'Legend', legend, (1024 - legend_width) / 2 + 16, 205, legend_width - 32, 50, fitted_size(legend, 29, legend_width - 40), 'bold')

# Both sections share five column positions. Full rows are centered independently.
# Their vertical budgets adapt to both count and actual supplied asset proportions.
rows = [max(1, math.ceil(n / 5)) for n in values]
preferred_heights = []
for i in range(2):
    natural_height = min(218, 153 / assets[i][1])
    preferred_heights.append(rows[i] * natural_height + (rows[i] - 1) * 17 + 12)
# All image fields together have 528 pixels; the remaining space holds headers and gaps.
available = 528.0
weights = [max(80.0, p) for p in preferred_heights]
field_heights = [available * p / sum(weights) for p in weights]
header_y = 281.0
colors = ['#EFA522', '#6DA6CE']
for category in range(2):
    label = labels[category]
    count = values[category]
    accent = colors[category]
    prefix = f'category-{category}'
    shape(prefix + '-connector', label + ' connector', 'connector', 70, header_y + 35, 884, 4, f'background:{accent};')
    shape(prefix + '-label-plaque', label + ' label plaque', 'plaque category-plaque', 44, header_y, 252, 74, f'background-color:{accent};')
    shape(prefix + '-value-plaque', label + ' value plaque', 'plaque value-plaque', 774, header_y, 206, 74)
    text(prefix + '-label', label + ' category label', label, 57, header_y + 3, 226, 65, fitted_size(label, 47, 218), 'bold')
    text(prefix + '-total', label + ' numeric total', count, 788, header_y - 1, 78, 74, 64, 'number')
    text(prefix + '-unit', label + ' unit label', unit, 864, header_y + 19, 102, 42, fitted_size(unit, 28, 100), 'bold')
    field_y = header_y + 90
    field_height = field_heights[category]
    row_count = rows[category]
    row_gap = 16.0
    row_height = (field_height - row_gap * (row_count - 1)) / row_count
    uri, ratio = assets[category]
    image_height = min(row_height - 12, 218, 153 / ratio)
    image_width = image_height * ratio
    remaining = count
    index = 0
    for row in range(row_count):
        in_row = min(5, remaining)
        remaining -= in_row
        if in_row == 0:
            continue
        pitch = 184.0
        center_start = 512 - (in_row - 1) * pitch / 2
        top = field_y + row * (row_height + row_gap) + (row_height - image_height) / 2 - 3
        for column in range(in_row):
            index += 1
            center_x = center_start + column * pitch
            left = center_x - image_width / 2
            identity = prefix + '-image-' + str(index)
            shadow_width = min(67, image_width * 0.58)
            shape(prefix + '-shadow-' + str(index), label + ' ' + str(index) + ' contact shadow', 'contact-shadow', center_x - shadow_width / 2, top + image_height - 3, shadow_width, 9)
            layers.append(f'<img src="{uri}" alt="{esc(label)} — unit {index}" draggable="false" data-category="{esc(label)}" data-layer-type="image" data-layer-id="{identity}" data-layer-label="{esc(label)} {index}" style="left:{left:.2f}px;top:{top:.2f}px;width:{image_width:.2f}px;height:{image_height:.2f}px;">')
            manifest.append({'id': identity, 'category': label, 'unit': index, 'x': round(left, 2), 'y': round(top, 2), 'width': round(image_width, 2), 'height': round(image_height, 2)})
    header_y = field_y + field_height + 22

css = '''
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #fff1d9; }
.canvas { width:1024px; height:1024px; position:relative; overflow:hidden; isolation:isolate; color:#101c36; font-family:'DejaVu Serif','Liberation Serif',serif; }
.canvas > div, .canvas > img { position:absolute; }
.paper { background-color:#fff1d9; background-image:radial-gradient(ellipse at 22% 14%,rgba(255,255,255,.48),transparent 62%),radial-gradient(ellipse at 90% 92%,rgba(226,185,126,.13),transparent 65%),repeating-linear-gradient(19deg,rgba(114,80,37,.024) 0,rgba(114,80,37,.024) 1px,transparent 1px,transparent 4px),repeating-linear-gradient(106deg,rgba(255,255,255,.18) 0,rgba(255,255,255,.18) 1px,transparent 1px,transparent 5px); }
.text { display:flex; align-items:center; justify-content:center; white-space:nowrap; line-height:1.08; outline-offset:3px; }
.title { font-weight:700; letter-spacing:-3px; }
.bold, .number { font-weight:700; }
.number { font-style:italic; letter-spacing:-3px; }
.subtitle { font-style:italic; letter-spacing:-.5px; }
.underline { background:linear-gradient(180deg,#f6bd53,#e49a1c); border-radius:65% 40% 50% 35%; transform:rotate(-.35deg); box-shadow:0 2px 2px rgba(142,91,24,.12),inset 0 2px 1px rgba(255,240,189,.6); }
.plaque { border-radius:30px 32px 28px 31px; background-image:linear-gradient(175deg,rgba(255,255,255,.28),transparent 45%,rgba(153,95,26,.075)); box-shadow:inset 0 2px 3px rgba(255,255,255,.48),inset 0 -2px 3px rgba(141,98,41,.09),0 4px 5px rgba(112,77,36,.13),0 1px 1px rgba(112,77,36,.09); }
.legend-plaque, .value-plaque { background-color:#f4dfbe; }
.connector { border-radius:3px; opacity:.85; box-shadow:0 1px 0 rgba(255,255,255,.48); }
.contact-shadow { border-radius:50%; background:radial-gradient(ellipse,rgba(101,73,43,.19),rgba(101,73,43,.055) 49%,transparent 73%); }
img { display:block; object-fit:contain; }
'''
page = '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=1024"><title>' + esc(title) + '</title><style>' + css + '</style></head><body><main class="canvas" data-canvas-width="1024" data-canvas-height="1024" style="width:1024px;height:1024px;position:relative;" aria-label="' + esc(title) + '">' + '\n'.join(layers) + '</main></body></html>'
(OUTPUT / 'index.html').write_text(page, encoding='utf-8')
(OUTPUT / 'layout.json').write_text(json.dumps({'width': 1024, 'height': 1024, 'categories': [{'label': labels[i], 'value': values[i]} for i in range(2)], 'images': manifest}, ensure_ascii=False, indent=2), encoding='utf-8')
