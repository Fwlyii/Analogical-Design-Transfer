import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

INPUT = Path('/input')
OUTPUT = Path('/output')
OUTPUT.mkdir(exist_ok=True)
brief = json.loads((INPUT / 'brief.json').read_text())
labels = list(map(str, brief['labels']))
values = np.asarray(brief['values'], dtype=float)
x_values = np.asarray(brief['x'], dtype=float)
maximum = float(brief['scale_max'])
count = len(labels)
if not count or len(values) != count or len(x_values) != count:
    raise ValueError('Data arrays must be nonempty and aligned')
if not np.isfinite(values).all() or not np.isfinite(x_values).all() or not math.isfinite(maximum):
    raise ValueError('Data must be finite')
if maximum <= 0 or np.any(values < 0) or np.any(values > maximum) or len(set(x_values)) != count:
    raise ValueError('Invalid scale, value or duplicated position')
SCALE = 3 if brief['id'] == 'water' else 2
SIZE = 1024 * SCALE
RESAMPLE = Image.Resampling.LANCZOS
TITLE_FONT = str(INPUT / 'title.otf')
BODY_FONT = '/fonts/NotoSansCJKsc-Regular.otf'
NUMBER_FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSerifCondensed-Bold.ttf'
asset_uses = []
relations = []
items = []
text_boxes = []


def asset(index, trim=False):
    image = Image.open(INPUT / f'asset{index}.png').convert('RGBA')
    if trim:
        bounds = image.getchannel('A').getbbox()
        if not bounds:
            raise ValueError('Empty asset')
        image = image.crop(bounds)
    return image


def trim_alpha(image):
    alpha = np.asarray(image.getchannel('A'))
    vertical, horizontal = np.where(alpha > 14)
    if not len(horizontal):
        raise ValueError('Empty slice')
    return image.crop((int(horizontal.min()), int(vertical.min()), int(horizontal.max()) + 1, int(vertical.max()) + 1))


def split_specimens(image, number=6):
    image = trim_alpha(image)
    projection = (np.asarray(image.getchannel('A')) > 20).sum(axis=0)
    cuts = [0]
    for index in range(1, number):
        low = max(cuts[-1] + 1, round(image.width * (index / number - .035)))
        high = min(image.width - 1, round(image.width * (index / number + .035)))
        segment = projection[low:high + 1]
        candidates = np.flatnonzero(segment == segment.min()) + low
        cuts.append(int(candidates[np.argmin(abs(candidates - image.width * index / number))]))
    cuts.append(image.width)
    return [trim_alpha(image.crop((cuts[index], 0, cuts[index + 1], image.height))) for index in range(number)]


def stroke(target, points, color, width=1):
    ImageDraw.Draw(target).line([(round(horizontal * SCALE), round(vertical * SCALE)) for horizontal, vertical in points], fill=color, width=max(1, round(width * SCALE)), joint='curve')


def ellipse(target, box, fill=None, outline=None, width=1):
    ImageDraw.Draw(target).ellipse(tuple(round(coord * SCALE) for coord in box), fill=fill, outline=outline, width=max(1, round(width * SCALE)))


def paste_at(target, image, box):
    left, top, right, bottom = box
    resized = image.resize((max(1, round((right - left) * SCALE)), max(1, round((bottom - top) * SCALE))), RESAMPLE)
    target.alpha_composite(resized, (round(left * SCALE), round(top * SCALE)))


def label(target, content, box, size=24, color='#553220', face='body', align='center'):
    content = str(content)
    left, top, right, bottom = box
    path = {'body': BODY_FONT, 'title': TITLE_FONT, 'number': NUMBER_FONT}[face]
    draw = ImageDraw.Draw(target)
    for font_size in range(round(size), 3, -1):
        font = ImageFont.truetype(path, font_size * SCALE)
        bounds = draw.textbbox((0, 0), content, font=font)
        if bounds[2] - bounds[0] <= (right - left) * SCALE and bounds[3] - bounds[1] <= (bottom - top) * SCALE:
            break
    horizontal = left * SCALE if align == 'left' else (left + right) * SCALE / 2 - draw.textlength(content, font=font) / 2
    vertical = (top + bottom) * SCALE / 2 - (bounds[3] - bounds[1]) / 2 - bounds[1]
    pixel_box = draw.textbbox((round(horizontal), round(vertical)), content, font=font)
    if face == 'title':
        glyph = Image.new('RGBA', (pixel_box[2] - pixel_box[0], pixel_box[3] - pixel_box[1]))
        ImageDraw.Draw(glyph).text((round(horizontal) - pixel_box[0], round(vertical) - pixel_box[1]), content, font=font, fill=color)
        grain = np.asarray(target.crop(pixel_box).convert('L'), dtype=np.float32)
        grain = 1 + np.clip((grain - grain.mean()) / 255, -.5, .5) * .13
        glyph_pixels = np.asarray(glyph).copy()
        glyph_pixels[:, :, :3] = np.clip(glyph_pixels[:, :, :3] * grain[:, :, None], 0, 255).astype(np.uint8)
        target.alpha_composite(Image.fromarray(glyph_pixels), pixel_box[:2])
    else:
        draw.text((round(horizontal), round(vertical)), content, font=font, fill=color)
    actual = [coord / SCALE for coord in pixel_box]
    text_boxes.append({'text': content, 'box': actual, 'face': face})
    return actual


def plaque(target, box, fill='#f6e9cc', edge='#b89462', radius=6, inset=True):
    layer = Image.new('RGBA', target.size)
    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle(tuple(round(coord * SCALE) for coord in box), radius=radius * SCALE, fill=fill, outline=edge, width=SCALE)
    if inset:
        left, top, right, bottom = box
        draw.rounded_rectangle((round((left + 3) * SCALE), round((top + 3) * SCALE), round((right - 3) * SCALE), round((bottom - 3) * SCALE)), radius=max(1, radius - 2) * SCALE, outline=edge, width=1)
    target.alpha_composite(layer)


def cubic(start, control_a, control_b, end, steps=50):
    points = []
    for fraction in np.linspace(0, 1, steps):
        point = (1 - fraction) ** 3 * np.asarray(start) + 3 * (1 - fraction) ** 2 * fraction * np.asarray(control_a) + 3 * (1 - fraction) * fraction ** 2 * np.asarray(control_b) + fraction ** 3 * np.asarray(end)
        points.append(tuple(map(float, point)))
    return points


def finish(canvas, geometry):
    relations.append({'name': '所有文字在画布内', 'ok': all(0 <= record['box'][0] <= record['box'][2] <= 1024 and 0 <= record['box'][1] <= record['box'][3] <= 1024 for record in text_boxes)})
    canvas.convert('RGB').resize((1024, 1024), RESAMPLE).save(OUTPUT / 'render.png')
    (OUTPUT / 'scene.json').write_text(json.dumps({'items': items, 'asset_uses': asset_uses, 'relations': relations, 'text': text_boxes, 'geometry': geometry}, ensure_ascii=False, indent=2, default=lambda value: value.item() if isinstance(value, np.generic) else str(value)))
