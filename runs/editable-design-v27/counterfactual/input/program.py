import base64
import html
import io
import json
import math
from pathlib import Path

from PIL import Image


INPUT = Path('/input')
OUTPUT = Path('/output')


def encode_asset(path):
    image = Image.open(path).convert('RGBA')
    pixels = list(image.getdata())
    cleaned = []
    for red, green, blue, alpha in pixels:
        # Key only strongly green pixels. Existing transparent assets also work.
        dominance = green - max(red, blue)
        if green > 110 and dominance > 40:
            coverage = min(1.0, max(0.0, (dominance - 40) / 100.0))
            new_alpha = round(alpha * (1.0 - coverage))
            # Remove green spill at the edge of a keyed background.
            cleaned.append((red, min(green, max(red, blue)), blue, new_alpha))
        else:
            cleaned.append((red, green, blue, alpha))
    image.putdata(cleaned)
    bounds = image.getchannel('A').getbbox()
    if bounds is None:
        raise ValueError('Asset contains no visible object: ' + str(path))
    image = image.crop(bounds)
    # A small transparent guard prevents edge sampling from clipping the object.
    guard = max(3, round(max(image.size) * 0.015))
    padded = Image.new('RGBA', (image.width + guard * 2, image.height + guard * 2))
    padded.alpha_composite(image, (guard, guard))
    buffer = io.BytesIO()
    padded.save(buffer, format='PNG', optimize=True)
    return 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode('ascii')


def escape(value):
    return html.escape(str(value), quote=True)


def text(value, layer_id, label, class_name, tag='span', style=''):
    return (
        '<' + tag + ' class="' + escape(class_name) + '"'
        + ' data-layer-id="' + escape(layer_id) + '"'
        + ' data-layer-type="text" data-layer-label="' + escape(label) + '"'
        + ' contenteditable="true" spellcheck="false"'
        + (' style="' + escape(style) + '"' if style else '')
        + '>' + escape(value) + '</' + tag + '>'
    )


def main():
    brief = json.loads((INPUT / 'brief.json').read_text(encoding='utf-8'))
    labels = brief['labels']
    values = brief['values']
    if len(labels) != 2 or len(values) != 2:
        raise ValueError('This two-card composition requires two labels and values.')
    counts = []
    for value in values:
        number = float(value)
        if not math.isfinite(number) or number < 0 or not number.is_integer():
            raise ValueError('Site counts must be nonnegative whole numbers.')
        counts.append(int(number))
    sources = [encode_asset(INPUT / 'solar.png'), encode_asset(INPUT / 'wind.png')]
    unit = brief['unit']
    rows = []
    for index, (label, count, source) in enumerate(zip(labels, counts, sources)):
        kind = 'solar' if index == 0 else 'wind'
        row_id = 'category-' + str(index + 1)
        # At seven icons each object has its own 82px-wide cell. Higher counts
        # flow onto additional grid lines, retaining identical sizes per category.
        columns = min(max(count, 1), 7)
        grid_rows = max(1, math.ceil(count / columns))
        icon_width = min(94 if index == 0 else 124, 580 / columns - 8)
        icon_height = min(126 if index == 0 else 184, 184 / grid_rows - 8)
        images = []
        for occurrence in range(count):
            images.append(
                '<div class="icon-slot"><img src="' + source + '"'
                + ' alt="' + escape(label) + ' site ' + str(occurrence + 1) + '"'
                + ' data-category="' + escape(label) + '"'
                + ' data-layer-id="' + row_id + '-icon-' + str(occurrence + 1) + '"'
                + ' data-layer-type="image"'
                + ' style="width:' + format(icon_width, '.3f') + 'px;'
                + 'height:' + format(icon_height, '.3f') + 'px;"'
                + '></div>'
            )
        rows.append(
            '<section class="category-card ' + kind + '"'
            + ' aria-label="' + escape(label) + '">'
            + '<div class="index-strip">'
            + text(str(index + 1).zfill(2), row_id + '-index', label + ' row index', 'row-index')
            + '</div>'
            + '<div class="category-label">'
            + text(label, row_id + '-label', label + ' category label', 'category-name', 'h2')
            + '<span class="category-dash" aria-hidden="true"></span></div>'
            + '<div class="divider divider-left" aria-hidden="true"></div>'
            + '<div class="icon-grid" style="grid-template-columns:repeat('
            + str(columns) + ',1fr);grid-template-rows:repeat(' + str(grid_rows) + ',1fr);">'
            + ''.join(images) + '</div>'
            + '<div class="divider divider-right" aria-hidden="true"></div>'
            + '<div class="total">'
            + text(count, row_id + '-total', label + ' numerical total', 'total-number')
            + text(unit, row_id + '-unit', label + ' total unit', 'total-unit')
            + '</div></section>'
        )

    decorations = '''<svg class="sun-decoration" viewBox="0 0 160 160" width="160" height="160" aria-hidden="true">
      <g fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round">
        <circle cx="80" cy="80" r="29"/>
        <path d="M80 24V12 M80 136V148 M24 80H12 M136 80H148 M40 40L31 31 M120 120L129 129 M40 120L31 129 M120 40L129 31 M59 28L55 18 M101 132L105 142 M28 59L18 55 M132 101L142 105 M28 101L18 105 M132 59L142 55 M59 132L55 142 M101 28L105 18"/>
      </g></svg>
      <svg class="landscape-decoration" viewBox="0 0 1024 88" width="1024" height="88" aria-hidden="true">
        <path d="M0 62Q150 5 340 58T710 52T1024 43V88H0Z" fill="#e6d8b7" opacity="0.55"/>
        <path d="M0 78Q200 46 400 76T800 63T1024 68V88H0Z" fill="#bac9cb" opacity="0.37"/>
        <path d="M715 30h75c28 0 28-27 8-27-10 0-16 7-16 14 M747 42h108c30 0 30-31 8-31" fill="none" stroke="#8ba4aa" stroke-width="2" stroke-linecap="round" opacity="0.7"/>
      </svg>'''

    stylesheet = '''
* { box-sizing:border-box; }
html { margin:0px; padding:0px; background:#e9e3d7; }
body { margin:0px; padding:0px; color:#203442; font-family:'DejaVu Sans','Liberation Sans',sans-serif; }
.canvas {
  width:1024px;height:1024px;position:relative;overflow:hidden;
  background-color:#f6f1e6;
  background-image:radial-gradient(ellipse at 18% 11%,rgba(255,255,255,0.54),transparent 62%),repeating-linear-gradient(0deg,rgba(110,85,40,0.018) 0px,rgba(110,85,40,0.018) 1px,transparent 1px,transparent 4px),repeating-linear-gradient(90deg,rgba(110,85,40,0.012) 0px,rgba(110,85,40,0.012) 1px,transparent 1px,transparent 5px);
}
[contenteditable='true'] { cursor:text; }
[contenteditable='true']:focus { outline:2px solid #a17a35;outline-offset:5px; }
.masthead { position:absolute;left:56px;top:49px;right:56px;height:235px; }
.eyebrow { position:absolute;left:2px;top:0px;font-size:12px;line-height:18px;font-weight:700;letter-spacing:3px; }
h1 { margin:0px;position:absolute;left:-4px;top:42px;font-size:91px;line-height:104px;font-weight:800;letter-spacing:-6px;white-space:nowrap; }
.subtitle { position:absolute;left:2px;top:161px;font-size:20px;line-height:29px;font-style:italic;color:#59616a; }
.title-rule { position:absolute;left:2px;top:218px;width:82px;height:5px;border-radius:3px;background:#c89439; }
.sun-decoration { position:absolute;right:44px;top:42px;color:#c8953e;opacity:0.73; }
.category-card { position:absolute;left:32px;width:960px;height:220px;border:1px solid #ddd1bb;border-radius:19px;background:#fffcf4;box-shadow:0px 5px 0px rgba(76,60,32,0.035),0px 12px 24px rgba(76,60,32,0.035);overflow:hidden; }
.solar { top:325px;--accent:#c78c2e;--strip:#e5b453;--strip-ink:#654721; }
.wind { top:565px;--accent:#688d99;--strip:#7899a3;--strip-ink:#ffffff; }
.index-strip { position:absolute;left:0px;top:0px;width:39px;height:220px;background:var(--strip); }
.row-index { position:absolute;top:23px;left:0px;width:39px;text-align:center;font-size:12px;line-height:18px;font-weight:700;letter-spacing:1px;color:var(--strip-ink); }
.category-label { position:absolute;left:56px;top:76px;width:130px;height:76px; }
.category-name { margin:0px;font-size:29px;line-height:38px;letter-spacing:-1px;font-weight:750; }
.category-dash { display:block;width:29px;height:3px;background:var(--accent);border-radius:2px;margin-top:13px; }
.divider { position:absolute;top:35px;width:1px;height:150px;background:#e4dac8; }
.divider-left { left:194px; }
.divider-right { left:796px; }
.icon-grid { display:grid;position:absolute;left:206px;top:18px;width:580px;height:184px;align-items:stretch; }
.icon-slot { display:flex;align-items:flex-end;justify-content:center;min-width:0px;padding-bottom:1px; }
.icon-slot img { display:block;object-fit:contain;object-position:center bottom;flex-shrink:0; }
.total { position:absolute;right:20px;top:56px;width:126px;text-align:right;display:flex;flex-direction:column;align-items:flex-end; }
.total-number { font-size:66px;line-height:77px;font-weight:750;letter-spacing:-4px;font-variant-numeric:tabular-nums;color:var(--accent); }
.total-unit { font-size:17px;line-height:26px;color:#64676b;letter-spacing:0.4px; }
.legend { position:absolute;left:50%;top:836px;transform:translateX(-50%);min-height:57px;max-width:900px;padding:15px 28px;border:1px solid #cfc1a7;border-radius:32px;background:rgba(255,252,244,0.65);text-align:center; }
.legend-text { display:block;font-size:18px;line-height:25px;font-weight:500;letter-spacing:0.1px;white-space:nowrap; }
.footer-rule { position:absolute;left:56px;top:936px;width:912px;height:1px;background:#d9cdb6; }
.landscape-decoration { position:absolute;left:0px;bottom:0px;pointer-events:none; }
'''

    document = (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        + '<meta name="viewport" content="width=1024">\n'
        + '<title>' + escape(brief['title']) + '</title>\n'
        + '<style>' + stylesheet + '</style>\n</head>\n<body>\n'
        + '<main class="canvas" data-canvas-width="1024" data-canvas-height="1024"'
        + ' style="width:1024px;height:1024px;position:relative;"'
        + ' aria-label="' + escape(brief['title']) + '">'
        + decorations
        + '<header class="masthead">'
        + text('ENERGY / SITE COUNT', 'header-eyebrow', 'Editorial eyebrow', 'eyebrow')
        + text(brief['title'], 'main-title', 'Main title', 'title', 'h1')
        + text(brief['subtitle'], 'main-subtitle', 'Scenario subtitle', 'subtitle', 'div')
        + '<div class="title-rule" aria-hidden="true"></div></header>'
        + ''.join(rows)
        + '<div class="legend">'
        + text(brief['legend'], 'icon-legend', 'Icon counting legend', 'legend-text')
        + '</div><div class="footer-rule" aria-hidden="true"></div>'
        + '</main>\n</body>\n</html>\n'
    )
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / 'index.html').write_text(document, encoding='utf-8')


if __name__ == '__main__':
    main()
