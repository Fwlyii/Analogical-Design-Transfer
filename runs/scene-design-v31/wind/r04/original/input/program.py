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

if count != 8:
    raise ValueError('This development renderer requires eight years')
background = ImageOps.fit(asset(0), (SIZE, SIZE), method=RESAMPLE)
canvas = Image.new('RGBA', (SIZE, SIZE), '#749c87')
canvas.alpha_composite(background, (0, -78 * SCALE))
paper = ImageOps.fit(asset(1).convert('RGB'), (SIZE, SIZE), method=RESAMPLE)
turbine = asset(2, trim=True)
shore = asset(3, trim=True)
asset_uses.append({'asset': 'asset0.png', 'role': '整幅场景上移，保留落日远山并压缩空白天空', 'box': [0, -78, 1024, 946]})
label(canvas, brief['title'], (61, 40, 957, 190), 110, '#103e36', 'title', 'left')
stroke(canvas, cubic((263, 205), (429, 254), (547, 153), (731, 207)), '#689180', 2.3)
stroke(canvas, cubic((372, 217), (508, 247), (590, 181), (681, 213)), '#b7b578', 1.2)
plaque(canvas, (49, 247, 263, 291), '#f5e7c4', '#b8a574', 12, False)
label(canvas, '发电量 · ' + brief['unit'], (59, 253, 253, 286), 23, '#214f41', 'title')
left, right = 115., 945.
baseline, peak_y = 754., 342.
depth = baseline - peak_y
positions = left + (x_values - x_values.min()) / np.ptp(x_values) * (right - left)
tops = baseline - values / maximum * depth
order = np.argsort(x_values)
sorted_positions, sorted_tops = positions[order], tops[order]
gap = float(np.diff(sorted_positions).min())
half_tread = gap * .30
terrace_path = [(0., float(sorted_tops[0]))]
plateaus = []
for ordinal, (center, top) in enumerate(zip(sorted_positions, sorted_tops)):
    start = center - half_tread if ordinal else 0.
    end = center + half_tread if ordinal < count - 1 else 1024.
    terrace_path.extend([(float(start), float(top)), (float(end), float(top))])
    plateaus.append([float(start), float(end), float(top)])
    if ordinal < count - 1:
        next_start = sorted_positions[ordinal + 1] - half_tread
        next_top = sorted_tops[ordinal + 1]
        middle = (end + next_start) / 2
        terrace_path.extend(cubic((end, top), (middle, top), (middle, next_top), (next_start, next_top), 32))
texture_luma = np.asarray(paper, dtype=np.float32).mean(axis=2) / 255
paper_gain = .99 + (texture_luma - texture_luma.mean()) * 1.1
terrain = Image.new('RGBA', (SIZE, SIZE))
layer_masks = []
layer_colors = [(142, 172, 121), (102, 151, 119), (61, 128, 110), (36, 108, 97), (23, 86, 82)]
terrain_bottom = 1024.
for layer_index, color in enumerate(layer_colors):
    edge = []
    for horizontal, vertical in terrace_path:
        offset = layer_index * (19 + .053 * (baseline - vertical))
        wave = layer_index * 2.6 * math.sin(horizontal / 103 + layer_index * .6)
        edge.append((horizontal, min(terrain_bottom - 4, vertical + offset + wave)))
    polygon = edge + [(terrace_path[-1][0], terrain_bottom), (terrace_path[0][0], terrain_bottom)]
    mask = Image.new('L', (SIZE, SIZE))
    ImageDraw.Draw(mask).polygon([(round(horizontal * SCALE), round(vertical * SCALE)) for horizontal, vertical in polygon], fill=255)
    if layer_index:
        shadow_mask = Image.new('L', (SIZE, SIZE))
        shadow_mask.paste(mask, (0, -5 * SCALE))
        shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(4 * SCALE))
        shadow_mask = ImageChops.multiply(shadow_mask, layer_masks[0])
        shadow = Image.new('RGBA', (SIZE, SIZE), (6, 51, 42, 0))
        shadow.putalpha(shadow_mask.point(lambda alpha: round(alpha * .48)))
        terrain.alpha_composite(shadow)
    pigment = np.clip(paper_gain[:, :, None] * np.asarray(color), 0, 255).astype(np.uint8)
    material = Image.fromarray(pigment).convert('RGBA')
    material.putalpha(mask)
    terrain.alpha_composite(material)
    stroke(terrain, edge, tuple(min(255, channel + 32) for channel in color) + (180,), .75)
    layer_masks.append(mask)
stroke(terrain, terrace_path, '#fff0bd', 5)
canvas.alpha_composite(terrain)
asset_uses.append({'asset': 'asset1.png', 'role': '真实台阶边界与五层有投影的纸雕地形', 'box': [68, float(tops.min()), 996, terrain_bottom]})
stroke(canvas, [(62, baseline), (993, baseline)], '#f9ecc4', 1.5)
stroke(canvas, [(62, 327), (62, baseline)], '#375b48', 1.2)
stroke(canvas, [(57, 336), (62, 326), (67, 336)], '#375b48', 1.4)
label(canvas, '0', (33, baseline - 12, 53, baseline + 9), 14, '#294c3d', 'number')
turbine_height = 108.
turbine_width = turbine_height * turbine.width / turbine.height
for index, (center, top, name, value) in enumerate(zip(positions, tops, labels, values)):
    turbine_center = center + 29
    turbine_box = [turbine_center - turbine_width / 2, top - turbine_height, turbine_center + turbine_width / 2, top]
    shadow = Image.new('RGBA', (SIZE, SIZE))
    ellipse(shadow, (turbine_center - 12, top - 1.5, turbine_center + 13, top + 3), (15, 65, 49, 95))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(1.3 * SCALE)))
    turbine_shadow = Image.new('RGBA', turbine.size, '#3b654e')
    turbine_shadow.putalpha(turbine.getchannel('A').point(lambda alpha: round(alpha * .27)))
    paste_at(canvas, turbine_shadow, [turbine_box[0] + .65, turbine_box[1] + .7, turbine_box[2] + .65, turbine_box[3] + .7])
    paste_at(canvas, turbine, turbine_box)
    asset_uses.append({'asset': 'asset2.png', 'role': '等尺寸风机底部锚定真实台面', 'box': turbine_box})
    for vertical in np.arange(top + 7, baseline - 2, 7):
        stroke(canvas, [(center, vertical), (center, min(vertical + 3, baseline - 2))], (245, 240, 206, 160), .75)
    ellipse(canvas, (center - 3.5, top - 3.5, center + 3.5, top + 3.5), '#fff2c5', '#315b43', 1)
    ellipse(canvas, (center - 2.5, baseline - 2.5, center + 2.5, baseline + 2.5), '#ffebba')
    card_width = 78.
    card_left, card_top = center - 57, top - 55
    plaque(canvas, (card_left, card_top, card_left + card_width, card_top + 37), '#fbefd1', '#b8aa7f', 6, False)
    number = format(float(value), '.15g')
    number_box = label(canvas, number, (card_left + 4, card_top + 4, card_left + card_width - 4, card_top + 32), 26, '#16483d', 'number')
    plaque(canvas, (center - 43, 772, center + 43, 803), '#f7eac7', '#baac7b', 8, False)
    year_box = label(canvas, name, (center - 39, 776, center + 39, 799), 21, '#1d4a3b', 'number')
    items.append({'label': name, 'value': float(value), 'value_text': number, 'start': [float(center), baseline], 'end': [float(center), float(top)], 'text_box': number_box, 'category_box': year_box})
    relations.append({'name': name + '统一量程台阶高度', 'ok': abs(baseline - top - depth * value / maximum) < 1e-7})
lake_edge = cubic((0, 854), (225, 839), (302, 885), (512, 869)) + cubic((512, 869), (728, 845), (845, 843), (1024, 870))
lake_mask = Image.new('L', (SIZE, SIZE))
ImageDraw.Draw(lake_mask).polygon([(round(horizontal * SCALE), round(vertical * SCALE)) for horizontal, vertical in lake_edge + [(1024, 1024), (0, 1024)]], fill=255)
lake_rgb = np.clip(paper_gain[:, :, None] * np.array([48, 118, 111]), 0, 255).astype(np.uint8)
lake = Image.fromarray(lake_rgb).convert('RGBA')
lake.putalpha(lake_mask)
canvas.alpha_composite(lake)
shore_glint = Image.new('RGBA', (SIZE, SIZE))
stroke(shore_glint, lake_edge, (173, 188, 135, 125), 1.5)
for ripple_index, ripple_y in enumerate(np.arange(877, 1010, 4.2)):
    ripple_center = 220 + 9 * math.sin(ripple_index * 1.8)
    ripple_half = 27 + ripple_index * 1.4 + 10 * math.sin(ripple_index * 2.3)
    stroke(shore_glint, [(ripple_center - ripple_half, ripple_y), (ripple_center + ripple_half, ripple_y)], (242, 210, 134, 100), .65)
shore_glint.putalpha(ImageChops.multiply(shore_glint.getchannel('A'), lake_mask))
canvas.alpha_composite(shore_glint)
reflection = ImageOps.flip(terrain.crop((0, round(peak_y * SCALE), SIZE, round(baseline * SCALE)))).resize((SIZE, 120 * SCALE), RESAMPLE)
reflection_alpha = np.asarray(reflection.getchannel('A'), dtype=np.float32)
reflection_y = np.arange(reflection.height)[:, None] / SCALE
reflection_x = np.arange(SIZE)[None, :] / SCALE
fade = np.clip(1 - reflection_y / 120, 0, 1) * (.5 + .5 * np.sin(reflection_y * 2.2)) * np.clip((reflection_x - 160) / 130, 0, 1) * np.clip((850 - reflection_x) / 130, 0, 1)
reflection.putalpha(Image.fromarray((reflection_alpha * fade * .20).astype(np.uint8)))
canvas.alpha_composite(reflection, (0, 900 * SCALE))
shore_height = min(182, 1024 * shore.height / shore.width)
paste_at(canvas, shore, (0, 1024 - shore_height, 1024, 1024))
asset_uses.append({'asset': 'asset3.png', 'role': '独立完整湖面、岸线与植物前景', 'box': [0, 1024 - shore_height, 1024, 1024]})
plaque(canvas, (48, 963, 440, 1008), '#f7e9c6', '#b6a070', 13, False)
label(canvas, brief['display_source'], (63, 970, 427, 1000), 21, '#214a39', 'title')
relations.append({'name': '每年数据点处于水平踏面内部', 'ok': all(start < center < end and abs(top - expected) < 1e-8 for (start, end, top), center, expected in zip(plateaus, sorted_positions, sorted_tops))})
finish(canvas, {'encoding': 'horizontal_terraces_with_rounded_risers', 'baseline': baseline, 'max_depth': depth, 'scale_max': maximum, 'plateaus': plateaus, 'top_path': terrace_path, 'year_x': positions.tolist(), 'layer_role': 'decorative paper layers do not encode additional series'})
