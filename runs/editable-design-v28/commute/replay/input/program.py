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
labels = [str(x) for x in brief['labels']]
values = [int(x) for x in brief['values']]
if len(labels) != 2 or len(values) != 2:
    raise ValueError('The infographic requires exactly two categories.')
if any(x < 0 or x > 9 for x in values):
    raise ValueError('Category values must be integers from 0 through 9.')

def esc(value):
    return html.escape(str(value), quote=True)

font_candidates = [
    '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-BoldOblique.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf',
    '/usr/share/fonts/truetype/liberation2/LiberationSans-BoldItalic.ttf'
]
font_path = next((x for x in font_candidates if Path(x).exists()), None)
font_css = ''
if font_path:
    encoded_font = base64.b64encode(Path(font_path).read_bytes()).decode('ascii')
    font_css = "@font-face{font-family:CommuteDisplay;src:url(data:font/ttf;base64," + encoded_font + ") format('truetype');font-weight:700;font-style:italic;}"

def fit_font(value, maximum, width):
    value = str(value)
    if not font_path:
        return min(maximum, width / max(1, len(value) * .62))
    size = int(maximum)
    while size > 10:
        font = ImageFont.truetype(font_path, size)
        box = font.getbbox(value)
        if box[2] - box[0] <= width:
            return size
        size -= 1
    return size

def mask_asset(path):
    image = Image.open(path).convert('RGBA')
    output = []
    for r, g, b, a in image.getdata():
        dominance = g - max(r, b)
        if dominance > 35 and g > 90:
            alpha = max(0, min(255, int(255 - dominance * 1.45)))
            if dominance > 150:
                alpha = 0
            output.append((r, g, b, min(a, alpha)))
        else:
            output.append((r, g, b, a))
    image.putdata(output)
    stream = io.BytesIO()
    image.save(stream, format='PNG')
    return {'url': 'data:image/png;base64,' + base64.b64encode(stream.getvalue()).decode('ascii'), 'width': image.width, 'height': image.height}

assets = [mask_asset(INPUT / 'asset0.png'), mask_asset(INPUT / 'asset1.png')]
markup = []
layout = []

def shape(layer_id, label, classes, style=''):
    markup.append("<div aria-hidden='true' class='shape " + classes + "' data-layer-type='shape' data-layer-id='" + esc(layer_id) + "' data-layer-label='" + esc(label) + "' style='" + style + "'></div>")

def text_layer(layer_id, label, value, x, y, width, height, classes='', style=''):
    markup.append("<div class='text " + classes + "' contenteditable='true' spellcheck='false' data-layer-type='text' data-layer-id='" + esc(layer_id) + "' data-layer-label='" + esc(label) + "' style='left:" + f'{x:.2f}' + "px;top:" + f'{y:.2f}' + "px;width:" + f'{width:.2f}' + "px;height:" + f'{height:.2f}' + "px;" + style + "'>" + esc(value) + '</div>')
    layout.append({'id': layer_id, 'type': 'text', 'text': str(value), 'x': x, 'y': y, 'width': width, 'height': height})

shape('corner-blue-left', 'Upper left cobalt paper wedge', 'corner-blue-left')
shape('corner-coral-left', 'Upper left coral paper wedge', 'corner-coral-left')
shape('corner-blue-right', 'Upper right cobalt paper wedge', 'corner-blue-right')
shape('headline-paper', 'Angled ivory headline paper', 'headline-paper')
shape('headline-underline', 'Coral headline underline', 'headline-underline')

title = str(brief['title'])
parts = title.split(' ', 1)
title_html = "<span style='color:var(--coral)'>" + esc(parts[0]) + '</span>'
if len(parts) > 1:
    title_html += ' ' + esc(parts[1])
title_size = fit_font(title, 102, 884)
markup.append("<div class='text title' contenteditable='true' spellcheck='false' data-layer-type='text' data-layer-id='title' data-layer-label='Infographic title' style='left:56px;top:38px;width:912px;height:126px;font-size:" + str(title_size) + "px;'>" + title_html + '</div>')
layout.append({'id': 'title', 'type': 'text', 'text': title, 'x': 56, 'y': 38, 'width': 912, 'height': 126})
for i, values_ray in enumerate([(930, 30, 30), (948, 63, 64), (951, 98, 100)]):
    x, y, angle = values_ray
    shape('title-ray-' + str(i), 'Coral title emphasis ray', 'ray', 'left:' + str(x) + 'px;top:' + str(y) + 'px;transform:rotate(' + str(angle) + 'deg);')

subtitle = str(brief.get('subtitle', ''))
text_layer('subtitle', 'Scenario subtitle', subtitle, 76, 177, 872, 35, 'subtitle', 'font-size:' + str(fit_font(subtitle, 25, 865)) + 'px;')
shape('legend-ribbon', 'Cobalt notched legend ribbon', 'legend-ribbon')
legend = str(brief.get('legend', ''))
text_layer('legend', 'Icon unit legend', legend, 264, 233, 496, 46, 'legend', 'font-size:' + str(fit_font(legend, 30, 480)) + 'px;')
for side, x in [('left', 227), ('right', 787)]:
    for j, dy in enumerate((-17, 0, 17)):
        angle = (-24 + j * 24) if side == 'right' else (204 - j * 24)
        shape('legend-ray-' + side + '-' + str(j), 'Coral legend emphasis ray', 'small-ray', 'left:' + str(x) + 'px;top:' + str(252 + dy) + 'px;transform:rotate(' + str(angle) + 'deg);')

row_counts = [max(1, math.ceil(value / 4)) for value in values]
content_top = 326.0
content_bottom = 946.0
header_height = 61.0
header_gap = 13.0
section_gap = 24.0
row_gap = 10.0
row_weights = [125.0, 115.0]
fixed = 2 * (header_height + header_gap) + section_gap + sum((rows - 1) * row_gap for rows in row_counts)
remaining = content_bottom - content_top - fixed
weight_total = sum(rows * weight for rows, weight in zip(row_counts, row_weights))
row_heights = [remaining * weight / weight_total for weight in row_weights]
unit = str(brief.get('unit', 'units'))
y = content_top

for category_index, (label, total, asset) in enumerate(zip(labels, values, assets)):
    prefix = 'category-' + str(category_index)
    shape(prefix + '-value-paper', label + ' ivory total tab', 'value-paper', 'left:285px;top:' + f'{y + 1:.2f}' + 'px;width:253px;height:60px;')
    shape(prefix + '-label-paper', label + ' coral category tab', 'label-paper', 'left:30px;top:' + f'{y:.2f}' + 'px;width:294px;height:61px;')
    text_layer(prefix + '-label', label + ' category label', label, 53, y + 2, 253, 57, 'category-label', 'font-size:' + str(fit_font(label, 45, 257)) + 'px;')
    text_layer(prefix + '-total', label + ' numeric total', total, 326, y - 1, 78, 62, 'total')
    text_layer(prefix + '-unit', label + ' unit label', unit, 408, y + 17, 110, 37, 'unit', 'font-size:' + str(fit_font(unit, 26, 108)) + 'px;')
    rows = row_counts[category_index]
    row_height = row_heights[category_index]
    base, extra = divmod(total, rows)
    distribution = [base + (1 if index < extra else 0) for index in range(rows)]
    columns = max(distribution) if total else 1
    cell_width = 948.0 / columns
    max_width = min(218 if category_index == 0 else 291, cell_width - 18)
    max_height = min(137 if category_index == 0 else 132, row_height - 4)
    scale = min(max_width / asset['width'], max_height / asset['height'])
    image_width = asset['width'] * scale
    image_height = asset['height'] * scale
    image_top = y + header_height + header_gap
    instance = 0
    for row, count in enumerate(distribution):
        group_width = count * cell_width
        start_x = (1024.0 - group_width) / 2.0
        for column in range(count):
            instance += 1
            x = start_x + column * cell_width + (cell_width - image_width) / 2.0
            image_y = image_top + row * (row_height + row_gap) + (row_height - image_height) / 2.0
            layer_id = prefix + '-vehicle-' + str(instance)
            layer_label = label + ' unit ' + str(instance) + ' of ' + str(total)
            markup.append("<img class='vehicle' src='" + asset['url'] + "' alt='" + esc(label) + "' draggable='false' data-category='" + esc(label) + "' data-layer-type='image' data-layer-id='" + layer_id + "' data-layer-label='" + esc(layer_label) + "' style='left:" + f'{x:.3f}' + "px;top:" + f'{image_y:.3f}' + "px;width:" + f'{image_width:.3f}' + "px;height:" + f'{image_height:.3f}' + "px;'>")
            layout.append({'id': layer_id, 'type': 'image', 'category': label, 'x': x, 'y': image_y, 'width': image_width, 'height': image_height})
    y = image_top + rows * row_height + (rows - 1) * row_gap + section_gap

shape('bottom-coral-paper', 'Broad coral lower paper strip', 'bottom-coral-paper')
shape('bottom-blue-paper', 'Broad cobalt lower paper strip', 'bottom-blue-paper')

css = '''
:root{--ivory:#FFF5DF;--coral:#F65340;--blue:#06479E}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:#e9e1d0;font-family:'DejaVu Sans','Liberation Sans',sans-serif}
.canvas{width:1024px;height:1024px;position:relative;overflow:hidden;background:var(--ivory);isolation:isolate}
.canvas:before{content:'';position:absolute;inset:0;pointer-events:none;z-index:0;opacity:.32;background-image:repeating-linear-gradient(14deg,rgba(114,76,30,.035) 0 1px,transparent 1px 4px),repeating-linear-gradient(103deg,rgba(255,255,255,.3) 0 1px,transparent 1px 5px),radial-gradient(ellipse at 42% 28%,#fffdf4 0%,transparent 73%)}
.shape{position:absolute;pointer-events:none;z-index:1}
.text{position:absolute;z-index:3;color:var(--blue);margin:0;padding:0;white-space:nowrap;line-height:1.15;outline:none}
.text:focus{outline:2px dashed rgba(6,71,158,.55);outline-offset:4px}
.title,.category-label,.total,.legend,.unit{font-family:CommuteDisplay,'DejaVu Sans','Liberation Sans',sans-serif;font-weight:700;font-style:italic}
.title{text-align:center;letter-spacing:-5px;line-height:1.13;transform:rotate(-1.8deg)}
.subtitle{text-align:center;font-weight:600;font-style:italic;line-height:1.4}
.legend{text-align:center;color:var(--ivory);line-height:1.4}
.category-label{color:var(--ivory);line-height:1.25;letter-spacing:-1.5px}
.total{font-size:59px;line-height:1.07;text-align:center;letter-spacing:-3px}
.unit{line-height:1.2}
.vehicle{position:absolute;z-index:2;object-fit:contain;display:block}
.corner-blue-left{left:0;top:0;width:238px;height:87px;background:var(--blue);clip-path:polygon(0 0,100% 0,0 100%)}
.corner-coral-left{left:0;top:0;width:352px;height:183px;background:var(--coral);clip-path:polygon(0 0,100% 0,0 100%);z-index:0}
.corner-blue-right{right:0;top:92px;width:142px;height:110px;background:var(--blue);clip-path:polygon(100% 0,100% 100%,0 49%)}
.headline-paper{left:39px;top:20px;width:945px;height:143px;background:#fff6e3;clip-path:polygon(3% 6%,100% 0,97% 90%,0 100%);filter:drop-shadow(2px 5px 3px #71523630)}
.headline-underline{left:92px;top:151px;width:776px;height:11px;background:var(--coral);transform:rotate(-1.8deg);clip-path:polygon(0 0,100% 15%,99% 100%,1% 75%)}
.ray{width:13px;height:32px;background:var(--coral);clip-path:polygon(15% 0,100% 0,70% 100%,35% 100%)}
.legend-ribbon{left:253px;top:226px;width:518px;height:61px;background:var(--blue);clip-path:polygon(0 0,100% 0,96.5% 50%,100% 100%,0 100%,3.5% 50%);filter:drop-shadow(1px 3px 1px #3a34201c);transform:rotate(-.7deg)}
.small-ray{width:24px;height:9px;background:var(--coral);clip-path:polygon(0 30%,100% 0,100% 100%,0 65%)}
.label-paper{background:var(--coral);clip-path:polygon(6% 0,100% 0,93% 100%,0 100%);filter:drop-shadow(1px 4px 2px #493a2426)}
.value-paper{background:#fff8e8;clip-path:polygon(0 0,100% 0,92% 100%,0 100%);filter:drop-shadow(2px 4px 2px #493a242b)}
.bottom-coral-paper{left:0;top:961px;width:1024px;height:63px;background:var(--coral);clip-path:polygon(0 47%,8% 54%,18% 75%,29% 59%,41% 24%,52% 30%,64% 60%,75% 65%,88% 29%,100% 0,100% 100%,0 100%)}
.bottom-blue-paper{left:0;top:962px;width:1024px;height:62px;background:var(--blue);clip-path:polygon(0 0,10% 8%,22% 43%,36% 100%,71% 100%,87% 82%,100% 35%,100% 100%,0 100%)}
'''

html_page = "<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=1024'><title>" + esc(title) + '</title><style>' + font_css + css + "</style></head><body><main class='canvas' data-canvas-width='1024' data-canvas-height='1024' style='width:1024px;height:1024px;position:relative' aria-label='" + esc(title) + "'>" + '\n'.join(markup) + '</main></body></html>\n'
(OUTPUT / 'index.html').write_text(html_page, encoding='utf-8')
(OUTPUT / 'layout.json').write_text(json.dumps({'width':1024,'height':1024,'layers':layout}, ensure_ascii=False, indent=2), encoding='utf-8')