import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def main():
    parser = argparse.ArgumentParser(description="Tile numbered thumbnails for model screening.")
    parser.add_argument("--folder", type=Path, default=ROOT / "library/reference-screening")
    parser.add_argument("--per-sheet", type=int, default=20)
    args = parser.parse_args()
    items = json.loads((args.folder / "catalog.json").read_text())["items"]
    thumbnails = {path.stem: path for path in (args.folder / "thumbnails").iterdir() if path.suffix != ".json"}
    items = [item for item in items if item["id"] in thumbnails]
    output = args.folder / "contact-sheets"
    output.mkdir(exist_ok=True)
    columns, cell_width, cell_height, label = 5, 360, 300, 34
    font = ImageFont.truetype(FONT, 26)
    index = []
    for sheet_number, start in enumerate(range(0, len(items), args.per_sheet), 1):
        batch = items[start:start + args.per_sheet]
        rows = (len(batch) + columns - 1) // columns
        sheet = Image.new("RGB", (columns * cell_width, rows * (cell_height + label)), "white")
        draw = ImageDraw.Draw(sheet)
        for position, item in enumerate(batch, 1):
            image = Image.open(thumbnails[item["id"]]).convert("RGB")
            image.thumbnail((cell_width - 12, cell_height - 6))
            column, row = (position - 1) % columns, (position - 1) // columns
            left, top = column * cell_width, row * (cell_height + label)
            draw.rectangle([left, top, left + 52, top + label - 2], fill="black")
            draw.text((left + 8, top + 2), str(position), font=font, fill="white")
            sheet.paste(image, (left + (cell_width - image.width) // 2, top + label))
        name = f"sheet-{sheet_number:03d}.jpg"
        sheet.save(output / name, quality=88)
        index.append({"sheet": name, "items": [item["id"] for item in batch]})
    (output / "index.json").write_text(json.dumps(index, indent=2))
    print(f"Built {len(index)} contact sheets")


if __name__ == "__main__":
    main()
