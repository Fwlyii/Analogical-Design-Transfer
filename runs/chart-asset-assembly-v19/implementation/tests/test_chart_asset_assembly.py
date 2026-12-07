import json

import numpy as np
import pytest
from PIL import Image

from chartmeta.assembly import quantitative_layout, render_scene


def test_data_ratios_and_unchanged_follower_dimensions():
    layers = [
        {'label': 'large', 'top_y': 100, 'baseline_y': 500, 'followers': []},
        {'label': 'small', 'top_y': 200, 'baseline_y': 500,
         'followers': [{'name': 'landmark', 'bbox': [10, 150, 80, 200], 'anchor': 'top'}]},
    ]
    layout = quantitative_layout(layers, {'large': 100, 'small': 25}, 600)
    assert layout[0]['height'] == 4 * layout[1]['height']
    follower = layout[1]['followers'][0]
    assert follower['bbox'][3] + follower['delta_y'] == layout[1]['top_y']
    assert follower['bbox'] == [10, 150, 80, 200]


def test_invalid_binding_is_rejected():
    with pytest.raises(ValueError, match='missing_data_binding'):
        quantitative_layout([{'label': 'missing'}], {'known': 10}, 500)


def test_render_keeps_follower_pixels_and_moves_as_a_layer(tmp_path):
    Image.new('RGB', (40, 60), 'white').save(tmp_path / 'background.png')
    Image.new('RGBA', (10, 20), (80, 100, 120, 255)).save(tmp_path / 'body.png')
    cap = np.zeros((5, 10, 4), dtype=np.uint8)
    cap[:, :, :] = [200, 40, 20, 255]
    cap[2, 3, :3] = [1, 2, 3]
    Image.fromarray(cap).save(tmp_path / 'cap.png')
    scene = {'background': 'background.png',
             'bodies': [{'asset': 'body.png', 'height': 30, 'left': 10, 'top': 20}],
             'followers': [{'asset': 'cap.png', 'left': 10, 'top': 15}],
             'foregrounds': [], 'fixed_text': []}
    (tmp_path / 'scene.json').write_text(json.dumps(scene))
    result = np.asarray(render_scene(tmp_path))
    assert np.array_equal(result[15:20, 10:20], cap[:, :, :3])
    assert np.array_equal(result[50, 10], [255, 255, 255])
    assert np.array_equal(result[20:50, 10], np.tile([80, 100, 120], (30, 1)))
