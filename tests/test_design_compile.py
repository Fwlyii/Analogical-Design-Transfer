import json

import numpy as np
import pytest
from PIL import Image

from chartmeta.design_compile import audit_render, box_checked, polygon_mask


def test_invalid_region_and_coordinate_rejected():
    with pytest.raises(ValueError):
        box_checked([0, 0, 21, 20], (20, 20))
    with pytest.raises(ValueError):
        polygon_mask([[0, 0], [21, 0], [0, 20]], (20, 20))


def test_gate_detects_clipped_geometry_stale_labels_and_protected_changes(tmp_path):
    Image.new('RGB', (100, 100), 'white').save(tmp_path / 'source.png')
    Image.new('L', (100, 100), 255).save(tmp_path / 'allowed.png')
    Image.new('RGB', (100, 100), 'white').save(tmp_path / 'render.png')
    for index, width in enumerate([80, 20]):
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask[20:30, 10:10 + width] = 255
        Image.fromarray(mask).save(tmp_path / f'mask{index}.png')
    items = [{'label': label, 'encoding': 'width', 'mask': f'mask{index}.png'} for index, label in enumerate(['big', 'small'])]
    (tmp_path / 'raster.json').write_text(json.dumps({'items': items}))
    texts = [{'label': label, 'value_text': str(value), 'box': [0, 0, 20, 20]} for label, value in [('big', 100), ('small', 25)]]
    (tmp_path / 'text.json').write_text(json.dumps({'items': texts}))
    def audit():
        return audit_render(tmp_path / 'source.png', tmp_path / 'render.png', tmp_path / 'allowed.png', tmp_path, {'labels': ['big', 'small'], 'values': [100, 25]})
    assert audit()['structural_pass']
    mask = np.asarray(Image.open(tmp_path / 'mask0.png')).copy()
    mask[:, 50:] = 0
    Image.fromarray(mask).save(tmp_path / 'mask0.png')
    assert 'raster_ratio_error_above_1pp' in audit()['errors']
    texts[0]['value_text'] = '50'
    (tmp_path / 'text.json').write_text(json.dumps({'items': texts}))
    assert 'text:stale_value_text' in audit()['errors']
    Image.new('L', (100, 100), 0).save(tmp_path / 'allowed.png')
    Image.new('RGB', (100, 100), 'black').save(tmp_path / 'render.png')
    assert audit()['unauthorized_changed_pixels'] == 10000
