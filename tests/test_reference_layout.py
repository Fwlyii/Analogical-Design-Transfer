from pathlib import Path

import numpy as np
from PIL import Image
import pytest

from chartmeta.reference_layout import LayoutPlan, bounded_preview, measure_columns, render


def plan():
    return LayoutPlan(title="SAMPLE DESIGN", subtitle="Synthetic data", design_features=[], design_changes=[], variant="coin_stack", background="#fff5de", title_color="#bb7700", text_color="#555555", body_color="#eec033", outline_color="#ad8011", highlight_color="#ffe883", title_box=[0.05, 0.03, 0.60, 0.22], illustration_box=[0.72, 0.03, 0.23, 0.22], chart_box=[0.06, 0.30, 0.88, 0.52], illustration_prompt="emblem")


def test_raster_measurement_and_changed_data(tmp_path):
    asset = tmp_path / "asset.png"
    Image.new("RGBA", (64, 64), (200, 80, 20, 255)).save(asset)
    brief = {"labels": ["One", "Two", "Three"], "values": [30, 60, 100], "unit": "%"}
    render(plan(), brief, asset, tmp_path / "original")
    render(plan(), dict(brief, values=[100, 60, 30]), asset, tmp_path / "changed")
    original = tmp_path / "original/render.png"
    changed = tmp_path / "changed/render.png"
    assert measure_columns(original, brief["values"])["pass"] is True
    assert measure_columns(changed, brief["values"])["pass"] is False
    assert measure_columns(changed, [100, 60, 30])["pass"] is True
    render(plan(), brief, asset, tmp_path / "replay")
    assert original.read_bytes() == (tmp_path / "replay/render.png").read_bytes()


def test_missing_column_cannot_pass(tmp_path):
    image = Image.new("RGB", (1024, 1024), "white")
    image.save(tmp_path / "blank.png")
    assert measure_columns(tmp_path / "blank.png", [20, 40, 60])["pass"] is None


def test_layout_overlap_is_rejected():
    fields = plan().model_dump()
    fields["illustration_box"] = fields["title_box"]
    with pytest.raises(ValueError, match="overlapping"):
        LayoutPlan.model_validate(fields)


def test_noisy_preview_bounded_and_original_preserved(tmp_path):
    source = tmp_path / "noise.png"
    Image.fromarray(np.random.default_rng(1).integers(0, 256, (1600, 1600, 3), dtype=np.uint8)).save(source)
    original = source.read_bytes()
    preview = bounded_preview(source, tmp_path / "preview.jpg")
    assert preview.stat().st_size <= 204800
    with Image.open(preview) as image:
        assert max(image.size) <= 900
    assert source.read_bytes() == original
    with pytest.raises(ValueError, match="preserve_original"):
        bounded_preview(source, source)
