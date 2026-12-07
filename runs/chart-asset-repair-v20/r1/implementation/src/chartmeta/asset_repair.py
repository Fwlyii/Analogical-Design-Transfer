"""开发期载体分层修订：刚性端部、完整清除和显式素材归属。"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image


def box_mask(shape, bounds, padding=0):
    left, top, right, bottom = bounds
    height, width = shape[:2]
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise ValueError('invalid_asset_box')
    mask = np.zeros((height, width), bool)
    mask[max(0, top-padding):min(height, bottom+padding),
         max(0, left-padding):min(width, right+padding)] = True
    return mask


def text_owner(bounds, groups):
    left, top, right, bottom = bounds
    area = (right-left) * (bottom-top)
    if area <= 0:
        raise ValueError('invalid_text_box')
    overlaps = []
    for index, group in enumerate(groups):
        overlap = max(0, min(right, group[2])-max(left, group[0])) * max(0, min(bottom, group[3])-max(top, group[1]))
        overlaps.append((overlap / area, index))
    share, index = max(overlaps, default=(0, -1))
    return index if share >= 0.5 else None


def label_position(preferred_top, height, cap_bottom, baseline, foot_height, gap=4):
    lower = cap_bottom + gap
    upper = baseline - foot_height - gap - height
    if lower > upper:
        return baseline + 8, False
    return int(np.clip(preferred_top, lower, upper)), True


def resize_with_cap(image, height, cap_height):
    if height <= 0 or not 0 <= cap_height < image.height:
        raise ValueError('invalid_cap_geometry')
    if height <= cap_height:
        raise ValueError('target_too_short_for_rigid_cap')
    result = Image.new('RGBA', (image.width, height))
    result.paste(image.crop((0, 0, image.width, cap_height)), (0, 0))
    result.paste(image.crop((0, cap_height, image.width, image.height)).resize(
        (image.width, height-cap_height), Image.Resampling.LANCZOS), (0, cap_height))
    return result


def render_scene(directory: Path):
    scene = json.loads((directory / 'scene.json').read_text())
    result = Image.open(directory / scene['background']).convert('RGBA')
    for layer in scene['layers']:
        asset = Image.open(directory / layer['asset']).convert('RGBA')
        left, top = layer['left'], layer['top']
        if min(left, top) < 0 or left+asset.width > result.width or top+asset.height > result.height:
            raise ValueError('asset_outside_canvas')
        result.alpha_composite(asset, (left, top))
    return result.convert('RGB')
