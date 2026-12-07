"""用提取素材与数据布局重建竖直数据载体，不依赖远端模型重新渲染。"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from .correct import fit_scale, stretch_cutout


def quantitative_layout(layers: list[dict], values: dict[str, float], canvas_height: int) -> list[dict]:
    if not layers or any(layer['label'] not in values for layer in layers):
        raise ValueError('missing_data_binding')
    if len({layer['label'] for layer in layers}) != len(layers):
        raise ValueError('duplicate_data_binding')
    heights = [layer['baseline_y'] - layer['top_y'] for layer in layers]
    numbers = [values[layer['label']] for layer in layers]
    if min(heights) <= 0 or min(numbers) <= 0:
        raise ValueError('pilot_requires_positive_heights_and_values')
    scale = fit_scale(heights, numbers)
    for layer, number in zip(layers, numbers):
        overhead = max([layer['top_y'] - follower['bbox'][1]
                        for follower in layer['followers'] if follower['anchor'] == 'top'] + [0])
        scale = min(scale, (layer['baseline_y'] - overhead) / number)
    if scale <= 0:
        raise ValueError('no_vertical_room')
    layouts = []
    for layer, value, old_height in zip(layers, numbers, heights):
        height = max(1, int(round(scale * value)))
        top = layer['baseline_y'] - height
        followers = []
        for follower in layer['followers']:
            bounds = follower['bbox']
            if follower['anchor'] == 'top':
                delta = top - layer['top_y']
            else:
                center = (bounds[1] + bounds[3]) / 2
                fraction = (layer['baseline_y'] - center) / old_height
                delta = int(round(layer['baseline_y'] - fraction * height - center))
            if bounds[1] + delta < 0 or bounds[3] + delta > canvas_height:
                raise ValueError('follower_outside_canvas')
            followers.append({**follower, 'delta_y': delta})
        layouts.append({'label': layer['label'], 'value': value, 'scale': scale,
                        'top_y': top, 'baseline_y': layer['baseline_y'], 'height': height,
                        'old_height': old_height, 'followers': followers})
    return layouts


def paste_layer(canvas: Image.Image, layer: Image.Image, left: int, top: int):
    if left < 0 or top < 0 or left + layer.width > canvas.width or top + layer.height > canvas.height:
        raise ValueError('asset_outside_canvas')
    canvas.alpha_composite(layer.convert('RGBA'), (left, top))


def render_scene(directory: Path, output: Path | None = None) -> Image.Image:
    scene = json.loads((directory / 'scene.json').read_text())
    canvas = Image.open(directory / scene['background']).convert('RGBA')
    for item in scene['bodies']:
        asset = np.asarray(Image.open(directory / item['asset']).convert('RGBA'))
        if item['height'] == 1:
            layer = Image.fromarray(asset).resize((asset.shape[1], 1), Image.Resampling.LANCZOS)
        else:
            rgb, alpha = stretch_cutout(asset[..., :3], asset[..., 3].astype(float) / 255, item['height'])
            layer = Image.fromarray(np.dstack([np.clip(rgb, 0, 255).astype(np.uint8),
                                               np.clip(alpha * 255, 0, 255).astype(np.uint8)]))
        paste_layer(canvas, layer, item['left'], item['top'])
    for item in scene['followers'] + scene['foregrounds'] + scene['fixed_text']:
        layer = Image.open(directory / item['asset']).convert('RGBA')
        paste_layer(canvas, layer, item['left'], item['top'])
    image = canvas.convert('RGB')
    if output:
        image.save(output)
    return image
