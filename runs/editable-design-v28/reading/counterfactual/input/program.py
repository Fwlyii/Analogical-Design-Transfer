import base64
import html
import io
import json
import math
import os
import random
from pathlib import Path
from PIL import Image, ImageFont

INPUT = Path('/input')
OUTPUT = Path('/output')
OUTPUT.mkdir(parents=True, exist_ok=True)
brief = json.loads((INPUT / 'brief.json').read_text(encoding='utf-8'))
# Also accept a document containing the brief under its own key.
if 'brief' in brief and isinstance(brief['brief'], dict):
    brief = brief['brief']
labels = [str(x) for x in brief['labels']]
values = [int(x) for x in brief['values']]
if len(labels) != 2 or len(values) != 2 or any(x < 0 for x in values):
    raise ValueError('Expected two labels and two nonnegative integer values.')

BURGUNDY = '#790F19'
OCHRE = '#BB781C'
PAPER = '#F3DCAA'
IVORY = '#F8E6BA'

def esc(value):
    return html.escape(str(value), quote=True)

def png_url(image):
    out = io.BytesIO()
    image.save(out, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(out.getvalue()).decode('ascii')

def prepare_asset(path):
    image = Image.open(path).convert('RGBA')
    pixels = image.load()
    # Only chroma-key green is modified. No subject is redrawn or recolored.
    for y in range(image.height):
        for x in range(image.width):
            r, g, b, a = pixels[x, y]
            dominance = g - max(r, b)
            if g > 90 and dominance > 28:
                coverage = max(0.0, min(1.0, (dominance - 28) / 100.0))
                pixels[x, y] = (r, g, b, round(a * (1.0 - coverage)))
    box = image.getchannel('A').getbbox()
    if box:
        # Trim transparent margins only; retain every part of the subject.
        image = image.crop(box)
    return png_url(image), image.width / image.height

assets = [prepare_asset(INPUT / ('asset%d.png' % i)) for i in range(2)]

font_candidates = [
    '/usr/share/fonts/truetype/dejavu/DejaVuSerifCondensed-Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf',
    '/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf'
]
font_path = next((p for p in font_candidates if os.path.exists(p)), None)
font_family = 'Liberation Serif' if font_path and 'Liberation' in font_path else 'DejaVu Serif'
if font_path and 'Condensed' in font_path:
    font_family = 'DejaVu Serif Condensed'

def fitted_size(text, maximum, width, spacing=0):
    if not font_path:
        return min(maximum, int(width / max(1, len(text) * 0.72)))
    for size in range(maximum, 9, -1):
        font = ImageFont.truetype(font_path, size)
        measured = font.getlength(text) + max(0, len(text)-1) * spacing
        if measured <= width:
            return size
    return 10

parts = []
def shape(identifier, label, style, extra_class=''):
    parts.append('<div class="shape %s" data-layer-type="shape" data-layer-id="%s" data-layer-label="%s" style="%s" aria-hidden="true"></div>' % (extra_class, esc(identifier), esc(label), esc(style)))

def text(identifier, label, value, style, extra_class=''):
    parts.append('<div class="text %s" data-layer-type="text" data-layer-id="%s" data-layer-label="%s" contenteditable="true" spellcheck="false" style="%s">%s</div>' % (extra_class, esc(identifier), esc(label), esc(style), esc(value)))

# A separate, subtle raster texture is used only for the paper surface.
rng = random.Random(78)
noise = Image.new('RGBA', (256, 256))
noise.putdata([(87, 43, 20, rng.choice([0, 0, 0, 3, 5, 8, 11])) for _ in range(256*256)])
texture_url = png_url(noise)
shape('paper', 'Warm cream paper', 'inset:0;background:' + PAPER)
parts.append('<div class="paper-texture" data-layer-type="image" data-layer-id="paper-texture" data-layer-label="Fine paper grain" style="background-image:url(%s)" aria-hidden="true"></div>' % texture_url)
shape('frame', 'Fine burgundy frame', 'left:20px;top:20px;width:984px;height:984px;border:3px solid '+BURGUNDY+';border-radius:5px;')
shape('frame-inner', 'Inner hairline frame', 'left:27px;top:27px;width:970px;height:970px;border:1px solid rgba(121,15,25,.3);')
for i, (x, y) in enumerate([(20,20),(994,20),(20,994),(994,994)]):
    shape('frame-corner-%d' % i, 'Frame corner %d' % (i+1), 'left:%dpx;top:%dpx;width:10px;height:10px;background:%s;border:2px solid %s;' % (x,y,PAPER,BURGUNDY))

title = str(brief.get('title', 'READ & REFUEL'))
title_size = fitted_size(title, 112, 886, -5)
text('title', 'Poster title', title, 'left:64px;top:78px;width:896px;height:139px;font-family:"%s",serif;font-size:%dpx;font-weight:700;letter-spacing:-5px;line-height:1.12;text-align:center;' % (font_family,title_size))
# Independent accents keep the display typography fully editable.
for side in range(2):
    for j in range(3):
        x = 43 if side == 0 else 957
        rotation = (-28 + j*28) * (1 if side == 0 else -1)
        shape('ray-%d-%d' % (side,j), 'Ochre headline ray', 'left:%dpx;top:%dpx;width:24px;height:4px;background:%s;transform:rotate(%ddeg);' % (x,116+j*21,OCHRE,rotation))
shape('headline-swash', 'Ochre curved headline flourish', 'left:250px;top:223px;width:524px;height:34px;border-top:7px solid '+OCHRE+';border-radius:50%;transform:rotate(-1deg);')
shape('headline-fine-swash', 'Fine headline flourish', 'left:355px;top:239px;width:344px;height:23px;border-top:2px solid '+OCHRE+';border-radius:50%;transform:rotate(2deg);')
subtitle = str(brief.get('subtitle', 'Synthetic scenario - not real statistics'))
subtitle_size = fitted_size(subtitle, 28, 854)
text('subtitle', 'Scenario subtitle', subtitle, 'left:85px;top:276px;width:854px;height:43px;font-size:%dpx;font-style:italic;text-align:center;line-height:1.4;' % subtitle_size)
shape('legend-rule-left', 'Left legend rule', 'left:65px;top:376px;width:202px;height:3px;background:'+BURGUNDY)
shape('legend-rule-right', 'Right legend rule', 'left:757px;top:376px;width:202px;height:3px;background:'+BURGUNDY)
shape('legend-ribbon', 'Notched ochre legend ribbon', 'left:262px;top:344px;width:500px;height:66px;background:'+OCHRE+';clip-path:polygon(0 0,100% 0,97% 50%,100% 100%,0 100%,3% 50%);')
legend = str(brief.get('legend', 'One icon = one unit'))
legend_size = fitted_size(legend, 30, 438)
text('legend', 'Icon unit legend', legend, 'left:293px;top:354px;width:438px;height:46px;color:%s;font-size:%dpx;font-weight:700;font-style:italic;text-align:center;line-height:1.45;' % (IVORY,legend_size))
shape('category-divider', 'Ochre category divider', 'left:60px;top:682px;width:904px;height:2px;background:'+OCHRE)

for category_index, (label, count) in enumerate(zip(labels, values)):
    top, bottom = [(466, 651), (721, 937)][category_index]
    center = (top + bottom) / 2
    plaque_y = center - 43
    shape('plaque-%d' % category_index, label+' label plaque', 'left:54px;top:%.2fpx;width:185px;height:83px;background:%s;transform:rotate(-7deg);clip-path:polygon(0 5%%,100%% 0,97%% 100%%,0 95%%);' % (plaque_y,BURGUNDY))
    label_size = fitted_size(label, 39, 162)
    text('category-%d' % category_index, label+' category label', label, 'left:65px;top:%.2fpx;width:163px;height:66px;font-size:%dpx;color:%s;font-style:italic;font-weight:700;line-height:1.6;text-align:center;transform:rotate(-7deg);' % (center-34,label_size,IVORY))
    shape('total-rule-%d' % category_index, label+' total separator', 'left:878px;top:%dpx;width:2px;height:%dpx;background:%s;' % (top+8,bottom-top-16,OCHRE))
    total_size = fitted_size(str(count), 88, 88)
    text('total-%d' % category_index, label+' numeric total', str(count), 'left:889px;top:%.2fpx;width:88px;height:104px;font-size:%dpx;font-weight:700;line-height:1.15;text-align:center;' % (center-67,total_size))
    text('units-%d' % category_index, label+' total unit', str(brief.get('unit','units')), 'left:888px;top:%.2fpx;width:90px;height:34px;font-size:23px;font-weight:700;text-align:center;line-height:1.35;' % (center+30))
    if count == 0:
        continue
    # Books retain a spacious single row through five. Cups favor a two-row grid.
    preferred_columns = 5 if category_index == 0 else 4
    rows = max(1, math.ceil(count / preferred_columns))
    columns = math.ceil(count / rows)
    grid_left, grid_width = 263, 598
    row_gap = 15
    available_height = bottom-top
    cell_height = (available_height - (rows-1)*row_gap) / rows
    cell_width = grid_width / columns
    url, ratio = assets[category_index]
    max_width = min(cell_width-16, 112 if category_index == 0 else 126)
    max_height = min(cell_height-4, 146 if category_index == 0 else 90)
    icon_width = min(max_width, max_height*ratio)
    icon_height = icon_width/ratio
    total_grid_height = rows*icon_height+(rows-1)*row_gap
    grid_top = center-total_grid_height/2
    remaining = count
    serial = 0
    for row in range(rows):
        row_count = min(columns, remaining)
        row_start = grid_left+(grid_width-row_count*cell_width)/2
        for col in range(row_count):
            serial += 1
            x = row_start+col*cell_width+(cell_width-icon_width)/2
            y = grid_top+row*(icon_height+row_gap)
            parts.append('<img class="subject" src="%s" alt="%s" draggable="false" data-category="%s" data-layer-type="image" data-layer-id="category-%d-icon-%d" data-layer-label="%s" style="left:%.3fpx;top:%.3fpx;width:%.3fpx;height:%.3fpx;">' % (url,esc(label+' icon '+str(serial)),esc(label),category_index,serial,esc(label+' — unit '+str(serial)),x,y,icon_width,icon_height))
        remaining -= row_count

css = '''
* { box-sizing: border-box; }
html, body { margin:0; padding:0; }
body { background:#F3DCAA; }
.canvas { width:1024px; height:1024px; position:relative; overflow:hidden; isolation:isolate; color:#790F19; font-family:"DejaVu Serif","Liberation Serif",serif; }
.shape,.text,.subject,.paper-texture { position:absolute; }
.text { margin:0; padding:0; white-space:nowrap; z-index:2; }
.text:focus { outline:1px dashed #BB781C; outline-offset:4px; }
.subject { display:block; object-fit:contain; z-index:2; }
.paper-texture { inset:0; background-repeat:repeat; pointer-events:none; z-index:1; }
'''
page = '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=1024"><title>'+esc(title)+'</title><style>'+css+'</style></head><body><main class="canvas" data-canvas-width="1024" data-canvas-height="1024" style="width:1024px;height:1024px;position:relative;" aria-label="'+esc(title)+'">'+''.join(parts)+'</main></body></html>'
(OUTPUT / 'index.html').write_text(page, encoding='utf-8')
