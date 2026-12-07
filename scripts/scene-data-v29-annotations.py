from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/scene-data-v29'
FONT = '/home/wenli/.local/share/fonts/NotoSansCJKsc-Regular.otf'


def read(path):
    return json.loads(path.read_text())


def annotate(image_path, observation_path, target):
    with Image.open(image_path) as opened:
        image = opened.convert('RGB')
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(FONT, 13)
    colors = ['#ff2467', '#00bcf2', '#ac38ff', '#ff7614', '#23ba45', '#d817ec', '#177cff', '#c1ac00']
    for index, row in enumerate(read(observation_path)['rows']):
        color = colors[index % len(colors)]
        points = [row.get('start'), row.get('end')]
        if any(point is None or len(point) != 2 for point in points):
            continue
        pixels = [(point[0] * image.width/1000, point[1] * image.height/1000) for point in points]
        draw.line(pixels, fill=color, width=3)
        for horizontal, vertical in pixels:
            draw.ellipse((horizontal-4, vertical-4, horizontal+4, vertical+4), outline=color, width=2)
        draw.text((pixels[1][0]+5, pixels[1][1]), row['label'], font=font, fill=color, stroke_width=2, stroke_fill='white')
    target.parent.mkdir(parents=True, exist_ok=True)
    quality = 88
    while True:
        image.save(target, quality=quality, optimize=True)
        if target.stat().st_size <= 200*1024:
            break
        quality -= 8
        if quality < 30:
            image.thumbnail((max(1, image.width*9//10), max(1, image.height*9//10)))
            quality = 70
    return {'image': str(image_path.relative_to(OUT)), 'observation': str(observation_path.relative_to(OUT)), 'overlay': str(target.relative_to(OUT))}


def main():
    records = []
    for task in read(OUT / 'manifest.json')['tasks']:
        folder = OUT / task['id']
        direct_selection = folder / 'direct-selection.json'
        if direct_selection.exists() and (folder / 'final-direct.json').exists():
            selected = read(direct_selection)['selected']
            records.append(annotate(folder / f'direct/{selected}/preview.jpg', folder / 'final-direct.json', folder / 'measurement-overlays/direct.jpg'))
        for arm in ['free', 'contract']:
            selection = folder / arm / 'selection.json'
            if not selection.exists():
                continue
            versions = [(read(selection)['selected'], f'final-{arm}'), ('half_max', f'variant-{arm}-half_max'), ('rotate', f'variant-{arm}-rotate')]
            for version, name in versions:
                observation = folder / f'{name}.json'
                image = folder / arm / version / 'output/preview.jpg'
                if observation.exists() and image.exists():
                    records.append(annotate(image, observation, folder / f'measurement-overlays/{arm}-{version}.jpg'))
    (OUT / 'measurement-overlays.json').write_text(json.dumps({'description': 'visualization_of_evaluator_estimates_not_independent_measurements', 'records': records}, ensure_ascii=False, indent=2))
    print(f'{len(records)} endpoint overlays saved')


if __name__ == '__main__':
    main()
