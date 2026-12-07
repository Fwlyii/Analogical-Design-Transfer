import json
from pathlib import Path

import pytest
from PIL import Image

from chartmeta.dynamic_codegen import audit_geometry, preview, run_program


def test_geometry_is_self_report_and_rejects_duplicate_labels(tmp_path):
    brief = {'labels': ['large', 'small'], 'values': [100, 25]}
    path = tmp_path / 'geometry.json'
    items = [{'label': label, 'value': value, 'encoding': 'area', 'measure': value * 3}
             for label, value in zip(brief['labels'], brief['values'])]
    path.write_text(json.dumps({'items': items}))
    result = audit_geometry(path, brief)
    assert result['valid'] and result['mae_pp'] == 0
    assert result['evidence'] == 'model_self_report_not_pixel_validation'
    items[1]['label'] = 'large'
    path.write_text(json.dumps({'items': items}))
    assert not audit_geometry(path, brief)['valid']


def test_geometry_detects_area_length_confusion_and_nonfinite(tmp_path):
    brief = {'labels': ['large', 'small'], 'values': [100, 25]}
    path = tmp_path / 'geometry.json'
    items = [{'label': label, 'value': value, 'encoding': 'area', 'measure': measure}
             for label, value, measure in zip(brief['labels'], brief['values'], [100, 50])]
    path.write_text(json.dumps({'items': items}))
    assert not audit_geometry(path, brief)['valid']
    items[1]['measure'] = float('nan')
    path.write_text(json.dumps({'items': items}))
    assert not audit_geometry(path, brief)['valid']


def test_preview_caps_size_preserving_source(tmp_path):
    source = tmp_path / 'source.png'
    Image.new('RGB', (1024, 1536), 'white').save(source)
    original = source.read_bytes()
    result = preview(source, tmp_path / 'preview.png')
    assert Image.open(result).size == (800, 1200)
    assert source.read_bytes() == original


@pytest.mark.parametrize('size', [(1024, 1536), (1199, 1312)])
def test_sandbox_hides_credentials_and_host_and_denies_network(tmp_path, monkeypatch, size):
    runtime = Path('/home/wenli/science/Analogy-Based/.venv')
    font = Path('/home/wenli/.local/share/fonts/NotoSansCJKsc-Regular.otf')
    if not runtime.exists() or not font.exists():
        import pytest
        pytest.skip('local experiment runtime unavailable')
    monkeypatch.setenv('EXPERIMENT_SECRET', 'never-inherit-this')
    input_dir = tmp_path / 'input'
    input_dir.mkdir()
    (input_dir / 'brief.json').write_text(json.dumps({'labels': ['one'], 'values': [1]}))
    (input_dir / 'program.py').write_text('''import os, socket, json
from pathlib import Path
from PIL import Image
assert 'EXPERIMENT_SECRET' not in os.environ
assert not Path('/home/wenli/.codex').exists()
try:
    Path('/input/forbidden.txt').write_text('bad')
    raise AssertionError('input writable')
except OSError:
    pass
connection = socket.socket()
connection.settimeout(0.2)
assert connection.connect_ex(('1.1.1.1', 443)) != 0
Image.new('RGB', (1024, 1536), 'white').save('/output/render.png')
Path('/output/geometry.json').write_text(json.dumps({'items': [{'label': 'one', 'value': 1, 'encoding': 'height', 'measure': 100}]}))
'''.replace('(1024, 1536)', repr(size)))
    result = run_program(input_dir, tmp_path / 'output', runtime, font,
                         Path(__file__).resolve().parents[1] / 'scripts/codegen-sandbox.sh', expected_size=size)
    assert result['render_success'], result
    assert result['geometry']['valid']
