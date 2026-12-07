from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image


def _box(value, size):
    if not isinstance(value, list) or len(value) != 4 or any(type(entry) is not int for entry in value):
        raise ValueError('box_requires_four_integers')
    left, top, right, bottom = value
    if not (0 <= left < right <= size[0] and 0 <= top < bottom <= size[1]):
        raise ValueError('box_outside_image')
    return tuple(value)


def audit_preservation(source: Path, output: Path, manifest: Path) -> dict:
    with Image.open(source) as image:
        original = image.convert('RGB')
    with Image.open(output) as image:
        rendered = image.convert('RGB')
    result = {'same_canvas': original.size == rendered.size, 'assets': [],
              'evidence': 'pixel_comparison_at_model_declared_regions_not_semantic_or_geometry_proof'}
    if result['same_canvas']:
        difference = np.abs(np.asarray(original, dtype=np.int16) - np.asarray(rendered, dtype=np.int16))
        result['unchanged_pixel_fraction'] = float(np.mean(np.max(difference, axis=2) == 0))
        result['changed_over_12_fraction'] = float(np.mean(np.max(difference, axis=2) > 12))
        result['mean_absolute_channel_difference'] = float(np.mean(difference))
        heat = np.clip(np.max(difference, axis=2) * 3, 0, 255).astype(np.uint8)
        Image.fromarray(heat).save(output.parent / 'difference.png')
    if not manifest.is_file():
        result['manifest_error'] = 'missing_reuse_manifest'
        return result
    try:
        declarations = json.loads(manifest.read_text())['assets']
        if not isinstance(declarations, list):
            raise ValueError('assets_must_be_list')
    except (ValueError, KeyError, TypeError) as error:
        result['manifest_error'] = str(error)
        return result
    for declaration in declarations:
        asset = {'declaration': declaration}
        try:
            source_box = _box(declaration['source_box'], original.size)
            output_box = _box(declaration['output_box'], rendered.size)
            actual = rendered.crop(output_box)
            expected = original.crop(source_box).resize(actual.size, Image.Resampling.LANCZOS)
            difference = np.abs(np.asarray(expected, dtype=np.int16) - np.asarray(actual, dtype=np.int16))
            selected = np.ones((actual.height, actual.width), dtype=bool)
            if declaration.get('mask'):
                mask_path = (manifest.parent / declaration['mask']).resolve()
                if not mask_path.is_relative_to(manifest.parent.resolve()):
                    raise ValueError('mask_outside_output')
                with Image.open(mask_path) as image:
                    if image.size != actual.size:
                        raise ValueError('mask_size_mismatch')
                    selected = np.asarray(image.convert('L')) > 127
            count = int(selected.sum())
            if count == 0:
                raise ValueError('empty_mask')
            asset.update(valid=True, checked_pixels=count, mask_fraction=float(selected.mean()),
                         mean_absolute_channel_difference=float(difference[selected].mean()),
                         matching_within_3_fraction=float(np.mean(np.max(difference, axis=2)[selected] <= 3)))
        except (ValueError, KeyError, TypeError, OSError) as error:
            asset.update(valid=False, error=str(error))
        result['assets'].append(asset)
    return result
