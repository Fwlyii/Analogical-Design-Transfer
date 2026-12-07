import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image


def report_module():
    path = Path(__file__).resolve().parents[1] / 'scripts/design-compile-v23-report.py'
    spec = importlib.util.spec_from_file_location('compile_report', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_noisy_preview_limits_bytes_and_dimensions_without_changing_original(tmp_path):
    report = report_module()
    source = tmp_path / 'original.png'
    pixels = np.random.default_rng(42).integers(0, 256, (1800, 2400, 3), dtype=np.uint8)
    Image.fromarray(pixels).save(source)
    original = source.read_bytes()
    report.PREVIEW_MAX_BYTES = 32 * 1024
    target = report.bounded_preview(source, tmp_path / 'preview.jpg')
    with Image.open(target) as image:
        assert max(image.size) <= 960
        assert image.format == 'JPEG'
    assert target.stat().st_size <= report.PREVIEW_MAX_BYTES
    assert source.read_bytes() == original
    with pytest.raises(ValueError, match='preserve_source'):
        report.bounded_preview(source, source)


@pytest.mark.parametrize('ready,visual,engineering,accepted', [
    (False, True, ['first'], None), (True, False, ['first'], None),
    (True, True, [], None), (True, True, ['first'], 'first'),
])
def test_acceptance_requires_asset_engineering_and_visual_gates(tmp_path, monkeypatch, ready, visual, engineering, accepted):
    report = report_module()
    monkeypatch.setattr(report, 'OUT', tmp_path)
    plan = tmp_path / 'samples/sample/plan/revised/response.json'
    plan.parent.mkdir(parents=True)
    plan.write_text(json.dumps({'ready_for_codegen': ready}))
    summary = {'jobs': [{'job': 'sample', 'engineering_qualified': engineering}]}
    report.finalize_acceptance(summary, {'sample': {'first': {'visual_pass': visual}}})
    assert summary['jobs'][0]['accepted'] == accepted
