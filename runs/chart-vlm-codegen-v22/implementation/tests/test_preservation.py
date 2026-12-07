import json

import numpy as np
from PIL import Image

from chartmeta.preservation import audit_preservation


def test_pixel_audit_detects_reused_crop_and_wrong_claim(tmp_path):
    generator = np.random.default_rng(5)
    source = Image.fromarray(generator.integers(0, 256, (40, 50, 3), dtype=np.uint8))
    output = Image.new('RGB', source.size, 'white')
    output.paste(source.crop((2, 3, 12, 13)).resize((20, 20), Image.Resampling.LANCZOS), (20, 10))
    source.save(tmp_path / 'source.png')
    output.save(tmp_path / 'render.png')
    declarations = [{'name': 'actual', 'source_box': [2, 3, 12, 13], 'output_box': [20, 10, 40, 30]},
                    {'name': 'false', 'source_box': [2, 3, 12, 13], 'output_box': [0, 0, 20, 20]},
                    {'name': 'invalid', 'source_box': [-1, 3, 12, 13], 'output_box': [0, 0, 20, 20]}]
    (tmp_path / 'reuse.json').write_text(json.dumps({'assets': declarations}))
    audit = audit_preservation(tmp_path / 'source.png', tmp_path / 'render.png', tmp_path / 'reuse.json')
    assert audit['assets'][0]['matching_within_3_fraction'] == 1
    assert audit['assets'][1]['matching_within_3_fraction'] < 0.1
    assert not audit['assets'][2]['valid']
    assert audit['changed_over_12_fraction'] > 0.9


def test_reuse_masks_cannot_hide_empty_evidence_or_read_outside(tmp_path):
    Image.new('RGB', (10, 10), 'white').save(tmp_path / 'source.png')
    Image.new('RGB', (10, 10), 'white').save(tmp_path / 'render.png')
    Image.new('L', (10, 10), 0).save(tmp_path / 'empty.png')
    assets = [{'source_box': [0, 0, 10, 10], 'output_box': [0, 0, 10, 10], 'mask': mask}
              for mask in ['empty.png', '../outside.png']]
    (tmp_path / 'reuse.json').write_text(json.dumps({'assets': assets}))
    audit = audit_preservation(tmp_path / 'source.png', tmp_path / 'render.png', tmp_path / 'reuse.json')
    assert audit['unchanged_pixel_fraction'] == 1
    assert [asset['error'] for asset in audit['assets']] == ['empty_mask', 'mask_outside_output']
