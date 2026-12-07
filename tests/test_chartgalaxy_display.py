import importlib.util
from pathlib import Path

from PIL import Image
import pytest


@pytest.mark.parametrize("mode", ["RGBA", "RGB"])
def test_display_normalization_preserves_source_and_visible_pixels(tmp_path, monkeypatch, mode):
    script = Path(__file__).resolve().parents[1] / "scripts/chartgalaxy-v26-display.py"
    spec = importlib.util.spec_from_file_location("chartgalaxy_display", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "OUT", tmp_path)
    source = tmp_path / "raw.png"
    output = tmp_path / "display.png"
    image = Image.new("RGBA", (1254, 1254), (255, 0, 255, 0))
    image.putpixel((10, 10), (10, 20, 30, 255))
    image.convert(mode).save(source)
    original = source.read_bytes()
    record = module.normalize(source, output, "#F7F4EB")
    assert source.read_bytes() == original
    assert record["original_mode"] == mode
    with Image.open(output) as display:
        assert display.size == (1254, 1254)
        assert display.getpixel((10, 10)) == (10, 20, 30)
        assert display.getpixel((0, 0)) == ((247, 244, 235) if mode == "RGBA" else (255, 0, 255))
    preview = output.with_suffix(".preview.jpg")
    assert preview.stat().st_size <= 204800
    with Image.open(preview) as bounded:
        assert max(bounded.size) <= 900
