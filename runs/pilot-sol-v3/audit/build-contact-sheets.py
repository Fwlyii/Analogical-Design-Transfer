import io
import json
from pathlib import Path

import cairosvg
from PIL import Image, ImageDraw


experiment = Path(__file__).resolve().parents[1]
output = Path(__file__).resolve().parent
previews = sorted(experiment.glob('*/s5-render/*/preview.png'))
sheet = Image.new('RGB', (360, len(previews) * 88), '#F4F1EA')
labels = ImageDraw.Draw(sheet)
inventory = []
for row, preview in enumerate(previews):
    condition = preview.parents[2].name
    identifier = preview.parent.name
    destination = output / condition / identifier
    destination.mkdir(parents=True, exist_ok=True)
    labels.text((8, row * 88 + 2), condition, fill='#2E282A')
    labels.text((8, row * 88 + 16), identifier, fill='#2E282A')
    frames = []
    for index, svg in enumerate(sorted(preview.parent.glob('level-*.svg'))):
        png = cairosvg.svg2png(url=str(svg), output_width=48, output_height=48)
        frame_path = destination / f'{svg.stem}-48.png'
        frame_path.write_bytes(png)
        frame = Image.open(io.BytesIO(png)).convert('RGB')
        sheet.paste(frame, (8 + index * 56, row * 88 + 34))
        frames.append(str(frame_path.relative_to(experiment)))
    inventory.append({'condition': condition, 'candidate_id': identifier,
                      'preview': str(preview.relative_to(experiment)), 'frames_48': frames})
sheet.save(output / 'contact-48.png')
(output / 'inventory.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + '\n')
print(f'{len(inventory)} candidates, {sum(len(item["frames_48"]) for item in inventory)} native 48px frames')
