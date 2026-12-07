import base64
import html
import io
import json
import os
from pathlib import Path

from PIL import Image

INPUT = Path('/input')
OUTPUT = Path('/output')
OUTPUT.mkdir(parents=True, exist_ok=True)

with open(INPUT / 'brief.json', 'r', encoding='utf-8') as f:
    brief = json.load(f)


def remove_green(path):
    im = Image.open(path).convert('RGBA')
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            # Chroma-key the supplied flat green while preserving anti-aliased edges.
            green_strength = g - max(r, b)
            if green_strength > 18 and g > 115:
                alpha = max(0, min(255, int(255 - green_strength * 5.0)))
                if alpha < 20:
                    px[x, y] = (r, g, b, 0)
                else:
                    # Remove the green contribution from partially transparent edge pixels.
                    t = alpha / 255.0
                    nr = max(0, min(255, int((r - 0 * (1 - t)) / max(t, 0.01))))
                    ng = max(0, min(255, int((g - 255 * (1 - t)) / max(t, 0.01))))
                    nb = max(0, min(255, int((b - 0 * (1 - t)) / max(t, 0.01))))
                    px[x, y] = (nr, ng, nb, alpha)
    out = io.BytesIO()
    im.save(out, format='PNG', optimize=True)
    return base64.b64encode(out.getvalue()).decode('ascii')


assets = [remove_green(INPUT / 'asset0.png'), remove_green(INPUT / 'asset1.png')]
labels = brief.get('labels', ['Foxes', 'Owls'])
values = brief.get('values', [4, 9])
unit = str(brief.get('unit', 'units'))
title = str(brief.get('title', 'FOREST WATCH'))
subtitle = str(brief.get('subtitle', 'Synthetic scenario - not real statistics'))
legend = str(brief.get('legend', 'One icon = one unit'))


def esc(value):
    return html.escape(str(value), quote=True)


def text_layer(layer_id, label, value, cls):
    return '<div class="%s" data-layer-type="text" data-layer-id="%s" data-layer-label="%s">%s</div>' % (cls, esc(layer_id), esc(label), esc(value))


def shape_layer(layer_id, label, cls, extra=''):
    return '<div class="%s" data-layer-type="shape" data-layer-id="%s" data-layer-label="%s"%s></div>' % (cls, esc(layer_id), esc(label), extra)


def section(index, y, label, value, asset_data, box_w, box_h):
    color = 'fox' if index == 0 else 'owl'
    heading = text_layer('category-%d-label' % index, 'category label %s' % label, label, 'category-label %s' % color)
    swash = shape_layer('category-%d-swash' % index, 'watercolor swash behind %s' % label, 'category-swash %s' % color)
    divider = shape_layer('category-%d-divider' % index, 'divider for %s' % label, 'category-divider')
    total = text_layer('category-%d-total' % index, 'numeric total for %s' % label, '%s %s' % (value, unit), 'category-total')
    header = '<div class="section-header" style="top:%dpx">%s%s%s%s</div>' % (y, swash, heading, divider, total)
    n = max(0, int(value))
    items = []
    if index == 0:
        cols = min(max(n, 1), 5)
        centers = [235, 414, 592, 770] if n == 4 else None
        if centers is None:
            left = 142
            right = 842
            step = (right - left) / max(cols - 1, 1)
            centers = [round(left + i * step) for i in range(cols)]
        for i in range(n):
            col = i if i < len(centers) else i % len(centers)
            row = i // len(centers)
            x = centers[col] - box_w // 2
            top = y + 52 + row * (box_h + 18)
            items.append('<img src="data:image/png;base64,%s" class="subject fox-subject" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx" data-category="%s" data-layer-type="image" data-layer-id="%s-%d" data-layer-label="%s icon %d" alt="%s">' % (asset_data, x, top, box_w, box_h, esc(label), color, i + 1, esc(label), i + 1, esc(label)))
    else:
        cols = 5 if n > 5 else max(n, 1)
        for i in range(n):
            if n == 9:
                row = 0 if i < 5 else 1
                col = i if i < 5 else i - 5
                row_cols = 5 if row == 0 else 4
                centers = [198, 352, 506, 660, 814] if row == 0 else [275, 429, 583, 737]
                center = centers[col]
            else:
                row = i // cols
                col = i % cols
                left = 150
                right = 874
                step = (right - left) / max(cols - 1, 1)
                center = round(left + col * step)
            x = center - box_w // 2
            top = y + 62 + row * (box_h + 16)
            items.append('<img src="data:image/png;base64,%s" class="subject owl-subject" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx" data-category="%s" data-layer-type="image" data-layer-id="%s-%d" data-layer-label="%s icon %d" alt="%s">' % (asset_data, x, top, box_w, box_h, esc(label), color, i + 1, esc(label), i + 1, esc(label)))
    return header + ''.join(items)


parts = []
parts.append('<!doctype html><html><head><meta charset="utf-8"><title>%s</title>' % esc(title))
parts.append('''<style>
*{box-sizing:border-box}html,body{margin:0;padding:0;background:#e8e0cf}body{font-family:Georgia,"DejaVu Serif",serif}.canvas{width:1024px;height:1024px;position:relative;overflow:hidden;background:#f7f1df;color:#203d2d;background-image:radial-gradient(rgba(104,82,49,.045) .7px,transparent .8px),radial-gradient(rgba(196,149,110,.035) .8px,transparent .9px);background-size:17px 17px,23px 23px}.border{position:absolute;left:14px;top:14px;width:996px;height:996px;border:2px solid #87906c;border-radius:18px;opacity:.85}.title{position:absolute;top:27px;left:50px;width:924px;text-align:center;color:#1d422f;font-size:58px;line-height:70px;letter-spacing:8px;font-weight:bold}.subtitle{position:absolute;top:101px;left:185px;width:654px;text-align:center;color:#604e3c;font-size:18px;font-style:italic;letter-spacing:.3px}.rule{position:absolute;top:113px;width:58px;height:1px;background:#766b55}.rule.left{left:133px}.rule.right{right:133px}.legend-ribbon{position:absolute;left:346px;top:157px;width:332px;height:55px;border-radius:7px;background:rgba(205,211,177,.74);box-shadow:0 2px 0 rgba(123,117,83,.15),inset 0 0 17px rgba(255,255,255,.38);transform:rotate(-.7deg)}.legend{position:absolute;left:346px;top:174px;width:332px;text-align:center;color:#31452e;font-size:22px;font-weight:bold}.legend-sprig{position:absolute;top:180px;width:105px;height:23px;border-top:2px solid #87906c;opacity:.8}.legend-sprig.left{left:227px;transform:rotate(-10deg)}.legend-sprig.right{right:227px;transform:rotate(10deg)}.corner{position:absolute;width:160px;height:150px;opacity:.78}.corner:before,.corner:after{content:"";position:absolute;background:#87906c;border-radius:100% 0 100% 0;transform:rotate(-25deg)}.corner:before{width:34px;height:15px;left:35px;top:28px;box-shadow:32px 17px 0 #9ba178,61px 35px 0 #87906c,87px 59px 0 #9ba178,107px 83px 0 #87906c}.corner:after{width:10px;height:10px;background:#b66a4b;border-radius:50%;left:72px;top:58px;box-shadow:22px 21px 0 #b66a4b,24px -27px 0 #b66a4b,51px 43px 0 #b66a4b}.corner.tl{left:29px;top:22px;transform:scaleX(-1)}.corner.tr{right:29px;top:22px}.corner.bl{left:29px;bottom:22px;transform:scale(-1)}.corner.br{right:29px;bottom:22px;transform:scaleY(-1)}.section-header{position:absolute;left:60px;width:900px;height:58px}.category-swash{position:absolute;left:-14px;top:1px;width:145px;height:47px;border-radius:18px 28px 20px 12px;transform:rotate(-2deg);opacity:.72}.category-swash.fox{background:rgba(231,177,148,.52)}.category-swash.owl{background:rgba(174,191,207,.61)}.category-label{position:absolute;left:-2px;top:3px;font-size:34px;line-height:45px;font-weight:bold;z-index:2}.category-label.fox{color:#a94d31}.category-label.owl{color:#273f67}.category-divider{position:absolute;left:126px;top:6px;width:2px;height:38px;background:#8b806e;opacity:.72}.category-total{position:absolute;left:150px;top:4px;color:#24422f;font-size:31px;line-height:40px;font-weight:bold}.subject{position:absolute;object-fit:contain;z-index:3}.fox-subject{filter:saturate(.96)}.owl-subject{filter:saturate(.92)}
</style></head><body>''')
parts.append('<main class="canvas" data-canvas-width="1024" data-canvas-height="1024">')
parts.append(shape_layer('outer-border', 'fine muted olive rounded border', 'border'))
for name, cls in [('upper left botanical decoration','tl'),('upper right botanical decoration','tr'),('lower left botanical decoration','bl'),('lower right botanical decoration','br')]:
    parts.append(shape_layer('botanical-' + cls, name, 'corner ' + cls))
parts.append(text_layer('title', 'main title', title, 'title'))
parts.append(shape_layer('subtitle-rule-left', 'left subtitle rule', 'rule left'))
parts.append(shape_layer('subtitle-rule-right', 'right subtitle rule', 'rule right'))
parts.append(text_layer('subtitle', 'subtitle', subtitle, 'subtitle'))
parts.append(shape_layer('legend-ribbon', 'legend watercolor ribbon', 'legend-ribbon'))
parts.append(shape_layer('legend-sprig-left', 'left legend botanical sprig', 'legend-sprig left'))
parts.append(shape_layer('legend-sprig-right', 'right legend botanical sprig', 'legend-sprig right'))
parts.append(text_layer('legend', 'legend', legend, 'legend'))
if len(labels) > 0:
    parts.append(section(0, 270, labels[0], values[0], assets[0], 122, 172))
if len(labels) > 1:
    parts.append(section(1, 537, labels[1], values[1], assets[1], 112, 162))
parts.append('</main></body></html>')

with open(OUTPUT / 'index.html', 'w', encoding='utf-8') as f:
    f.write(''.join(parts))
