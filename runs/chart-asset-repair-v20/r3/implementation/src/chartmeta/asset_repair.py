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


def tapered_stem(texture, height, top_interval, bottom_interval):
    if height < 2 or any(right <= left for left, right in [top_interval, bottom_interval]):
        raise ValueError('invalid_stem_geometry')
    left = min(top_interval[0], bottom_interval[0])
    right = max(top_interval[1], bottom_interval[1])
    canvas = np.zeros((height, right-left, 4), np.uint8)
    strip = np.asarray(texture.convert('RGB'))
    for row, fraction in enumerate(np.linspace(0, 1, height)):
        row_left = round(top_interval[0]*(1-fraction)+bottom_interval[0]*fraction)-left
        row_right = round(top_interval[1]*(1-fraction)+bottom_interval[1]*fraction)-left
        source_row = Image.fromarray(strip[min(strip.shape[0]-1, round(fraction*(strip.shape[0]-1))):
                                           min(strip.shape[0]-1, round(fraction*(strip.shape[0]-1)))+1])
        canvas[row, row_left:row_right, :3] = np.asarray(source_row.resize((row_right-row_left, 1)))[0]
        canvas[row, row_left:row_right, 3] = 255
    return Image.fromarray(canvas), left


def trace_stem(image, bounds, expected_center):
    left, top, right, bottom = bounds
    box_mask(image.shape, bounds)
    crop = image[top:bottom, left:right].astype(float)
    columns = np.arange(right-left)
    mask = np.zeros(image.shape[:2], bool)
    center = expected_center-left
    for row in range(crop.shape[0]-1, -1, -1):
        fraction = np.linspace(0, 1, right-left)[:, None]
        background = crop[row, :2].mean(axis=0)*(1-fraction)+crop[row, -2:].mean(axis=0)*fraction
        contrast = np.linalg.norm(crop[row]-background, axis=1)
        scores = contrast / (1+((columns-center)/max(6, (right-left)/3))**2)
        peak = int(np.argmax(scores))
        if contrast[peak] < 12:
            continue
        threshold = max(8, contrast[peak]*0.3)
        begin, end = peak, peak+1
        while begin > 1 and contrast[begin-1] >= threshold:
            begin -= 1
        while end < right-left-1 and contrast[end] >= threshold:
            end += 1
        mask[top+row, left+begin:left+end] = True
        center = (begin+end-1)/2
    return mask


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
