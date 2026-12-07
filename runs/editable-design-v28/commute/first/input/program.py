import base64
import html
import io
import json
import math
from pathlib import Path

from PIL import Image, ImageFont

INPUT = Path('/input')
OUTPUT = Path('/output')
OUTPUT.mkdir(parents=True, exist_ok=True)
brief = json.loads((INPUT / 'brief.json').read_text(encoding='utf-8'))
labels = [str(v) for v in brief['labels']]
values = [int(v) for v in brief['values']]
if len(labels) != 2 or len(values) != 2:
    raise ValueError('This composition requires exactly two categories.')
if any(v < 0 or v > 9 for v in values):
    raise ValueError('Values must be integers from zero through nine.')

def esc(value):
    return html.escape(str(value), quote=True)

font_paths = [
    '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-BoldOblique.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf',
    '/usr/share/fonts/truetype/liberation2/LiberationSans-BoldItalic.ttf',
]
font_path = next((p for p in font_paths if Path(p).exists()), None)
font_css = ''
if font_path:
    font_data = base64.b64encode(Path(font_path).read_bytes()).decode('ascii')
    font_css = "@font-face{font-family:CommuteDisplay;src:url(data:font/ttf;base64," + font_data + ") format('truetype');font-weight:700;font-style:italic;}"

def fit_font(text, max_size, max_width):
    if not font_path:
        return min(max_size, max_width / max(1, len(text) * 0.65))
    size = max_size
    while size > 10:
        font = ImageFont.truetype(font_path, int(size))
        box = font.getbbox(str(text))
        if box[2] - box[0] <= max_width:
            break
        size -= 1
    return size

def prepare_asset(path):
    image = Image.open(path).convert('RGBA')
    pixels = []
    for r, g, b, a in image.getdata():
        # Remove green screens, including the green contribution in edge pixels.
        # Preserve the complete image dimensions and all vehicle geometry.
        excess = g - max(r, b)
        if g > 150 and excess > 90:
            alpha_factor = max(0.0, min(1.0, 1.0 - excess / 255.0))
            if excess > 175:
                alpha_factor = 0.0
            if alpha_factor > 0:
                g = min(g, max(r, b))
            a = round(a * alpha_factor)
        elif g > 90 and excess > 30:
            alpha_factor = max(0.0, 1.0 - excess / 255.0)
            g = min(g, max(r, b))
            a = round(a * alpha_factor)
        pixels.append((r, g, b, a))
    image.putdata(pixels)
    stream = io.BytesIO()
    image.save(stream, format='PNG')
    return {
        'url': 'data:image/png;base64,' + base64.b64encode(stream.getvalue()).decode('ascii'),
        'width': image.width,
        'height': image.height,
    }

assets = [prepare_asset(INPUT / 'asset0.png'), prepare_asset(INPUT / 'asset1.png')]
layers = []
layout = []

def text_layer(layer_id, label, text, x, y, w, h, classes='', extra=''):
    layers.append(
        f'<div class="text {classes}" contenteditable="true" spellcheck="false" '
        f'data-layer-type="text" data-layer-id="{esc(layer_id)}" '
        f'data-layer-label="{esc(label)}" '
        f'style="left:{x:.2f}px;top:{y:.2f}px;width:{w:.2f}px;height:{h:.2f}px;{extra}">{esc(text)}</div>'
    )
    layout.append({'id': layer_id, 'type': 'text', 'text': str(text), 'x': x, 'y': y, 'width': w, 'height': h})

def shape(layer_id, label, classes, style=''):
    layers.append(f'<div aria-hidden="true" class="shape {classes}" data-layer-type="shape" data-layer-id="{esc(layer_id)}" data-layer-label="{esc(label)}" style="{style}"></div>')

shape('corner-blue-left', 'Upper left cobalt paper wedge', 'corner-blue-left')
shape('corner-coral-left', 'Upper left coral paper wedge', 'corner-coral-left')
shape('corner-blue-right', 'Upper right cobalt paper wedge', 'corner-blue-right')
shape('headline-paper', 'Angled ivory headline paper', 'headline-paper')
shape('headline-underline', 'Coral headline underline', 'headline-underline')

# The complete title is one editable native text layer. A child span supplies
# the first word's coral color without changing the actual title wording.
title = str(brief['title'])
title_size = fit_font(title, 102, 884)
parts = title.split(' ', 1)
first = esc(parts[0])
rest = (' ' + esc(parts[1])) if len(parts) == 2 else ''
layers.append(
    '<div class="text title" contenteditable="true" spellcheck="false" '
    'data-layer-type="text" data-layer-id="title" data-layer-label="Infographic title" '
    f'style="left:56px;top:38px;width:912px;height:126px;font-size:{title_size}px;">'
    f'<span style="color:var(--coral)">{first}</span>{rest}</div>'
)
layout.append({'id': 'title', 'type': 'text', 'text': title, 'x': 56, 'y': 38, 'width': 912, 'height': 126})
for i, (x, y, angle) in enumerate([(937, 31, 30), (956, 62, 64), (959, 97, 100)]):
    shape(f'title-ray-{i}', 'Coral headline emphasis ray', 'ray', f'left:{x}px;top:{y}px;transform:rotate({angle}deg);')

subtitle = str(brief.get('subtitle', ''))
text_layer('subtitle', 'Scenario subtitle', subtitle, 76, 177, 872, 35, 'subtitle', f'font-size:{fit_font(subtitle, 25, 865)}px;')
shape('legend-ribbon', 'Cobalt notched legend ribbon', 'legend-ribbon')
legend = str(brief.get('legend', ''))
text_layer('legend', 'Icon unit legend', legend, 264, 233, 496, 46, 'legend', f'font-size:{fit_font(legend, 30, 480)}px;')
for side, x in [('left', 227), ('right', 787)]:
    for j, dy in enumerate([-17, 0, 17]):
        angle = (-24 + j * 24) if side == 'right' else (204 - j * 24)
        shape(f'legend-ray-{side}-{j}', 'Coral legend emphasis ray', 'small-ray', f'left:{x}px;top:{252 + dy}px;transform:rotate({angle}deg);')

# Reserve a fixed frame for the information and divide its vertical space
# according to the actual number of rows in each category.
column_limits = [4, 3]
row_counts = [max(1, math.ceil(n / c)) for n, c in zip(values, column_limits)]
row_weights = [125, 115]
content_top = 326.0
content_bottom = 946.0
header_h = 61.0
header_gap = 13.0
section_gap = 24.0
row_gap = 10.0
fixed = 2 * (header_h + header_gap) + section_gap + sum((r - 1) * row_gap for r in row_counts)
remaining = content_bottom - content_top - fixed
weight_sum = sum(r * w for r, w in zip(row_counts, row_weights))
row_heights = [remaining * w / weight_sum for w in row_weights]
y = content_top
unit = str(brief.get('unit', 'units'))

for category_index, (label, total, asset) in enumerate(zip(labels, values, assets)):
    prefix = f'category-{category_index}'
    label_size = fit_font(label, 45, 257)
    shape(prefix + '-value-paper', label + ' ivory total tab', 'value-paper', f'left:285px;top:{y + 1:.2f}px;width:253px;height:60px;')
    shape(prefix + '-label-paper', label + ' coral category tab', 'label-paper', f'left:30px;top:{y:.2f}px;width:294px;height:61px;')
    text_layer(prefix + '-label', label + ' category label', label, 53, y + 2, 253, 57, 'category-label', f'font-size:{label_size}px;')
    text_layer(prefix + '-total', label + ' numeric total', total, 326, y - 1, 78, 62, 'total')
    text_layer(prefix + '-unit', label + ' unit label', unit, 408, y + 17, 110, 37, 'unit', f'font-size:{fit_font(unit, 26, 108)}px;')
    image_top = y + header_h + header_gap
    rows = row_counts[category_index]
    rh = row_heights[category_index]
    base, extra = divmod(total, rows)
    distribution = [base + (1 if r < extra else 0) for r in range(rows)]
    max_columns = max(distribution) if total else 1
    region_width = 948.0
    cell_width = region_width / max_columns
    max_width = min(218 if category_index == 0 else 291, cell_width - 18)
    max_height = min(137 if category_index == 0 else 132, rh - 4)
    scale = min(max_width / asset['width'], max_height / asset['height'])
    iw = asset['width'] * scale
    ih = asset['height'] * scale
    instance = 0
    for row, count in enumerate(distribution):
        group_width = count * cell_width
        start_x = (1024 - group_width) / 2
        for col in range(count):
            instance += 1
            x = start_x + col * cell_width + (cell_width - iw) / 2
            iy = image_top + row * (rh + row_gap) + (rh - ih) / 2
            layer_id = f'{prefix}-vehicle-{instance}'
            layer_label = f'{label} — unit {instance} of {total}'
            layers.append(
                f'<img class="vehicle" src="{asset["url"]}" alt="{esc(label)}" '
                f'data-category="{esc(label)}" data-layer-type="image" '
                f'data-layer-id="{layer_id}" data-layer-label="{esc(layer_label)}" '
                f'draggable="false" style="left:{x:.3f}px;top:{iy:.3f}px;width:{iw:.3f}px;height:{ih:.3f}px;">'
            )
            layout.append({'id': layer_id, 'type': 'image', 'category': label, 'x': x, 'y': iy, 'width': iw, 'height': ih})
    y = image_top + rows * rh + (rows - 1) * row_gap + section_gap

shape('bottom-coral-paper', 'Broad coral lower paper strip', 'bottom-coral-paper')
shape('bottom-blue-paper', 'Broad cobalt lower paper strip', 'bottom-blue-paper')

css = r'''
:root{--ivory:#FFF5DF;--coral:#F65340;--blue:#06479E;}
*{box-sizing:border-box;}
html,body{margin:0;padding:0;}
body{background:#e9e1d0;font-family:'DejaVu Sans','Liberation Sans',sans-serif;}
.canvas{width:1024px;height:1024px;position:relative;overflow:hidden;background:var(--ivory);isolation:isolate;}
.canvas:before{content:'';position:absolute;inset:0;pointer-events:none;z-index:0;opacity:.32;background-image:repeating-linear-gradient(14deg,rgba(114,76,30,.035) 0px,rgba(114,76,30,.035) 1px,transparent 1px,transparent 4px),repeating-linear-gradient(103deg,rgba(255,255,255,.3) 0px,rgba(255,255,255,.3) 1px,transparent 1px,transparent 5px),radial-gradient(ellipse at 42% 28%,#fffdf4 0%,transparent 73%);}
.shape{position:absolute;pointer-events:none;z-index:1;}
.text{position:absolute;z-index:3;color:var(--blue);margin:0;padding:0;white-space:nowrap;line-height:1.15;outline:none;}
.text:focus{outline:2px dashed rgba(6,71,158,.55);outline-offset:4px;}
.title,.category-label,.total,.legend,.unit{font-family:CommuteDisplay,'DejaVu Sans','Liberation Sans',sans-serif;font-weight:700;font-style:italic;}
.title{text-align:center;letter-spacing:-5px;line-height:1.13;transform:rotate(-1.8deg);transform-origin:50% 50%;}
.subtitle{text-align:center;font-weight:600;font-style:italic;line-height:1.4;}
.legend{text-align:center;color:var(--ivory);line-height:1.4;}
.category-label{color:var(--ivory);line-height:1.25;letter-spacing:-1.5px;}
.total{font-size:59px;line-height:1.07;text-align:center;letter-spacing:-3px;}
.unit{line-height:1.2;}
.vehicle{position:absolute;z-index:2;object-fit:contain;display:block;}
.corner-blue-left{left:-30px;top:-28px;width:268px;height:115px;background:var(--blue);clip-path:polygon(0 0,100% 0,0 100%);filter:drop-shadow(2px 5px 2px #583f2520);}
.corner-coral-left{left:-30px;top:0;width:381px;height:199px;background:var(--coral);clip-path:polygon(0 0,100% 0,0 100%);z-index:0;}
.corner-blue-right{right:-4px;top:92px;width:146px;height:110px;background:var(--blue);clip-path:polygon(100% 0,100% 100%,0 49%);}
.headline-paper{left:39px;top:20px;width:945px;height:143px;background:#fff6e3;clip-path:polygon(3% 6%,100% 0,97% 90%,0 100%);filter:drop-shadow(2px 5px 3px #71523630);}
.headline-underline{left:92px;top:151px;width:776px;height:11px;background:var(--coral);transform:rotate(-1.8deg);clip-path:polygon(0 0,100% 15%,99% 100%,1% 75%);}
.ray{width:13px;height:32px;background:var(--coral);clip-path:polygon(15% 0,100% 0,70% 100%,35% 100%);}
.legend-ribbon{left:253px;top:226px;width:518px;height:61px;background:var(--blue);clip-path:polygon(0 0,100% 0,96.5% 50%,100% 100%,0 100%,3.5% 50%);filter:drop-shadow(1px 3px 1px #3a34201c);transform:rotate(-.7deg);}
.small-ray{width:24px;height:9px;background:var(--coral);clip-path:polygon(0 30%,100% 0,100% 100%,0 65%);}
.label-paper{background:var(--coral);clip-path:polygon(6% 0,100% 0,93% 100%,0 100%);filter:drop-shadow(1px 4px 2px #493a2426);}
.value-paper{background:#fff8e8;clip-path:polygon(0 0,100% 0,92% 100%,0 100%);filter:drop-shadow(2px 4px 2px #493a242b);}
.bottom-coral-paper{left:0;top:961px;width:1024px;height:64px;background:var(--coral);clip-path:polygon(0 47%,8% 54%,18% 75%,29% 59%,41% 24%,52% 30%,64% 60%,75% 65%,88% 29%,100% 0,100% 100%,0 100%);}
.bottom-blue-paper{left:0;top:962px;width:1024px;height:62px;background:var(--blue);clip-path:polygon(0 0,10% 8%,22% 43%,36% 100%,71% 100%,87% 82%,100% 35%,100% 100%,0 100%);}
'''

page = '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=1024">\n<title>' + esc(title) + '</title>\n<style>' + font_css + css + '</style>\n</head>\n<body>\n<main class="canvas" data-canvas-width="1024" data-canvas-height="1024" style="width:1024px;height:1024px;position:relative;" aria-label="' + esc(title) + '">\n' + '\n'.join(layers) + '\n</main>\n</body>\n</html>\n'
(OUTPUT / 'index.html').write_text(page, encoding='utf-8')
(OUTPUT / 'layout.json').write_text(json.dumps({'width': 1024, 'height': 1024, 'layers': layout}, ensure_ascii=False, indent=2), encoding='utf-8')
