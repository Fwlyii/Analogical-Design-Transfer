from __future__ import annotations

import json
from pathlib import Path
import re
import sys

import cv2
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chartmeta.image_api import save_record
from chartmeta.reference_layout import bounded_preview
from chartmeta.screen import ocr_texts

OUT = ROOT / "runs/chartgalaxy-v26"


def main():
    cv2.setNumThreads(1)
    for folder in sorted((OUT / "samples").iterdir()):
        brief = json.loads((folder / "brief.json").read_text())
        measurement_path = folder / "measurements.json"
        if not measurement_path.exists():
            continue
        measurements = json.loads(measurement_path.read_text())
        for condition, record in measurements.items():
            target = folder / ("verification/reversed" if condition == "counterfactual" else condition)
            image_path = target / ("raw.png" if condition.startswith("G-") else "render.png")
            display = target / "display.png"
            if display.exists():
                image_path = display
                record = json.loads((target / "display-measurement.json").read_text())
            if not image_path.exists():
                continue
            with Image.open(image_path) as opened:
                image = opened.convert("RGB")
            draw = ImageDraw.Draw(image)
            for index, (left, top, width, height) in enumerate(record.get("boxes", [])):
                draw.rectangle([left, top, left + width, top + height], outline="red", width=3)
                draw.text((left, top + 4), str(index + 1), fill="red")
            image.save(target / "measured-boxes.png")
            bounded_preview(target / "measured-boxes.png", target / "measured-boxes.preview.jpg")
            ocr_path = target / ("ocr-normalized.json" if display.exists() else "ocr.json")
            if ocr_path.exists():
                continue
            try:
                texts = ocr_texts(image_path)
                compact = " ".join(item["text"].replace(",", "") for item in texts)
                wanted = [f"{value:g}" for value in brief["values"]]
                missing = [number for number in wanted if not re.search(r"(?<![\d.])" + re.escape(number) + r"(?![\d.])", compact)]
                save_record(ocr_path, {"texts": texts, "values_missing": missing, "evidence": "OCR_text_presence_only_not_category_binding_or_visual_validation"})
                print(folder.name, condition, "OCR missing", missing, flush=True)
            except Exception as error:
                save_record(ocr_path, {"error": str(error)[:500]})


if __name__ == "__main__":
    main()
