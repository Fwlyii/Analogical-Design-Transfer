import base64
import json
from pathlib import Path
import subprocess

from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path('/tmp/pwenv/bin/python')


@pytest.mark.skipif(not RUNTIME.exists() or not Path('/opt/google/chrome/chrome').exists(), reason='local browser runtime unavailable')
@pytest.mark.parametrize('source_kind, expected, passed', [('embedded', 1, True), ('embedded', 2, False), ('remote', 1, False)])
def test_rendered_count_does_not_follow_claimed_numeric_text(tmp_path, source_kind, expected, passed):
    asset = tmp_path / 'asset.png'
    Image.new('RGB', (32, 32), 'orange').save(asset)
    source = 'data:image/png;base64,' + base64.b64encode(asset.read_bytes()).decode()
    if source_kind == 'remote':
        source = 'https://example.invalid/not-an-asset.png'
    page = tmp_path / 'index.html'
    page.write_text(f'<html><body><main data-canvas-width="1024" data-canvas-height="1024"><div data-layer-id="text">Title Subtitle Legend Solar {expected}</div><img data-category="Solar" data-layer-id="asset" src="{source}" width="32" height="32"></main></body></html>')
    brief = {'title': 'Title', 'subtitle': 'Subtitle', 'legend': 'Legend', 'labels': ['Solar'], 'values': [expected]}
    (tmp_path / 'brief.json').write_text(json.dumps(brief))
    subprocess.run([str(RUNTIME), str(ROOT / 'scripts/editable-design-v27-browser.py'), str(page), str(tmp_path / 'brief.json')], check=True, timeout=30, capture_output=True)
    audit = json.loads((tmp_path / 'browser-audit.json').read_text())
    assert audit['pass'] is passed
    assert audit['observed_dom_counts']['Solar'] == (1 if source_kind == 'embedded' else 0)
