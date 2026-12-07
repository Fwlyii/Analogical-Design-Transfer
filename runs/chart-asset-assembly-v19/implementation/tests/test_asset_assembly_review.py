import importlib.util
from pathlib import Path

from PIL import Image


def load_review():
    path = Path(__file__).resolve().parents[1] / 'scripts/asset-assembly-v19-review.py'
    spec = importlib.util.spec_from_file_location('asset_review', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_failure_is_recorded_without_aborting_batch(tmp_path, monkeypatch):
    review = load_review()
    monkeypatch.setattr(review, 'OUT', tmp_path)

    def fail(task, retry_502=False):
        raise RuntimeError('review unavailable')

    monkeypatch.setattr(review, 'review_task', fail)
    assert review.guarded(('sample', 'A')) is False
    result = review.runner.read(tmp_path / 'review-errors/sample-A.json')
    assert result == {'error': 'RuntimeError', 'message': 'review unavailable'}


def test_review_image_caps_dimensions_and_preserves_original(tmp_path):
    review = load_review()
    source = tmp_path / 'source.png'
    Image.new('RGB', (1600, 2400), 'white').save(source)
    original = source.read_bytes()
    preview = review.review_image(source)
    assert Image.open(preview).size == (800, 1200)
    assert source.read_bytes() == original
    first_preview = preview.read_bytes()
    assert review.review_image(source).read_bytes() == first_preview
