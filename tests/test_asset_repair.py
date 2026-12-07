import numpy as np
import pytest
from PIL import Image
import importlib.util
from pathlib import Path

from chartmeta.asset_repair import box_mask, label_position, resize_with_cap, tapered_stem, text_owner, trace_stem


def test_cleanup_includes_crest_above_water_center():
    cleanup = box_mask((100, 100), [20, 30, 70, 90], padding=3)
    assert cleanup[29, 40] and cleanup[30, 40]
    assert not cleanup[20, 40]


def test_text_belongs_to_full_sign_box_even_when_segmentation_has_holes():
    assert text_owner([20, 30, 40, 50], [[10, 20, 50, 60]]) == 0
    assert text_owner([60, 30, 80, 50], [[10, 20, 50, 60]]) is None


def test_short_pole_moves_label_below_baseline_without_covering_head():
    top, attached = label_position(90, 40, 95, 110, 8)
    assert not attached and top > 110


def test_attached_label_fits_between_head_and_foot():
    top, attached = label_position(30, 40, 60, 200, 20)
    assert attached and top >= 64 and top+40 <= 176


def test_rigid_cap_pixels_survive_stem_resize():
    array = np.zeros((30, 12, 4), np.uint8)
    array[:, :, :] = [50, 90, 120, 255]
    array[2, 3] = [210, 30, 90, 255]
    result = np.asarray(resize_with_cap(Image.fromarray(array), 18, 8))
    assert result.shape == (18, 12, 4)
    assert np.array_equal(result[:8], array[:8])
    with pytest.raises(ValueError, match='target_too_short'):
        resize_with_cap(Image.fromarray(array), 8, 8)


def test_tapered_stem_meets_both_connection_intervals():
    stem, left = tapered_stem(Image.new('RGB', (6, 10), 'brown'), 30, (12, 16), (18, 24))
    alpha = np.asarray(stem)[..., 3]
    assert left == 12
    assert np.flatnonzero(alpha[0]).tolist() == [0, 1, 2, 3]
    assert np.flatnonzero(alpha[-1]).tolist() == [6, 7, 8, 9, 10, 11]
    assert all(row.any() for row in alpha)


def test_stem_trace_keeps_shifted_neck_continuous():
    image = np.full((60, 60, 3), [50, 60, 90], np.uint8)
    for row in range(10, 50):
        center = 24+row//10
        image[row, center-2:center+3] = [180, 120, 30]
    mask = trace_stem(image, [10, 10, 45, 50], 29)
    assert all(row.any() for row in mask[10:50])
    assert not mask[:, :10].any()
    assert mask[10, 25] and mask[49, 28]


def test_imported_review_schema_resolves_nested_models():
    path = Path(__file__).resolve().parents[1] / 'scripts/asset-repair-v20-review.py'
    spec = importlib.util.spec_from_file_location('repair_review_loader_test', path)
    loader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loader)
    reviewer = loader.load('nested_review_schema_test', 'asset-assembly-v19-review.py')
    geometry = reviewer.Geometry.model_validate({'encoding': 'height', 'readings': [
        {'label': 'sample', 'visual_percent': 50}], 'number_mask_leak': False, 'note': ''})
    assert geometry.readings[0].visual_percent == 50
    pair = reviewer.Pair.model_validate({'images': [{'image_index': 1, 'aesthetics': 4,
        'labels_values_correct': True, 'defects': []}], 'identity_preserved': True,
        'preferred_image': 1, 'note': ''})
    assert pair.images[0].aesthetics == 4
