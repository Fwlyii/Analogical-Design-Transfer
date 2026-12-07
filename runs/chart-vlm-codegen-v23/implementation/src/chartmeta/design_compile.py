from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, Field, model_validator

from .dynamic_codegen import sha256
from .image_api import save_record


class AssetSpec(BaseModel):
    id: str = Field(pattern=r'^[a-z][a-z0-9_]{0,35}$')
    name: str
    role: Literal['object', 'texture', 'label_plate']
    method: Literal['sam', 'polygon', 'rect']
    box: list[int] = Field(min_length=4, max_length=4)
    polygon: list[list[int]] = Field(default_factory=list, max_length=100)
    remove_from_scene: bool
    relation: str


class Erasure(BaseModel):
    name: str
    polygon: list[list[int]] = Field(min_length=3, max_length=100)
    target: Literal['background', 'both']


class CompilePlan(BaseModel):
    design_analysis: str
    encoding: str
    assets: list[AssetSpec] = Field(min_length=1, max_length=24)
    erasures: list[Erasure] = Field(max_length=24)
    edit_regions: list[list[list[int]]] = Field(min_length=1, max_length=12)
    protected_regions: list[list[int]] = Field(max_length=12)
    relationships: list[str]
    asset_issues: list[str]
    ready_for_codegen: bool
    limitations: list[str]

    @model_validator(mode='after')
    def unique_ids(self):
        if len({asset.id for asset in self.assets}) != len(self.assets):
            raise ValueError('duplicate_asset_ids')
        return self


def box_checked(box, size):
    if len(box) != 4 or any(type(value) is not int for value in box):
        raise ValueError('invalid_box')
    left, top, right, bottom = box
    if not 0 <= left < right <= size[0] or not 0 <= top < bottom <= size[1]:
        raise ValueError('box_outside_canvas')
    return tuple(box)


def polygon_mask(points, size):
    if len(points) < 3 or any(len(point) != 2 or any(type(value) is not int for value in point)
                             or not 0 <= point[0] <= size[0] or not 0 <= point[1] <= size[1] for point in points):
        raise ValueError('invalid_polygon')
    mask = Image.new('L', size)
    ImageDraw.Draw(mask).polygon([tuple(point) for point in points], fill=255)
    return np.asarray(mask) > 0


def prepare_assets(source: Path, plan: CompilePlan, output: Path, segmenter, inpainter, font: Path):
    output.mkdir(parents=True, exist_ok=True)
    if (output / 'manifest.json').exists():
        return json.loads((output / 'manifest.json').read_text())
    from .correct import dilate
    original = Image.open(source).convert('RGB')
    pixels = np.asarray(original)
    size = original.size
    manifest = {'source_sha256': sha256(source), 'assets': [], 'failures': []}
    cleanup_masks = []
    masks = []
    for spec in plan.assets:
        try:
            left, top, right, bottom = box_checked(spec.box, size)
            mask = np.zeros((size[1], size[0]), dtype=bool)
            if spec.method == 'sam':
                padding = max(12, round(max(right - left, bottom - top) * 0.15))
                crop_box = (max(0, left - padding), max(0, top - padding),
                            min(size[0], right + padding), min(size[1], bottom + padding))
                crop = original.crop(crop_box)
                scale = min(4.0, 1024 / max(crop.size))
                scaled = crop.resize((round(crop.width * scale), round(crop.height * scale)), Image.Resampling.LANCZOS)
                prompt_box = [round((left - crop_box[0]) * scale), round((top - crop_box[1]) * scale),
                              round((right - crop_box[0]) * scale), round((bottom - crop_box[1]) * scale)]
                extracted = segmenter(np.asarray(scaled), [prompt_box])[0]
                local = np.asarray(Image.fromarray(np.uint8(extracted) * 255).resize(crop.size, Image.Resampling.NEAREST)) > 0
                mask[crop_box[1]:crop_box[3], crop_box[0]:crop_box[2]] = local
            elif spec.method == 'polygon':
                mask = polygon_mask(spec.polygon, size)
            else:
                mask[top:bottom, left:right] = True
            if not mask.any():
                raise ValueError('empty_asset_mask')
            rows, columns = np.nonzero(mask)
            actual_box = [int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1]
            full = Image.fromarray(np.dstack([pixels, np.uint8(mask) * 255]))
            full.crop(actual_box).save(output / (spec.id + '.png'))
            Image.fromarray(np.uint8(mask) * 255).save(output / (spec.id + '-mask.png'))
            manifest['assets'].append({**spec.model_dump(), 'actual_box': actual_box,
                'path': spec.id + '.png', 'mask_path': spec.id + '-mask.png', 'mask_pixels': int(mask.sum()),
                'sha256': sha256(output / (spec.id + '.png'))})
            masks.append((spec.id, mask))
            if spec.remove_from_scene:
                cleanup_masks.append(dilate(mask, 3))
        except (ValueError, OSError, RuntimeError) as error:
            manifest['failures'].append({'id': spec.id, 'error': str(error)[:500]})
    both = [polygon_mask(item.polygon, size) for item in plan.erasures if item.target == 'both']
    backdrop = [polygon_mask(item.polygon, size) for item in plan.erasures if item.target == 'background']
    clean = pixels.copy()
    for mask in cleanup_masks + both:
        clean = inpainter(clean, mask)
    Image.fromarray(clean).save(output / 'texture_clean.png')
    background = clean.copy()
    for mask in backdrop:
        background = inpainter(background, mask)
    Image.fromarray(background).save(output / 'background.png')
    for asset in manifest['assets']:
        bounds = tuple(asset['actual_box'])
        full_mask = np.asarray(Image.open(output / asset['mask_path']))
        clean_asset = Image.fromarray(np.dstack([clean, full_mask])).crop(bounds)
        clean_asset.save(output / (asset['id'] + '-clean.png'))
        asset['clean_path'] = asset['id'] + '-clean.png'
    allowed = np.zeros(pixels.shape[:2], dtype=bool)
    for points in plan.edit_regions:
        allowed |= polygon_mask(points, size)
    for bounds in plan.protected_regions:
        left, top, right, bottom = box_checked(bounds, size)
        allowed[top:bottom, left:right] = False
    Image.fromarray(np.uint8(allowed) * 255).save(output / 'allowed_edit.png')
    sheet = Image.new('RGB', (1200, 1100), '#ededed')
    draw = ImageDraw.Draw(sheet)
    caption_font = ImageFont.truetype(str(font), 15)
    for index, filename in enumerate(['background.png', 'texture_clean.png']):
        thumb = Image.open(output / filename).convert('RGB')
        thumb.thumbnail((370, 505))
        top = index * 550
        draw.text((5, top + 5), filename, fill='black', font=caption_font)
        sheet.paste(thumb, (5, top + 30))
    for index, asset in enumerate(manifest['assets']):
        left = 385 + (index % 4) * 200
        top = (index // 4) * 180
        draw.text((left, top), asset['id'], fill='black', font=caption_font)
        patch = Image.open(output / asset['path']).convert('RGBA')
        patch.thumbnail((190, 150))
        tile = Image.new('RGBA', patch.size, '#777777')
        tile.alpha_composite(patch)
        sheet.paste(tile.convert('RGB'), (left, top + 25))
    sheet.save(output / 'sheet.png')
    overlay = original.copy()
    overlay_draw = ImageDraw.Draw(overlay, 'RGBA')
    for index, (name, mask) in enumerate(masks):
        color = [(255, 50, 50, 95), (40, 180, 240, 95), (190, 50, 220, 95)][index % 3]
        tint = Image.new('RGBA', size, color)
        overlay.paste(tint.convert('RGB'), (0, 0), Image.fromarray(np.uint8(mask) * 90))
    overlay.thumbnail((1000, 1000))
    overlay.save(output / 'mask-overlay.png')
    save_record(output / 'manifest.json', manifest)
    return manifest


def audit_render(source: Path, rendered: Path, allowed_path: Path, output: Path, brief: dict):
    original = np.asarray(Image.open(source).convert('RGB'))
    final = np.asarray(Image.open(rendered).convert('RGB'))
    allowed = np.asarray(Image.open(allowed_path).convert('L')) > 127
    if original.shape != final.shape:
        return {'structural_pass': False, 'errors': ['canvas_size_changed']}
    changed = np.any(original != final, axis=2)
    result = {'unauthorized_changed_pixels': int((changed & ~allowed).sum()),
              'unchanged_pixel_fraction': float((~changed).mean()), 'errors': [],
              'mask_evidence': 'model_exported_raster_masks_not_independent_image_segmentation'}
    if result['unauthorized_changed_pixels']:
        result['errors'].append('protected_pixels_changed')
    measures = []
    try:
        raster = json.loads((output / 'raster.json').read_text())
        if sorted(item['label'] for item in raster['items']) != sorted(brief['labels']):
            raise ValueError('raster_labels_missing_or_duplicated')
        truth = dict(zip(brief['labels'], brief['values']))
        encodings = set()
        for item in raster['items']:
            mask_path = (output / item['mask']).resolve()
            if not mask_path.is_relative_to(output.resolve()):
                raise ValueError('mask_outside_output')
            mask = np.asarray(Image.open(mask_path).convert('L')) > 127
            if mask.shape != allowed.shape:
                raise ValueError('carrier_mask_size_mismatch')
            if not mask.any():
                raise ValueError('carrier_empty')
            rows, columns = np.nonzero(mask)
            encoding = item['encoding']
            encodings.add(encoding)
            if encoding == 'area':
                measure = float(mask.sum())
            elif encoding == 'width':
                measure = float(columns.max() - columns.min() + 1)
            elif encoding == 'height':
                measure = float(rows.max() - rows.min() + 1)
            else:
                raise ValueError('unsupported_raster_encoding')
            measures.append({'label': item['label'], 'value': truth[item['label']], 'measure': measure,
                             'bbox': [int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1]})
        if len(encodings) != 1:
            raise ValueError('inconsistent_raster_encoding')
        peak_measure = max(item['measure'] for item in measures)
        peak_value = max(truth.values())
        errors = [100 * abs(item['measure'] / peak_measure - item['value'] / peak_value) for item in measures]
        result['raster_max_error_pp'] = max(errors)
        result['raster_measurements'] = measures
        if max(errors) > 1.0:
            result['errors'].append('raster_ratio_error_above_1pp')
    except (ValueError, TypeError, KeyError, OSError) as error:
        result['errors'].append('raster:' + str(error))
    try:
        texts = json.loads((output / 'text.json').read_text())['items']
        if sorted(item['label'] for item in texts) != sorted(brief['labels']):
            raise ValueError('text_labels_missing_or_duplicated')
        truth = dict(zip(brief['labels'], brief['values']))
        for item in texts:
            number = float(item['value_text'].replace(',', ''))
            if not math.isfinite(number) or not math.isclose(number, truth[item['label']]):
                raise ValueError('stale_value_text')
            box_checked(item['box'], (original.shape[1], original.shape[0]))
        result['text_declarations_valid'] = True
    except (ValueError, TypeError, KeyError, OSError) as error:
        result['errors'].append('text:' + str(error))
    result['structural_pass'] = not result['errors']
    result['visual_quality_pass'] = None
    return result
