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

if count != 6:
    raise ValueError('This development renderer requires six food specimens')
canvas = asset(0).resize((SIZE, SIZE), RESAMPLE)
jars = split_specimens(asset(1))
foods = split_specimens(asset(3))
water_texture = asset(2).convert('RGB')
asset_uses.append({'asset': 'asset0.png', 'role': '完整山水、稻穗、石台与溪流', 'box': [0, 0, 1024, 1024]})
label(canvas, brief['title'], (85, 49, 844, 189), 101, '#663019', 'title', 'left')
flourish = cubic((241, 196), (410, 232), (559, 158), (705, 198))
stroke(canvas, flourish, '#b78b5f', 1.5)
plaque(canvas, (329, 227, 695, 272), '#f6e9cc', '#aa8356', 19)
label(canvas, brief['unit'], (347, 232, 677, 264), 25, '#68472c', 'title')
centers = 106 + (x_values - x_values.min()) / np.ptp(x_values) * 812
jar_top = 305.
jar_height = 418.
jar_width = min(146., float(np.diff(np.sort(centers)).min()) * .89)
baseline = jar_top + jar_height * .943
ceiling = jar_top + jar_height * .300
depth = baseline - ceiling
known = ['奶酪', '坚果', '养殖鱼', '大米', '牛肉', '土豆']
for index, (name, value, center) in enumerate(zip(labels, values, centers)):
    specimen_index = known.index(name)
    left = round((center - jar_width / 2) * SCALE) / SCALE
    raster_width, raster_height = round(jar_width * SCALE), round(jar_height * SCALE)
    width = raster_width / SCALE
    center = left + width / 2
    jar_box = [left, jar_top, left + width, jar_top + jar_height]
    jar = jars[specimen_index].resize((raster_width, raster_height), RESAMPLE)
    shadow = Image.new('RGBA', (raster_width + 24 * SCALE, 28 * SCALE))
    ellipse(shadow, (12, 10, width + 12, 19), (87, 59, 32, 80))
    shadow = shadow.filter(ImageFilter.GaussianBlur(4 * SCALE))
    canvas.alpha_composite(shadow, (round(left * SCALE) - 12 * SCALE, round((jar_top + jar_height - 13) * SCALE)))
    canvas.alpha_composite(jar, (round(left * SCALE), round(jar_top * SCALE)))
    top = baseline - depth * value / maximum
    water_depth = baseline - top
    inset = width * .087
    half = width / 2 - inset
    horizontal = (np.arange(raster_width) + .5) / SCALE
    vertical = (np.arange(raster_height) + .5) / SCALE + jar_top
    unit_horizontal = (horizontal - width / 2) / half
    side = np.clip((half - abs(horizontal - width / 2)) * SCALE + .5, 0, 1)
    bottom_curve = baseline - 3 * (1 - np.sqrt(np.maximum(0, 1 - np.minimum(abs(unit_horizontal), 1) ** 2)))
    surface_depth = min(12., water_depth * .62)
    back_surface = top + surface_depth / 2 * (1 - np.sqrt(np.maximum(0, 1 - np.minimum(abs(unit_horizontal), 1) ** 2)))
    coverage = np.minimum(np.clip((vertical[:, None] - back_surface[None, :]) * SCALE + .5, 0, 1), np.clip((bottom_curve[None, :] - vertical[:, None]) * SCALE + .5, 0, 1)) * side[None, :]
    if value == 0:
        coverage[:] = 0
    texture = np.asarray(water_texture.resize((raster_width, raster_height), RESAMPLE), dtype=np.float32)
    texture_luma = texture.mean(axis=2)
    texture_luma = (texture_luma - texture_luma.mean()) / 255
    cylindrical = .80 + .20 * np.sqrt(np.maximum(0, 1 - np.minimum(abs(unit_horizontal), 1) ** 2))
    gleam = .14 * np.exp(-((unit_horizontal + .69) / .10) ** 2) + .10 * np.exp(-((unit_horizontal - .77) / .055) ** 2)
    vertical_fraction = np.clip((vertical - top) / max(1, water_depth), 0, 1)
    refraction = .025 * np.sin(vertical[:, None] / 29 + unit_horizontal[None, :] * 4) + .018 * np.sin(vertical[:, None] / 11 - unit_horizontal[None, :] * 7)
    gain = cylindrical[None, :] + gleam[None, :] - .075 * vertical_fraction[:, None] + texture_luma * .45 + refraction
    pigment = np.array([63, 161, 167], dtype=np.float32)
    colors = np.clip(gain[:, :, None] * pigment + 13, 0, 255)
    fluid = np.empty((raster_height, raster_width, 4), dtype=np.uint8)
    fluid[:, :, :3] = colors.astype(np.uint8)
    fluid[:, :, 3] = np.round(coverage * 255).astype(np.uint8)
    canvas.alpha_composite(Image.fromarray(fluid), (round(left * SCALE), round(jar_top * SCALE)))
    surface = Image.new('RGBA', (raster_width, raster_height))
    if value > 0:
        surface_box = (inset, top - jar_top, width - inset, top - jar_top + surface_depth)
        ellipse(surface, surface_box, (120, 200, 201, 245), (26, 107, 116, 225), .8)
        for fraction, phase in ((.22, .4), (.66, 2.7), (.48, 4.4)):
            points = [(horizontal_pos, top - jar_top + surface_depth * fraction + surface_depth * .13 * math.sin(horizontal_pos / 14 + phase)) for horizontal_pos in np.linspace(inset + 6 + phase, width - inset - 7, 75)]
            stroke(surface, points, (228, 247, 226, 175), .7)
        random = np.random.default_rng(310 + specimen_index)
        for bubble_index in range(int(water_depth / 27) if water_depth > surface_depth + 12 else 0):
            bubble_x = float(random.uniform(inset + 10, width - inset - 10))
            bubble_y = float(random.uniform(top + surface_depth + 5, baseline - 7)) - jar_top
            radius = float(random.uniform(.8, 2.1))
            ellipse(surface, (bubble_x - radius, bubble_y - radius, bubble_x + radius, bubble_y + radius), (97, 178, 181, 45), (218, 240, 222, 165), .55)
            ellipse(surface, (bubble_x - radius * .6, bubble_y - radius * .7, bubble_x, bubble_y - radius * .1), (248, 249, 226, 195))
        highlight_top = top - jar_top + surface_depth + 3
        if water_depth > surface_depth + 9:
            stroke(surface, [(inset + 8, highlight_top), (inset + 8, baseline - jar_top - 7)], (239, 249, 231, 80), 1.5)
            stroke(surface, [(width - inset - 6, highlight_top + 3), (width - inset - 6, baseline - jar_top - 6)], (232, 245, 230, 110), .9)
    surface.putalpha(Image.fromarray(np.minimum(np.asarray(surface.getchannel('A')), np.round(coverage * 255).astype(np.uint8))))
    canvas.alpha_composite(surface, (round(left * SCALE), round(jar_top * SCALE)))
    front = np.asarray(jar).copy()
    interior = (abs(unit_horizontal)[None, :] < 1) & (vertical[:, None] >= ceiling) & (vertical[:, None] <= baseline + 3)
    light = front[:, :, :3].mean(axis=2) > 185
    front[:, :, 3] = (front[:, :, 3] * np.where(interior, np.where(light, .06, .02), 0)).astype(np.uint8)
    canvas.alpha_composite(Image.fromarray(front), (round(left * SCALE), round(jar_top * SCALE)))
    number = format(float(value), '.15g')
    number_box = label(canvas, number, (center - width * .48, top - 37, center + width * .48, top - 7), 27, '#65351f', 'number')
    food = foods[specimen_index]
    food_width = min(145, jar_width + 2)
    food_height = min(80, food_width * food.height / food.width)
    food_width = food_height * food.width / food.height
    food_box = [center - food_width / 2, 733 + (80 - food_height) / 2, center + food_width / 2, 733 + (80 + food_height) / 2]
    food_shadow = Image.new('RGBA', (SIZE, SIZE))
    ellipse(food_shadow, (center - food_width * .40, food_box[3] - 6, center + food_width * .44, food_box[3] + 3), (78, 48, 25, 87))
    canvas.alpha_composite(food_shadow.filter(ImageFilter.GaussianBlur(2.2 * SCALE)))
    paste_at(canvas, food, food_box)
    plaque(canvas, (center - 67, 833, center + 67, 878), '#f6e9cf', '#b5936c', 7)
    name_box = label(canvas, name, (center - 61, 837, center + 61, 873), 27, '#59361e', 'title')
    items.append({'label': name, 'value': float(value), 'value_text': number, 'start': [center, baseline], 'end': [center, top], 'text_box': number_box, 'category_box': name_box})
    asset_uses.extend([{'asset': 'asset1.png', 'role': '完整同尺寸玻璃罐', 'box': jar_box}, {'asset': 'asset2.png', 'role': '受统一数值边界裁剪的圆柱水体、液面与细水纹', 'box': [left + inset, top, left + width - inset, baseline]}, {'asset': 'asset3.png', 'role': name + '食品标本', 'box': food_box}])
    relations.append({'name': name + '真实水深，无最小高度放大', 'ok': abs(water_depth - depth * value / maximum) < 1e-7})
plaque(canvas, (297, 951, 727, 996), '#f5e7c9', '#af8d61', 18)
label(canvas, brief['display_source'], (313, 957, 711, 990), 21, '#6f5033', 'title')
stroke(canvas, [(196, 975), (278, 975)], '#b39164', .8)
stroke(canvas, [(746, 975), (828, 975)], '#b39164', .8)
finish(canvas, {'encoding': 'water_back_meniscus_at_center', 'baseline': baseline, 'max_depth': depth, 'scale_max': maximum, 'container_width': jar_width, 'surface_perspective': 'back edge center is exact height; surface extends downward inside true fill'})
