from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chartmeta.image_api import save_record
from chartmeta.reference_layout import bounded_preview, measure_columns

OUT = ROOT / "runs/chartgalaxy-v26"


def normalize(source: Path, output: Path, background: str) -> dict:
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    with Image.open(source) as original:
        mode = original.mode
        image = original.convert("RGBA")
        base = Image.new("RGBA", image.size, background)
        composed = Image.alpha_composite(base, image).convert("RGB")
    composed.save(output)
    bounded_preview(output, output.with_suffix(".preview.jpg"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != before:
        raise ValueError("original_changed")
    return {"source": str(source.relative_to(OUT)), "source_sha256": before, "original_mode": mode, "native_size": list(composed.size), "background": background, "output": str(output.relative_to(OUT)), "operation": "alpha_composite_no_geometric_change_no_regeneration"}


def main():
    records = []
    for folder in sorted((OUT / "samples").iterdir()):
        brief = json.loads((folder / "brief.json").read_text())
        layout = json.loads((folder / "layout.json").read_text())
        for condition, filename in [("C", "render.png"), ("G-text", "raw.png")]:
            source = folder / condition / filename
            if not source.exists():
                continue
            output = source.parent / "display.png"
            records.append(normalize(source, output, layout["background"]))
            save_record(source.parent / "display-measurement.json", measure_columns(output, brief["values"]))
    save_record(OUT / "display-normalization.json", {"reason": "initial_preview_discarded_alpha_exposing_hidden_RGB_in_coffee_G_text", "frozen_generator_unchanged": True, "records": records, "invalid_evidence": "initial_coffee_G_text_RGB_preview_and_any_review_using_its_hash"})
    page_path = OUT / "review.html"
    if page_path.exists():
        page = page_path.read_text()
        for record in records:
            folder = Path(record["source"]).parent
            page = page.replace(f'src="{folder}/preview.jpg"', f'src="{folder}/display.preview.jpg"')
        if 'id="display-normalization"' not in page:
            page = page.replace("<h1>", '<p id="display-normalization">显示修正：透明图先合成到公共设计指定底色；原图/原预览均保留。几何未知不算通过，模型返回Schema不算评分。</p><h1>', 1)
        page_path.write_text(page)
    print("normalized displays", len(records), flush=True)


if __name__ == "__main__":
    main()
