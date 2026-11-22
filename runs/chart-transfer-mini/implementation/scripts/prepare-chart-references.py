from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]


def main():
    sources = json.loads((ROOT / "data/chart-references/mini-sources.json").read_text())
    folder = ROOT / "runs/chart-transfer-mini/references"
    folder.mkdir(parents=True, exist_ok=True)
    pdf_path = folder / "bateman-useful-junk.pdf"
    if not pdf_path.exists():
        response = httpx.get(sources["paper_url"], timeout=60, follow_redirects=True)
        response.raise_for_status()
        if not response.content.startswith(b"%PDF"):
            raise ValueError("Reference source did not return a PDF")
        pdf_path.write_bytes(response.content)
    pdf = pdfium.PdfDocument(pdf_path)
    page = pdf[sources["pdf_page_index"]]
    bitmap = page.render(scale=4)
    image = bitmap.to_pil()
    for entry in sources["crops"]:
        left, top, right, bottom = entry["box_at_1224x1584"]
        box = (round(left * image.width / 1224), round(top * image.height / 1584),
               round(right * image.width / 1224), round(bottom * image.height / 1584))
        cropped = image.crop(box)
        cropped.save(folder / (entry["id"] + ".png"))
    bitmap.close()
    page.close()
    pdf.close()
    manifest = {**sources, "downloaded_pdf_sha256": hashlib.sha256(pdf_path.read_bytes()).hexdigest()}
    (folder / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    print("Three reference crops prepared: " + str(folder))


if __name__ == "__main__":
    main()
