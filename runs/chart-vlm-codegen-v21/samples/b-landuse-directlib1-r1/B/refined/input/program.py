import json
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def main():
    random.seed(218)
    rng = np.random.default_rng(218)
    brief = json.loads(Path('/input/brief.json').read_text(encoding='utf-8'))
    labels = ['羊肉', '牛肉', '奶酪', '黑巧克力', '猪肉', '豆腐']
    values = [369.8, 326.2, 87.8, 69.0, 17.4, 3.5]
    printed_values = ['369.8', '326.2', '87.8', '69', '17.4', '3.5']

    if isinstance(brief, dict):
        supplied_labels = brief.get('labels')
        supplied_values = brief.get('values')
        if isinstance(supplied_labels, list) and isinstance(supplied_values, list):
            if len(supplied_labels) != len(supplied_values):
                raise ValueError('输入类别与数值数量不一致')
            supplied = dict(zip(supplied_labels, supplied_values))
            for label, value in zip(labels, values):
                if label in supplied and not math.isclose(float(supplied[label]), value, rel_tol=0, abs_tol=1e-8):
                    raise ValueError('输入数据与题目权威数值不一致：' + label)

    output = Path('/output')
    output.mkdir(parents=True, exist_ok=True)
    scale = 2
    width, height = 1024, 1536
    font_path = '/fonts/NotoSansCJKsc-Regular.otf'
    paper = (244, 240, 230)
    ink = (48, 44, 35)
    muted = (112, 103, 86)
    image = Image.new('RGB', (width * scale, height * scale), paper)
    draw = ImageDraw.Draw(image)
    fonts = {}

    def font(size):
        pixels = round(size * scale)
        if pixels not in fonts:
            fonts[pixels] = ImageFont.truetype(font_path, pixels)
        return fonts[pixels]

    def text(x, y, content, size, fill=ink):
        draw.text((round(x * scale), round(y * scale)), content, font=font(size), fill=fill, anchor='lt')

    text(108, 100, '每一口食物', 73)
    text(108, 199, '都占着土地', 73)
    text(112, 333, '生产每千克食物所需的土地', 28)
    text(112, 381, '切片长度表示占地 · 单位：平方米/每千克食物', 22, muted)

    items = []
    x_start = 112
    max_length = 800
    strip_height = 46
    maximum = max(values)

    for index, (label, value, number) in enumerate(zip(labels, values, printed_values)):
        y_top = 521 + index * 130
        label_y = y_top - 43
        text(x_start, label_y, label, 27)
        number_font = font(27)
        number_width = draw.textlength(number, font=number_font)
        draw.text((round(912 * scale - number_width), round(label_y * scale)), number, font=number_font, fill=ink, anchor='lt')

        x0 = round(x_start * scale)
        y0 = round(y_top * scale)
        x1 = x0 + round(max_length * scale * value / maximum)
        y1 = y0 + round(strip_height * scale)
        patch_width = x1 - x0
        patch_height = y1 - y0
        if patch_width <= 0 or patch_height <= 0:
            raise ValueError('数据载体不可见：' + label)
        if not (0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height):
            raise ValueError('数据载体超出画布：' + label)

        yy, xx = np.mgrid[0:patch_height, 0:patch_width]
        depth = yy.astype(np.float64) / max(1, patch_height - 1)
        base = np.zeros((patch_height, patch_width, 3), dtype=np.float64)
        base[:] = (151, 112, 69)
        vertical = 13.0 * (1.0 - depth) - 19.0 * depth ** 1.5
        layer = 2.0 * np.sin(depth * 19.0 + 0.7 * np.sin(xx / (110.0 * scale)))
        grain = rng.normal(0.0, 3.1, (patch_height, patch_width))
        base += (vertical + layer + grain)[..., None]
        base[..., 0] += 4.0 * np.sin(depth * 4.4)
        base[..., 2] -= 2.0 * np.sin(depth * 3.0)
        texture = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
        texture_draw = ImageDraw.Draw(texture)
        particle_count = max(1, int(patch_width * patch_height / (165 * scale * scale)))
        for _ in range(particle_count):
            px = int(rng.integers(0, patch_width))
            py = int(rng.integers(0, patch_height))
            span = int(rng.integers(scale, 3 * scale + 1))
            color = (120, 88, 53) if rng.random() < 0.66 else (179, 142, 94)
            texture_draw.line((px, py, min(patch_width - 1, px + span), py), fill=color, width=1)
        image.paste(texture, (x0, y0))

        actual_right = x0 + texture.width
        actual_bottom = y0 + texture.height
        actual_length = (actual_right - x0) / scale
        items.append({
            'label': label,
            'value': value,
            'encoding': 'length',
            'measure': actual_length,
            'description': '对应类别下方赭土色矩形切片的水平长度，单位为最终图像像素；左端x=' + str(x0 / scale) + '，右端x=' + str(actual_right / scale) + '，上边y=' + str(y0 / scale) + '，下边y=' + str(actual_bottom / scale) + '。坐标描述矩形边界，纹理完全位于该矩形内部。'
        })

    text(112, 1377, '数据：Poore & Nemecek (2018) /', 21, muted)
    text(112, 1414, 'Our World in Data', 21, muted)

    if len(items) != len(labels) or len({item['label'] for item in items}) != len(labels):
        raise ValueError('几何记录必须与类别一一对应')
    if any(items[i]['measure'] <= items[i + 1]['measure'] for i in range(len(items) - 1)):
        raise ValueError('可见长度顺序与真实数值不一致')
    for item in items:
        expected = max_length * item['value'] / maximum
        if abs(item['measure'] - expected) > 0.5 / scale + 1e-9:
            raise ValueError('绘制长度超出量化误差：' + item['label'])

    final_image = image.resize((width, height), Image.Resampling.LANCZOS).convert('RGB')
    if final_image.size != (1024, 1536) or final_image.mode != 'RGB':
        raise ValueError('最终图像规格不正确')
    final_image.save(output / 'render.png')
    (output / 'geometry.json').write_text(json.dumps({'items': items}, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
