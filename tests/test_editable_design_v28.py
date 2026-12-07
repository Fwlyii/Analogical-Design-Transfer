import base64
import importlib.util
import json
from pathlib import Path
import subprocess

from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('v28', ROOT / 'scripts/editable-design-v28.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.mark.parametrize('mode, passed', [('visible', True), ('hidden', False), ('transparent', False), ('covered', False), ('wrongcount', False), ('missing', False)])
def test_browser_rejects_invisible_or_missing_icons(tmp_path, mode, passed):
    asset = tmp_path / 'asset.png'
    Image.new('RGB', (32, 32), 'orange').save(asset)
    source = 'data:image/png;base64,' + base64.b64encode(asset.read_bytes()).decode()
    if mode == 'missing':
        source = 'https://example.invalid/missing.png'
    style = {'hidden': 'display:none;', 'transparent': 'opacity:0;'}.get(mode, '')
    cover = '<div style="position:absolute;left:0;top:100px;width:50px;height:50px;background:white;z-index:4"></div>' if mode == 'covered' else ''
    page = tmp_path / 'index.html'
    page.write_text(f'<body style="margin:0"><main data-canvas-width="1024" data-canvas-height="1024"><div data-layer-id="text">Title Subtitle Legend Solar 1</div><img data-category="Solar" data-layer-id="image" src="{source}" style="position:absolute;left:0;top:100px;width:32px;height:32px;{style}">{cover}</main></body>')
    brief = {'title': 'Title', 'subtitle': 'Subtitle', 'legend': 'Legend', 'labels': ['Solar'], 'values': [2 if mode == 'wrongcount' else 1]}
    (tmp_path / 'brief.json').write_text(json.dumps(brief))
    subprocess.run(['/tmp/pwenv/bin/python', str(ROOT / 'scripts/editable-design-v28-browser.py'), str(page), str(tmp_path / 'brief.json')], check=True, timeout=30, capture_output=True)
    assert json.loads((tmp_path / 'browser-audit.json').read_text())['pass'] is passed


def test_pixel_score_cannot_pass_on_printed_totals_alone():
    task = MODULE.TASKS[0]
    observation = {'readable_text': [task['title'], task['subtitle'], task['legend']], 'rows': [{'label': label, 'visible_icon_count': None, 'printed_value': value} for label, value in zip(task['labels'], task['values'])], 'incomplete_or_obscured_icons': False, 'unreadable_or_overlapping_required_text': False, 'composition': 5, 'style_fidelity': 5, 'integration': 5, 'visual_appeal': 5}
    assert not MODULE.score(observation, task)['strict_correct']
    for row, value in zip(observation['rows'], task['values']):
        row['visible_icon_count'] = value
    assert MODULE.score(observation, task)['joint_success']
    observation['readable_text'].pop()
    assert not MODULE.score(observation, task)['strict_correct']
